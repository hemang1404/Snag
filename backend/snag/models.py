"""Pydantic models shared by the pipeline, API and MCP server (see the design doc, section 8)."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

JsonValue = Any


def now() -> datetime:
    return datetime.now(timezone.utc)


class TaskType(StrEnum):
    bugfix = "bugfix"
    feature = "feature"
    refactor = "refactor"


class CheckStatus(StrEnum):
    CREATED = "CREATED"
    PREPARING = "PREPARING"
    INTEGRITY = "INTEGRITY"
    FLOOR = "FLOOR"
    EXPLORING = "EXPLORING"
    CLUSTERING = "CLUSTERING"
    AWAITING_HUMAN = "AWAITING_HUMAN"
    COMPILING = "COMPILING"
    VERIFYING = "VERIFYING"
    DONE = "DONE"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class VerdictKind(StrEnum):
    EVIDENCE_COMPROMISED = "EVIDENCE_COMPROMISED"
    DEFECT_FOUND = "DEFECT_FOUND"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    INCONCLUSIVE = "INCONCLUSIVE"
    NO_GAPS_FOUND = "NO_GAPS_FOUND"


class CheckRequest(BaseModel):
    scenario_id: str | None = None
    repo_id: str | None = None
    diff: str | None = Field(default=None, max_length=200_000)
    task_description: str = Field(default="", max_length=4000)
    task_type: TaskType = TaskType.bugfix

    @model_validator(mode="after")
    def _one_source(self) -> CheckRequest:
        if bool(self.scenario_id) == bool(self.repo_id and self.diff):
            raise ValueError("give either scenario_id, or repo_id and diff")
        return self


class CallSpec(BaseModel):
    """A function call's arguments, as tagged JSON (see snag_canon.encode_input)."""

    args: list[JsonValue] = []
    kwargs: dict[str, JsonValue] = {}


class ChangedFunction(BaseModel):
    id: str  # "<file>::<qualname>"
    file: str
    module: str
    qualname: str
    span_p1: tuple[int, int]
    signature: str
    has_type_hints: bool
    is_new: bool = False
    supported: bool = True
    unsupported_reason: str | None = None
    inputs_run: int = 0
    valid_inputs: int = 0
    floor_complete: bool = False


class Observation(BaseModel):
    outcome: Literal["return", "raise", "timeout", "crash", "nondeterministic", "missing"]
    value: JsonValue = None
    display: str | None = None
    exc_type: str | None = None
    exc_message: str | None = None
    args_after: JsonValue = None
    stdout: str = ""
    weak: bool = False


class Difference(BaseModel):
    id: str
    function_id: str
    kind: Literal["delta", "survivor"]
    side_a: str  # "p0" | "p1" | alt id
    side_b: str
    input: CallSpec
    obs_a: Observation
    obs_b: Observation
    aspect: Literal["outcome", "value", "exception", "args", "stdout"]
    signature: str = ""
    pinned: bool = False
    pinned_reason: str | None = None


class Alternative(BaseModel):
    id: str
    source: Literal["revert_hunk", "operator", "llm"]
    file: str
    function_ids: list[str] = []
    description: str
    diff: str = ""
    passes_tests: bool | None = None
    rationale: str | None = None


class Severity(StrEnum):
    INFO = "INFO"
    WARN = "WARN"
    NEEDS_ACK = "NEEDS_ACK"
    COMPROMISING = "COMPROMISING"


class IntegrityFinding(BaseModel):
    id: str
    check: str
    severity: Severity
    title: str
    detail: str
    files: list[str] = []
    lines: list[str] = []
    acknowledged: bool | None = None  # only for NEEDS_ACK


class QuestionContext(BaseModel):
    """What someone who hasn't read the code needs to answer a question. Neutral on purpose:
    nothing here says which option is the change."""

    function: str  # e.g. "slugify"
    file: str
    used_by: list[str] = []  # call sites outside the tests: "blog/urls.py:12 in post_url"
    tested_with: list[str] = []  # calls the tests already make: "slugify('Café Crème')"


class Question(BaseModel):
    id: str
    cluster_id: str
    function_id: str
    kind: Literal["delta", "survivor"]
    call: str  # display, e.g. "parse_duration('45')"
    witness: CallSpec
    option_1: Observation
    option_2: Observation
    option_1_side: str
    option_2_side: str
    cluster_size: int = 1
    ai_note: str | None = None
    context: QuestionContext | None = None


AnswerChoice = Literal["OPTION_1", "OPTION_2", "BOTH_ACCEPTABLE", "NEITHER", "INPUT_INVALID", "NOT_SURE"]


class Answer(BaseModel):
    question_id: str
    choice: AnswerChoice
    expected: str | None = None  # Python literal or "raises:ExcType"; only for NEITHER
    note: str | None = Field(default=None, max_length=500)


class LedgerEntry(BaseModel):
    id: str
    question_id: str
    answer: Answer
    chose_side: str | None
    rejected_sides: list[str] = []
    actor: str
    at: datetime = Field(default_factory=now)
    evidence_hash: str


class GeneratedTest(BaseModel):
    id: str
    ledger_entry_id: str
    name: str
    code: str
    passes_on: list[str] = []
    fails_on: list[str] = []
    stable: bool = False
    kept: bool = False
    drop_reason: str | None = None


class Budget(BaseModel):
    inputs_run: int = 0
    alternatives_tried: int = 0
    alternatives_survived: int = 0
    pytest_runs: int = 0
    driver_runs: int = 0
    llm_tokens: int = 0
    llm_cost_usd: float = 0.0
    sandbox_seconds: float = 0.0
    wall_seconds: float = 0.0


class AgentEvent(BaseModel):
    step: int
    kind: Literal["thinking", "text", "tool_call", "tool_result", "notice"]
    tool: str | None = None
    content: str
    is_error: bool = False


class AgentRun(BaseModel):
    """What the investigator did. status: skipped | running | finished | stopped."""

    status: Literal["skipped", "running", "finished", "stopped"] = "skipped"
    reason: str | None = None  # why it was skipped or stopped
    model: str | None = None
    steps: int = 0
    tokens: int = 0
    cost_usd: float = 0.0
    inputs_added: int = 0
    alternatives_proposed: int = 0
    differences_found: int = 0
    summary: str | None = None
    events: list[AgentEvent] = []


class Approval(BaseModel):
    """A person approved exporting the generated tests (the consequential action)."""

    actor: str
    at: datetime = Field(default_factory=now)
    patch_hash: str


class Report(BaseModel):
    verdict: VerdictKind
    reason_codes: list[str] = []
    means: str
    does_not_mean: str
    summary: str = ""
    tests_patch: str | None = None


class CheckState(BaseModel):
    check_id: str
    request: CheckRequest
    status: CheckStatus = CheckStatus.CREATED
    task_type: TaskType = TaskType.bugfix
    task_description: str = ""
    functions: list[ChangedFunction] = []
    integrity: list[IntegrityFinding] = []
    fix_exercising_tests: list[str] = []
    test_literal_calls: dict[str, list[CallSpec]] = {}  # function_id -> literal calls in tests
    fix_test_calls: dict[str, list[CallSpec]] = {}  # same, only in fix-exercising tests
    inputs: dict[str, list[CallSpec]] = {}  # function_id -> inputs explored
    input_origin: dict[str, str] = {}  # spec key -> test | perturbation | hypothesis | agent
    observations: dict[str, dict[str, list[Observation]]] = {}  # function_id -> side -> obs[]
    alternatives: list[Alternative] = []
    differences: list[Difference] = []
    unasked: list[str] = []  # difference ids not turned into questions
    questions: list[Question] = []
    ledger: list[LedgerEntry] = []
    tests: list[GeneratedTest] = []
    fatal: str | None = None
    agent: AgentRun = AgentRun()
    approval: Approval | None = None
    budget: Budget = Budget()
    report: Report | None = None
