"""Command-line interface.

    snag check --repo .                  check your uncommitted changes against HEAD
    snag check --repo . --base main      check everything since main (commits and working tree)
    snag scenarios                       list bundled scenarios
    snag check 01_regression --human sim run a scenario (sim | ask | accept | none)
    snag diff 01_regression              print a scenario's change as a unified diff
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

from snag import localrepo, scenarios
from snag.core.compare import describe
from snag.human import AcceptChangeHuman, NoHuman, SimulatedHuman, TerminalHuman
from snag.models import CheckRequest, TaskType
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
        elif kind == "agent_started":
            print(f"   agent: {p['model']} (up to {p['max_steps']} steps, ${p['max_cost_usd']:.2f})")
        elif kind == "agent_skipped":
            print(f"   agent skipped: {p['reason']}")
        elif kind == "agent":
            text = p["content"].replace("\n", " ")
            if p["kind"] == "tool_call":
                print(f"   [{p['step']}] -> {p['tool']} {text[:150]}")
            elif p["kind"] == "tool_result" and (verbose or p["is_error"]):
                print(f"   [{p['step']}] <- {'ERROR ' if p['is_error'] else ''}{text[:200]}")
            elif p["kind"] in ("text", "notice") or (p["kind"] == "thinking" and verbose):
                print(f"   [{p['step']}] {p['kind']}: {text[:300]}")
        elif kind == "agent_finished":
            print(f"   agent {p['status']}{': ' + p['reason'] if p.get('reason') else ''} - {p['steps']} step(s), "
                  f"{p['inputs_added']} input(s), {p['alternatives_proposed']} alternative(s), "
                  f"{p['differences_found']} new difference(s), ${p['cost_usd']:.3f}")
            if p.get("summary"):
                print(f"   agent summary: {p['summary']}")
        elif kind in ("fatal", "error", "note", "cancelled"):
            print(f"   {kind.upper()}: {p.get('reason') or p.get('message') or p.get('text') or ''}"
                  + (f" ({p['error']})" if p.get("error") else ""))
    return emit


def print_report(state) -> bool:
    rep = state.report
    if rep is None:
        print(f"\nNo report (status {state.status}).")
        return False
    color = COLORS.get(rep.verdict, "")
    print(f"\n{color}VERDICT: {rep.verdict}{RESET}  {', '.join(rep.reason_codes)}")
    print(f"  means: {rep.means}\n  does not mean: {rep.does_not_mean}\n  {rep.summary}")
    return True


def tests_preview(patch: str) -> str:
    """The new file's name and its test functions, without the helper code above them."""
    lines = [ln[1:] for ln in patch.splitlines() if ln.startswith("+") and not ln.startswith("+++")]
    name = next((ln.split(" b/", 1)[1] for ln in patch.splitlines() if ln.startswith("diff --git")), "")
    marker = next((i for i, ln in enumerate(lines) if ln.startswith("# --- end of encoder")), -1)
    body = "\n".join(lines[marker + 1:]).strip() if marker >= 0 else "\n".join(lines)
    return f"  {name}\n\n" + "\n".join("    " + ln if ln else "" for ln in body.splitlines())


def cmd_check_repo(ns) -> int:
    if ns.agent:
        os.environ["SNAG_AGENT"] = ns.agent
    human = {"ask": TerminalHuman, "accept": AcceptChangeHuman, "none": NoHuman}.get(ns.human or "ask")
    if human is None:
        print("--human sim needs a scenario's reference answers; use ask, accept or none with --repo")
        return 2
    with tempfile.TemporaryDirectory(prefix="snag_local_") as tmp:
        try:
            change = localrepo.prepare(Path(ns.repo), ns.base, Path(tmp))
        except localrepo.LocalRepoError as e:
            print(f"snag: {e}")
            return 2
        task = ns.task or change.task
        print(f"Repository {change.root}\nComparing the working tree with {ns.base} ({change.base_sha[:8]})")
        print(f"Changed: {', '.join(change.changed_files)}")
        print(f"Task ({ns.type}): {task or '(none given: pass --task to make the questions easier to answer)'}")
        request = CheckRequest(repo_id=change.root.name, diff=change.diff, task_description=task,
                               task_type=TaskType(ns.type))
        state, _ = run_check(request, human(), sandbox=ns.sandbox, emit=printer(ns.verbose),
                             base_dir=change.base_dir, python=ns.python)
        if not print_report(state):
            return 2
        if state.fatal == "TESTS_DONT_RUN_HERE":
            print("\n  Your tests don't run in the interpreter Snag used, even on the code before the change.\n"
                  "  Install the project's test dependencies there, or point --python at an environment that\n"
                  "  has them (it also needs pytest and hypothesis).")
        if ns.json:
            Path(ns.json).write_text(state.model_dump_json(indent=2), encoding="utf-8")
        patch = state.report.tests_patch
        if not patch:
            return 0
        kept = sum(1 for t in state.tests if t.kept)
        print(f"\n{kept} verified test(s), each passing on your choice and failing on the other:\n")
        print(tests_preview(patch))
        write = ns.write_tests
        if write is None:
            write = sys.stdin.isatty() and input("Write these tests into the repository? [y/N]: ").strip().lower() == "y"
        if not write:
            print("Not written. Rerun with --write-tests to add them.")
            return 0
        try:
            files = localrepo.write_tests(change, patch)
        except localrepo.LocalRepoError as e:
            print(f"snag: {e}")
            return 2
        print(f"Wrote {', '.join(files)}")
        return 0


def cmd_check(ns) -> int:
    if ns.repo:
        return cmd_check_repo(ns)
    if not ns.scenario:
        print("snag check: give a scenario name, or --repo PATH to check your own repository")
        return 2
    sc = scenarios.load(ns.scenario)
    if ns.agent:
        os.environ["SNAG_AGENT"] = ns.agent
    human = {"sim": lambda: SimulatedHuman(sc.reference_dir, sc.sim_ack), "ask": TerminalHuman,
             "accept": AcceptChangeHuman, "none": NoHuman}[ns.human or "sim"]()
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
    expected = sc.expected_verdict(agent_ran=state.agent.status != "skipped")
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
    c.add_argument("scenario", nargs="?", help="a bundled scenario (or use --repo)")
    c.add_argument("--repo", help="check a change in this git repository: the working tree against --base")
    c.add_argument("--base", default="HEAD", help="with --repo: the commit to compare against (default HEAD)")
    c.add_argument("--task", help="with --repo: what the change is meant to do (default: commit messages since --base)")
    c.add_argument("--type", choices=[t.value for t in TaskType], default="bugfix", help="with --repo: kind of change")
    c.add_argument("--python", help="with --repo: the interpreter that runs your project's code (needs pytest and "
                                     "hypothesis; default: the one running Snag)")
    write = c.add_mutually_exclusive_group()
    write.add_argument("--write-tests", dest="write_tests", action="store_true", default=None,
                       help="with --repo: write the verified tests into the repository without asking")
    write.add_argument("--no-write-tests", dest="write_tests", action="store_false")
    c.add_argument("--human", choices=["sim", "ask", "accept", "none"], default=None,
                   help="who answers: sim (scenarios only), ask in the terminal (default with --repo), accept, none")
    c.add_argument("--sandbox", choices=["local", "docker"], default=None)
    c.add_argument("--json", help="write the full check state to this file")
    c.add_argument("--agent", choices=["auto", "on", "off", "replay"], default=None,
                   help="investigator agent: auto (on when an API key is set), on, off, or replay a recorded run")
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
