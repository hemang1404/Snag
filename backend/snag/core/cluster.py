"""From raw differences to at most a few questions (design doc 6.5)."""

from __future__ import annotations

import json
import random
from collections import defaultdict

from snag.core.astutil import call_source, spec_key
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


def mark_pinned(state: CheckState) -> None:
    """A delta cluster is pinned when a test that exercises the fix calls one of its inputs."""
    if state.task_type == TaskType.refactor:
        return  # a refactor should change nothing: every delta stays a finding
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
