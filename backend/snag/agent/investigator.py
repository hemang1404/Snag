"""The investigator: a bounded tool-calling loop that runs between the floor and clustering.

Why a hand-written loop rather than the SDK's tool runner: every step has to check
cancellation, a step limit, a dollar budget and a wall-clock limit, emit events for the live UI,
and be able to stop cleanly mid-run with whatever evidence it has gathered. Those are the cases
the manual loop is for.

Failure is never fatal to the check. If the model can't be reached, refuses, or runs out of
budget, the agent stops, says why, and the check continues with the deterministic evidence.
"""

from __future__ import annotations

import time
from pathlib import Path

from snag import observability, scenarios
from snag.agent import prompts
from snag.agent.llm import LLM, LLMError, agent_mode
from snag.agent.tools import Limits, Toolbox, tool_specs
from snag.models import AgentEvent, AgentRun, CheckStatus
from snag.pipeline import stages


def make_llm(ctx: stages.Ctx) -> tuple[LLM | None, str | None]:
    """The model to use, or (None, reason it is skipped)."""
    mode = agent_mode()
    if mode == "off":
        return None, "agent disabled (no ANTHROPIC_API_KEY or GEMINI_API_KEY, or SNAG_AGENT=off)"
    if mode == "replay":
        from snag.agent.scripted import ScriptedLLM
        sid = ctx.state.request.scenario_id
        script = scenarios.ROOT / sid / "agent_script.yaml" if sid else None
        if script is None or not Path(script).is_file():
            return None, "replay mode, and this scenario has no recorded agent run"
        return ScriptedLLM.from_file(Path(script)), None
    try:
        from snag.agent.llm import make_client
        return make_client(), None
    except Exception as e:  # noqa: BLE001
        return None, f"could not set up the model client: {e}"


def explore(ctx: stages.Ctx, llm: LLM | None = None, limits: Limits | None = None) -> AgentRun:
    ctx.stage(CheckStatus.EXPLORING)
    s = ctx.state
    run = s.agent = AgentRun(status="skipped")
    c = ctx.config
    limits = limits or Limits(max_steps=c.agent_max_steps, max_cost_usd=c.agent_max_cost_usd,
                              max_seconds=c.agent_max_seconds)

    if c.agent_disabled_reason:
        return _skip(ctx, run, c.agent_disabled_reason)
    if not any(f.supported for f in s.functions):
        return _skip(ctx, run, "no changed function Snag can run")
    if llm is None:
        llm, why = make_llm(ctx)
        if llm is None:
            return _skip(ctx, run, why)

    run.status, run.model = "running", llm.model
    ctx.emit("agent_started", {"model": llm.model, "max_steps": limits.max_steps,
                               "max_cost_usd": limits.max_cost_usd})
    tools = Toolbox(ctx, limits)
    specs = tool_specs()
    messages: list[dict] = [{"role": "user", "content": prompts.kickoff(s, ctx.diff)}]
    started = time.monotonic()
    diffs_before = len(s.differences)

    with observability.span("investigator", as_type="agent", input={"model": llm.model}) as obs:
        for step in range(1, limits.max_steps + 1):
            ctx.check()
            if time.monotonic() - started > limits.max_seconds:
                _stop(run, f"time limit ({limits.max_seconds:.0f}s) reached")
                break
            if run.cost_usd >= limits.max_cost_usd:
                _stop(run, f"budget (${limits.max_cost_usd:.2f}) reached")
                break

            try:
                resp = llm(system=prompts.SYSTEM, messages=messages, tools=specs)
            except LLMError as e:
                _stop(run, f"model call failed ({e})")
                break
            run.steps = step
            run.tokens += resp.usage.total_tokens
            run.cost_usd = round(run.cost_usd + resp.usage.cost_usd, 6)
            s.budget.llm_tokens += resp.usage.total_tokens
            s.budget.llm_cost_usd = round(s.budget.llm_cost_usd + resp.usage.cost_usd, 6)
            messages.append({"role": "assistant", "content": resp.content})

            calls = []
            for b in resp.content:
                if b.type == "thinking" and getattr(b, "thinking", None):
                    _event(ctx, run, step, "thinking", b.thinking)
                elif b.type == "text" and b.text and b.text.strip():
                    _event(ctx, run, step, "text", b.text)
                elif b.type == "tool_use":
                    calls.append(b)

            if resp.stop_reason == "refusal":
                _stop(run, "the model declined to continue")
                break
            if resp.stop_reason == "max_tokens":
                _stop(run, "the model's response was cut off")
                break
            if not calls:
                run.status = "finished"
                break

            results = []
            for b in calls:
                _event(ctx, run, step, "tool_call", _short_json(b.input), tool=b.name)
                if tools.finished:
                    content, is_error = "Ignored: finish was already called.", True
                else:
                    with observability.span(b.name, as_type="tool", input=b.input) as tspan:
                        content, is_error = tools.run(b.name, b.input)
                        tspan.update(output=content[:4000], level="ERROR" if is_error else "DEFAULT")
                _event(ctx, run, step, "tool_result", content, tool=b.name, is_error=is_error)
                results.append({"type": "tool_result", "tool_use_id": b.id, "content": content,
                                **({"is_error": True} if is_error else {})})
            messages.append({"role": "user", "content": results})

            if tools.finished:
                run.status = "finished"
                break
            left = limits.max_steps - step
            if left <= 2 or run.cost_usd >= 0.8 * limits.max_cost_usd:
                notice = prompts.budget_notice(left, run.cost_usd, limits.max_cost_usd)
                _event(ctx, run, step, "notice", notice)
                if llm.supports_system_messages:
                    messages.append({"role": "system", "content": notice})
                else:
                    results.append({"type": "text", "text": notice})
        else:
            _stop(run, f"step limit ({limits.max_steps}) reached")

        run.summary = tools.summary
        run.inputs_added = tools.inputs_used
        run.alternatives_proposed = tools.alternatives_used
        run.differences_found = len(s.differences) - diffs_before
        obs.update(output={"status": run.status, "reason": run.reason, "summary": run.summary,
                           "differences_found": run.differences_found, "cost_usd": run.cost_usd})

    for fn in s.functions:
        if fn.supported:
            stages._update_floor(ctx, fn)  # agent inputs count towards the floor
    ctx.emit("agent_finished", run.model_dump(mode="json", exclude={"events"}))
    return run


def _skip(ctx: stages.Ctx, run: AgentRun, reason: str) -> AgentRun:
    run.status, run.reason = "skipped", reason
    ctx.emit("agent_skipped", {"reason": reason})
    return run


def _stop(run: AgentRun, reason: str) -> None:
    run.status, run.reason = "stopped", reason


def _event(ctx: stages.Ctx, run: AgentRun, step: int, kind: str, content: str, tool: str | None = None,
           is_error: bool = False) -> None:
    ev = AgentEvent(step=step, kind=kind, tool=tool, content=content[:6000], is_error=is_error)
    run.events.append(ev)
    ctx.emit("agent", ev.model_dump(mode="json"))


def _short_json(v) -> str:
    import json
    return json.dumps(v, ensure_ascii=False)[:2000]
