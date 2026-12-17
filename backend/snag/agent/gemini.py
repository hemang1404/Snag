"""The investigator's model calls through Google's Gemini API (google-genai SDK).

The agent loop (investigator.py) speaks one shape: Anthropic-style messages in, content blocks
out. This adapter translates both ways so the loop, its limits and the UI stay unchanged:

- tool specs become function declarations (our JSON schemas are passed as-is);
- assistant turns are sent back as the exact parts Gemini returned, because function calls can
  carry a thought signature that must come back unchanged on the next request;
- tool results become function responses ("output", or "error" when the tool failed).

Prices: Gemini prices change often, so none are hard-coded. Set AGENT_PRICE="<input>,<output>"
(USD per million tokens) for the model you use. Without it the cost is estimated at $4/$20, on
the high side, so the per-check dollar cap stops the agent early rather than late.
"""

from __future__ import annotations

import os
import uuid
from dataclasses import dataclass
from typing import Any

from snag import observability
from snag.agent.llm import LLMError, LLMResponse, Usage

FALLBACK_PRICE = (4.00, 20.00)  # USD per million input / output tokens, when AGENT_PRICE is unset
REFUSALS = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION", "MODEL_ARMOR"}


@dataclass
class GeminiBlock:
    """A content block in the shape the agent loop reads, plus the Gemini part it came from."""

    type: str  # text | thinking | tool_use
    raw: Any = None
    text: str | None = None
    thinking: str | None = None
    id: str | None = None
    name: str | None = None
    input: Any = None


def gemini_price() -> tuple[tuple[float, float], bool]:
    """(input, output) USD per million tokens, and whether it was configured (not the fallback)."""
    raw = os.environ.get("AGENT_PRICE", "").strip()
    if raw:
        try:
            p_in, p_out = (float(x) for x in raw.split(","))
            return (p_in, p_out), True
        except ValueError as e:
            raise ValueError("AGENT_PRICE must be '<input>,<output>' in USD per million tokens") from e
    return FALLBACK_PRICE, False


class GeminiLLM:
    supports_system_messages = False  # budget notices are sent as text in the user turn instead

    def __init__(self, model: str | None = None, effort: str | None = None, max_tokens: int = 16000,
                 client: Any = None):
        from google.genai import types

        self.model = model or os.environ.get("AGENT_MODEL") or ""
        if not self.model.startswith("gemini"):
            raise ValueError("set AGENT_MODEL to a Gemini model id (list them with "
                             "`python scripts/eval_agent.py --list-gemini-models`)")
        # Only set when asked: not every Gemini model accepts a thinking level.
        self.effort = (effort or os.environ.get("AGENT_EFFORT") or "").lower() or None
        self.max_tokens = max_tokens
        (self.p_in, self.p_out), self.price_configured = gemini_price()
        self.types = types
        if client is None:
            from google import genai
            client = genai.Client(http_options=types.HttpOptions(
                timeout=180_000,
                retry_options=types.HttpRetryOptions(
                    # free-tier keys hit per-minute limits: AGENT_RETRIES=8 waits out a full minute
                    attempts=int(os.environ.get("AGENT_RETRIES") or 4), initial_delay=2.0, max_delay=30.0)))
        self.client = client

    # ---------------------------------------------------------------- request

    def _config(self, system: str, tools: list[dict]) -> Any:
        t = self.types
        thinking = t.ThinkingConfig(include_thoughts=True)
        if self.effort and self.effort != "none":
            thinking.thinking_level = self.effort.upper()
        return t.GenerateContentConfig(
            system_instruction=system,
            max_output_tokens=self.max_tokens,
            tools=[t.Tool(function_declarations=[
                t.FunctionDeclaration(name=s["name"], description=s["description"],
                                      parameters_json_schema=s["input_schema"]) for s in tools])],
            tool_config=t.ToolConfig(function_calling_config=t.FunctionCallingConfig(mode="AUTO")),
            automatic_function_calling=t.AutomaticFunctionCallingConfig(disable=True),
            thinking_config=thinking,
        )

    def _contents(self, messages: list) -> list:
        t = self.types
        names: dict[str, str] = {}  # tool call id -> tool name, for the function responses
        contents = []
        for m in messages:
            role, content = m["role"], m["content"]
            if role == "assistant":
                parts = []
                for b in content:
                    if getattr(b, "raw", None) is not None:
                        parts.append(b.raw)
                    elif b.type == "text" and b.text:
                        parts.append(t.Part(text=b.text))
                    elif b.type == "tool_use":
                        parts.append(t.Part(function_call=t.FunctionCall(id=b.id, name=b.name, args=b.input)))
                    if b.type == "tool_use":
                        names[b.id] = b.name
                if parts:
                    contents.append(t.Content(role="model", parts=parts))
            elif role == "user":
                if isinstance(content, str):
                    contents.append(t.Content(role="user", parts=[t.Part(text=content)]))
                    continue
                parts = []
                for item in content:
                    if item.get("type") == "tool_result":
                        key = "error" if item.get("is_error") else "output"
                        parts.append(t.Part(function_response=t.FunctionResponse(
                            id=item["tool_use_id"], name=names.get(item["tool_use_id"], "tool"),
                            response={key: item["content"]})))
                    elif item.get("type") == "text":
                        parts.append(t.Part(text=item["text"]))
                if parts:
                    contents.append(t.Content(role="user", parts=parts))
            # "system" entries are never added for this adapter (supports_system_messages is False)
        return contents

    # ---------------------------------------------------------------- call

    def __call__(self, *, system: str, messages: list, tools: list[dict]) -> LLMResponse:
        from google.genai import errors

        with observability.generation("investigator-step", model=self.model,
                                      model_parameters={"effort": self.effort or "default"}) as gen:
            try:
                resp = self.client.models.generate_content(
                    model=self.model, contents=self._contents(messages), config=self._config(system, tools))
            except errors.ClientError as e:
                kind = {400: "bad_request", 401: "auth", 403: "permission", 404: "not_found",
                        429: "rate_limit"}.get(e.code, "bad_request")
                msg = {"auth": "the API key was rejected", "not_found": f"model {self.model!r} is not available",
                       "rate_limit": "rate limited after retries"}.get(kind, e.message or str(e))
                raise LLMError(kind, msg) from e
            except errors.ServerError as e:
                raise LLMError("server", f"HTTP {e.code}") from e
            except errors.APIError as e:
                raise LLMError("server", str(e)[:200]) from e
            except Exception as e:  # noqa: BLE001  network errors come from the HTTP library
                raise LLMError("connection", f"could not reach the API ({type(e).__name__})") from e

            blocks, stop = self._read(resp)
            usage = self._usage(resp)
            gen.update(output=[_summary(b) for b in blocks],
                       usage_details={"input": usage.input_tokens, "output": usage.output_tokens},
                       cost_details={"total": usage.cost_usd},
                       metadata={"stop_reason": stop, "price_configured": self.price_configured})
        return LLMResponse(content=blocks, stop_reason=stop, model=self.model, usage=usage)

    def _read(self, resp: Any) -> tuple[list[GeminiBlock], str]:
        cands = getattr(resp, "candidates", None) or []
        if not cands:
            fb = getattr(resp, "prompt_feedback", None)
            if fb is not None and getattr(fb, "block_reason", None):
                return [], "refusal"
            raise LLMError("bad_response", "the model returned no candidates")
        cand = cands[0]
        finish = getattr(cand.finish_reason, "name", None) or str(cand.finish_reason or "")
        if finish in ("MALFORMED_FUNCTION_CALL", "UNEXPECTED_TOOL_CALL", "MISSING_THOUGHT_SIGNATURE"):
            raise LLMError("bad_response", f"the model returned an invalid tool call ({finish})")

        blocks = []
        for part in (cand.content.parts if cand.content and cand.content.parts else []):
            if part.function_call is not None:
                fc = part.function_call
                if not fc.id:  # older models leave ids empty; we need one to pair the result
                    fc.id = f"call_{uuid.uuid4().hex[:12]}"
                blocks.append(GeminiBlock("tool_use", raw=part, id=fc.id, name=fc.name, input=dict(fc.args or {})))
            elif part.text is not None and part.thought:
                blocks.append(GeminiBlock("thinking", raw=part, thinking=part.text))
            elif part.text is not None:
                blocks.append(GeminiBlock("text", raw=part, text=part.text))
            else:
                blocks.append(GeminiBlock("other", raw=part))  # kept so the turn is sent back whole

        if any(b.type == "tool_use" for b in blocks):
            return blocks, "tool_use"
        if finish == "MAX_TOKENS":
            return blocks, "max_tokens"
        if finish in REFUSALS:
            return blocks, "refusal"
        return blocks, "end_turn"

    def _usage(self, resp: Any) -> Usage:
        u = getattr(resp, "usage_metadata", None)
        inp = (getattr(u, "prompt_token_count", 0) or 0) + (getattr(u, "tool_use_prompt_token_count", 0) or 0)
        # Thinking tokens are billed as output.
        out = (getattr(u, "candidates_token_count", 0) or 0) + (getattr(u, "thoughts_token_count", 0) or 0)
        usage = Usage(input_tokens=inp, output_tokens=out)
        usage.cost_usd = round((inp * self.p_in + out * self.p_out) / 1_000_000, 6)
        return usage


def _summary(b: GeminiBlock) -> Any:
    if b.type == "text":
        return {"text": b.text}
    if b.type == "tool_use":
        return {"tool_use": b.name, "input": b.input}
    if b.type == "thinking":
        return {"thinking": (b.thinking or "")[:2000]}
    return {"type": b.type}


def list_models() -> list[str]:
    """Gemini models this key can call with generate_content."""
    from google import genai

    client = genai.Client()  # keep a reference: the pager needs the client open while it iterates
    out = []
    for m in client.models.list():
        actions = getattr(m, "supported_actions", None) or []
        if "generateContent" in actions:
            out.append(m.name.removeprefix("models/"))
    return sorted(out)
