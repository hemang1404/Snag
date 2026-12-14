"""The comparison policy: when do two observations count as different behaviour?

- timeout / crash / nondeterministic / missing are never behavioural differences.
- return vs raise                      -> "outcome"
- both return, values differ           -> "value"   (canonical encoding, floats to 12 digits)
- both raise, exception types differ   -> "exception" (messages are ignored)
- same result, arguments mutated differently -> "args"
- only stdout differs                  -> "stdout"  (low priority)
"""

from __future__ import annotations

import json
from typing import Literal

from snag.models import Observation

UNRELIABLE = {"timeout", "crash", "nondeterministic", "missing"}
Aspect = Literal["outcome", "value", "exception", "args", "stdout"]


def _j(v) -> str:
    return json.dumps(v, sort_keys=True, ensure_ascii=False)


def reliable(o: Observation) -> bool:
    return o.outcome not in UNRELIABLE


def differ(a: Observation, b: Observation) -> Aspect | None:
    if not (reliable(a) and reliable(b)):
        return None
    if a.outcome != b.outcome:
        return "outcome"
    if a.outcome == "return" and _j(a.value) != _j(b.value):
        return "value"
    if a.outcome == "raise" and a.exc_type != b.exc_type:
        return "exception"
    if _j(a.args_after) != _j(b.args_after):
        return "args"
    if a.stdout != b.stdout:
        return "stdout"
    return None


def same(a: Observation, b: Observation) -> bool:
    return reliable(a) and reliable(b) and differ(a, b) is None


def value_type(v) -> str:
    if v is None:
        return "None"
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "int"
    if isinstance(v, str):
        return "str"
    if isinstance(v, list):
        return "list"
    if isinstance(v, dict):
        for tag, name in (("__float__", "float"), ("__tuple__", "tuple"), ("__dict__", "dict"),
                          ("__set__", "set"), ("__bytes__", "bytes"), ("__enum__", "enum")):
            if tag in v:
                return name
        if "__type__" in v:
            return v["__type__"]
    return "object"


def short(o: Observation) -> str:
    if o.outcome == "return":
        return f"return:{value_type(o.value)}"
    if o.outcome == "raise":
        return f"raise:{o.exc_type}"
    return o.outcome


def signature(a: Observation, b: Observation, aspect: str) -> str:
    return f"{short(a)} | {short(b)} | {aspect}"


def describe(o: Observation) -> str:
    """Human-readable one-liner for an observation."""
    if o.outcome == "return":
        s = f"returns {o.display}"
    elif o.outcome == "raise":
        msg = f": {o.exc_message}" if o.exc_message else ""
        s = f"raises {o.exc_type}{msg}"
    else:
        s = o.outcome
    if o.stdout:
        s += f" (prints {o.stdout[:60]!r})"
    return s
