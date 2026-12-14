"""Snag execution driver. Runs inside the sandbox with `python -I`.

    snag_driver.py run --root DIR --module M --qualname Q --inputs F --out O [--timeout S]
    snag_driver.py gen --root DIR --module M --qualname Q --n N --out O

`run` calls the function on each input twice (to detect nondeterminism) and writes
one JSON line per input to --out, flushing after each, so a crash loses at most one.
`gen` uses Hypothesis to produce inputs from the function's type hints.

Standard library only, apart from Hypothesis for `gen`.
"""

import argparse
import contextlib
import copy
import importlib
import io
import json
import os
import sys
import threading

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from snag_canon import Unencodable, canon, decode, encode_input, is_weak  # noqa: E402


class _Timeout(Exception):
    pass


def _load(root, module, qualname):
    sys.path.insert(0, root)
    mod = importlib.import_module(module)
    obj = mod
    for part in qualname.split("."):
        obj = getattr(obj, part)
    return obj


def _call_with_timeout(fn, args, kwargs, timeout):
    if hasattr(__import__("signal"), "setitimer"):
        import signal

        def _alarm(signum, frame):
            raise _Timeout()

        old = signal.signal(signal.SIGALRM, _alarm)
        signal.setitimer(signal.ITIMER_REAL, timeout)
        try:
            return fn(*args, **kwargs)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, old)
    # Windows (development only): run in a daemon thread and give up after `timeout`.
    box = {}

    def target():
        try:
            box["value"] = fn(*args, **kwargs)
        except BaseException as e:  # noqa: BLE001
            box["error"] = e

    t = threading.Thread(target=target, daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        raise _Timeout()
    if "error" in box:
        raise box["error"]
    return box.get("value")


def _exc_name(e):
    t = type(e)
    return t.__qualname__ if t.__module__ == "builtins" else f"{t.__module__}.{t.__qualname__}"


def _observe(fn, args, kwargs, timeout):
    a, k = copy.deepcopy(args), copy.deepcopy(kwargs)
    out = io.StringIO()
    obs = {"outcome": "return", "value": None, "display": None, "exc_type": None,
           "exc_message": None, "args_after": None, "stdout": "", "weak": False}
    with contextlib.redirect_stdout(out):
        try:
            result = _call_with_timeout(fn, a, k, timeout)
            obs["value"] = canon(result)
            obs["display"] = repr(result)[:300]
            obs["weak"] = is_weak(obs["value"])
        except _Timeout:
            obs["outcome"] = "timeout"
        except BaseException as e:  # noqa: BLE001 - SystemExit etc. are behaviour too
            obs["outcome"] = "raise"
            obs["exc_type"] = _exc_name(e)
            obs["exc_message"] = str(e)[:300]
    obs["stdout"] = out.getvalue()[:2000]
    try:
        obs["args_after"] = canon([a, k])
    except Exception:  # noqa: BLE001
        obs["args_after"] = None
    return obs


def _comparable(obs):
    return {k: v for k, v in obs.items() if k not in ("display", "exc_message")}


def cmd_run(ns):
    with open(ns.inputs, encoding="utf-8") as f:
        inputs = json.load(f)
    with open(ns.out, "w", encoding="utf-8") as out:
        try:
            fn = _load(ns.root, ns.module, ns.qualname)
        except Exception as e:  # noqa: BLE001
            out.write(json.dumps({"fatal": f"{_exc_name(e)}: {e}"[:500]}) + "\n")
            return
        for i, spec in enumerate(inputs):
            try:
                args = decode(spec.get("args", []))
                kwargs = {k: decode(v) for k, v in spec.get("kwargs", {}).items()}
            except Unencodable as e:
                out.write(json.dumps({"i": i, "outcome": "crash", "error": f"bad input: {e}"}) + "\n")
                continue
            first = _observe(fn, args, kwargs, ns.timeout)
            if first["outcome"] != "timeout":
                second = _observe(fn, args, kwargs, ns.timeout)
                if _comparable(first) != _comparable(second):
                    first["outcome"] = "nondeterministic"
            first["i"] = i
            out.write(json.dumps(first, ensure_ascii=False) + "\n")
            out.flush()


def cmd_gen(ns):
    import inspect
    import typing

    from hypothesis import HealthCheck, Phase, given, settings
    from hypothesis import strategies as st

    result = {"inputs": [], "error": None}
    try:
        fn = _load(ns.root, ns.module, ns.qualname)
        hints = typing.get_type_hints(fn)
        params = [p for p in inspect.signature(fn).parameters.values()
                  if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
        missing = [p.name for p in params if p.name not in hints]
        if missing:
            raise TypeError(f"no type hints for: {', '.join(missing)}")
        strategies = [st.from_type(hints[p.name]) for p in params]
        seen = []

        @settings(max_examples=ns.n, derandomize=True, database=None, deadline=None,
                  phases=[Phase.generate], suppress_health_check=list(HealthCheck))
        @given(st.tuples(*strategies))
        def collect(values):
            seen.append(values)

        collect()
        for values in seen:
            try:
                spec = {"args": [encode_input(v) for v in values], "kwargs": {}}
            except Unencodable:
                continue
            if len(json.dumps(spec)) <= 2000:
                result["inputs"].append(spec)
    except Exception as e:  # noqa: BLE001
        result["error"] = f"{_exc_name(e)}: {e}"[:500]
    with open(ns.out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("run", "gen"):
        s = sub.add_parser(name)
        s.add_argument("--root", required=True)
        s.add_argument("--module", required=True)
        s.add_argument("--qualname", required=True)
        s.add_argument("--out", required=True)
    sub.choices["run"].add_argument("--inputs", required=True)
    sub.choices["run"].add_argument("--timeout", type=float, default=2.0)
    sub.choices["gen"].add_argument("--n", type=int, default=20)
    ns = p.parse_args()
    {"run": cmd_run, "gen": cmd_gen}[ns.cmd](ns)


if __name__ == "__main__":
    main()
