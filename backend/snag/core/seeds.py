"""Deterministic input generation for the floor: test literals plus perturbations."""

from __future__ import annotations

from snag.core.astutil import spec_key
from snag.models import CallSpec
from snag.sandbox.driver.snag_canon import Unencodable, decode, encode_input


def perturb_value(x) -> list:
    """A fixed, ordered list of nearby values of the same kind."""
    if isinstance(x, bool):
        return [not x]
    if isinstance(x, int):
        return [x - 1, x + 1, 0, -1]
    if isinstance(x, float):
        return [x + 0.5, x - 0.5, 0.0, -x]
    if isinstance(x, str):
        out = ["", x + " ", x.upper(), x[:-1], x + x[-1:]]
        if x.strip().isdigit():
            out.append(str(int(x.strip()) + 1))
        return out
    if isinstance(x, list):
        return [[], x[:1], x + x[-1:], x[::-1]]
    if isinstance(x, tuple):
        return [(), x[:1], x[::-1]]
    if isinstance(x, dict):
        return [{}]
    return []


def perturbations(spec: CallSpec) -> list[CallSpec]:
    """Vary one argument at a time."""
    try:
        args = [decode(a) for a in spec.args]
        kwargs = {k: decode(v) for k, v in spec.kwargs.items()}
    except Unencodable:
        return []
    out: list[CallSpec] = []
    for i, a in enumerate(args):
        for v in perturb_value(a):
            new = list(args)
            new[i] = v
            try:
                out.append(CallSpec(args=[encode_input(x) for x in new],
                                    kwargs={k: encode_input(val) for k, val in kwargs.items()}))
            except Unencodable:
                pass
    for k, a in kwargs.items():
        for v in perturb_value(a):
            new_kw = dict(kwargs)
            new_kw[k] = v
            try:
                out.append(CallSpec(args=[encode_input(x) for x in args],
                                    kwargs={kk: encode_input(val) for kk, val in new_kw.items()}))
            except Unencodable:
                pass
    return out


def dedupe(specs: list[CallSpec], cap: int | None = None) -> list[CallSpec]:
    seen, out = set(), []
    for s in specs:
        k = spec_key(s)
        if k not in seen:
            seen.add(k)
            out.append(s)
            if cap and len(out) >= cap:
                break
    return out


def floor_inputs(seeds: list[CallSpec], generated: list[CallSpec], cap: int = 60) -> list[CallSpec]:
    """Seeds first, then their perturbations, then generated inputs; deterministic order."""
    seeds = dedupe(seeds)
    perturbed = [p for s in seeds for p in perturbations(s)]
    return dedupe(seeds + perturbed + generated, cap)
