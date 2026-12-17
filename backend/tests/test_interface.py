"""Calls outside a function's declared interface don't become questions."""

from snag import scenarios
from snag.agent.scripted import ScriptedLLM
from snag.core.cluster import OFF_INTERFACE, mark_pinned
from snag.core.interface import off_interface, parse_signature
from snag.human import SimulatedHuman
from snag.models import (
    CallSpec,
    ChangedFunction,
    CheckRequest,
    CheckState,
    Difference,
    Observation,
)
from snag.pipeline.runner import run_check

# ------------------------------------------------------------------ the check itself

def test_signature_parsing_handles_defaults_and_kinds():
    sig = parse_signature("(a: int, /, b: str = 'x', *args, c: bool = False, **kw) -> None")
    assert [p.kind.name for p in sig.parameters.values()] == [
        "POSITIONAL_ONLY", "POSITIONAL_OR_KEYWORD", "VAR_POSITIONAL", "KEYWORD_ONLY", "VAR_KEYWORD"]
    assert parse_signature("(not valid python") is None


def test_calls_that_do_not_bind_are_off_interface():
    assert "doesn't match" in off_interface("(text: str) -> str", CallSpec(args=["a", "-"]))
    assert "doesn't match" in off_interface("(text: str) -> str", CallSpec(args=["a"], kwargs={"sep": "-"}))
    assert off_interface("(text: str, sep: str = '_') -> str", CallSpec(args=["a"], kwargs={"sep": "-"})) is None
    assert off_interface("(*args, **kw)", CallSpec(args=[1, 2], kwargs={"x": 3})) is None


def test_values_of_the_wrong_declared_type_are_off_interface():
    assert "size is declared int but got float" in off_interface(
        "(items: list, page: int, size: int) -> list", CallSpec(args=[[1, 2, 3], 1, 0.5]))
    sig = "(items: list, page: int, size: int) -> list"
    assert off_interface(sig, CallSpec(args=[[1, 2, 3], 1, 2])) is None
    assert off_interface("(x: float) -> float", CallSpec(args=[2])) is None          # int is a fine float
    assert off_interface("(xs: list[int]) -> int", CallSpec(args=["abc"])) is not None
    # Not judged: unions, Optional, unknown classes, None values, unannotated, methods.
    assert off_interface("(x: int | None)", CallSpec(args=["a"])) is None
    assert off_interface("(x: Optional[int])", CallSpec(args=["a"])) is None
    assert off_interface("(p: Path)", CallSpec(args=["a"])) is None
    assert off_interface("(x: int = 0)", CallSpec(args=[None])) is None
    assert off_interface("(x)", CallSpec(args=["anything"])) is None
    assert off_interface("(self, x: int)", CallSpec(args=["a"])) is None


# ------------------------------------------------------------------ which differences it settles

def _state(kind, p0_or_alt: Observation, p1: Observation, call: CallSpec) -> CheckState:
    fn = ChangedFunction(id="m.py::f", file="m.py", module="m", qualname="f", span_p1=(1, 2),
                         signature="(x: int) -> int", has_type_hints=True)
    if kind == "delta":
        d = Difference(id="d1", function_id=fn.id, kind="delta", side_a="p0", side_b="p1", input=call,
                       obs_a=p0_or_alt, obs_b=p1, aspect="outcome")
    else:
        d = Difference(id="d1", function_id=fn.id, kind="survivor", side_a="p1", side_b="a1", input=call,
                       obs_a=p1, obs_b=p0_or_alt, aspect="outcome")
    return CheckState(check_id="t", request=CheckRequest(scenario_id="x"), functions=[fn], differences=[d])


RAISES = Observation(outcome="raise", exc_type="TypeError")
RAISES_OTHER = Observation(outcome="raise", exc_type="ValueError")
RETURNS = Observation(outcome="return", value=1, display="1")


def test_settles_when_the_change_rejects_an_off_interface_call():
    s = _state("survivor", RETURNS, RAISES, CallSpec(args=["a"]))      # alternative accepts a str for x: int
    mark_pinned(s)
    assert s.differences[0].pinned and s.differences[0].pinned_reason.startswith(OFF_INTERFACE)

    s = _state("delta", RAISES_OTHER, RAISES, CallSpec(args=["a"]))    # both versions reject it
    mark_pinned(s)
    assert s.differences[0].pinned


def test_an_interface_break_still_gets_asked():
    """The code before the change accepted the call and the change rejects it: that's a real change."""
    s = _state("delta", RETURNS, RAISES, CallSpec(args=[1, 2]))
    mark_pinned(s)
    assert not s.differences[0].pinned


def test_valid_calls_and_accepting_changes_are_left_alone():
    s = _state("survivor", RETURNS, RAISES, CallSpec(args=[5]))        # fits the interface
    mark_pinned(s)
    assert not s.differences[0].pinned
    s = _state("survivor", RAISES, RETURNS, CallSpec(args=["a"]))      # the change accepts it
    mark_pinned(s)
    assert not s.differences[0].pinned


# ------------------------------------------------------------------ end to end, from the live diagnostic

def _run(scenario_id, steps):
    sc = scenarios.load(scenario_id)
    return run_check(CheckRequest(scenario_id=scenario_id), SimulatedHuman(sc.reference_dir, sc.sim_ack),
                     llm=ScriptedLLM(steps))[0]


def test_alternative_that_grows_a_parameter_is_not_asked_about():
    """Live Gemini run on scenario 06 asked about slugify('hello world', '-')."""
    fid = "tinyutils/text.py::slugify"
    state = _run("06_edited_test", [
        [{"tool": "propose_alternative", "input": {
            "function_id": fid,
            "search": 'def slugify(text: str) -> str:',
            "replace": 'def slugify(text: str, sep: str = "_") -> str:',
            "description": "allows a configurable separator"}}],
        [{"tool": "run_inputs", "input": {"function_id": fid, "calls": ["slugify('hello world', '-')"],
                                          "why": "custom separator"}}],
        [{"tool": "finish", "input": {"summary": "done"}}],
    ])
    asked = [q.call for q in state.questions]
    assert "slugify('hello world', '-')" not in asked
    settled = [d for d in state.differences if (d.pinned_reason or "").startswith(OFF_INTERFACE)]
    assert settled and all(d.input.args[1] == "-" for d in settled)
    assert state.report.verdict == "NO_GAPS_FOUND"
    assert any(r.startswith("SETTLED_OFF_INTERFACE:") for r in state.report.reason_codes)


def test_wrongly_typed_input_is_not_asked_about():
    """Live Gemini run on scenario 02 asked about paginate([1, 2, 3], 1, 0.5)."""
    fid = "tinyutils/paging.py::paginate"
    state = _run("02_weak_test", [
        [{"tool": "run_inputs", "input": {"function_id": fid, "calls": ["paginate([1, 2, 3], 1, 0.5)"],
                                          "why": "fractional page size"}}],
        [{"tool": "finish", "input": {"summary": "done"}}],
    ])
    assert "paginate([1, 2, 3], 1, 0.5)" not in [q.call for q in state.questions]
    assert len(state.questions) == 1  # the deterministic question from the baseline is still asked
    assert state.report.verdict == "NO_GAPS_FOUND"
