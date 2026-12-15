"""Run bundled scenarios through a running Snag API over HTTP, the way the web page does.

For each scenario: start a check, wait for the questions, answer them the way the simulated
reviewer would (by running the scenario's reference implementation on each question's input),
wait for the verdict, read the event stream, and approve the tests. Then compare the verdict with
the one the scenario expects.

    python scripts/e2e_http.py                              # all scenarios, API at 127.0.0.1:8000
    python scripts/e2e_http.py --api https://<space>.hf.space 03_llm_alternative

A public-mode server allows 5 checks an hour per client, so run a few scenarios at a time there.
Exit code 0 means every scenario matched.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from snag import scenarios
from snag.core.compare import same
from snag.models import CallSpec, Observation
from snag.sandbox.base import LocalSandbox
from snag.sandbox.driver_runner import run_inputs

TERMINAL = {"DONE", "FAILED", "CANCELLED"}


class Api:
    def __init__(self, base: str):
        self.base = base.rstrip("/")

    def call(self, method: str, path: str, body: dict | None = None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"null")

    def wait(self, cid: str, until: set[str], timeout: float) -> dict:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            _, v = self.call("GET", f"/api/checks/{cid}")
            if v["status"] in until:
                return v
            time.sleep(1)
        raise TimeoutError(f"check {cid} still {v['status']} after {timeout:.0f}s")

    def events(self, cid: str) -> list[dict]:
        """Read the whole server-sent event stream of a finished check."""
        out, current = [], {}
        with urllib.request.urlopen(f"{self.base}/api/checks/{cid}/events", timeout=60) as r:
            for raw in r:
                line = raw.decode("utf-8").rstrip("\n").rstrip("\r")
                if not line:
                    if "data" in current:
                        ev = json.loads(current["data"])
                        out.append({"seq": int(current.get("id", ev.get("seq", 0))), "type": ev.get("type")})
                        if ev.get("type") == "end":
                            break
                    current = {}
                elif not line.startswith(":") and ":" in line:
                    k, v = line.split(":", 1)
                    current[k] = v.lstrip()
        return out


class Reviewer:
    """Answers like snag.human.SimulatedHuman, using only what the API shows."""

    def __init__(self, sc, root: Path):
        self.sc = sc
        self.sb = LocalSandbox(root=root)
        ref = self.sb.hpath("ref")
        shutil.copytree(sc.repo_dir, ref)
        for layer in (sc.dir / "after", sc.reference_dir):
            if layer and layer.is_dir():
                shutil.copytree(layer, ref, dirs_exist_ok=True)

    def answers(self, state: dict) -> list[dict]:
        if self.sc.reference_dir is None:
            return [{"question_id": q["id"], "choice": "NOT_SURE"} for q in state["questions"]]
        fns = {f["id"]: f for f in state["functions"]}
        out = []
        for q in state["questions"]:
            fn = fns[q["function_id"]]
            r = run_inputs(self.sb, "ref", fn["module"], fn["qualname"], [CallSpec(**q["witness"])])[0]
            o1, o2 = Observation(**q["option_1"]), Observation(**q["option_2"])
            a = {"question_id": q["id"]}
            if same(r, o1) and same(r, o2):
                a["choice"] = "BOTH_ACCEPTABLE"
            elif same(r, o1):
                a["choice"] = "OPTION_1"
            elif same(r, o2):
                a["choice"] = "OPTION_2"
            elif r.outcome == "raise" and r.exc_type == "TypeError":
                a["choice"] = "INPUT_INVALID"
            elif r.outcome == "raise":
                a.update(choice="NEITHER", expected=f"raises:{r.exc_type}")
            elif r.outcome == "return" and r.display:
                a.update(choice="NEITHER", expected=r.display)
            else:
                a["choice"] = "NOT_SURE"
            out.append(a)
        return out


def run_one(api: Api, sc, timeout: float) -> list[str]:
    """Run one scenario; return the list of problems (empty if it passed)."""
    problems = []
    status, started = api.call("POST", "/api/checks", {"scenario_id": sc.id})
    if status not in (200, 201, 202):
        return [f"start returned {status}: {started}"]
    cid = started["check_id"]
    v = api.wait(cid, TERMINAL | {"AWAITING_HUMAN"}, timeout)
    st = v["state"]
    print(f"  {cid}: {v['status']} with {len(st['questions'])} question(s), "
          f"{len(st['open_acknowledgements'])} acknowledgement(s)")

    if v["status"] == "AWAITING_HUMAN":
        if any("option_1_side" in q for q in st["questions"]):
            problems.append("question sides were visible before answering")
        if len(st["questions"]) > 3:
            problems.append(f"{len(st['questions'])} questions (limit is 3)")
        status, _ = api.call("POST", f"/api/checks/{cid}/approve-tests", {})
        if status != 409:
            problems.append(f"approving before the answers returned {status}, expected 409")
        with tempfile.TemporaryDirectory() as tmp:
            answers = Reviewer(sc, Path(tmp)).answers(st)
        print("  answers: " + ", ".join(a["choice"] for a in answers))
        body = {"answers": answers, "actor": "e2e",
                "acknowledgements": {f: sc.sim_ack for f in st["open_acknowledgements"]}}
        status, resp = api.call("POST", f"/api/checks/{cid}/answers", body)
        if status != 202:
            return problems + [f"answers returned {status}: {resp}"]
        v = api.wait(cid, TERMINAL, timeout)
        st = v["state"]
        if not all("option_1_side" in q for q in st["questions"]):
            problems.append("question sides were not revealed after answering")

    if v["status"] != "DONE":
        return problems + [f"ended {v['status']}: {st.get('fatal')}"]

    agent_ran = st["agent"]["status"] in ("finished", "stopped")
    want = sc.expected_verdict(agent_ran=agent_ran)
    got = st["report"]["verdict"]
    kept = [t for t in st["tests"] if t["kept"]]
    print(f"  verdict {got} (expected {want}; agent {st['agent']['status']}), {len(kept)} verified test(s)")
    if got != want:
        problems.append(f"verdict {got}, expected {want} ({st['report'].get('reason_codes')})")

    events = api.events(cid)
    seqs = [e["seq"] for e in events]
    if not events or events[-1]["type"] != "end":
        problems.append("event stream did not end with an end event")
    if seqs != list(range(1, len(seqs) + 1)):
        problems.append("event ids are not 1..n in order")

    status, appr = api.call("POST", f"/api/checks/{cid}/approve-tests", {"actor": "e2e"})
    if kept:
        if status != 200 or not (appr or {}).get("tests_patch", "").startswith("diff --git"):
            problems.append(f"approval returned {status} without a patch")
    elif status not in (200, 409):
        problems.append(f"approval with no tests returned {status}")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("ids", nargs="*", help="scenario ids (default: all)")
    ap.add_argument("--api", default="http://127.0.0.1:8000")
    ap.add_argument("--timeout", type=float, default=300, help="seconds to wait at each stage")
    args = ap.parse_args()

    api = Api(args.api)
    status, health = api.call("GET", "/api/health")
    if status != 200:
        print(f"API at {args.api} is not healthy: {status} {health}")
        return 2
    print(f"API {args.api}: agent {health.get('agent')}, sandbox {health.get('sandbox')}, "
          f"public mode {health.get('public_mode')}")

    chosen = [scenarios.load(i) for i in args.ids] if args.ids else scenarios.list_scenarios()
    failed = []
    for sc in chosen:
        print(f"\n{sc.id}: {sc.title}")
        started = time.monotonic()
        try:
            problems = run_one(api, sc, args.timeout)
        except Exception as e:  # report and carry on with the next scenario
            problems = [f"{type(e).__name__}: {e}"]
        took = time.monotonic() - started
        if problems:
            failed.append(sc.id)
            for p in problems:
                print(f"  FAIL {p}")
        print(f"  {'FAILED' if problems else 'passed'} in {took:.0f}s")

    print(f"\n{len(chosen) - len(failed)}/{len(chosen)} scenarios passed"
          + (f"; failed: {', '.join(failed)}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
