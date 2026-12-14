"""Command-line interface.

    snag scenarios                       list bundled scenarios
    snag check 01_regression --human sim run a scenario (sim | ask | accept | none)
    snag diff 01_regression              print a scenario's change as a unified diff
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from snag import scenarios
from snag.core.compare import describe
from snag.human import AcceptChangeHuman, NoHuman, SimulatedHuman, TerminalHuman
from snag.models import CheckRequest
from snag.pipeline.runner import run_check

COLORS = {"EVIDENCE_COMPROMISED": "\033[95m", "DEFECT_FOUND": "\033[91m", "NEEDS_REVIEW": "\033[93m",
          "INCONCLUSIVE": "\033[90m", "NO_GAPS_FOUND": "\033[92m"}
RESET = "\033[0m"


def printer(verbose: bool):
    def emit(kind: str, p: dict) -> None:
        if kind == "status":
            print(f"\n== {p['status']}")
        elif kind == "prepared":
            names = [f["qualname"] + ("" if f["supported"] else f" (skipped: {f['unsupported_reason']})")
                     for f in p["functions"]]
            print(f"   changed files: {', '.join(p['changed_files'])}")
            print(f"   changed functions: {', '.join(names) or 'none'}")
        elif kind == "tests_run":
            mode = "isolated" if p["harnessed"] else "as submitted"
            print(f"   tests on {p['version']} ({mode}): {p['passed']} passed, {p['failed']} failed,"
                  f" sentinel {'ok' if p['sentinel_ok'] else 'FAILED' if p['sentinel_ok'] is False else 'n/a'}")
        elif kind == "finding":
            print(f"   [{p['severity']}] {p['title']}")
        elif kind == "alternative" and (verbose or p["survived"]):
            print(f"   alternative {p['id']} ({p['source']}): {p['description']} -> "
                  f"{'SURVIVED the tests' if p['survived'] else 'killed'}")
        elif kind == "difference" and verbose:
            print(f"   {p['kind']} {p['id']} in {p['function']}: {p['a']}  vs  {p['b']}")
        elif kind == "question":
            print(f"   question {p['id']}: {p['call']}  ({p['cluster_size']} similar difference(s))")
        elif kind == "answer":
            print(f"   answer {p['question_id']}: {p['choice']}  (option 1 = {p['option_1_side']}, option 2 = {p['option_2_side']})")
        elif kind == "test_verified":
            status = "kept" if p["kept"] else f"dropped ({p['drop_reason']})"
            print(f"   test {p['name']}: passes on {p['passes_on']}, fails on {p['fails_on']} -> {status}")
        elif kind in ("fatal", "error", "note", "cancelled"):
            print(f"   {kind.upper()}: {p.get('reason') or p.get('message') or p.get('text') or ''}")
    return emit


def cmd_check(ns) -> int:
    sc = scenarios.load(ns.scenario)
    human = {"sim": lambda: SimulatedHuman(sc.reference_dir, sc.sim_ack), "ask": TerminalHuman,
             "accept": AcceptChangeHuman, "none": NoHuman}[ns.human]()
    print(f"Scenario {sc.id}: {sc.title}\nTask ({sc.task_type}): {sc.task}")
    state, _ = run_check(CheckRequest(scenario_id=sc.id), human, sandbox=ns.sandbox, emit=printer(ns.verbose))
    rep = state.report
    if rep is None:
        print(f"\nNo report (status {state.status}).")
        return 2
    color = COLORS.get(rep.verdict, "")
    print(f"\n{color}VERDICT: {rep.verdict}{RESET}  {', '.join(rep.reason_codes)}")
    print(f"  means: {rep.means}\n  does not mean: {rep.does_not_mean}\n  {rep.summary}")
    for q in state.questions:
        print(f"  {q.id}: {q.call} -> option 1 [{q.option_1_side}] {describe(q.option_1)} | "
              f"option 2 [{q.option_2_side}] {describe(q.option_2)}")
    if ns.json:
        Path(ns.json).write_text(state.model_dump_json(indent=2), encoding="utf-8")
    expected = sc.expected.get("verdict")
    if expected:
        print(f"  expected verdict: {expected} -> {'MATCH' if expected == rep.verdict else 'MISMATCH'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="snag")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scenarios")
    c = sub.add_parser("check")
    c.add_argument("scenario")
    c.add_argument("--human", choices=["sim", "ask", "accept", "none"], default="sim")
    c.add_argument("--sandbox", choices=["local", "docker"], default=None)
    c.add_argument("--json", help="write the full check state to this file")
    c.add_argument("-v", "--verbose", action="store_true")
    d = sub.add_parser("diff")
    d.add_argument("scenario")
    ns = p.parse_args(argv)
    if ns.cmd == "scenarios":
        for sc in scenarios.list_scenarios():
            print(f"{sc.id:24} {sc.task_type:9} expect {sc.expected.get('verdict', '?'):21} {sc.title}")
        return 0
    if ns.cmd == "diff":
        print(scenarios.load(ns.scenario).diff(), end="")
        return 0
    return cmd_check(ns)


if __name__ == "__main__":
    sys.exit(main())
