"""A refactor promises unchanged behaviour, so some questions answer themselves."""

from snag import scenarios
from snag.agent.scripted import ScriptedLLM
from snag.core.cluster import REFACTOR_CONTRACT
from snag.human import SimulatedHuman
from snag.models import CheckRequest
from snag.pipeline.runner import run_check

FID = "tinyutils/seq.py::chunk"

# An alternative that passes chunk()'s tests (they only use lists) but differs on strings:
# it wraps each slice in list(), so chunk('abcde', 2) gives [['a', 'b'], ...] instead of ['ab', ...].
LIST_WRAP = [
    [{"tool": "propose_alternative", "input": {
        "function_id": FID,
        "search": "    return [items[i:i + n] for i in range(0, len(items), n)]",
        "replace": "    return [list(items[i:i + n]) for i in range(0, len(items), n)]",
        "description": "wraps each chunk in list()"}}],
    [{"tool": "run_inputs", "input": {"function_id": FID, "calls": ["chunk('abcde', 2)", "chunk((1, 2, 3), 2)"],
                                      "why": "sequences other than lists"}}],
    [{"tool": "finish", "input": {"summary": "list() alternative differs on strings and tuples."}}],
]


def _run(scenario_id, steps):
    sc = scenarios.load(scenario_id)
    return run_check(CheckRequest(scenario_id=scenario_id), SimulatedHuman(sc.reference_dir, sc.sim_ack),
                     llm=ScriptedLLM(steps))[0]


def test_refactor_does_not_ask_about_behaviour_the_change_kept():
    state = _run("07_refactor", LIST_WRAP)
    assert state.agent.status == "finished" and state.agent.alternatives_proposed == 1
    survivors = [d for d in state.differences if d.kind == "survivor" and d.function_id == FID]
    assert survivors, "the alternative should differ from the change on strings and tuples"
    assert all(d.pinned and d.pinned_reason == REFACTOR_CONTRACT for d in survivors)
    assert state.questions == []
    assert state.report.verdict == "NO_GAPS_FOUND"
    assert f"SETTLED_BY_REFACTOR_CONTRACT:{len(survivors)}" in state.report.reason_codes


def test_bugfix_still_asks_when_before_and_after_agree():
    """Scenario 03's defect sits exactly where before == after; only refactors may skip those."""
    sc = scenarios.load("03_llm_alternative")
    state = run_check(CheckRequest(scenario_id=sc.id), SimulatedHuman(sc.reference_dir, sc.sim_ack),
                      llm=ScriptedLLM.from_file(sc.dir / "agent_script.yaml"))[0]
    assert not any(d.pinned_reason == REFACTOR_CONTRACT for d in state.differences)
    assert len(state.questions) == 1
    assert state.report.verdict == "DEFECT_FOUND"
