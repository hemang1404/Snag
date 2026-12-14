"""Runs a check end to end. The web API and MCP server use start_check/finish_check
around the human pause; the CLI and evals use run_check."""

from __future__ import annotations

import time
import traceback
import uuid
from pathlib import Path

from snag import scenarios
from snag.human import Human
from snag.models import CheckRequest, CheckState, CheckStatus, TaskType
from snag.pipeline import stages
from snag.pipeline.workspace import Workspace, WorkspaceError
from snag.sandbox.base import make_sandbox


def resolve(request: CheckRequest) -> tuple[Path, str, str, TaskType]:
    if request.scenario_id:
        sc = scenarios.load(request.scenario_id)
        return sc.repo_dir, sc.diff(), request.task_description or sc.task, TaskType(sc.task_type)
    return scenarios.repo_dir(request.repo_id), request.diff, request.task_description, request.task_type


def start_check(request: CheckRequest, *, check_id: str | None = None, sandbox: str | None = None,
                emit: stages.Emit = lambda t, p: None, config: stages.Config | None = None,
                is_cancelled=lambda: False) -> stages.Ctx:
    """Everything up to the questions."""
    repo_dir, diff, task, task_type = resolve(request)
    state = CheckState(check_id=check_id or uuid.uuid4().hex[:10], request=request,
                       task_type=task_type, task_description=task)
    sb = make_sandbox(sandbox)
    ctx = stages.Ctx(state=state, sb=sb, ws=Workspace(sb), repo_dir=repo_dir, diff=diff, emit=emit,
                     config=config or stages.Config(), is_cancelled=is_cancelled)
    try:
        stages.prepare(ctx)
        stages.integrity(ctx)
        if not state.fatal:
            stages.floor(ctx)
            stages.cluster(ctx)
        state.status = CheckStatus.AWAITING_HUMAN if (state.questions or _needs_ack(state)) else state.status
    except WorkspaceError as e:
        state.fatal = e.code
        emit("fatal", {"reason": e.code, "detail": e.detail})
    except stages.Cancelled:
        state.status = CheckStatus.CANCELLED
        emit("cancelled", {})
    except Exception as e:  # noqa: BLE001
        state.status = CheckStatus.FAILED
        state.fatal = f"INTERNAL_ERROR:{type(e).__name__}"
        emit("error", {"message": str(e), "trace": traceback.format_exc()[-2000:]})
    return ctx


def _needs_ack(state: CheckState) -> bool:
    return any(f.severity == "NEEDS_ACK" and f.acknowledged is None for f in state.integrity)


def finish_check(ctx: stages.Ctx, answers, acks, actor: str) -> CheckState:
    """Record the human's decisions, compile and verify tests, decide the verdict."""
    s = ctx.state
    if s.status in (CheckStatus.CANCELLED, CheckStatus.FAILED):
        return s
    try:
        if answers or acks:
            stages.record_answers(ctx, answers, acks, actor)
        if not s.fatal:
            stages.compile_and_verify(ctx)
        stages.report(ctx)
    except stages.Cancelled:
        s.status = CheckStatus.CANCELLED
        ctx.emit("cancelled", {})
    except Exception as e:  # noqa: BLE001
        s.status = CheckStatus.FAILED
        ctx.emit("error", {"message": str(e), "trace": traceback.format_exc()[-2000:]})
    finally:
        ctx.sb.close()
    return s


def run_check(request: CheckRequest, human: Human, **kw) -> tuple[CheckState, stages.Ctx]:
    t0 = time.monotonic()
    ctx = start_check(request, **kw)
    if ctx.state.status not in (CheckStatus.CANCELLED, CheckStatus.FAILED):
        answers, acks = human.answer(ctx) if not ctx.state.fatal else ([], {})
        finish_check(ctx, answers, acks, human.actor)
    ctx.state.budget.wall_seconds = round(time.monotonic() - t0, 2)
    return ctx.state, ctx
