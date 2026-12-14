"""Runs the driver inside a sandbox and parses its results."""

from __future__ import annotations

import json

from snag.models import CallSpec, Observation
from snag.sandbox.base import Sandbox


def run_inputs(sb: Sandbox, version_rel: str, module: str, qualname: str,
               inputs: list[CallSpec], timeout_per_call: float = 2.0) -> list[Observation]:
    """Observe `module.qualname` on each input in the given version directory."""
    if not inputs:
        return []
    run = sb.new_run_dir()
    sb.hpath(f"{run}/inputs.json").write_text(
        json.dumps([i.model_dump() for i in inputs], ensure_ascii=False), encoding="utf-8")
    budget = 10 + timeout_per_call * 2 * len(inputs)
    res = sb.exec([sb.python, "-P", "-s", sb.rpath("tools/snag_driver.py"), "run",
                   "--root", sb.rpath(version_rel), "--module", module, "--qualname", qualname,
                   "--inputs", sb.rpath(f"{run}/inputs.json"), "--out", sb.rpath(f"{run}/out.jsonl"),
                   "--timeout", str(timeout_per_call)],
                  timeout=budget)
    out_path = sb.hpath(f"{run}/out.jsonl")
    lines = [ln for ln in out_path.read_text(encoding="utf-8").split("\n") if ln.strip()] if out_path.exists() else []
    results: dict[int, Observation] = {}
    for line in lines:
        rec = json.loads(line)
        if "fatal" in rec:
            return [Observation(outcome="missing", exc_message=rec["fatal"]) for _ in inputs]
        i = rec.pop("i")
        rec.pop("error", None)
        results[i] = Observation(**rec)
    # Inputs with no result: the process crashed or timed out on them.
    reason = "process timed out" if res.timed_out else f"process exited ({res.rc})"
    return [results.get(i) or Observation(outcome="crash", exc_message=reason) for i in range(len(inputs))]


def generate_inputs(sb: Sandbox, version_rel: str, module: str, qualname: str, n: int = 20) -> tuple[list[CallSpec], str | None]:
    """Hypothesis-generated inputs from type hints (runs inside the sandbox)."""
    run = sb.new_run_dir()
    sb.exec([sb.python, "-P", "-s", sb.rpath("tools/snag_driver.py"), "gen",
             "--root", sb.rpath(version_rel), "--module", module, "--qualname", qualname,
             "--n", str(n), "--out", sb.rpath(f"{run}/gen.json")], timeout=60)
    path = sb.hpath(f"{run}/gen.json")
    if not path.exists():
        return [], "generator did not run"
    data = json.loads(path.read_text(encoding="utf-8"))
    return [CallSpec(**i) for i in data["inputs"]], data.get("error")
