"""One model call per investigator step, through the Anthropic Messages API.

Kept thin on purpose: the loop in investigator.py owns control flow (step limit, budget,
cancellation, human-visible events). This module only sends a request, prices the usage and
turns SDK errors into one LLMError with a short reason the UI can show.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Protocol

from snag import observability

# USD per million tokens: input, output, cache write (5 minute TTL), cache read.
PRICES: dict[str, tuple[float, float, float, float]] = {
    "claude-opus-5-5": (4.00, 20.00, 5.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 2.50, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01),
    "claude-opus-5": (5.00, 25.00, 6.25, 0.50),
    "claude-sonnet-5": (2.00, 10.00, 2.50, 0.20),
    "claude-opus-4-8": (5.00, 25.00, 6.25, 0.50),
}
DEFAULT_MODEL = "claude-opus-5-5"

# Models that accept {"role": "system"} entries inside `messages` (operator notes mid-run).
SYSTEM_MESSAGE_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5", "claude-opus-5",
                         "claude-opus-4-8", "claude-fable-5", "claude-fable-5-1", "claude-fable-5-2"}


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0
    cost_usd: float = 0.0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens + self.cache_write_tokens + self.cache_read_tokens


@dataclass
class LLMResponse:
    content: list[Any]  # SDK content blocks; appended back to the conversation unchanged
    stop_reason: str
    model: str
    usage: Usage = field(default_factory=Usage)


class LLMError(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(f"{kind}: {message}")
        self.kind = kind


class LLM(Protocol):
    model: str
    supports_system_messages: bool

    def __call__(self, *, system: str, messages: list, tools: list[dict]) -> LLMResponse: ...


def price(model: str, u: Usage) -> float:
    p_in, p_out, p_cw, p_cr = PRICES.get(model, PRICES[DEFAULT_MODEL])
    return round((u.input_tokens * p_in + u.output_tokens * p_out +
                  u.cache_write_tokens * p_cw + u.cache_read_tokens * p_cr) / 1_000_000, 6)


class AnthropicLLM:
    """Claude through the official SDK.

    - Adaptive thinking (the default on current models) with summarized display, so the UI
      can show what the agent was weighing.
    - Effort set explicitly (Opus 5.5 defaults to medium; finding gaps is reasoning-heavy).
    - Top-level cache_control: the system prompt, tools and the growing transcript are
      cached between steps, so each step pays full price only for the new turn.
    - Server-side refusal fallback ("default" routing) unless AGENT_FALLBACKS=off.
    """

    def __init__(self, model: str | None = None, effort: str | None = None, max_tokens: int = 16000,
                 fallbacks: bool | None = None):
        import anthropic

        self.model = model or os.environ.get("AGENT_MODEL") or DEFAULT_MODEL
        self.effort = effort or os.environ.get("AGENT_EFFORT") or "high"
        self.max_tokens = max_tokens
        self.fallbacks = fallbacks if fallbacks is not None else os.environ.get("AGENT_FALLBACKS", "on") != "off"
        self.supports_system_messages = self.model in SYSTEM_MESSAGE_MODELS
        self.client = anthropic.Anthropic(max_retries=2, timeout=180.0)

    def __call__(self, *, system: str, messages: list, tools: list[dict]) -> LLMResponse:
        import anthropic

        kwargs: dict[str, Any] = dict(
            model=self.model, max_tokens=self.max_tokens,
            system=[{"type": "text", "text": system}],
            messages=messages, tools=tools,
            thinking={"type": "adaptive", "display": "summarized"},
            output_config={"effort": self.effort},
            cache_control={"type": "ephemeral"},
        )
        with observability.generation("investigator-step", model=self.model,
                                       model_parameters={"effort": self.effort}) as gen:
            try:
                if self.fallbacks:
                    resp = self.client.beta.messages.create(
                        betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs)
                else:
                    resp = self.client.messages.create(**kwargs)
            except anthropic.AuthenticationError as e:
                raise LLMError("auth", "the API key was rejected") from e
            except anthropic.PermissionDeniedError as e:
                raise LLMError("permission", e.message) from e
            except anthropic.NotFoundError as e:
                raise LLMError("not_found", f"model {self.model!r} is not available") from e
            except anthropic.RateLimitError as e:
                raise LLMError("rate_limit", "rate limited after retries") from e
            except anthropic.BadRequestError as e:
                raise LLMError("bad_request", e.message) from e
            except anthropic.APIStatusError as e:
                raise LLMError("server", f"HTTP {e.status_code}") from e
            except anthropic.APIConnectionError as e:
                raise LLMError("connection", "could not reach the API") from e

            u = resp.usage
            usage = Usage(input_tokens=u.input_tokens or 0, output_tokens=u.output_tokens or 0,
                          cache_write_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
                          cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0)
            served_by = getattr(resp, "model", None) or self.model
            usage.cost_usd = price(served_by, usage)
            gen.update(output=[_block_summary(b) for b in resp.content],
                       usage_details={"input": usage.input_tokens, "output": usage.output_tokens,
                                      "cache_read_input_tokens": usage.cache_read_tokens,
                                      "cache_creation_input_tokens": usage.cache_write_tokens},
                       cost_details={"total": usage.cost_usd},
                       metadata={"stop_reason": resp.stop_reason, "served_by": served_by})
        return LLMResponse(content=list(resp.content), stop_reason=resp.stop_reason or "end_turn",
                           model=served_by, usage=usage)


def _block_summary(b: Any) -> Any:
    t = getattr(b, "type", None)
    if t == "text":
        return {"text": b.text}
    if t == "tool_use":
        return {"tool_use": b.name, "input": b.input}
    if t == "thinking":
        return {"thinking": (getattr(b, "thinking", "") or "")[:2000]}
    return {"type": t}


def _has_anthropic_key() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))


def _has_gemini_key() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))


def provider() -> str:
    """AGENT_PROVIDER: anthropic or gemini. Unset: gemini when AGENT_MODEL names a Gemini model or
    only a Gemini key is present, otherwise anthropic."""
    p = os.environ.get("AGENT_PROVIDER", "").lower()
    if p in ("anthropic", "gemini"):
        return p
    if os.environ.get("AGENT_MODEL", "").startswith("gemini"):
        return "gemini"
    return "gemini" if _has_gemini_key() and not _has_anthropic_key() else "anthropic"


def make_client() -> LLM:
    """The live model client for the configured provider."""
    if provider() == "gemini":
        from snag.agent.gemini import GeminiLLM
        return GeminiLLM()
    return AnthropicLLM()


def agent_mode() -> str:
    """SNAG_AGENT: auto (default; on when an Anthropic or Gemini key is in the environment), on, off,
    replay."""
    mode = os.environ.get("SNAG_AGENT", "auto").lower()
    if mode == "auto":
        return "on" if (_has_anthropic_key() or _has_gemini_key()) else "off"
    return mode
