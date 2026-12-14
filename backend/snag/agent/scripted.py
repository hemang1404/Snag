"""A stand-in for the model that replays a fixed script of steps.

Used by the tests (no API key needed) and by the replay demo mode (SNAG_AGENT=replay), where a
scenario's agent_script.yaml is played back so the public demo can show the agent without
spending on every visit. Replayed runs are labelled as such in the report.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from snag.agent.llm import LLMResponse, Usage


@dataclass
class Block:
    type: str
    text: str | None = None
    thinking: str | None = None
    id: str | None = None
    name: str | None = None
    input: Any = None


class ScriptedLLM:
    supports_system_messages = True

    def __init__(self, steps: list[list[dict]], model: str = "scripted"):
        """steps: one list per model turn; each item is {"text": ...}, {"thinking": ...} or
        {"tool": name, "input": {...}}."""
        self.steps = steps
        self.model = model
        self.requests: list[dict] = []
        self._n = 0

    @classmethod
    def from_file(cls, path: Path, model: str = "replay") -> ScriptedLLM:
        return cls(yaml.safe_load(path.read_text(encoding="utf-8"))["steps"], model=model)

    def __call__(self, *, system: str, messages: list, tools: list[dict]) -> LLMResponse:
        self.requests.append({"system": system, "messages": list(messages), "tools": tools})
        if self._n >= len(self.steps):
            return LLMResponse(content=[Block("text", text="(script ended)")], stop_reason="end_turn",
                               model=self.model, usage=Usage())
        content = []
        for i, item in enumerate(self.steps[self._n]):
            if "tool" in item:
                content.append(Block("tool_use", id=f"toolu_{self._n}_{i}", name=item["tool"],
                                     input=item.get("input", {})))
            elif "thinking" in item:
                content.append(Block("thinking", thinking=item["thinking"]))
            else:
                content.append(Block("text", text=item["text"]))
        self._n += 1
        stop = "tool_use" if any(b.type == "tool_use" for b in content) else "end_turn"
        return LLMResponse(content=content, stop_reason=stop, model=self.model, usage=Usage())
