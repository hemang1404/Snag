import math

import pytest

from snag.core.compare import differ, signature
from snag.models import Observation
from snag.sandbox.driver.snag_canon import Unencodable, canon, canon_json, decode, encode_input


def test_bool_and_int_are_different():
    assert canon_json(True) != canon_json(1)
    assert canon_json(0) != canon_json(False)


def test_floats_rounded_to_12_digits():
    assert canon_json(0.1 + 0.2) == canon_json(0.3)
    assert canon_json(1.0) != canon_json(1)  # int vs float is a behaviour change
    assert canon(float("nan")) == {"__float__": "nan"}


def test_sets_and_dicts_are_order_insensitive():
    assert canon_json({3, 1, 2}) == canon_json({1, 2, 3})
    assert canon_json({"b": 1, "a": 2}) == canon_json({"a": 2, "b": 1})
    assert canon_json({1: "x", (2, 3): "y"})  # non-string keys are fine


def test_custom_eq_is_not_trusted():
    class Liar:
        def __init__(self, v):
            self.v = v

        def __eq__(self, other):
            return True

    assert canon_json(Liar(1)) != canon_json(Liar(2))


@pytest.mark.parametrize("value", [1, -2.5, "s", [1, (2, 3)], {"a": {1, 2}}, b"\x00\xff", None, True,
                                   {(1, 2): [3]}, float("inf")])
def test_input_roundtrip(value):
    assert decode(encode_input(value)) == value


def test_nan_roundtrip():
    assert math.isnan(decode(encode_input(float("nan"))))


def test_objects_are_not_inputs():
    with pytest.raises(Unencodable):
        encode_input(object())


def ret(v, **kw):
    return Observation(outcome="return", value=canon(v), display=repr(v), **kw)


def raises(t):
    return Observation(outcome="raise", exc_type=t, exc_message="msg")


def test_comparison_policy():
    assert differ(ret(1), ret(1)) is None
    assert differ(ret(1), ret(2)) == "value"
    assert differ(ret(1), raises("ValueError")) == "outcome"
    assert differ(raises("ValueError"), raises("TypeError")) == "exception"
    assert differ(Observation(outcome="raise", exc_type="ValueError", exc_message="a"),
                  Observation(outcome="raise", exc_type="ValueError", exc_message="b")) is None  # messages ignored
    assert differ(ret(1, stdout="x"), ret(1, stdout="y")) == "stdout"
    assert differ(ret(None, args_after=[[1]]), ret(None, args_after=[[2]])) == "args"


@pytest.mark.parametrize("bad", ["timeout", "crash", "nondeterministic", "missing"])
def test_unreliable_outcomes_never_count_as_differences(bad):
    assert differ(Observation(outcome=bad), ret(1)) is None


def test_signature():
    assert signature(ret(1), raises("ValueError"), "outcome") == "return:int | raise:ValueError | outcome"
