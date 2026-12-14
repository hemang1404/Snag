"""Canonical encoding of Python values, used to compare behaviour.

Self-contained (standard library only): it is copied into sandboxes and embedded
in generated test files. Comparison never calls the target code's own __eq__.

Two encodings:
- canon(x): for comparing results. Floats are rounded to 12 significant digits.
- encode_input(x) / decode(v): exact, reversible tagged JSON for function inputs.
"""

import dataclasses
import enum
import json
import math

MAX_DEPTH = 6


class Unencodable(Exception):
    """Raised when a value can't be represented as a reversible input."""


def _sort_key(v):
    return json.dumps(v, sort_keys=True, ensure_ascii=False)


def canon(x, _depth=0, _exact=False):
    if _depth > MAX_DEPTH:
        return {"__trunc__": type(x).__qualname__}
    d = _depth + 1
    if x is None or isinstance(x, (bool, str)):
        return x
    if isinstance(x, enum.Enum):
        return {"__enum__": f"{type(x).__qualname__}.{x.name}"}
    if isinstance(x, int):
        return x
    if isinstance(x, float):
        if math.isnan(x):
            return {"__float__": "nan"}
        if math.isinf(x):
            return {"__float__": "inf" if x > 0 else "-inf"}
        return {"__float__": repr(x) if _exact else format(x, ".12g")}
    if isinstance(x, (bytes, bytearray)):
        return {"__bytes__": bytes(x).hex()}
    if isinstance(x, tuple) and hasattr(x, "_fields"):
        return {"__type__": type(x).__qualname__,
                "fields": {f: canon(getattr(x, f), d, _exact) for f in x._fields}}
    if isinstance(x, list):
        return [canon(i, d, _exact) for i in x]
    if isinstance(x, tuple):
        return {"__tuple__": [canon(i, d, _exact) for i in x]}
    if isinstance(x, dict):
        pairs = [[canon(k, d, _exact), canon(v, d, _exact)] for k, v in x.items()]
        return {"__dict__": sorted(pairs, key=lambda p: _sort_key(p[0]))}
    if isinstance(x, (set, frozenset)):
        return {"__set__": sorted((canon(i, d, _exact) for i in x), key=_sort_key)}
    if dataclasses.is_dataclass(x) and not isinstance(x, type):
        return {"__type__": type(x).__qualname__,
                "fields": {f.name: canon(getattr(x, f.name), d, _exact)
                           for f in dataclasses.fields(x)}}
    if hasattr(x, "__dict__") and not callable(x):
        fields = {k: canon(v, d, _exact) for k, v in sorted(vars(x).items())
                  if not k.startswith("__")}
        return {"__type__": type(x).__qualname__, "fields": fields}
    return {"__type__": type(x).__qualname__, "repr": repr(x)[:200], "__weak__": True}


def canon_json(x):
    return json.dumps(canon(x), sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def is_weak(encoded):
    """True if the encoding fell back to repr() somewhere (comparison is unreliable)."""
    if isinstance(encoded, dict):
        if encoded.get("__weak__"):
            return True
        return any(is_weak(v) for v in encoded.values())
    if isinstance(encoded, list):
        return any(is_weak(v) for v in encoded)
    return False


def encode_input(x):
    """Exact, reversible encoding for inputs. Raises Unencodable for objects."""
    enc = canon(x, _exact=True)
    _check_reversible(enc)
    return enc


def _check_reversible(v):
    if isinstance(v, list):
        for i in v:
            _check_reversible(i)
    elif isinstance(v, dict):
        if any(k in v for k in ("__type__", "__enum__", "__trunc__", "__weak__")):
            raise Unencodable(str(v)[:80])
        for i in v.values():
            _check_reversible(i)


def decode(v):
    """Inverse of encode_input."""
    if isinstance(v, list):
        return [decode(i) for i in v]
    if isinstance(v, dict):
        if "__tuple__" in v:
            return tuple(decode(i) for i in v["__tuple__"])
        if "__set__" in v:
            return set(decode(i) for i in v["__set__"])
        if "__bytes__" in v:
            return bytes.fromhex(v["__bytes__"])
        if "__float__" in v:
            return float(v["__float__"])
        if "__dict__" in v:
            return {_hashable(decode(k)): decode(val) for k, val in v["__dict__"]}
        raise Unencodable(str(v)[:80])
    return v


def _hashable(x):
    if isinstance(x, list):
        return tuple(_hashable(i) for i in x)
    if isinstance(x, set):
        return frozenset(x)
    return x
