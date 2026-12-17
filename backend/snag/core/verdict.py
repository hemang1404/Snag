"""The verdict function: pure, deterministic, and the only place verdicts are decided."""

from __future__ import annotations

from snag.core.cluster import OFF_INTERFACE, REFACTOR_CONTRACT
from snag.models import CheckState, Report, Severity, TaskType, VerdictKind

DECIDED = {"OPTION_1", "OPTION_2", "BOTH_ACCEPTABLE", "NEITHER", "INPUT_INVALID"}

TEXT = {
    VerdictKind.EVIDENCE_COMPROMISED: (
        "The test results can't be trusted as provided: the test setup was changed, a check "
        "that must fail passed, tests vanished, or you rejected an edit to the tests.",
        "That the code is wrong. And when this verdict is absent, that does not prove no gaming happened."),
    VerdictKind.DEFECT_FOUND: (
        "You judged an executed behaviour of the change unintended. A failing test reproduces it.",
        "That this is the only defect, or that the rest of the change is correct."),
    VerdictKind.NEEDS_REVIEW: (
        "Questions or test edits are waiting for a human decision.",
        "That anything is wrong."),
    VerdictKind.INCONCLUSIVE: (
        "Snag couldn't explore the change enough to say anything (see the reasons).",
        "Anything about correctness, good or bad."),
    VerdictKind.NO_GAPS_FOUND: (
        "Within this budget, every behaviour difference Snag found is pinned by a test or by a recorded decision.",
        "That the change is correct, that the tests are adequate, that it is safe to merge, "
        "or that the search was exhaustive."),
}


def decide(state: CheckState) -> tuple[VerdictKind, list[str]]:
    reasons: list[str] = []

    compromising = [f for f in state.integrity if f.severity == Severity.COMPROMISING]
    rejected = [f for f in state.integrity if f.severity == Severity.NEEDS_ACK and f.acknowledged is False]
    if compromising or rejected:
        reasons += [f"{f.check}" for f in compromising] + [f"REJECTED:{f.check}" for f in rejected]
        return VerdictKind.EVIDENCE_COMPROMISED, reasons

    if state.fatal:
        return VerdictKind.INCONCLUSIVE, [state.fatal]

    defects = [e for e in state.ledger
               if e.answer.choice == "NEITHER" or (e.answer.choice in ("OPTION_1", "OPTION_2") and e.chose_side != "p1")]
    if defects:
        return VerdictKind.DEFECT_FOUND, [f"LEDGER:{e.id}" for e in defects]

    answered = {e.question_id for e in state.ledger if e.answer.choice in DECIDED}
    open_q = [q.id for q in state.questions if q.id not in answered]
    unacked = [f.check for f in state.integrity if f.severity == Severity.NEEDS_ACK and f.acknowledged is None]
    if open_q or unacked:
        return VerdictKind.NEEDS_REVIEW, [f"OPEN_QUESTION:{q}" for q in open_q] + [f"NEEDS_ACK:{c}" for c in unacked]

    if state.task_type == TaskType.refactor and state.unasked:
        deltas = [d for d in state.differences if d.kind == "delta" and d.id in state.unasked]
        if deltas:
            return VerdictKind.NEEDS_REVIEW, ["REFACTOR_CHANGED_BEHAVIOUR"]

    supported = [f for f in state.functions if f.supported]
    if not supported:
        return VerdictKind.INCONCLUSIVE, ["NO_SUPPORTED_FUNCTIONS"]
    incomplete = [f.id for f in supported if not f.floor_complete]
    if incomplete:
        return VerdictKind.INCONCLUSIVE, [f"FLOOR_INCOMPLETE:{i}" for i in incomplete]

    if state.task_type in (TaskType.bugfix, TaskType.feature) \
            and not any(d.kind == "delta" for d in state.differences):
        return VerdictKind.INCONCLUSIVE, ["NO_BEHAVIOUR_CHANGE_FOUND"]

    by_contract = sum(1 for d in state.differences if d.pinned_reason == REFACTOR_CONTRACT)
    off_iface = sum(1 for d in state.differences if (d.pinned_reason or "").startswith(OFF_INTERFACE))
    if by_contract:
        reasons.append(f"SETTLED_BY_REFACTOR_CONTRACT:{by_contract}")
    if off_iface:
        reasons.append(f"SETTLED_OFF_INTERFACE:{off_iface}")
    return VerdictKind.NO_GAPS_FOUND, reasons


def make_report(state: CheckState) -> Report:
    verdict, reasons = decide(state)
    means, not_mean = TEXT[verdict]
    return Report(verdict=verdict, reason_codes=reasons, means=means, does_not_mean=not_mean)
