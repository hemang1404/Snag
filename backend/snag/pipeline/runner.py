"""Runs a check end to end through the LangGraph graph (pipeline/graph.py).

start_check runs until the human step (or the end); finish_check resumes it with the person's
decisions. The web API and MCP server use those two around the pause; the CLI and evals use
run_check with a Human implementation.
"""

from __future__ import annotations

import time
import uuid
from pathlib import Path

from snag import scenarios
from snag.human import Human
from snag.models import CheckRequest, CheckState, CheckStatus, TaskType
from snag.pipeline import graph, stages
from snag.pipeline.workspace import Workspace
from snag.sandbox.base import make_sandbox


def resolve(request: CheckRequest) -> tuple[Path, str, str, TaskType]:
    if request.scenario_id:
        sc = scenarios.load(request.scenario_id)
        return sc.repo_dir, sc.diff(), request.task_description or sc.task, TaskType(sc.task_type)
    return scenarios.repo_dir(request.repo_id), request.diff, request.task_description, request.task_type


def start_check(request: CheckRequest, *, check_id: str | None = None, sandbox: str | None = None,
                emit: stages.Emit = lambda t, p: None, config: stages.Config | None = None,
                is_cancelled=lambda: False, llm=None, base_dir: Path | None = None,
                python: str | None = None) -> stages.Ctx:
    """Everything up to the questions. `llm` overrides the agent's model (tests, replay).

    `base_dir` is a base version prepared outside the bundled repos (snag check --repo); `python`
    is the interpreter that runs the project's code, for the local sandbox."""
    if base_dir is not None:
        repo_dir, diff, task, task_type = base_dir, request.diff, request.task_description, request.task_type
    else:
        repo_dir, diff, task, task_type = resolve(request)
    state = CheckState(check_id=check_id or uuid.uuid4().hex[:10], request=request,
                       task_type=task_type, task_description=task)
    sb = make_sandbox(sandbox, python=python)
    ctx = stages.Ctx(state=state, sb=sb, ws=Workspace(sb), repo_dir=repo_dir, diff=diff, emit=emit,
                     config=config or stages.Config(), is_cancelled=is_cancelled)
    graph.register(ctx, llm)
    graph.start(state.check_id)
    return ctx


def finish_check(ctx: stages.Ctx, answers, acks, actor: str) -> CheckState:
    """Resume after the human step: record decisions, compile and verify tests, decide the verdict."""
    cid = ctx.state.check_id
    try:
        if graph.waiting(cid):
            graph.resume(cid, list(answers), dict(acks), actor)
    finally:
        graph.forget(cid)
    return ctx.state


def run_check(request: CheckRequest, human: Human, **kw) -> tuple[CheckState, stages.Ctx]:
    t0 = time.monotonic()
    ctx = start_check(request, **kw)
    s = ctx.state
    if s.status == CheckStatus.AWAITING_HUMAN:
        answers, acks = human.answer(ctx)
        finish_check(ctx, answers, acks, human.actor)
    else:
        finish_check(ctx, [], {}, human.actor)
    s.budget.wall_seconds = round(time.monotonic() - t0, 2)
    return s, ctx
