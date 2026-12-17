import ast

from snag.core.alternatives import hunk_reverts, operator_mutants
from snag.core.astutil import changed_line_numbers, literal_calls, normalized_dump
from snag.core.seeds import floor_inputs, perturbations
from snag.models import CallSpec

OLD = '''def f(x: int) -> int:
    if x < 0:
        return 0
    return x
'''
NEW = '''def f(x: int) -> int:
    if x < 1:
        return 0
    return x * 2
'''


def test_operator_mutants_only_touch_changed_lines():
    lines = changed_line_numbers(OLD, NEW)
    muts = operator_mutants(NEW, "f", lines, limit=20)
    descs = [d for d, _ in muts]
    assert any("'<' -> '<='" in d for d in descs)
    assert any("1 -> 2" in d for d in descs)
    assert any("'*' -> '//'" in d for d in descs)
    for _, text in muts:
        ast.parse(text)
        assert text != NEW


def test_hunk_reverts_one_per_hunk():
    reverts = hunk_reverts(OLD, NEW)
    assert len(reverts) == 2
    assert all(text not in (OLD, NEW) for _, text in reverts)


def test_normalized_dump_ignores_docstrings():
    a = 'def f():\n    "doc one"\n    return 1\n'
    b = 'def f():\n    "doc two"\n    return 1\n'
    assert normalized_dump(a) == normalized_dump(b)
    assert normalized_dump(a) != normalized_dump(a.replace("1", "2"))


def test_literal_calls_found_in_tests():
    src = 'def test_a():\n    assert f(1, k="x") == 2\n    assert f(y) == 3\n\nclass TestB:\n    def test_c(self):\n        f([1, 2])\n'
    calls = literal_calls(src, "tests/test_m.py", "f")
    assert [t for t, _ in calls] == ["tests.test_m::test_a", "tests.test_m.TestB::test_c"]
    assert calls[0][1] == CallSpec(args=[1], kwargs={"k": "x"})


def test_perturbations_are_deterministic_and_deduped():
    seed = CallSpec(args=["45s", 2])
    p1, p2 = perturbations(seed), perturbations(seed)
    assert p1 == p2
    inputs = floor_inputs([seed, seed], [], cap=100)
    assert inputs[0] == seed
    assert len(inputs) == len({str(i.model_dump()) for i in inputs})
    assert CallSpec(args=["45", 2]) in inputs  # dropping the unit gives the bare number


def test_a_large_test_table_does_not_crowd_out_generated_inputs():
    """humanize: 60+ integer seeds from the tests left no room for the floats that exposed a regression."""
    seeds = [CallSpec(args=[i]) for i in range(200)]
    generated = [CallSpec(args=[i + 0.5]) for i in range(10)]
    inputs = floor_inputs(seeds, generated, cap=60)
    assert len(inputs) == 60
    assert all(g in inputs for g in generated)                    # every generated input gets in
    picked = [x.args[0] for x in inputs if x in seeds]
    assert min(picked) == 0 and max(picked) > 150                 # seeds sampled across the table


def test_small_sources_are_kept_whole():
    seeds = [CallSpec(args=[1]), CallSpec(args=[2])]
    generated = [CallSpec(args=[f"s{i}"]) for i in range(5)]
    inputs = floor_inputs(seeds, generated, cap=60)
    assert all(x in inputs for x in seeds + generated)
