"""Inputs Snag takes from a repository's tests, including pytest.mark.parametrize tables."""

from snag.core.astutil import decode, literal_calls


def _calls(src: str, fname: str = "f") -> list[tuple[str, tuple, dict]]:
    out = []
    for tid, spec in literal_calls(src, "tests/test_m.py", fname):
        out.append((tid.split("::")[1], tuple(decode(a) for a in spec.args),
                    {k: decode(v) for k, v in spec.kwargs.items()}))
    return out


def test_direct_literal_calls_still_work():
    assert _calls("def test_a():\n    assert f('x', n=2) == 1\n    assert f(y) == 2\n") == [("test_a", ("x",), {"n": 2})]


def test_stacked_inline_parametrize():
    """inflection 9326e91: two stacked decorators, crossed."""
    src = '''
import pytest
@pytest.mark.parametrize("separator", ["\\\\", r"\\1"])
@pytest.mark.parametrize("text", ["One Two", "!One Two!"])
def test_p(text, separator):
    assert m.f(text, separator) == "x"
'''
    got = {c[1] for c in _calls(src)}
    assert got == {("One Two", "\\"), ("One Two", "\\1"), ("!One Two!", "\\"), ("!One Two!", "\\1")}


def test_module_level_table_and_tuple_names():
    """inflection's titleize tests: a module-level list of (input, expected) tuples."""
    src = '''
CASES = (
    ('2ND PART', '2nd Part'),
    ('the_23RD_day', 'The 23rd Day'),
)
@pytest.mark.parametrize(("word", "expected"), CASES)
def test_t(word, expected):
    assert f(word) == expected
'''
    assert [c[1] for c in _calls(src)] == [("2ND PART",), ("the_23RD_day",)]


def test_pytest_param_rows_and_non_literal_rows():
    src = '''
@pytest.mark.parametrize("v,exp", [pytest.param(1, "a", id="one"), (2, "b"), (make(), "c")])
def test_x(v, exp):
    assert f(v) == exp
'''
    assert [c[1] for c in _calls(src)] == [(1,), (2,)]


def test_unpacked_argument_lists():
    """humanize: @parametrize("test_args, expected", [(["100"], "100"), ...]) then intword(*test_args)."""
    src = '''
@pytest.mark.parametrize("test_args, expected", [(["100"], "100"), ([10**24 - 1, "%.1f"], "x")])
def test_intword(test_args, expected):
    assert humanize.f(*test_args) == expected
    assert humanize.f(*unknown) == expected
'''
    assert [c[1] for c in _calls(src)] == [("100",), (10**24 - 1, "%.1f")]


def test_constant_arithmetic_is_folded_within_limits():
    src = '''
def test_a():
    f(10**24 - 1)
    f(-(2**63), 1.5 * 2)
    f(10**100000)
    f(2**n)
'''
    assert [c[1] for c in _calls(src)] == [(10**24 - 1,), (-(2**63), 3.0)]


def test_combinations_are_capped():
    src = '''
@pytest.mark.parametrize("a", [0,1,2,3,4,5,6,7,8,9])
@pytest.mark.parametrize("b", [0,1,2,3,4,5,6,7,8,9])
@pytest.mark.parametrize("c", [0,1,2,3,4,5,6,7,8,9])
def test_x(a, b, c):
    f(a, b, c)
'''
    assert len(_calls(src)) == 64  # 1000 combinations, capped
