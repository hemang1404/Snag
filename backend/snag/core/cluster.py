"""From raw differences to at most a few questions (design doc 6.5)."""

from __future__ import annotations

import json
import random
from collections import defaultdict

from snag.core.astutil import call_source, spec_key
from snag.core.compare import same
from snag.core.interface import off_interface
from snag.models import CheckState, Difference, Question, TaskType

# Prefer witnesses close to what the tests already use: they're quicker for a reviewer to judge.
ORIGIN_RANK = {"test": 0, "perturbation": 0, "agent": 1, "hypothesis": 2}


def _rank(cluster: list[Difference], alt_source: dict[str, str]) -> tuple:
    d = cluster[0]
    if d.kind == "delta":
        base = 0 if (d.obs_a.outcome == "return" and d.obs_b.outcome == "raise") else 1
    else:
        base = {"revert_hunk": 2, "llm": 3, "operator": 4}.get(alt_source.get(d.side_b, ""), 4)
    if d.aspect == "stdout" or d.obs_a.weak or d.obs_b.weak:
        base += 10
    return (base, -len(cluster), d.function_id, d.signature)


REFACTOR_CONTRACT = "refactor: the change behaves exactly like the code before it here, which is what a refactor promises"
OFF_INTERFACE = "outside the function's declared interface, and the change rejects it"


def mark_pinned(state: CheckState) -> None:
    """A delta cluster is pinned when a test that exercises the fix calls one of its inputs.

    For a refactor, the task itself answers some questions: behaviour must not change. A survivor
    on an input where the change behaves exactly like the code before it is settled by that
    contract (the alternative is the one that's wrong), so it isn't put to the person.
    """
    _pin_off_interface(state)
    if state.task_type == TaskType.refactor:
        _pin_by_refactor_contract(state)
        return  # every delta (a behaviour change) stays a finding
    pinned_inputs = {fid: {spec_key(s) for s in specs} for fid, specs in state.fix_test_calls.items()}
    groups = _groups(state.differences)
    for key, diffs in groups.items():
        if diffs[0].kind != "delta":
            continue
        hits = pinned_inputs.get(diffs[0].function_id, set())
        if any(spec_key(d.input) in hits for d in diffs):
            for d in diffs:
                d.pinned = True
                d.pinned_reason = "a test that fails before the change and passes after it calls this input"


def _pin_off_interface(state: CheckState) -> None:
    """Settle differences on calls the change's signature doesn't accept, when the change rejects them.

    A survivor there means the alternative accepts something the change's interface doesn't (often
    an alternative that grew a parameter). A delta is settled only if the code before the change
    rejected the call too: if it used to accept it, rejecting it now is an interface change, and
    that stays a question.
    """
    sigs = {f.id: f.signature for f in state.functions if f.supported}
    for d in state.differences:
        if d.pinned or d.function_id not in sigs:
            continue
        p1, other = (d.obs_a, d.obs_b) if d.side_a == "p1" else (d.obs_b, d.obs_a)
        if p1.outcome != "raise":
            continue
        if d.kind == "delta" and other.outcome != "raise":
            continue
        why = off_interface(sigs[d.function_id], d.input)
        if why:
            d.pinned = True
            d.pinned_reason = f"{OFF_INTERFACE}: {why}"


def _pin_by_refactor_contract(state: CheckState) -> None:
    index = {fid: {spec_key(c): i for i, c in enumerate(calls)} for fid, calls in state.inputs.items()}
    for d in state.differences:
        if d.kind != "survivor" or d.pinned or d.side_a != "p1":
            continue
        i = index.get(d.function_id, {}).get(spec_key(d.input))
        before = state.observations.get(d.function_id, {}).get("p0", [])
        if i is not None and i < len(before) and same(before[i], d.obs_a):
            d.pinned = True
            d.pinned_reason = REFACTOR_CONTRACT


def _groups(diffs: list[Difference]) -> dict[tuple, list[Difference]]:
    groups: dict[tuple, list[Difference]] = defaultdict(list)
    for d in diffs:
        groups[(d.function_id, d.kind, d.signature)].append(d)
    return groups


def select_questions(state: CheckState, max_questions: int = 3) -> None:
    alt_source = {a.id: a.source for a in state.alternatives}
    fn_name = {f.id: f.qualname for f in state.functions}
    open_clusters = [c for c in _groups([d for d in state.differences if not d.pinned]).values()]
    open_clusters.sort(key=lambda c: _rank(c, alt_source))
    questions, unasked = [], []
    asked: set[tuple[str, str]] = set()  # (function, input) already shown to the human
    covered: set[str] = set()  # alternatives an asked input already tells apart from the change
    for n, cluster in enumerate(open_clusters):
        fresh = [d for d in cluster if (d.function_id, spec_key(d.input)) not in asked]
        if cluster[0].kind == "survivor" and all(d.side_b in covered for d in cluster):
            fresh = []
        if len(questions) >= max_questions or not fresh:
            # Not asked: either over the question cap, or every input here was already
            # shown in an earlier question (whose answer and test cover it).
            unasked += [d.id for d in cluster]
            continue
        witness = min(fresh, key=lambda d: (ORIGIN_RANK.get(state.input_origin.get(spec_key(d.input), ""), 2),
                                            len(json.dumps(d.input.model_dump())), d.id))
        asked.add((witness.function_id, spec_key(witness.input)))
        covered.update(d.side_b for d in state.differences
                       if d.kind == "survivor" and d.function_id == witness.function_id and d.input == witness.input)
        cid = f"c{n + 1}"
        rng = random.Random(f"{state.check_id}:{cid}")
        sides = [(witness.side_a, witness.obs_a), (witness.side_b, witness.obs_b)]
        if rng.random() < 0.5:
            sides.reverse()
        questions.append(Question(
            id=f"q{len(questions) + 1}", cluster_id=cid, function_id=witness.function_id,
            kind=witness.kind, call=call_source(fn_name.get(witness.function_id, "f"), witness.input),
            witness=witness.input, option_1=sides[0][1], option_2=sides[1][1],
            option_1_side=sides[0][0], option_2_side=sides[1][0], cluster_size=len(cluster)))
        unasked += [d.id for d in cluster if d is not witness]
    state.questions = questions
    state.unasked = unasked
