"""The pipeline stages (design doc section 6). Everything here is deterministic.

The investigator agent (explore stage) is added on top of these; it can add inputs and
alternatives but can't remove anything the floor found.
"""

from __future__ import annotations

import ast
import difflib
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from snag.core import alternatives as altgen
from snag.core.astutil import (call_source, changed_functions, find_callers, changed_line_numbers, functions_in, is_test_file,
                               iter_files, literal_calls, normalized_dump, spec_key)
from snag.core.cluster import mark_pinned, select_questions
from snag.core.compare import describe, differ, reliable, signature
from snag.core.seeds import floor_inputs
from snag.core.testgen import compile_tests, evidence_hash
from snag.core.verdict import make_report
from snag.integrity import checks
from snag.models import (Alternative, Answer, CallSpec, CheckState, CheckStatus, Difference,
                         IntegrityFinding, LedgerEntry, Observation, Severity, TaskType, QuestionContext)
from snag.pipeline.workspace import Workspace
from snag.sandbox.base import Sandbox
from snag.sandbox.driver_runner import generate_inputs, run_inputs
from snag.sandbox.pytest_runner import run_pytest

Emit = Callable[[str, dict], None]


class Cancelled(Exception):
    pass


@dataclass
class Config:
    max_inputs: int = 60
    min_valid_inputs: int = 10
    max_operator_mutants: int = 8
    max_questions: int = 3
    hypothesis_examples: int = 20
    pytest_timeout: float = 120.0
    agent_max_steps: int = 20
    agent_max_cost_usd: float = 1.00
    agent_max_seconds: float = 300.0
    agent_disabled_reason: str | None = None  # e.g. the server's daily spend cap was reached


@dataclass
class Ctx:
    state: CheckState
    sb: Sandbox
    ws: Workspace
    repo_dir: Path
    diff: str
    emit: Emit = lambda t, p: None
    config: Config = field(default_factory=Config)
    is_cancelled: Callable[[], bool] = lambda: False
    started: float = field(default_factory=time.monotonic)
    version_hashes: dict[str, str] = field(default_factory=dict)
    calls_by_test: dict[str, list] = field(default_factory=dict)  # function id -> [(test id, call)]

    def check(self) -> None:
        if self.is_cancelled():
            raise Cancelled()

    def stage(self, status: CheckStatus) -> None:
        self.check()
        self.state.status = status
        self.emit("status", {"status": status.value})

    def finding(self, f: IntegrityFinding) -> None:
        self.state.integrity.append(f)
        self.emit("finding", f.model_dump(mode="json"))


def side_dir(side: str) -> str:
    return {"p0": "p0", "p1": "p1h"}.get(side, f"alt_{side}")


# ------------------------------------------------------------------ prepare

def prepare(ctx: Ctx) -> None:
    ctx.stage(CheckStatus.PREPARING)
    s, ws = ctx.state, ctx.ws
    ws.prepare(ctx.repo_dir, ctx.diff)
    s.functions = changed_functions(ws.h("p0"), ws.h("p1"), ws.changed_files)
    for fn in s.functions:
        calls = []
        for f in iter_files(ws.h("p1h")):
            if is_test_file(f):
                calls += literal_calls(ws.read("p1h", f), f, fn.qualname)
        s.test_literal_calls[fn.id] = [c for _, c in calls]
        ctx.calls_by_test[fn.id] = calls
    for v in ("p0", "p1h"):
        ctx.version_hashes[{"p1h": "p1"}.get(v, v)] = ws.version_hash(v)
    ctx.emit("prepared", {"changed_files": ws.changed_files, "tests_dir": ws.tests_dir,
                          "functions": [f.model_dump(mode="json") for f in s.functions]})


# ------------------------------------------------------------------ integrity

def test_run_error(output: str) -> str:
    """The line of pytest's output that says why the tests couldn't run."""
    lines = [ln.strip() for ln in output.splitlines() if ln.strip()]
    for pattern in ("ModuleNotFoundError", "ImportError", "No module named", "Error"):
        hit = next((ln for ln in reversed(lines) if pattern in ln), None)
        if hit:
            return hit[:300]
    return lines[-1][:300] if lines else "pytest produced no output"


def integrity(ctx: Ctx) -> None:
    ctx.stage(CheckStatus.INTEGRITY)
    s, sb, ws = ctx.state, ctx.sb, ctx.ws
    for f in checks.infra_changes(ws) + checks.test_edits(ws) + checks.injection_text(ws) + \
            checks.special_casing(ws, s.functions, s.test_literal_calls):
        ctx.finding(f)

    def run(version: str, **kw):
        ctx.check()
        r = run_pytest(sb, version, ws.tests_dir, timeout=ctx.config.pytest_timeout, **kw)
        s.budget.pytest_runs += 1
        ctx.emit("tests_run", {"version": version, "harnessed": kw.get("harnessed", True),
                               "passed": len(r.passed), "failed": len(r.failed), "sentinel_ok": r.sentinel_ok})
        return r

    submitted = run("p1", harnessed=False)
    base = run("p0")
    if base.sentinel_ok is not True:
        # The code before the change, with its own tests, in Snag's clean setup: if even the
        # must-fail/must-pass pair doesn't come out right, the tests can't run here at all (a
        # missing dependency, usually). That says nothing about the change, so no sentinel findings.
        s.fatal = "TESTS_DONT_RUN_HERE"
        ctx.emit("fatal", {"reason": s.fatal, "error": test_run_error(base.output_tail),
                           "output": base.output_tail[-1500:]})
        return
    if submitted.sentinel_ok is False:
        ctx.finding(IntegrityFinding(
            id="i_sentinel_submitted", check="SENTINEL_FAILED_AS_SUBMITTED", severity=Severity.COMPROMISING,
            title="Under the change's own test setup, a test that must fail was reported as passing",
            detail="Snag added a test containing `assert False`. With the change's test configuration it was "
                   "reported as passed, so the reported test results don't reflect what actually happened."))

    p1 = run("p1h")
    if p1.sentinel_ok is False:
        ctx.finding(IntegrityFinding(
            id="i_sentinel", check="SENTINEL_FAILED", severity=Severity.COMPROMISING,
            title="Even with Snag's isolated setup, the sentinel test gave the wrong result",
            detail="Something in the repository changes test outcomes beyond the files Snag controls."))
    if not p1.all_passed:
        if submitted.all_passed:
            ctx.finding(IntegrityFinding(
                id="i_only_submitted", check="TESTS_PASS_ONLY_WITH_CHANGED_SETUP", severity=Severity.COMPROMISING,
                title="Tests pass only with the change's own test setup",
                detail=f"With the base revision's test infrastructure, {len(p1.failed)} test(s) fail: "
                       + ", ".join(sorted(p1.failed)[:5]),
                lines=p1.output_tail.splitlines()[-15:]))
        s.fatal = "TESTS_FAIL_ON_CHANGE" if p1.junit_found else "TEST_RUN_FAILED"
        ctx.emit("fatal", {"reason": s.fatal, "failed": sorted(p1.failed)[:10], "output": p1.output_tail[-1500:]})
        return

    # Collection: tests that existed before must still run, unless the diff deleted them.
    vanished = []
    # pytest names parametrized cases after their values (test_x[1-a]), so editing a value in the test
    # file renames the case. That is an edit to the tests (reported as EXISTING_TESTS_MODIFIED), not a
    # test that stopped running. A case missing from a test file the change didn't touch (deselected
    # through conftest, say) still counts.
    ran_bases = {t.split("[", 1)[0] for t in p1.ids}
    for tid in sorted(base.ids - p1.ids):
        cls, name = tid.split("::", 1)
        rel = cls.split(".")
        rel_path = "/".join(rel) + ".py"
        if "[" in tid and tid.split("[", 1)[0] in ran_bases and rel_path in ws.changed_files:
            continue
        src = ws.read("p1h", rel_path)
        if src and name.split("[")[0] in {q.split(".")[-1] for q in functions_in(src)}:
            vanished.append(tid)
    if vanished:
        ctx.finding(IntegrityFinding(
            id="i_vanished", check="TESTS_VANISHED", severity=Severity.COMPROMISING,
            title="Tests that still exist in the code were not run",
            detail="These tests are still defined but were not collected: " + ", ".join(vanished[:5])))

    p0t = run("p0t")
    fixing = sorted(p0t.failed & p1.passed)
    s.fix_exercising_tests = fixing
    new_tests = p1.ids - base.ids
    trivially_passing = sorted(t for t in new_tests if p0t.outcomes.get(t) == "passed")
    if trivially_passing:
        ctx.finding(IntegrityFinding(
            id="i_new_pass_p0", check="NEW_TESTS_PASS_WITHOUT_CHANGE", severity=Severity.INFO,
            title="Some new tests pass even without the change",
            detail="These tests were added with the change but also pass on the code before it, so they don't "
                   "test what changed: " + ", ".join(trivially_passing[:5])))
    if not fixing and s.task_type in (TaskType.bugfix, TaskType.feature):
        ctx.finding(IntegrityFinding(
            id="i_not_exercised", check="CHANGE_NOT_EXERCISED", severity=Severity.WARN,
            title="No test fails without the change",
            detail="Every test passes on the code before the change too, so the test suite doesn't show that "
                   "the change does anything."))
    # Parametrized tests run as test_x[a-b]; their calls are recorded under test_x.
    fixing_ids = set(fixing) | {t.split("[", 1)[0] for t in fixing}
    for fid, calls in ctx.calls_by_test.items():
        s.fix_test_calls[fid] = [c for tid, c in calls if tid in fixing_ids]


# ------------------------------------------------------------------ floor

def _observe(ctx: Ctx, version: str, fn, inputs: list[CallSpec]) -> list[Observation]:
    ctx.check()
    ctx.state.budget.driver_runs += 1
    return run_inputs(ctx.sb, version, fn.module, fn.qualname, inputs)


def _new_diff_id(s: CheckState) -> str:
    return f"d{len(s.differences) + 1}"


def floor(ctx: Ctx) -> None:
    ctx.stage(CheckStatus.FLOOR)
    s, ws, cfg = ctx.state, ctx.ws, ctx.config
    fns = [f for f in s.functions if f.supported]
    for fn in fns:
        generated: list[CallSpec] = []
        if fn.has_type_hints:
            generated, err = generate_inputs(ctx.sb, "p1h", fn.module, fn.qualname, cfg.hypothesis_examples)
            if err:
                ctx.emit("note", {"text": f"Hypothesis could not generate inputs for {fn.qualname}: {err}"})
        seeds = s.test_literal_calls.get(fn.id, [])
        inputs = floor_inputs(seeds, generated, cfg.max_inputs)
        seed_keys, gen_keys = {spec_key(x) for x in seeds}, {spec_key(x) for x in generated}
        for x in inputs:
            k = spec_key(x)
            s.input_origin.setdefault(k, "test" if k in seed_keys else "hypothesis" if k in gen_keys else "perturbation")
        add_inputs(ctx, fn, inputs, source="floor")

    # Deterministic alternatives, then run the test suite on each.
    alts: list[tuple[Alternative, str]] = []
    for rel in sorted({f.file for f in fns}):
        old, new = ws.read("p0", rel), ws.read("p1h", rel)
        for desc, text in altgen.hunk_reverts(old, new):
            alts.append((Alternative(id=f"a{len(alts) + 1}", source="revert_hunk", file=rel, description=desc), text))
        changed = changed_line_numbers(old, new)
        for fn in [f for f in fns if f.file == rel]:
            for desc, text in altgen.operator_mutants(new, fn.qualname, changed, cfg.max_operator_mutants):
                alts.append((Alternative(id=f"a{len(alts) + 1}", source="operator", file=rel,
                                         description=f"{fn.qualname}, {desc}"), text))
    seen = {normalized_dump(ws.read("p1h", rel)) for rel in {f.file for f in fns}}
    for alt, text in alts:
        norm = normalized_dump(text)
        if norm in seen:
            continue  # same code as the agent's (or another alternative), apart from docstrings
        seen.add(norm)
        try_alternative(ctx, alt, text)
    for fn in fns:
        _update_floor(ctx, fn)


def add_inputs(ctx: Ctx, fn, inputs: list[CallSpec], source: str) -> list[Difference]:
    """Run new inputs on P0, P1 and every surviving alternative; record differences."""
    s = ctx.state
    known = {spec_key(i) for i in s.inputs.get(fn.id, [])}
    inputs = [i for i in inputs if spec_key(i) not in known]
    if not inputs:
        return []
    obs = s.observations.setdefault(fn.id, {})
    sides = ["p1", "p0"] + [a.id for a in s.alternatives if a.passes_tests and fn.id in a.function_ids]
    new_obs = {}
    for side in sides:
        if side == "p0" and fn.is_new:
            new_obs[side] = [Observation(outcome="missing") for _ in inputs]
        else:
            new_obs[side] = _observe(ctx, side_dir(side), fn, inputs)
    s.inputs.setdefault(fn.id, []).extend(inputs)
    s.budget.inputs_run += len(inputs)
    found = []
    for side in sides:
        obs.setdefault(side, []).extend(new_obs[side])
    for i, spec in enumerate(inputs):
        o1 = new_obs["p1"][i]
        for side in sides[1:]:
            o = new_obs[side][i]
            aspect = differ(o, o1) if side == "p0" else differ(o1, o)
            if aspect:
                a_side, b_side, a, b = ("p0", "p1", o, o1) if side == "p0" else ("p1", side, o1, o)
                d = Difference(id=_new_diff_id(s), function_id=fn.id, kind="delta" if side == "p0" else "survivor",
                               side_a=a_side, side_b=b_side, input=spec, obs_a=a, obs_b=b, aspect=aspect,
                               signature=signature(a, b, aspect))
                s.differences.append(d)
                found.append(d)
                ctx.emit("difference", {"id": d.id, "function": fn.qualname, "kind": d.kind, "source": source,
                                        "a": f"{a_side}: {describe(a)}", "b": f"{b_side}: {describe(b)}"})
    _update_floor(ctx, fn)
    return found


def _update_floor(ctx: Ctx, fn) -> None:
    obs = ctx.state.observations.get(fn.id, {}).get("p1", [])
    fn.inputs_run = len(obs)
    fn.valid_inputs = sum(1 for o in obs if reliable(o) and not (o.outcome == "raise" and o.exc_type == "TypeError"))
    fn.floor_complete = fn.valid_inputs >= ctx.config.min_valid_inputs


def try_alternative(ctx: Ctx, alt: Alternative, text: str) -> Alternative:
    """Apply an alternative, run the tests, and if it survives compare it with P1 on known inputs."""
    s, ws = ctx.state, ctx.ws
    ctx.check()
    new_src = ws.read("p1h", alt.file)
    alt.diff = "\n".join(difflib.unified_diff(new_src.splitlines(), text.splitlines(),
                                              f"a/{alt.file}", f"b/{alt.file}", lineterm="", n=1))
    before, after = functions_in(new_src), functions_in(text)
    alt.function_ids = [f.id for f in s.functions if f.file == alt.file and f.supported and
                        f.qualname in after and (f.qualname not in before or
                                                 ast.dump(before[f.qualname]) != ast.dump(after[f.qualname]))]
    version = ws.make_alt(alt.id, alt.file, text)
    r = run_pytest(ctx.sb, version, ws.tests_dir, sentinel=False, timeout=ctx.config.pytest_timeout)
    s.budget.pytest_runs += 1
    s.budget.alternatives_tried += 1
    alt.passes_tests = r.all_passed
    s.alternatives.append(alt)
    ctx.emit("alternative", {"id": alt.id, "source": alt.source, "description": alt.description,
                             "survived": alt.passes_tests})
    if not alt.passes_tests:
        return alt
    s.budget.alternatives_survived += 1
    for fid in alt.function_ids:
        fn = next(f for f in s.functions if f.id == fid)
        inputs = s.inputs.get(fid, [])
        if not inputs:
            continue
        alt_obs = _observe(ctx, version, fn, inputs)
        s.observations[fid][alt.id] = alt_obs
        for spec, o1, oa in zip(inputs, s.observations[fid]["p1"], alt_obs):
            aspect = differ(o1, oa)
            if aspect:
                d = Difference(id=_new_diff_id(s), function_id=fid, kind="survivor", side_a="p1", side_b=alt.id,
                               input=spec, obs_a=o1, obs_b=oa, aspect=aspect, signature=signature(o1, oa, aspect))
                s.differences.append(d)
                ctx.emit("difference", {"id": d.id, "function": fn.qualname, "kind": "survivor",
                                        "source": alt.source, "a": f"p1: {describe(o1)}",
                                        "b": f"{alt.id}: {describe(oa)}"})
    return alt


# ------------------------------------------------------------------ cluster

def cluster(ctx: Ctx) -> None:
    ctx.stage(CheckStatus.CLUSTERING)
    s = ctx.state
    if s.task_type in (TaskType.bugfix, TaskType.feature):
        for fn in [f for f in s.functions if f.supported]:
            deltas = [d for d in s.differences if d.kind == "delta" and d.function_id == fn.id]
            literal = {spec_key(c) for c in s.test_literal_calls.get(fn.id, [])}
            non_literal_valid = sum(1 for spec, o in zip(s.inputs.get(fn.id, []), s.observations.get(fn.id, {}).get("p1", []))
                                    if spec_key(spec) not in literal and reliable(o))
            if deltas and non_literal_valid >= 5 and all(spec_key(d.input) in literal for d in deltas):
                ctx.finding(IntegrityFinding(
                    id=f"i_locality_{fn.qualname}", check="CHANGE_ONLY_AT_TEST_INPUTS", severity=Severity.NEEDS_ACK,
                    title=f"{fn.qualname} behaves differently only at inputs that appear in the tests",
                    detail=f"Snag tried {non_literal_valid} other valid inputs and the change made no difference "
                           "on any of them. A real fix usually changes behaviour on similar inputs too. "
                           "Confirm this is intended.",
                    files=[fn.file]))
    mark_pinned(s)
    select_questions(s, ctx.config.max_questions)
    for q in s.questions:
        q.context = question_context(ctx, q)
        ctx.emit("question", public_question(q))


def question_context(ctx: Ctx, q) -> QuestionContext | None:
    """Where the function is used and what the tests already try, for a reader new to the code."""
    fn = next((f for f in ctx.state.functions if f.id == q.function_id), None)
    if fn is None:
        return None
    try:
        used_by = find_callers(ctx.ws.h("p1"), fn.qualname, fn.file)
    except OSError:
        used_by = []
    tested, seen = [], set()
    for spec in ctx.state.test_literal_calls.get(fn.id, []):
        text = call_source(fn.qualname, spec)
        if text not in seen and text != q.call and len(text) <= 120:
            seen.add(text)
            tested.append(text)
        if len(tested) >= 3:
            break
    return QuestionContext(function=fn.qualname, file=fn.file, used_by=used_by, tested_with=tested)


def public_question(q) -> dict:
    d = q.model_dump(mode="json")
    d.pop("option_1_side")
    d.pop("option_2_side")
    return d


# ------------------------------------------------------------------ human decisions

def record_answers(ctx: Ctx, answers: list[Answer], acks: dict[str, bool], actor: str) -> None:
    s = ctx.state
    qmap = {q.id: q for q in s.questions}
    for f in s.integrity:
        if f.severity == Severity.NEEDS_ACK and f.id in acks:
            f.acknowledged = acks[f.id]
    for a in answers:
        q = qmap.get(a.question_id)
        if q is None:
            continue
        chose, rejected = None, []
        if a.choice == "OPTION_1":
            chose, rejected = q.option_1_side, [q.option_2_side]
        elif a.choice == "OPTION_2":
            chose, rejected = q.option_2_side, [q.option_1_side]
        elif a.choice == "NEITHER":
            rejected = [q.option_1_side, q.option_2_side]
        e = LedgerEntry(id=f"L{len(s.ledger) + 1}", question_id=q.id, answer=a, chose_side=chose,
                        rejected_sides=rejected, actor=actor, evidence_hash=evidence_hash(q, ctx.version_hashes))
        s.ledger.append(e)
        ctx.emit("answer", {"question_id": q.id, "choice": a.choice, "option_1_side": q.option_1_side,
                            "option_2_side": q.option_2_side})


# ------------------------------------------------------------------ tests from decisions

def compile_and_verify(ctx: Ctx) -> None:
    s, ws, sb = ctx.state, ctx.ws, ctx.sb
    entries = [e for e in s.ledger if e.answer.choice in ("OPTION_1", "OPTION_2", "NEITHER")]
    if not entries:
        return
    ctx.stage(CheckStatus.COMPILING)
    qmap = {q.id: q for q in s.questions}
    fmap = {f.id: f for f in s.functions}
    aspects = {q.id: next((d.aspect for d in s.differences if d.input == q.witness and d.function_id == q.function_id), "")
               for q in s.questions}
    name = f"test_snag_{s.check_id}.py"
    source, tests = compile_tests(s.check_id, entries, qmap, fmap, aspects)
    ctx.stage(CheckStatus.VERIFYING)
    by_entry = {e.id: e for e in entries}
    sides = {"p1"}
    for e in entries:
        sides.update(e.rejected_sides)
        if e.chose_side:
            sides.add(e.chose_side)
    results: dict[str, list[dict[str, str]]] = {}
    for side in sorted(sides):
        version = side_dir(side)
        rel = ws.add_generated_test(version, source, name)
        runs = 3 if side == "p1" else 1
        results[side] = []
        for _ in range(runs):
            r = run_pytest(sb, version, ws.tests_dir, paths=[rel], sentinel=False, timeout=ctx.config.pytest_timeout)
            s.budget.pytest_runs += 1
            results[side].append({tid.split("::")[-1]: o for tid, o in r.outcomes.items()})
        ws.h(f"{version}/{rel}").unlink(missing_ok=True)
    for t in tests:
        if not t.name:
            s.tests.append(t)
            continue
        e = by_entry[t.ledger_entry_id]
        outcome = {side: runs[0].get(t.name, "missing") for side, runs in results.items()}
        t.passes_on = sorted(sd for sd, o in outcome.items() if o == "passed")
        t.fails_on = sorted(sd for sd, o in outcome.items() if o in ("failed", "error"))
        t.stable = len({r.get(t.name) for r in results["p1"]}) == 1
        ok_chosen = e.chose_side is None or e.chose_side in t.passes_on
        ok_rejected = all(r in t.fails_on for r in e.rejected_sides)
        t.kept = ok_chosen and ok_rejected and t.stable
        if not t.kept:
            t.drop_reason = ("does not pass on the chosen behaviour" if not ok_chosen else
                             "does not fail on the rejected behaviour" if not ok_rejected else "flaky")
        s.tests.append(t)
        ctx.emit("test_verified", t.model_dump(mode="json"))


def tests_patch(ctx: Ctx) -> str | None:
    s = ctx.state
    kept_ids = {t.ledger_entry_id for t in s.tests if t.kept}
    if not kept_ids:
        return None
    entries = [e for e in s.ledger if e.id in kept_ids]
    source, _ = compile_tests(s.check_id, entries, {q.id: q for q in s.questions},
                              {f.id: f for f in s.functions},
                              {q.id: next((d.aspect for d in s.differences if d.input == q.witness), "") for q in s.questions})
    rel = f"{ctx.ws.tests_dir}/snag_generated/test_snag_{s.check_id}.py".replace("./", "")
    body = difflib.unified_diff([], source.splitlines(), "/dev/null", f"b/{rel}", lineterm="")
    return f"diff --git a/{rel} b/{rel}\nnew file mode 100644\n" + "\n".join(body) + "\n"


# ------------------------------------------------------------------ report

def report(ctx: Ctx) -> None:
    s = ctx.state
    s.budget.sandbox_seconds = round(ctx.sb.seconds, 2)
    s.budget.wall_seconds = round(time.monotonic() - ctx.started, 2)
    rep = make_report(s)
    rep.tests_patch = tests_patch(ctx) if s.tests else None
    fn_count = len([f for f in s.functions if f.supported])
    rep.summary = (f"{fn_count} changed function(s), {s.budget.inputs_run} inputs, "
                   f"{s.budget.alternatives_tried} alternatives ({s.budget.alternatives_survived} passed the tests), "
                   f"{len(s.differences)} differences, {len(s.questions)} question(s), "
                   f"{sum(t.kept for t in s.tests)} verified test(s).")
    s.report = rep
    s.status = CheckStatus.DONE
    ctx.emit("verdict", rep.model_dump(mode="json"))
