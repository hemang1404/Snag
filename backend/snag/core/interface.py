"""Does a call fit a function's declared interface?

Used to avoid asking a person about calls the function was never meant to accept: an argument the
signature doesn't have (an agent-written alternative that grew a parameter), or a value of the
wrong declared type (a page size of 0.5 for `size: int`). Rejecting such a call is fine behaviour,
so a difference there isn't a question about the change.

The signature is parsed from source text; no repository code is run or imported.
"""

from __future__ import annotations

import ast
import inspect
from typing import Any

from snag.core.astutil import decode
from snag.models import CallSpec

_DEFAULT = object()  # stands in for any default value; only its presence matters for binding

# Plain builtin annotations we can check against a decoded literal. Anything else is not checked.
_CHECKS = {
    "int": lambda v: isinstance(v, int),
    "float": lambda v: isinstance(v, (int, float)),
    "complex": lambda v: isinstance(v, (int, float, complex)),
    "str": lambda v: isinstance(v, str),
    "bytes": lambda v: isinstance(v, bytes),
    "bool": lambda v: isinstance(v, bool),
    "list": lambda v: isinstance(v, list),
    "tuple": lambda v: isinstance(v, tuple),
    "dict": lambda v: isinstance(v, dict),
    "set": lambda v: isinstance(v, (set, frozenset)),
}


def parse_signature(signature: str) -> inspect.Signature | None:
    """An inspect.Signature for text like "(items: list, size: int = 2) -> list", or None."""
    try:
        fn = ast.parse(f"def _f{signature}:\n    pass\n").body[0]
    except SyntaxError:
        return None
    if not isinstance(fn, ast.FunctionDef):
        return None
    a = fn.args
    params: list[inspect.Parameter] = []
    positional = a.posonlyargs + a.args
    defaults = [None] * (len(positional) - len(a.defaults)) + list(a.defaults)
    for i, (arg, default) in enumerate(zip(positional, defaults)):
        kind = inspect.Parameter.POSITIONAL_ONLY if i < len(a.posonlyargs) else inspect.Parameter.POSITIONAL_OR_KEYWORD
        params.append(_param(arg, kind, default is not None))
    if a.vararg:
        params.append(_param(a.vararg, inspect.Parameter.VAR_POSITIONAL, False))
    for arg, default in zip(a.kwonlyargs, a.kw_defaults):
        params.append(_param(arg, inspect.Parameter.KEYWORD_ONLY, default is not None))
    if a.kwarg:
        params.append(_param(a.kwarg, inspect.Parameter.VAR_KEYWORD, False))
    try:
        return inspect.Signature(params)
    except ValueError:
        return None


def _param(arg: ast.arg, kind, has_default: bool) -> inspect.Parameter:
    ann = ast.unparse(arg.annotation) if arg.annotation is not None else inspect.Parameter.empty
    return inspect.Parameter(arg.arg, kind, default=_DEFAULT if has_default else inspect.Parameter.empty,
                             annotation=ann)


def off_interface(signature: str, spec: CallSpec, check_types: bool = True) -> str | None:
    """Why the call doesn't fit the declared interface, or None if it fits (or can't be judged)."""
    sig = parse_signature(signature)
    if sig is None:
        return None
    try:
        args = [decode(v) for v in spec.args]
        kwargs = {k: decode(v) for k, v in spec.kwargs.items()}
    except Exception:  # noqa: BLE001  undecodable values: don't judge
        return None
    params = list(sig.parameters.values())
    if params and params[0].name in ("self", "cls"):
        return None  # methods: Snag can't tell how the instance was supplied
    try:
        bound = sig.bind(*args, **kwargs)
    except TypeError as e:
        return f"the call doesn't match the signature {signature} ({e})"
    if not check_types:
        return None
    for name, value in bound.arguments.items():
        p = sig.parameters[name]
        if p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD) or value is None:
            continue
        check = _CHECKS.get(_base(p.annotation))
        if check is not None and not check(value):
            return f"{name} is declared {p.annotation} but got {type(value).__name__} {value!r}"
    return None


def _base(annotation: Any) -> str | None:
    """'list[int]' -> 'list'; unions, Optional and anything else -> None (not checked)."""
    if not isinstance(annotation, str) or "|" in annotation:
        return None
    return annotation.split("[", 1)[0].strip()
