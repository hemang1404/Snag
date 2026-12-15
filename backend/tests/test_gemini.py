"""The Gemini adapter, driven by a fake client that returns real SDK objects (no API calls)."""

import pytest
import yaml
from google.genai import errors, types

from snag import scenarios
from snag.agent import llm as llm_mod
from snag.agent.gemini import GeminiLLM
from snag.agent.llm import LLMError
from snag.agent.tools import tool_specs
from snag.human import SimulatedHuman
from snag.models import CheckRequest
from snag.pipeline.runner import run_check

SC = "03_llm_alternative"
SIG = b"opaque-thought-signature"


def response(parts, finish="STOP", prompt=1000, out=100, thoughts=50):
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=parts), finish_reason=finish)],
        usage_metadata=types.GenerateContentResponseUsageMetadata(
            prompt_token_count=prompt, candidates_token_count=out, thoughts_token_count=thoughts))


class FakeModels:
    def __init__(self, replies):
        self.replies = list(replies)
        self.requests = []

    def generate_content(self, *, model, contents, config):
        self.requests.append({"model": model, "contents": contents, "config": config})
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


class FakeClient:
    def __init__(self, replies):
        self.models = FakeModels(replies)


def gemini(replies, **kw):
    return GeminiLLM(model="gemini-test", client=FakeClient(replies), **kw)


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    for k in ("AGENT_PRICE", "AGENT_EFFORT", "AGENT_MODEL", "AGENT_PROVIDER", "GEMINI_API_KEY",
              "GOOGLE_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        monkeypatch.delenv(k, raising=False)


# ------------------------------------------------------------------ translation

def test_tool_call_round_trip_keeps_the_thought_signature():
    llm = gemini([
        response([types.Part(text="weighing it", thought=True),
                  types.Part(function_call=types.FunctionCall(name="read_source", args={"version": "after"}),
                             thought_signature=SIG)]),
        response([types.Part(text="done")]),
    ])
    first = llm(system="sys", messages=[{"role": "user", "content": "go"}], tools=tool_specs())
    assert first.stop_reason == "tool_use"
    thinking, call = first.content
    assert thinking.type == "thinking" and thinking.thinking == "weighing it"
    assert call.type == "tool_use" and call.name == "read_source" and call.input == {"version": "after"}
    assert call.id  # generated when the model leaves it empty, so the result can be paired

    messages = [{"role": "user", "content": "go"}, {"role": "assistant", "content": first.content},
                {"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": call.id, "content": "def slugify(): ..."},
                    {"type": "text", "text": "2 steps left"}]}]
    second = llm(system="sys", messages=messages, tools=tool_specs())
    assert second.stop_reason == "end_turn" and second.content[0].text == "done"

    sent = llm.client.models.requests[1]["contents"]
    assert [c.role for c in sent] == ["user", "model", "user"]
    model_turn = sent[1].parts
    assert model_turn[1].thought_signature == SIG  # sent back exactly as received
    fr = sent[2].parts[0].function_response
    assert fr.id == call.id and fr.name == "read_source" and fr.response == {"output": "def slugify(): ..."}
    assert sent[2].parts[1].text == "2 steps left"


def test_failed_tool_results_are_sent_as_errors():
    llm = gemini([response([types.Part(text="ok")])])
    assistant = [type("B", (), {"type": "tool_use", "id": "c1", "name": "run_inputs", "input": {}, "raw": None})()]
    llm(system="s", tools=tool_specs(), messages=[
        {"role": "user", "content": "go"}, {"role": "assistant", "content": assistant},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "content": "bad call",
                                      "is_error": True}]}])
    sent = llm.client.models.requests[0]["contents"]
    assert sent[1].parts[0].function_call.name == "run_inputs"
    assert sent[2].parts[0].function_response.response == {"error": "bad call"}


def test_config_declares_every_tool_and_disables_automatic_calls():
    llm = gemini([response([types.Part(text="ok")])])
    llm(system="the system prompt", messages=[{"role": "user", "content": "go"}], tools=tool_specs())
    cfg = llm.client.models.requests[0]["config"]
    assert cfg.system_instruction == "the system prompt"
    names = [f.name for f in cfg.tools[0].function_declarations]
    assert names == [s["name"] for s in tool_specs()]
    assert cfg.automatic_function_calling.disable is True
    assert cfg.thinking_config.include_thoughts is True and cfg.thinking_config.thinking_level is None


def test_effort_sets_the_thinking_level(monkeypatch):
    monkeypatch.setenv("AGENT_EFFORT", "low")
    llm = gemini([response([types.Part(text="ok")])])
    llm(system="s", messages=[{"role": "user", "content": "go"}], tools=tool_specs())
    assert llm.client.models.requests[0]["config"].thinking_config.thinking_level == "LOW"


# ------------------------------------------------------------------ stop reasons, errors, cost

@pytest.mark.parametrize("finish,stop", [("MAX_TOKENS", "max_tokens"), ("SAFETY", "refusal"),
                                         ("STOP", "end_turn")])
def test_finish_reasons(finish, stop):
    assert gemini([response([types.Part(text="x")], finish=finish)])(
        system="s", messages=[{"role": "user", "content": "go"}], tools=[]).stop_reason == stop


def test_blocked_prompt_is_a_refusal():
    blocked = types.GenerateContentResponse(
        candidates=[], prompt_feedback=types.GenerateContentResponsePromptFeedback(block_reason="SAFETY"))
    assert gemini([blocked])(system="s", messages=[{"role": "user", "content": "go"}], tools=[]).stop_reason \
        == "refusal"


def test_malformed_tool_call_stops_with_a_reason():
    with pytest.raises(LLMError) as e:
        gemini([response([], finish="MALFORMED_FUNCTION_CALL")])(
            system="s", messages=[{"role": "user", "content": "go"}], tools=[])
    assert e.value.kind == "bad_response"


@pytest.mark.parametrize("code,kind", [(429, "rate_limit"), (401, "auth"), (404, "not_found"),
                                       (400, "bad_request")])
def test_client_errors_map_to_llm_errors(code, kind):
    err = errors.ClientError(code, {"error": {"code": code, "message": "nope", "status": "X"}})
    with pytest.raises(LLMError) as e:
        gemini([err])(system="s", messages=[{"role": "user", "content": "go"}], tools=[])
    assert e.value.kind == kind


def test_cost_uses_the_configured_price_and_bills_thinking_as_output(monkeypatch):
    monkeypatch.setenv("AGENT_PRICE", "1.00,10.00")
    r = gemini([response([types.Part(text="x")], prompt=2_000_000, out=50_000, thoughts=50_000)])(
        system="s", messages=[{"role": "user", "content": "go"}], tools=[])
    assert r.usage.input_tokens == 2_000_000 and r.usage.output_tokens == 100_000
    assert r.usage.cost_usd == pytest.approx(2.0 + 1.0)


def test_unpriced_models_are_overestimated():
    llm = gemini([])
    assert not llm.price_configured and (llm.p_in, llm.p_out) == (4.0, 20.0)


def test_model_must_be_a_gemini_id():
    with pytest.raises(ValueError):
        GeminiLLM(model="claude-opus-5-5", client=FakeClient([]))


# ------------------------------------------------------------------ provider selection

def test_provider_selection(monkeypatch):
    monkeypatch.setenv("SNAG_AGENT", "auto")  # conftest turns the agent off for the rest of the suite
    assert llm_mod.provider() == "anthropic" and llm_mod.agent_mode() == "off"
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    assert llm_mod.provider() == "gemini" and llm_mod.agent_mode() == "on"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "y")
    assert llm_mod.provider() == "anthropic"
    monkeypatch.setenv("AGENT_MODEL", "gemini-test")
    assert llm_mod.provider() == "gemini"
    monkeypatch.setenv("AGENT_PROVIDER", "anthropic")
    assert llm_mod.provider() == "anthropic"


# ------------------------------------------------------------------ the real loop, through Gemini

def test_recorded_run_through_the_gemini_adapter_finds_the_defect():
    """Scenario 03's recorded agent run, replayed as Gemini responses through the real loop and
    tools: the adapter has to carry every call and result for the check to reach DEFECT_FOUND."""
    sc = scenarios.load(SC)
    steps = yaml.safe_load((sc.dir / "agent_script.yaml").read_text(encoding="utf-8"))["steps"]
    replies = []
    for step in steps:
        parts = []
        for item in step:
            if "tool" in item:
                parts.append(types.Part(function_call=types.FunctionCall(name=item["tool"], args=item.get("input", {})),
                                        thought_signature=SIG))
            elif "thinking" in item:
                parts.append(types.Part(text=item["thinking"], thought=True))
            else:
                parts.append(types.Part(text=item["text"]))
        replies.append(response(parts))
    llm = gemini(replies)

    state, _ = run_check(CheckRequest(scenario_id=SC), SimulatedHuman(sc.reference_dir, sc.sim_ack), llm=llm)
    assert state.agent.status == "finished", state.agent.reason
    assert state.agent.alternatives_proposed == 1
    assert not any(e.is_error for e in state.agent.events if e.kind == "tool_result")
    assert state.report.verdict == "DEFECT_FOUND"
    assert state.agent.cost_usd > 0  # priced (at the fallback rate)

    # Every function response was paired with the call it answers.
    for req in llm.client.models.requests[1:]:
        last = req["contents"][-1]
        calls = {p.function_call.id for p in req["contents"][-2].parts if p.function_call}
        assert {p.function_response.id for p in last.parts if p.function_response} == calls
