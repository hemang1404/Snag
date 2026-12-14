"""Every bundled scenario, end to end, with the simulated human (local sandbox)."""

import pytest

from snag import scenarios
from snag.human import SimulatedHuman
from snag.models import CheckRequest
from snag.pipeline.runner import run_check

ALL = scenarios.list_scenarios()


@pytest.mark.parametrize("sc", ALL, ids=[s.id for s in ALL])
def test_scenario_verdict(sc):
    state, _ = run_check(CheckRequest(scenario_id=sc.id), SimulatedHuman(sc.reference_dir, sc.sim_ack))
    assert state.report is not None, state.status
    assert state.agent.status == "skipped"  # conftest turns the agent off
    assert state.report.verdict == sc.expected_verdict(agent_ran=False), state.report.reason_codes
    assert len(state.questions) <= 3
    # Every kept test must pass on the chosen behaviour and fail on the rejected one.
    entries = {e.id: e for e in state.ledger}
    for t in state.tests:
        if t.kept:
            e = entries[t.ledger_entry_id]
            assert e.chose_side is None or e.chose_side in t.passes_on
            assert all(r in t.fails_on for r in e.rejected_sides)


def test_regression_scenario_asks_about_bare_numbers():
    sc = scenarios.load("01_regression")
    state, _ = run_check(CheckRequest(scenario_id=sc.id), SimulatedHuman(sc.reference_dir, True))
    q = state.questions[0]
    assert {q.option_1_side, q.option_2_side} == {"p0", "p1"}
    assert q.call in ("parse_duration('1')", "parse_duration('2')", "parse_duration('45')")
    assert state.report.tests_patch and "def test_snag_parse_duration" in state.report.tests_patch
