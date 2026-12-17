"""Langfuse tracing, off unless LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are set.

One trace per check: every span is attached to a trace id derived from the check id, so the
part before the human pause and the part after it land in the same trace even though they run
as separate graph invocations.
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Iterator

_client: Any = None
_trace_id: ContextVar[str | None] = ContextVar("snag_trace_id", default=None)


class _Null:
    def update(self, **_: Any) -> None:
        pass


def enabled() -> bool:
    return bool(os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY"))


def client() -> Any:
    global _client
    if _client is None and enabled():
        from langfuse import Langfuse
        _client = Langfuse()
    return _client


@contextmanager
def check_trace(check_id: str, name: str | None = None, tags: list[str] | None = None,
                metadata: dict[str, str] | None = None) -> Iterator[None]:
    """Route spans opened inside this block to the check's trace, named and tagged."""
    lf = client()
    token = _trace_id.set(lf.create_trace_id(seed=check_id) if lf else None)
    try:
        if lf is None:
            yield
        else:
            from langfuse import propagate_attributes
            with propagate_attributes(trace_name=name, session_id=check_id, tags=tags, metadata=metadata):
                yield
    finally:
        _trace_id.reset(token)
        if lf:
            lf.flush()


@contextmanager
def span(name: str, as_type: str = "span", **kw: Any) -> Iterator[Any]:
    lf = client()
    if lf is None:
        yield _Null()
        return
    tid = _trace_id.get()
    ctx = {"trace_context": {"trace_id": tid}} if tid else {}
    try:
        cm = lf.start_as_current_observation(name=name, as_type=as_type, **ctx, **kw)
    except Exception:  # noqa: BLE001 - tracing must never break a check
        yield _Null()
        return
    with cm as obs:
        yield obs


def generation(name: str, **kw: Any):
    return span(name, as_type="generation", **kw)
