"""The check as a LangGraph state machine.

    prepare -> integrity -> floor -> explore (agent) -> cluster -> human? -> compile -> report
                    \\______ fatal / failed / cancelled ____________________________/

The human step is an interrupt(): the graph stops, the questions go to the UI (or MCP client),
and the graph resumes from the checkpoint with the person's answers. A resumed node runs again
from its start, so the human node does nothing with side effects before interrupt().

Graph state is only the check id. The live objects (sandbox, workspace, Pydantic state) can't be
serialized into a checkpoint, so they live in an in-process registry. That keeps one check's
evidence in one place, at the cost that a check can't resume in another process (documented
as a limitation).
"""

from __future__ import annotations

import traceback
from collections.abc import Callable
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from snag import observability
from snag.models import Answer, CheckStatus, Severity
from snag.pipeline import stages
from snag.pipeline.workspace import WorkspaceError

_CTX: dict[str, stages.Ctx] = {}
_AGENT_LLM: dict[str, object] = {}  # check id -> injected LLM (tests, replay)


class GState(TypedDict):
    check_id: str


def register(ctx: stages.Ctx, llm=None) -> None:
    _CTX[ctx.state.check_id] = ctx
    if llm is not None:
        _AGENT_LLM[ctx.state.check_id] = llm


def get(check_id: str) -> stages.Ctx | None:
    return _CTX.get(check_id)


def forget(check_id: str) -> None:
    _CTX.pop(check_id, None)
    _AGENT_LLM.pop(check_id, None)


def _node(name: str, fn: Callable[[stages.Ctx], None]):
    def run(state: GState) -> dict:
        ctx = _CTX[state["check_id"]]
        if _stopped(ctx):
            return {}
        with observability.span(name, as_type="chain") as obs:
            try:
                fn(ctx)
                if observability.enabled():
                    try:
                        obs.update(output=_stage_summary(name, ctx.state))
                    except Exception:  # noqa: BLE001, S110 - tracing must never break a check
                        pass
            except WorkspaceError as e:
                ctx.state.fatal = e.code
                ctx.emit("fatal", {"reason": e.code, "detail": e.detail})
            except stages.Cancelled:
                ctx.state.status = CheckStatus.CANCELLED
                ctx.emit("cancelled", {})
            except Exception as e:  # noqa: BLE001
                if ctx.is_cancelled():  # e.g. the sandbox was torn down under a running command
                    ctx.state.status = CheckStatus.CANCELLED
                    ctx.emit("cancelled", {})
                    return {}
                ctx.state.status = CheckStatus.FAILED
                ctx.state.fatal = f"INTERNAL_ERROR:{type(e).__name__}"
                ctx.emit("error", {"message": str(e), "trace": traceback.format_exc()[-2000:]})
        return {}
    run.__name__ = name
    return run


def _stopped(ctx: stages.Ctx) -> bool:
    return ctx.state.status in (CheckStatus.CANCELLED, CheckStatus.FAILED)


def _needs_human(ctx: stages.Ctx) -> bool:
    s = ctx.state
    return bool(s.questions) or any(f.severity == Severity.NEEDS_ACK and f.acknowledged is None
                                    for f in s.integrity)


def _explore(ctx: stages.Ctx) -> None:
    from snag.agent.investigator import explore
    explore(ctx, llm=_AGENT_LLM.get(ctx.state.check_id))


def _cluster(ctx: stages.Ctx) -> None:
    stages.cluster(ctx)
    if _needs_human(ctx):
        ctx.state.status = CheckStatus.AWAITING_HUMAN
        ctx.emit("status", {"status": CheckStatus.AWAITING_HUMAN.value})


def _checkpoint_safe(obj):
    """The checkpointer stores interrupt payloads as MessagePack, which has no integers beyond 64 bits.

    Inputs can be that large (humanize's tests call intword(10**101)), so they go in as decimal
    strings. The payload is informational: Snag reads questions from its own state, not from here.
    """
    if isinstance(obj, bool):
        return obj
    if isinstance(obj, int) and not -(2**63) <= obj < 2**64:
        return str(obj)
    if isinstance(obj, dict):
        return {k: _checkpoint_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_checkpoint_safe(v) for v in obj]
    return obj


def human(state: GState) -> dict:
    ctx = _CTX[state["check_id"]]
    s = ctx.state
    payload = {
        "questions": [stages.public_question(q) for q in s.questions],
        "acknowledgements": [f.model_dump(mode="json") for f in s.integrity
                             if f.severity == Severity.NEEDS_ACK and f.acknowledged is None],
    }
    decision = interrupt(_checkpoint_safe(payload))  # nothing above this line has side effects
    if _stopped(ctx):
        return {}
    answers = [a if isinstance(a, Answer) else Answer.model_validate(a) for a in decision.get("answers", [])]
    with observability.span("human_decisions", as_type="span",
                            input={"answers": [a.model_dump() for a in answers], "acks": decision.get("acks", {})}):
        stages.record_answers(ctx, answers, decision.get("acks", {}), decision.get("actor", "unknown"))
    return {}


def _compile(ctx: stages.Ctx) -> None:
    if not ctx.state.fatal:
        stages.compile_and_verify(ctx)


def _report(ctx: stages.Ctx) -> None:
    stages.report(ctx)


def finalize(state: GState) -> dict:
    ctx = _CTX[state["check_id"]]
    try:
        if not _stopped(ctx):
            _node("report", _report)(state)
    finally:
        ctx.sb.close()
    return {}


def _after(next_node: str):
    def route(state: GState) -> str:
        ctx = _CTX[state["check_id"]]
        return "finalize" if (_stopped(ctx) or ctx.state.fatal) else next_node
    return route


def _after_cluster(state: GState) -> str:
    ctx = _CTX[state["check_id"]]
    if _stopped(ctx) or ctx.state.fatal:
        return "finalize"
    return "human" if _needs_human(ctx) else "compile"


def build(checkpointer=None):
    g = StateGraph(GState)
    g.add_node("prepare", _node("prepare", stages.prepare))
    g.add_node("integrity", _node("integrity", stages.integrity))
    g.add_node("floor", _node("floor", stages.floor))
    g.add_node("explore", _node("explore", _explore))
    g.add_node("cluster", _node("cluster", _cluster))
    g.add_node("human", human)
    g.add_node("compile", _node("compile", _compile))
    g.add_node("finalize", finalize)
    g.add_edge(START, "prepare")
    g.add_conditional_edges("prepare", _after("integrity"), ["integrity", "finalize"])
    g.add_conditional_edges("integrity", _after("floor"), ["floor", "finalize"])
    g.add_conditional_edges("floor", _after("explore"), ["explore", "finalize"])
    g.add_conditional_edges("explore", _after("cluster"), ["cluster", "finalize"])
    g.add_conditional_edges("cluster", _after_cluster, ["human", "compile", "finalize"])
    g.add_edge("human", "compile")
    g.add_edge("compile", "finalize")
    g.add_edge("finalize", END)
    return g.compile(checkpointer=checkpointer or InMemorySaver())


GRAPH = build()


def _stage_summary(name: str, s) -> dict:
    """What a stage found, small enough to read at a glance in the trace view."""
    if name == "prepare":
        return {"task_type": s.task_type.value,
                "functions": [f.qualname + ("" if f.supported else " (unsupported)") for f in s.functions]}
    if name == "integrity":
        return {"findings": [f"{f.check} ({f.severity.value})" for f in s.integrity],
                "fix_exercising_tests": len(s.fix_exercising_tests)}
    if name == "floor":
        return {"inputs": {fid.split("::", 1)[-1]: len(v) for fid, v in s.inputs.items()},
                "alternatives": len(s.alternatives)}
    if name == "explore":
        a = s.agent
        return {"agent": a.status, "reason": a.reason, "steps": a.steps,
                "cost_usd": round(a.cost_usd, 4), "inputs_added": a.inputs_added,
                "alternatives_from_agent": sum(x.source == "llm" for x in s.alternatives)}
    if name == "cluster":
        return {"differences": len(s.differences), "pinned": sum(d.pinned for d in s.differences),
                "questions": [q.call for q in s.questions] if s.questions else []}
    if name == "compile":
        return {"tests_kept": sum(t.kept for t in s.tests), "tests_dropped": sum(not t.kept for t in s.tests)}
    if name == "report" and s.report:
        return {"verdict": s.report.verdict.value, "reason_codes": s.report.reason_codes}
    return {}


def _trace_attrs(check_id: str) -> dict:
    ctx = _CTX.get(check_id)
    req = ctx.state.request if ctx else None
    label = (req.scenario_id or req.repo_id or "custom") if req else "check"
    return {"name": f"check {label}", "tags": [label],
            "metadata": {"agent": "on" if check_id in _AGENT_LLM else "off"}}


def _config(check_id: str) -> dict:
    return {"configurable": {"thread_id": check_id}}


def start(check_id: str) -> None:
    """Run until the human step or the end."""
    with observability.check_trace(check_id, **_trace_attrs(check_id)):
        GRAPH.invoke({"check_id": check_id}, _config(check_id))


def waiting(check_id: str) -> bool:
    return bool(GRAPH.get_state(_config(check_id)).next)


def resume(check_id: str, answers: list, acks: dict[str, bool], actor: str) -> None:
    with observability.check_trace(check_id, **_trace_attrs(check_id)):
        GRAPH.invoke(Command(resume={"answers": answers, "acks": acks, "actor": actor}), _config(check_id))
