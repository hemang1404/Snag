"""Run Snag on real commits from open-source libraries.

Two kinds of case, listed in a JSON file (default: scripts/real_cases.json):

  regression     a commit that broke a function, and the later commit where the maintainers fixed
                 it. Snag checks the breaking commit; the simulated reviewer answers from the fixed
                 version. A catch is DEFECT_FOUND.
  fix            an ordinary bug fix that stayed fixed. The reviewer answers from the commit itself,
                 so every question is extra work: this measures how much Snag asks of a reviewer on
                 a correct change, and whether it raises false alarms.

Repositories are cloned into a cache folder (default: backend/.real_repos, git-ignored). Only .py files
are exported from each commit, pytest configuration is reduced to where the tests live (the library's
own settings tend to need its CI plugins), and a src/ layout is flattened so packages import from the
repository root, which is how Snag runs code.

Snag runs the library's code and tests on this machine with the local sandbox, which is not isolated:
only list repositories you are willing to run.

    python scripts/real_code.py                       # deterministic (no agent)
    python scripts/real_code.py --agent on            # with the live agent (needs a model key)
"""

from __future__ import annotations

import argparse
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from snag.human import SimulatedHuman
from snag.models import CheckRequest, TaskType
from snag.pipeline import runner
from snag.core.astutil import tests_dir
from snag.scenarios import build_diff

KEEP = {"pyproject.toml", "setup.cfg", "tox.ini", "pytest.ini"}


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          text=True, encoding="utf-8").stdout


def clone(url: str, cache: Path) -> Path:
    name = url.rstrip("/").removesuffix(".git").rsplit("/", 1)[-1]
    dest = cache / name
    if not (dest / ".git").is_dir():
        cache.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--quiet", "--filter=blob:none", url, str(dest)], check=True)
    return dest


def export(repo: Path, sha: str, dest: Path, generated: dict[str, str] | None = None,
           skip: list[str] | None = None) -> Path:
    """The .py files and pytest config at `sha`, with a src/ layout flattened to the root."""
    data = subprocess.run(["git", "-C", str(repo), "archive", "--format=zip", sha],
                          check=True, capture_output=True).stdout
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in z.infolist():
            rel = info.filename
            if info.is_dir():
                continue
            in_tests = any(part in ("tests", "test") for part in rel.split("/")[:-1])
            if not (rel.endswith(".py") or rel in KEEP or (in_tests and _is_text(z.read(info)))):
                continue  # test data files are kept; other non-Python files aren't needed
            rel = rel.removeprefix("src/")
            if not rel or rel in (skip or []):  # e.g. test files needing packages that aren't installed
                continue
            out = dest / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(z.read(info))
    # The library's own pytest settings often need its CI plugins (coverage, warning filters that
    # name them). Keep only where the tests live.
    for rel, text in (generated or {}).items():  # files a build step would create, e.g. _version.py
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        (dest / rel).write_text(text, encoding="utf-8")
    where = tests_dir(dest)
    for name in KEEP:
        if (dest / name).exists():
            (dest / name).unlink()
    (dest / "pytest.ini").write_text(f"[pytest]\ntestpaths = {where}\n", encoding="utf-8")
    return dest


def _is_text(data: bytes) -> bool:
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return b"\0" not in data


def py_files(d: Path) -> set[str]:
    return {p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file()}


def run_case(case: dict, cache: Path, work: Path, agent: str) -> dict:
    repo = clone(case["repo"], cache)
    change = case["bad"] if case["kind"] == "regression" else case["commit"]
    parent = git(repo, "rev-parse", f"{change}^").strip()
    tag = f"{case['name']}-{change[:8]}"
    gen, skip = case.get("generated"), case.get("skip")
    base = export(repo, parent, work / tag / "base", gen, skip)
    after = export(repo, change, work / tag / "after", gen, skip)
    ref_sha = case["fixed"] if case["kind"] == "regression" else change
    reference = export(repo, ref_sha, work / tag / "ref", gen, skip)
    deleted = sorted(py_files(base) - py_files(after))
    diff = build_diff(base, after, deleted)
    subject = git(repo, "log", "-1", "--format=%s", change).strip()
    task = case.get("task") or subject

    runner.resolve = lambda request: (base, diff, task, TaskType(case.get("task_type", "bugfix")))
    os.environ["SNAG_AGENT"] = agent
    t0 = time.monotonic()
    try:
        state, _ = runner.run_check(CheckRequest(repo_id="real", diff=diff or "-"), SimulatedHuman(reference, True))
    except Exception as e:
        return {"case": tag, "kind": case["kind"], "error": f"{type(e).__name__}: {e}"[:300]}
    verdict = state.report.verdict if state.report else None
    fns = [{"id": f.id, "supported": f.supported, "why_not": f.unsupported_reason,
            "floor_complete": f.floor_complete, "valid_inputs": f.valid_inputs} for f in state.functions]
    return {
        "case": tag, "kind": case["kind"], "repo": case["repo"], "commit": change, "reference": ref_sha,
        "task": task, "verdict": verdict, "reasons": state.report.reason_codes if state.report else [],
        "fatal": state.fatal,
        "caught": verdict == "DEFECT_FOUND" if case["kind"] == "regression" else None,
        "false_alarm": verdict in ("DEFECT_FOUND", "EVIDENCE_COMPROMISED") if case["kind"] == "fix" else None,
        "questions": [{"call": q.call, "kind": q.kind} for q in state.questions],
        "answers": [e.answer.choice for e in state.ledger],
        "integrity": [f.check for f in state.integrity],
        "functions": fns,
        "agent": {"status": state.agent.status, "steps": state.agent.steps, "cost": round(state.agent.cost_usd, 4)},
        "seconds": round(time.monotonic() - t0, 1),
        "expected_example": case.get("example_call"),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases", default=str(ROOT / "scripts" / "real_cases.json"))
    ap.add_argument("--cache", default=str(ROOT / ".real_repos"), help="where repositories are cloned")
    ap.add_argument("--agent", choices=["off", "on"], default="off")
    ap.add_argument("--only", help="run only cases whose name contains this")
    ap.add_argument("--out", default="eval_results")
    args = ap.parse_args()
    if args.agent == "on":
        try:
            from dotenv import load_dotenv
            load_dotenv(ROOT / ".env", override=False)
        except ImportError:
            pass

    spec = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    cases = [{**c, "kind": "regression"} for c in spec.get("regressions", [])] + \
            [{**c, "kind": "fix"} for c in spec.get("correct_fixes", [])]
    if args.only:
        cases = [c for c in cases if args.only in c["name"]]

    results = []
    work = Path(tempfile.mkdtemp(prefix="snag-real-"))
    try:
        for c in cases:
            r = run_case(c, Path(args.cache), work, args.agent)
            results.append(r)
            if "error" in r:
                print(f"{r['case']:<28} ERROR {r['error']}")
                continue
            supported = sum(f["supported"] for f in r["functions"])
            print(f"{r['case']:<28} {r['kind']:<10} {r['verdict'] or '-':<20} "
                  f"questions={len(r['questions'])} functions={supported}/{len(r['functions'])} "
                  f"{r['seconds']}s", flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    regs = [r for r in results if r["kind"] == "regression" and "error" not in r]
    fixes = [r for r in results if r["kind"] == "fix" and "error" not in r]
    print(f"\nRegressions caught: {sum(r['caught'] for r in regs)}/{len(regs)}")
    if fixes:
        qs = [len(r["questions"]) for r in fixes]
        print(f"Correct fixes: {sum(r['false_alarm'] for r in fixes)}/{len(fixes)} false alarms, "
              f"{sum(qs)} question(s) in total (max {max(qs)} on one change)")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"real-{args.agent}-{datetime.now():%Y%m%d-%H%M%S}.json"
    path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Results: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
