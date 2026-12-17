"""Evaluate the investigator agent on the bundled scenarios.

Each scenario runs once with the agent off (the baseline) and `--repeats` times with the agent in
the chosen mode, answered by the simulated reviewer. A run passes when its verdict matches the
verdict the scenario expects with the agent, and every kept test still passes on the chosen
behaviour and fails on the rejected one. The report also shows what the agent changed relative to
the baseline, its steps, cost, tool errors and why it stopped.

    python scripts/eval_agent.py --mode replay              # free: replays recorded runs
    python scripts/eval_agent.py --list-gemini-models       # what your GEMINI_API_KEY can call
    python scripts/eval_agent.py --mode on --model <gemini-model-id> --price 0.75,3.75 --repeats 3
    python scripts/eval_agent.py --mode on --model claude-haiku-5-5 03_llm_alternative

Live runs cost money. Keys are read from the environment or backend/.env (git-ignored):
ANTHROPIC_API_KEY for Claude, GEMINI_API_KEY for Gemini. For Gemini, pass the model's price
with --price (USD per million input,output tokens); without it cost is over-estimated at $4/$20.

`--budget` (default $5) is a hard stop: no new live run starts once the total spent reaches it.
Each live run is also capped by the agent's own limits (20 steps, $1.00, 5 minutes by default).
Writes a JSON file with every run and prints a summary table. Exit code 0 means every run passed.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from snag import scenarios
from snag.agent.llm import provider
from snag.human import SimulatedHuman
from snag.models import CheckRequest
from snag.pipeline.runner import run_check
from snag.pipeline.stages import Config


def _question_details(state) -> list[dict]:
    """What each question compared, so extra questions can be told apart from useful ones."""
    from snag.core.astutil import spec_key
    from snag.core.compare import same

    alts = {a.id: a for a in state.alternatives}
    answers = {e.question_id: e.answer.choice for e in state.ledger}

    def side(sid: str) -> str:
        a = alts.get(sid)
        return f"{a.source}:{a.description}" if a else sid

    out = []
    for q in state.questions:
        keys = [spec_key(c) for c in state.inputs.get(q.function_id, [])]
        obs = state.observations.get(q.function_id, {})
        before_eq_after = None
        if spec_key(q.witness) in keys and obs.get("p0") and obs.get("p1"):
            i = keys.index(spec_key(q.witness))
            before_eq_after = same(obs["p0"][i], obs["p1"][i])
        out.append({"call": q.call, "kind": q.kind, "option_1": [side(q.option_1_side), q.option_1.display],
                    "option_2": [side(q.option_2_side), q.option_2.display],
                    "before_equals_after": before_eq_after, "cluster_size": q.cluster_size,
                    "answer": answers.get(q.id)})
    return out


def run_once(sc, mode: str, agent_seconds: float | None = None) -> dict:
    os.environ["SNAG_AGENT"] = mode
    t0 = time.monotonic()
    cfg = Config(agent_max_seconds=agent_seconds) if agent_seconds else None
    state, _ = run_check(CheckRequest(scenario_id=sc.id), SimulatedHuman(sc.reference_dir, sc.sim_ack), config=cfg)
    a = state.agent
    ran = a.status in ("finished", "stopped")
    verdict = state.report.verdict if state.report else None
    expected = sc.expected_verdict(agent_ran=ran)

    # The same invariant the scenario tests check: kept tests separate the two behaviours.
    entries = {e.id: e for e in state.ledger}
    bad_tests = []
    for t in state.tests:
        if t.kept:
            e = entries[t.ledger_entry_id]
            if (e.chose_side is not None and e.chose_side not in t.passes_on) or \
                    any(r not in t.fails_on for r in e.rejected_sides):
                bad_tests.append(t.name)

    return {
        "scenario": sc.id, "mode": mode, "verdict": verdict, "expected": expected,
        "passed": verdict == expected and not bad_tests and state.report is not None,
        "fatal": state.fatal, "bad_tests": bad_tests,
        "questions": len(state.questions), "kept_tests": sum(t.kept for t in state.tests),
        "question_details": _question_details(state),
        "agent": {
            "status": a.status, "reason": a.reason, "model": a.model, "steps": a.steps, "tokens": a.tokens,
            "cost_usd": round(a.cost_usd, 4), "inputs_added": a.inputs_added,
            "alternatives_proposed": a.alternatives_proposed, "differences_found": a.differences_found,
            "tool_calls": sum(e.kind == "tool_call" for e in a.events),
            "tool_errors": sum(e.kind == "tool_result" and e.is_error for e in a.events),
            "summary": a.summary,
        },
        "seconds": round(time.monotonic() - t0, 1),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("ids", nargs="*", help="scenario ids (default: all)")
    ap.add_argument("--mode", choices=["on", "replay"], default="replay")
    ap.add_argument("--repeats", type=int, default=1, help="agent runs per scenario (live runs vary)")
    ap.add_argument("--model", help="agent model for live runs (sets AGENT_MODEL)")
    ap.add_argument("--budget", type=float, default=5.0, help="stop starting live runs past this many USD")
    ap.add_argument("--price", help="Gemini price, '<input>,<output>' USD per million tokens (sets AGENT_PRICE)")
    ap.add_argument("--list-gemini-models", action="store_true", help="list the Gemini models your key can call")
    ap.add_argument("--out", default="eval_results", help="folder for the JSON results")
    ap.add_argument("--agent-seconds", type=float, help="agent wall-clock limit (default 300); raise it for rate-limited free-tier keys, the step and cost limits are unchanged")
    ap.add_argument("--retries", type=int, help="model call attempts on rate limits and server errors (sets AGENT_RETRIES)")
    args = ap.parse_args()

    try:
        from dotenv import load_dotenv
        load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)
    except ImportError:
        pass
    if args.model:
        os.environ["AGENT_MODEL"] = args.model
    if args.price:
        os.environ["AGENT_PRICE"] = args.price
    if args.retries:
        os.environ["AGENT_RETRIES"] = str(args.retries)

    if args.list_gemini_models:
        from snag.agent.gemini import list_models
        print("\n".join(list_models()))
        return 0

    prov = provider()
    if args.mode == "on":
        keys = {"anthropic": ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"),
                "gemini": ("GEMINI_API_KEY", "GOOGLE_API_KEY")}
        if not any(os.environ.get(k) for k in keys[prov]):
            print(f"Live mode with {prov} needs {' or '.join(keys[prov])} in the environment or backend/.env.")
            return 2
        if prov == "gemini" and not os.environ.get("AGENT_MODEL", "").startswith("gemini"):
            print("Pass a Gemini model with --model (see --list-gemini-models).")
            return 2
        print(f"Live agent: {prov}, model {os.environ.get('AGENT_MODEL') or 'default'}")
        if prov == "gemini" and not os.environ.get("AGENT_PRICE"):
            print("No --price given: cost is estimated at $4/$20 per million tokens (likely too high).")

    chosen = [scenarios.load(i) for i in args.ids] if args.ids else scenarios.list_scenarios()
    runs, spent, skipped, baselines = [], 0.0, [], {}
    for sc in chosen:
        base = baselines[sc.id] = run_once(sc, "off")
        print(f"\n{sc.id}: baseline (no agent) {base['verdict']}, {base['questions']} question(s)")
        for i in range(args.repeats):
            if args.mode == "on" and spent >= args.budget:
                skipped.append(f"{sc.id}#{i + 1}")
                continue
            r = run_once(sc, args.mode, args.agent_seconds)
            r["run"] = i + 1
            r["baseline_verdict"] = base["verdict"]
            r["baseline_questions"] = base["questions"]
            spent += r["agent"]["cost_usd"]
            runs.append(r)
            a = r["agent"]
            print(f"  run {i + 1}: {r['verdict']} (expected {r['expected']}) {'PASS' if r['passed'] else 'FAIL'}"
                  f" | agent {a['status']}, {a['steps']} steps, {a['tool_calls']} tool calls,"
                  f" {a['tool_errors']} errors, {r['questions']} question(s), ${a['cost_usd']:.3f}, {r['seconds']}s"
                  + (f" | stopped: {a['reason']}" if a["status"] == "stopped" else "")
                  + (f" | bad tests: {r['bad_tests']}" if r["bad_tests"] else ""))

    # Summary per scenario.
    # "Questions" is baseline -> agent runs: questions the agent adds are reviewer effort, worth it only
    # when they change the verdict.
    print("\n| Scenario | Pass | Verdict(s) | Changed vs baseline | Questions (baseline -> runs) "
          "| Steps (median) | Cost (median) | Tool errors |")
    print("|---|---|---|---|---|---|---|---|")
    for sc in chosen:
        rs = [r for r in runs if r["scenario"] == sc.id]
        if not rs:
            continue
        verdicts = sorted({r["verdict"] or "none" for r in rs})
        changed = sum(r["verdict"] != r["baseline_verdict"] for r in rs)
        qs = ", ".join(str(r["questions"]) for r in rs)
        print(f"| {sc.id} | {sum(r['passed'] for r in rs)}/{len(rs)} | {', '.join(verdicts)} | {changed}/{len(rs)}"
              f" | {baselines[sc.id]['questions']} -> {qs}"
              f" | {statistics.median(r['agent']['steps'] for r in rs):g}"
              f" | ${statistics.median(r['agent']['cost_usd'] for r in rs):.3f}"
              f" | {sum(r['agent']['tool_errors'] for r in rs)} |")
    passed = sum(r["passed"] for r in runs)
    print(f"\n{passed}/{len(runs)} runs passed, total agent cost ${spent:.3f}"
          + (f"; {len(skipped)} run(s) skipped by the ${args.budget:.2f} budget" if skipped else ""))

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    path = out / f"eval-{args.mode}-{stamp}.json"
    path.write_text(json.dumps({"mode": args.mode, "provider": prov, "model": os.environ.get("AGENT_MODEL"),
                                "price": os.environ.get("AGENT_PRICE"),
                                "repeats": args.repeats, "budget_usd": args.budget, "spent_usd": round(spent, 4),
                                "skipped": skipped, "baselines": baselines, "runs": runs}, indent=2),
                    encoding="utf-8")
    print(f"Results: {path}")
    return 0 if passed == len(runs) and not skipped else 1


if __name__ == "__main__":
    sys.exit(main())
