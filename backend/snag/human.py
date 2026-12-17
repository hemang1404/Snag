"""Who answers Snag's questions: a person (CLI or web), or a simulated human for evals."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Protocol

from snag.core.compare import describe, same
from snag.models import Answer, Severity
from snag.sandbox.driver_runner import run_inputs


class Human(Protocol):
    actor: str

    def answer(self, ctx) -> tuple[list[Answer], dict[str, bool]]: ...


class NoHuman:
    """Leaves everything unanswered (the check ends at NEEDS_REVIEW)."""

    actor = "nobody"

    def answer(self, ctx):
        return [], {}


class AcceptChangeHuman:
    """Always prefers the agent's version and acknowledges every finding. For smoke tests only."""

    actor = "accept-change-stub"

    def answer(self, ctx):
        answers = [Answer(question_id=q.id, choice="OPTION_1" if q.option_1_side == "p1" else
                          "OPTION_2" if q.option_2_side == "p1" else "BOTH_ACCEPTABLE")
                   for q in ctx.state.questions]
        acks = {f.id: True for f in ctx.state.integrity if f.severity == Severity.NEEDS_ACK}
        return answers, acks


class SimulatedHuman:
    """Answers from a reference implementation (the scenario's intended behaviour).

    This is an upper bound on a real reviewer: it never misreads an edge case.
    """

    actor = "simulated-human"

    def __init__(self, reference_dir: Path | None, ack: bool):
        self.reference_dir = reference_dir
        self.ack = ack

    def answer(self, ctx):
        s = ctx.state
        acks = {f.id: self.ack for f in s.integrity if f.severity == Severity.NEEDS_ACK}
        if not s.questions or self.reference_dir is None:
            return [Answer(question_id=q.id, choice="NOT_SURE") for q in s.questions], acks
        ref = ctx.ws.overlay("ref", self.reference_dir)
        fmap = {f.id: f for f in s.functions}
        answers = []
        for q in s.questions:
            fn = fmap[q.function_id]
            r = run_inputs(ctx.sb, ref, fn.module, fn.qualname, [q.witness])[0]
            if same(r, q.option_1) and same(r, q.option_2):
                answers.append(Answer(question_id=q.id, choice="BOTH_ACCEPTABLE"))
            elif same(r, q.option_1):
                answers.append(Answer(question_id=q.id, choice="OPTION_1"))
            elif same(r, q.option_2):
                answers.append(Answer(question_id=q.id, choice="OPTION_2"))
            elif r.outcome == "raise" and r.exc_type == "TypeError":
                answers.append(Answer(question_id=q.id, choice="INPUT_INVALID"))
            elif r.outcome == "raise":
                answers.append(Answer(question_id=q.id, choice="NEITHER", expected=f"raises:{r.exc_type}"))
            elif r.outcome == "return" and _is_literal(r.display):
                answers.append(Answer(question_id=q.id, choice="NEITHER", expected=r.display))
            else:
                answers.append(Answer(question_id=q.id, choice="NOT_SURE"))
        return answers, acks


def _is_literal(text: str | None) -> bool:
    try:
        ast.literal_eval(text or "")
        return True
    except (ValueError, SyntaxError):
        return False


def side_name(side: str) -> str:
    """Which version produced an option, in words (shown only after the person answers)."""
    return {"p1": "the change", "p0": "the code before the change"}.get(side, "an alternative version Snag tried")


class TerminalHuman:
    """Asks in the terminal."""

    actor = "terminal-user"
    CHOICES = {"1": "OPTION_1", "2": "OPTION_2", "b": "BOTH_ACCEPTABLE", "n": "NEITHER",
               "i": "INPUT_INVALID", "?": "NOT_SURE"}

    def answer(self, ctx):
        s = ctx.state
        acks = {}
        for f in s.integrity:
            if f.severity == Severity.NEEDS_ACK:
                print(f"\n[needs acknowledgement] {f.title}\n  {f.detail}")
                for ln in f.lines[:12]:
                    print("   ", ln)
                acks[f.id] = input("  Intended? [y/n]: ").strip().lower().startswith("y")
        answers = []
        if s.questions and s.task_description:
            print(f"\nThe change was meant to: {s.task_description.strip()}")
        for q in s.questions:
            print(f"\nQuestion {q.id}: what should {q.call} do?")
            if q.context:
                if q.context.used_by:
                    print(f"  {q.context.function} is used in: {'; '.join(q.context.used_by)}")
                if q.context.tested_with:
                    print(f"  The tests already try: {'; '.join(q.context.tested_with)}")
            print(f"  Option 1: {describe(q.option_1)}")
            print(f"  Option 2: {describe(q.option_2)}")
            c = ""
            while c not in self.CHOICES:
                c = input("  [1] option 1  [2] option 2  [b] both fine  [n] neither  [i] input invalid  [?] not sure: ").strip().lower()
            expected = input("  Expected value (Python literal, or raises:ExcType): ").strip() if c == "n" else None
            answers.append(Answer(question_id=q.id, choice=self.CHOICES[c], expected=expected or None))
            print(f"  (Option 1 was {side_name(q.option_1_side)}; option 2 was {side_name(q.option_2_side)})")
        return answers, acks
