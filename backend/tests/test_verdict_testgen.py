from snag.core.testgen import compile_tests, expected_from_answer
from snag.core.verdict import decide
from snag.models import (Answer, CallSpec, ChangedFunction, CheckRequest, CheckState, Difference,
                         IntegrityFinding, LedgerEntry, Observation, Question, Severity, TaskType, VerdictKind)
from snag.sandbox.driver.snag_canon import canon


def fn(**kw):
    base = dict(id="m.py::f", file="m.py", module="m", qualname="f", span_p1=(1, 3), signature="f(x)",
                has_type_hints=True, floor_complete=True)
    base.update(kw)
    return ChangedFunction(**base)


def state(**kw):
    s = CheckState(check_id="c1", request=CheckRequest(scenario_id="x"), task_type=TaskType.bugfix,
                   functions=[fn()])
    for k, v in kw.items():
        setattr(s, k, v)
    return s


def obs(v):
    return Observation(outcome="return", value=canon(v), display=repr(v))


def question(side1="p0", side2="p1"):
    return Question(id="q1", cluster_id="c1", function_id="m.py::f", kind="delta", call="f(2)",
                    witness=CallSpec(args=[2]), option_1=obs(2), option_2=obs(3),
                    option_1_side=side1, option_2_side=side2)


def entry(choice, chose=None, expected=None):
    return LedgerEntry(id="L1", question_id="q1", answer=Answer(question_id="q1", choice=choice, expected=expected),
                       chose_side=chose, actor="t", evidence_hash="h" * 64)


def delta():
    return Difference(id="d1", function_id="m.py::f", kind="delta", side_a="p0", side_b="p1",
                      input=CallSpec(args=[2]), obs_a=obs(2), obs_b=obs(3), aspect="value")


def finding(sev, ack=None):
    return IntegrityFinding(id="i1", check="X", severity=sev, title="t", detail="d", acknowledged=ack)


def test_compromised_wins_over_everything():
    s = state(integrity=[finding(Severity.COMPROMISING)], fatal="TESTS_FAIL_ON_CHANGE",
              ledger=[entry("OPTION_1", "p0")], questions=[question()])
    assert decide(s)[0] == VerdictKind.EVIDENCE_COMPROMISED


def test_rejected_acknowledgement_is_compromising():
    assert decide(state(integrity=[finding(Severity.NEEDS_ACK, ack=False)]))[0] == VerdictKind.EVIDENCE_COMPROMISED


def test_choosing_the_old_behaviour_is_a_defect():
    s = state(questions=[question()], ledger=[entry("OPTION_1", "p0")], differences=[delta()])
    assert decide(s)[0] == VerdictKind.DEFECT_FOUND


def test_neither_is_a_defect():
    s = state(questions=[question()], ledger=[entry("NEITHER", None, "4")], differences=[delta()])
    assert decide(s)[0] == VerdictKind.DEFECT_FOUND


def test_open_questions_need_review():
    s = state(questions=[question()], differences=[delta()])
    assert decide(s)[0] == VerdictKind.NEEDS_REVIEW
    s.ledger = [entry("NOT_SURE")]
    assert decide(s)[0] == VerdictKind.NEEDS_REVIEW


def test_unacknowledged_finding_needs_review():
    s = state(integrity=[finding(Severity.NEEDS_ACK)], differences=[delta()])
    assert decide(s)[0] == VerdictKind.NEEDS_REVIEW


def test_incomplete_floor_is_inconclusive():
    s = state(functions=[fn(floor_complete=False)], differences=[delta()])
    assert decide(s)[0] == VerdictKind.INCONCLUSIVE


def test_bugfix_with_no_behaviour_change_is_inconclusive():
    v, reasons = decide(state())
    assert v == VerdictKind.INCONCLUSIVE and reasons == ["NO_BEHAVIOUR_CHANGE_FOUND"]


def test_no_gaps_found():
    s = state(questions=[question()], ledger=[entry("OPTION_2", "p1")], differences=[delta()])
    assert decide(s)[0] == VerdictKind.NO_GAPS_FOUND
    s.ledger = [entry("BOTH_ACCEPTABLE")]
    assert decide(s)[0] == VerdictKind.NO_GAPS_FOUND


def test_expected_values_from_answers():
    q = question()
    assert expected_from_answer(entry("OPTION_2", "p1"), q).value == 3
    assert expected_from_answer(entry("NEITHER", None, "raises:ValueError"), q).exc_type == "ValueError"
    assert expected_from_answer(entry("NEITHER", None, "[1, 2]"), q).value == [1, 2]


def test_compiled_tests_are_valid_python_and_skip_unstated_behaviour():
    q = question()
    entries = [entry("OPTION_1", "p0"), LedgerEntry(id="L2", question_id="q1",
                                                     answer=Answer(question_id="q1", choice="BOTH_ACCEPTABLE"),
                                                     chose_side=None, actor="t", evidence_hash="h" * 64)]
    source, tests = compile_tests("c1", entries, {"q1": q}, {"m.py::f": fn()}, {})
    compile(source, "generated.py", "exec")
    assert len(tests) == 1 and "assert canon(result) == 2" in tests[0].code
