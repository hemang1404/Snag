import textwrap

from snag.models import CallSpec
from snag.sandbox.base import LocalSandbox
from snag.sandbox.driver_runner import generate_inputs, run_inputs

MODULE = textwrap.dedent('''
    import random, time

    def double(x: int) -> int:
        return x * 2

    def boom(x):
        raise KeyError(x)

    def slow(x):
        time.sleep(30)

    def coin(x):
        return random.random()

    def append_one(items: list) -> None:
        items.append(1)

    def chatty(x):
        print("hello", x)
        return x
''')


def sandbox():
    sb = LocalSandbox()
    (sb.hpath("v") / "pkg").mkdir(parents=True)
    (sb.hpath("v/pkg/__init__.py")).write_text("")
    (sb.hpath("v/pkg/m.py")).write_text(MODULE)
    return sb


def run(sb, name, *args, **kw):
    return run_inputs(sb, "v", "pkg.m", name, [CallSpec(args=list(args))], **kw)[0]


def test_observations():
    sb = sandbox()
    assert run(sb, "double", 21).value == 42
    o = run(sb, "boom", 1)
    assert (o.outcome, o.exc_type) == ("raise", "KeyError")
    assert run(sb, "coin", 0).outcome == "nondeterministic"
    assert run(sb, "append_one", [5]).args_after == [[[5, 1]], {"__dict__": []}]
    assert run(sb, "chatty", 3).stdout == "hello 3\n"


def test_timeout_and_missing_function():
    sb = sandbox()
    assert run(sb, "slow", 1, timeout_per_call=0.5).outcome == "timeout"
    assert run(sb, "nope", 1).outcome == "missing"


def test_hypothesis_inputs_from_type_hints():
    sb = sandbox()
    inputs, err = generate_inputs(sb, "v", "pkg.m", "double", n=10)
    assert err is None and len(inputs) >= 5
    assert all(isinstance(i.args[0], int) for i in inputs)
    _, err = generate_inputs(sb, "v", "pkg.m", "boom", n=5)
    assert "no type hints" in err
