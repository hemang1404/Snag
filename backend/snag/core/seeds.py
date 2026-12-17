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
    """Seeds, their perturbations and generated inputs, sharing the cap fairly; deterministic order.

    A large test table must not crowd out the other sources: on humanize, 60 integer seeds from the
    tests left no room for the floats that exposed a real regression. Each source gets an equal share,
    unused share goes to the others, and a source larger than its share is sampled evenly.
    """
    seeds = dedupe(seeds)
    seen = {spec_key(x) for x in seeds}
    perturbed = [p for p in dedupe([p for s in seeds for p in perturbations(s)]) if spec_key(p) not in seen]
    seen |= {spec_key(x) for x in perturbed}
    generated = [g for g in dedupe(generated) if spec_key(g) not in seen]
    sources = [seeds, perturbed, generated]
    alloc = _fair_shares([len(x) for x in sources], cap)
    return dedupe([x for src, n in zip(sources, alloc) for x in _spread(src, n)], cap)


def _fair_shares(sizes: list[int], cap: int) -> list[int]:
    alloc, left, open_ = [0] * len(sizes), cap, [i for i, n in enumerate(sizes) if n]
    while left > 0 and open_:
        share = max(1, left // len(open_))
        for i in list(open_):
            take = min(share, sizes[i] - alloc[i], left)
            alloc[i] += take
            left -= take
            if alloc[i] == sizes[i]:
                open_.remove(i)
            if left == 0:
                break
    return alloc


def _spread(items: list, n: int) -> list:
    """n items taken evenly across the list (all of it when it is short enough)."""
    if n >= len(items):
        return items
    return [items[i * len(items) // n] for i in range(n)]
