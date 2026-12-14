"""The investigator's tools.

Every input is validated with a Pydantic model before anything runs; the JSON schemas the
model sees are generated from the same models (constraints stripped, since strict tool schemas
accept only a subset of JSON Schema, and enforced here instead).

What the agent can do is deliberately narrow:
- read the changed code and the tests that call it,
- run the changed function on literal inputs (parsed with ast.literal_eval, executed only in
  the sandbox, on P0, P1 and every surviving alternative),
- propose an alternative implementation, as one SEARCH/REPLACE edit inside a changed
  function. It goes through the same test-suite gate as the deterministic alternatives.

It cannot edit tests, run arbitrary code, delete findings, or influence the verdict directly:
it only adds inputs and alternatives, and every difference it surfaces still has to be
answered by a human before it becomes a test.
"""

from __future__ import annotations

import ast
import json
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from snag.core.astutil import call_source, functions_in, is_test_file, iter_files, normalized_dump, spec_key
from snag.core.compare import describe
from snag.models import Alternative, CallSpec, ChangedFunction
from snag.pipeline import stages
from snag.sandbox.driver.snag_canon import Unencodable, encode_input

UNTRUSTED = "untrusted_repo_content"
MAX_CHARS = 8000


def untrusted(source: str, text: str) -> str:
    """Wrap repository-derived text so the model can tell data from instructions."""
    text = text.replace(f"</{UNTRUSTED}", f"&lt;/{UNTRUSTED}")
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS] + f"\n... [truncated, {len(text) - MAX_CHARS} more characters]"
    return f'<{UNTRUSTED} source="{source}">\n{text}\n</{UNTRUSTED}>'


class ToolError(Exception):
    pass


# ------------------------------------------------------------------ input models

class _In(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ListChangedFunctions(_In):
    pass


class ReadSource(_In):
    function_id: str = Field(description="Id from list_changed_functions, e.g. 'pkg/mod.py::name'.")
    version: Literal["before", "after"] = Field(description="'before' = code before the change (P0), "
                                                            "'after' = the change under check (P1).")


class ReadTests(_In):
    function_id: str = Field(description="Id from list_changed_functions.")


class RunInputs(_In):
    function_id: str = Field(description="Id from list_changed_functions.")
    calls: list[str] = Field(min_length=1, max_length=12,
                             description="Calls written as Python, using only literal arguments, "
                                         "e.g. \"parse_duration('1h30m')\". At most 12.")
    why: str = Field(max_length=400, description="One sentence: what these inputs probe.")


class ProposeAlternative(_In):
    function_id: str = Field(description="Id from list_changed_functions.")
    search: str = Field(min_length=1, max_length=4000,
                        description="Exact text from the changed function (after the change) to replace. "
                                    "Must appear exactly once in the file, inside that function.")
    replace: str = Field(max_length=4000, description="Replacement text. Keep indentation valid.")
    description: str = Field(min_length=1, max_length=300,
                             description="What this alternative does differently, in one sentence.")


class Finish(_In):
    summary: str = Field(min_length=1, max_length=1500,
                         description="2-4 sentences: what you tried and what you found. No verdict.")


TOOL_MODELS: dict[str, tuple[type[_In], str]] = {
    "list_changed_functions": (ListChangedFunctions,
                               "List the functions the change touched, with how much exploration has "
                               "already been done and how many differences were found."),
    "read_source": (ReadSource, "Read the file containing a changed function, before or after the change."),
    "read_tests_for": (ReadTests, "Read the test functions that mention a changed function."),
    "run_inputs": (RunInputs,
                   "Run a changed function on new inputs, on the code before the change, after it, and every "
                   "alternative that passes the tests. Returns each result and any new differences."),
    "propose_alternative": (ProposeAlternative,
                            "Propose a different implementation of a changed function that a careful engineer "
                            "could have written for the same task, as one SEARCH/REPLACE edit inside that "
                            "function. Snag runs the test suite on it; if it passes, Snag compares it with the "
                            "change on every input so far."),
    "finish": (Finish, "End the investigation with a short summary."),
}

_DROP = {"title", "default", "minLength", "maxLength", "minItems", "maxItems", "minimum", "maximum"}


def _clean(s):
    if isinstance(s, dict):
        return {k: _clean(v) for k, v in s.items() if k not in _DROP}
    if isinstance(s, list):
        return [_clean(v) for v in s]
    return s


def tool_specs() -> list[dict]:
    specs = []
    for name, (model, desc) in TOOL_MODELS.items():
        schema = _clean(model.model_json_schema())
        schema["additionalProperties"] = False
        schema.setdefault("properties", {})
        schema["required"] = list(schema["properties"])
        specs.append({"name": name, "description": desc, "strict": True, "input_schema": schema})
    return specs


# ------------------------------------------------------------------ toolbox

@dataclass
class Limits:
    max_steps: int = 20
    max_cost_usd: float = 1.00
    max_seconds: float = 300.0
    max_agent_inputs: int = 48
    max_alternatives: int = 4


@dataclass
class Toolbox:
    ctx: stages.Ctx
    limits: Limits = field(default_factory=Limits)
    inputs_used: int = 0
    alternatives_used: int = 0
    finished: bool = False
    summary: str | None = None
    _seen_alts: set[str] = field(default_factory=set)

    def run(self, name: str, raw_input: object) -> tuple[str, bool]:
        """Returns (content, is_error). Cancellation propagates; everything else becomes an error result."""
        entry = TOOL_MODELS.get(name)
        if entry is None:
            return f"Unknown tool {name!r}.", True
        model, _ = entry
        try:
            args = model.model_validate(raw_input if isinstance(raw_input, dict) else {})
        except ValidationError as e:
            return "Invalid input: " + "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}"
                                                for x in e.errors()[:5]), True
        try:
            return getattr(self, f"_{name}")(args), False
        except ToolError as e:
            return str(e), True
        except stages.Cancelled:
            raise
        except Exception as e:  # noqa: BLE001 - a tool bug must not end the check
            return f"Tool failed: {type(e).__name__}: {e}"[:500], True

    # -------------------------------------------------------------- helpers

    def _fn(self, fid: str) -> ChangedFunction:
        fn = next((f for f in self.ctx.state.functions if f.id == fid), None)
        if fn is None:
            raise ToolError(f"No changed function {fid!r}. Call list_changed_functions for valid ids.")
        if not fn.supported:
            raise ToolError(f"{fid} can't be explored: {fn.unsupported_reason}")
        return fn

    def _short(self, fn: ChangedFunction) -> str:
        return fn.qualname.split(".")[-1]

    # -------------------------------------------------------------- tools

    def _list_changed_functions(self, _: ListChangedFunctions) -> str:
        s = self.ctx.state
        out = []
        for f in s.functions:
            out.append({
                "id": f.id, "signature": f.signature, "is_new": f.is_new, "supported": f.supported,
                "unsupported_reason": f.unsupported_reason, "inputs_run": f.inputs_run,
                "valid_inputs": f.valid_inputs,
                "differences": sum(1 for d in s.differences if d.function_id == f.id),
                "surviving_alternatives": [a.description for a in s.alternatives
                                           if a.passes_tests and f.id in a.function_ids],
            })
        return json.dumps(out, indent=1)

    def _read_source(self, a: ReadSource) -> str:
        fn = self._fn(a.function_id)
        version = "p0" if a.version == "before" else "p1h"
        src = self.ctx.ws.read(version, fn.file)
        if not src:
            return f"{fn.file} does not exist {a.version} the change."
        return untrusted(f"{fn.file} ({a.version})", _numbered(src))

    def _read_tests_for(self, a: ReadTests) -> str:
        fn = self._fn(a.function_id)
        name, chunks = self._short(fn), []
        root = self.ctx.ws.h("p1h")
        for rel in iter_files(root):
            if not is_test_file(rel):
                continue
            src = self.ctx.ws.read("p1h", rel)
            for qual, node in functions_in(src).items():
                seg = ast.get_source_segment(src, node) or ""
                if name in seg:
                    chunks.append(f"# {rel}::{qual}\n{seg}")
        fixing = self.ctx.state.fix_exercising_tests
        head = ("Tests that fail without the change: " + ", ".join(fixing) + "\n\n") if fixing else ""
        if not chunks:
            return head + f"No test function mentions {name}."
        return head + untrusted("tests", "\n\n".join(chunks))

    def _run_inputs(self, a: RunInputs) -> str:
        fn = self._fn(a.function_id)
        left = self.limits.max_agent_inputs - self.inputs_used
        if left <= 0:
            raise ToolError("Input budget for this check is used up. Call finish.")
        specs, problems = [], []
        for call in a.calls[:left]:
            try:
                specs.append(parse_call(call, self._short(fn)))
            except ToolError as e:
                problems.append(f"{call!r}: {e}")
        s = self.ctx.state
        for spec in specs:
            s.input_origin.setdefault(spec_key(spec), "agent")
        before = len(s.differences)
        stages.add_inputs(self.ctx, fn, specs, source="agent")
        self.inputs_used += len(specs)
        new = s.differences[before:]

        index = {spec_key(x): i for i, x in enumerate(s.inputs.get(fn.id, []))}
        obs = s.observations.get(fn.id, {})
        lines = []
        for spec in specs:
            i = index.get(spec_key(spec))
            if i is None:
                continue
            row = [call_source(self._short(fn), spec)]
            for side in ("p0", "p1"):
                if side in obs:
                    row.append(f"  {'before' if side == 'p0' else 'after'}: {describe(obs[side][i])}")
            for alt in s.alternatives:
                if alt.passes_tests and alt.id in obs and fn.id in alt.function_ids:
                    row.append(f"  alternative {alt.id}: {describe(obs[alt.id][i])}")
            lines.append("\n".join(row))
        summary = (f"{len(specs)} input(s) run, {len(new)} new difference(s)."
                   + (f" Remaining input budget: {left - len(specs)}." if left - len(specs) < 12 else ""))
        if problems:
            summary += "\nRejected: " + "; ".join(problems)
        return summary + "\n" + untrusted("execution results", "\n".join(lines))

    def _propose_alternative(self, a: ProposeAlternative) -> str:
        fn = self._fn(a.function_id)
        if self.alternatives_used >= self.limits.max_alternatives:
            raise ToolError("Alternative budget for this check is used up.")
        ws = self.ctx.ws
        src = ws.read("p1h", fn.file)
        n = src.count(a.search)
        if n != 1:
            raise ToolError(f"SEARCH text must appear exactly once in {fn.file}; it appears {n} times.")
        start = src[:src.index(a.search)].count("\n") + 1
        end = start + a.search.rstrip("\n").count("\n")
        node = functions_in(src).get(fn.qualname)
        lo, hi = (node.lineno, node.end_lineno) if node else fn.span_p1
        if start < lo or end > hi:
            raise ToolError(f"The edit must stay inside {fn.qualname} (lines {lo}-{hi}); "
                            f"SEARCH covers lines {start}-{end}.")
        text = src.replace(a.search, a.replace, 1)
        try:
            ast.parse(text)
        except SyntaxError as e:
            raise ToolError(f"The edited file does not parse: {e.msg} (line {e.lineno}).") from e
        if fn.qualname not in functions_in(text):
            raise ToolError(f"The edit removed or renamed {fn.qualname}.")
        norm = normalized_dump(text)
        if norm == normalized_dump(src):
            raise ToolError("The edit does not change the code (comments and docstrings don't count).")
        if norm in self._seen_alts:
            raise ToolError("You already proposed this alternative.")
        self._seen_alts.add(norm)
        self.alternatives_used += 1

        s = self.ctx.state
        alt = Alternative(id=f"llm{self.alternatives_used}", source="llm", file=fn.file,
                          description=f"{fn.qualname}, {a.description}", rationale=a.description)
        before = len(s.differences)
        stages.try_alternative(self.ctx, alt, text)
        if not alt.passes_tests:
            return (f"Alternative {alt.id} fails the existing test suite, so the tests already rule it out. "
                    "Try a different plausible implementation, or probe with run_inputs.")
        new = s.differences[before:]
        out = [f"Alternative {alt.id} passes the existing tests. Compared with the change on "
               f"{len(s.inputs.get(fn.id, []))} known input(s): {len(new)} difference(s)."]
        for d in new[:6]:
            out.append(f"  {call_source(self._short(fn), d.input)}: change {describe(d.obs_a)}; "
                       f"alternative {describe(d.obs_b)}")
        if not new:
            out.append("No known input tells them apart yet. Use run_inputs with inputs where you expect "
                       "them to disagree; they will be run on this alternative too.")
        return untrusted("execution results", "\n".join(out))

    def _finish(self, a: Finish) -> str:
        self.finished = True
        self.summary = a.summary.strip()
        return "Recorded. The investigation is over."


def _numbered(src: str) -> str:
    return "\n".join(f"{i:4d}  {line}" for i, line in enumerate(src.splitlines(), 1))


def parse_call(expr: str, fname: str) -> CallSpec:
    """`fname(<literals>)` -> CallSpec. Nothing is evaluated beyond ast.literal_eval."""
    try:
        node = ast.parse(expr.strip(), mode="eval").body
    except SyntaxError as e:
        raise ToolError("not valid Python") from e
    if not isinstance(node, ast.Call):
        raise ToolError("expected a call like f(1, 'x')")
    func = node.func
    called = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else None
    if called != fname:
        raise ToolError(f"must call {fname}")
    try:
        args = [_literal(a) for a in node.args]
        kwargs = {}
        for kw in node.keywords:
            if kw.arg is None:
                raise ToolError("**kwargs are not supported")
            kwargs[kw.arg] = _literal(kw.value)
        return CallSpec(args=[encode_input(a) for a in args], kwargs={k: encode_input(v) for k, v in kwargs.items()})
    except Unencodable as e:
        raise ToolError(f"argument can't be encoded: {e}") from e


def _literal(node: ast.expr):
    if isinstance(node, ast.Starred):
        raise ToolError("*args are not supported")
    try:
        return ast.literal_eval(node)
    except (ValueError, SyntaxError, TypeError) as e:
        raise ToolError("arguments must be literals (numbers, strings, lists, dicts, tuples, None, booleans)") from e
