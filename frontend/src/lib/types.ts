// Mirrors the backend's Pydantic models (backend/snag/models.py) as the API projects them.

export type TaskType = "bugfix" | "feature" | "refactor";

export type CheckStatus =
  | "CREATED" | "PREPARING" | "INTEGRITY" | "FLOOR" | "EXPLORING" | "CLUSTERING"
  | "AWAITING_HUMAN" | "COMPILING" | "VERIFYING" | "DONE" | "FAILED" | "CANCELLED";

export type Verdict = "EVIDENCE_COMPROMISED" | "DEFECT_FOUND" | "NEEDS_REVIEW" | "INCONCLUSIVE" | "NO_GAPS_FOUND";

export type Severity = "INFO" | "WARN" | "NEEDS_ACK" | "COMPROMISING";

export type AnswerChoice = "OPTION_1" | "OPTION_2" | "BOTH_ACCEPTABLE" | "NEITHER" | "INPUT_INVALID" | "NOT_SURE";

export interface CheckRequest {
  scenario_id?: string | null;
  repo_id?: string | null;
  diff?: string | null;
  task_description?: string;
  task_type?: TaskType;
}

export interface Scenario {
  id: string;
  title: string;
  repo: string;
  task: string;
  task_type: TaskType;
  tags: string[];
  expected_verdict?: Verdict;
  has_recorded_agent_run: boolean;
}

export interface Observation {
  outcome: "return" | "raise" | "timeout" | "crash" | "nondeterministic" | "missing";
  value?: unknown;
  display?: string | null;
  exc_type?: string | null;
  exc_message?: string | null;
  args_after?: unknown;
  stdout?: string;
  weak?: boolean;
}

export interface ChangedFunction {
  id: string;
  file: string;
  qualname: string;
  signature: string;
  supported: boolean;
  unsupported_reason?: string | null;
  inputs_run: number;
  valid_inputs: number;
  floor_complete: boolean;
}

export interface IntegrityFinding {
  id: string;
  check: string;
  severity: Severity;
  title: string;
  detail: string;
  files: string[];
  lines: string[];
  acknowledged?: boolean | null;
}

export interface Alternative {
  id: string;
  source: "revert_hunk" | "operator" | "llm";
  file: string;
  description: string;
  diff: string;
  passes_tests?: boolean | null;
  rationale?: string | null;
}

/** What a reader new to the code needs to answer. Neutral: it never says which option is the change. */
export interface QuestionContext {
  function: string;
  file: string;
  used_by: string[];
  tested_with: string[];
}

export interface Question {
  id: string;
  function_id: string;
  kind: "delta" | "survivor";
  call: string;
  option_1: Observation;
  option_2: Observation;
  option_1_side?: string; // only after the question is answered
  option_2_side?: string;
  cluster_size: number;
  context?: QuestionContext | null;
}

export interface Answer {
  question_id: string;
  choice: AnswerChoice;
  expected?: string | null;
  note?: string | null;
}

export interface LedgerEntry {
  id: string;
  question_id: string;
  answer: Answer;
  chose_side?: string | null;
  rejected_sides: string[];
  actor: string;
  at: string;
}

export interface GeneratedTest {
  id: string;
  ledger_entry_id: string;
  name: string;
  code: string;
  passes_on: string[];
  fails_on: string[];
  stable: boolean;
  kept: boolean;
  drop_reason?: string | null;
}

export interface AgentEvent {
  step: number;
  kind: "thinking" | "text" | "tool_call" | "tool_result" | "notice";
  tool?: string | null;
  content: string;
  is_error: boolean;
}

export interface AgentRun {
  status: "skipped" | "running" | "finished" | "stopped";
  reason?: string | null;
  model?: string | null;
  steps: number;
  tokens: number;
  cost_usd: number;
  inputs_added: number;
  alternatives_proposed: number;
  differences_found: number;
  summary?: string | null;
  events: AgentEvent[];
}

export interface Budget {
  inputs_run: number;
  alternatives_tried: number;
  alternatives_survived: number;
  pytest_runs: number;
  driver_runs: number;
  llm_tokens: number;
  llm_cost_usd: number;
  sandbox_seconds: number;
  wall_seconds: number;
}

export interface Report {
  verdict: Verdict;
  reason_codes: string[];
  means: string;
  does_not_mean: string;
  summary: string;
  tests_patch?: string | null;
}

export interface Approval {
  actor: string;
  at: string;
  patch_hash: string;
}

export interface CheckState {
  check_id: string;
  status: CheckStatus;
  task_type: TaskType;
  task_description: string;
  functions: ChangedFunction[];
  integrity: IntegrityFinding[];
  fix_exercising_tests: string[];
  alternatives: Alternative[];
  differences: { id: string; function_id: string; kind: string; side_a: string; side_b: string }[];
  questions: Question[];
  ledger: LedgerEntry[];
  tests: GeneratedTest[];
  fatal?: string | null;
  agent: AgentRun;
  approval?: Approval | null;
  budget: Budget;
  report?: Report | null;
  inputs_per_function: Record<string, number>;
  open_acknowledgements: string[];
}

export interface CheckView {
  check_id: string;
  status: CheckStatus;
  live: boolean;
  request: CheckRequest;
  state: CheckState | null;
  last_event: number | null;
}

export interface SnagEvent {
  seq: number;
  type: string;
  data: Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
  at: string;
}

export interface Health {
  ok: boolean;
  public_mode: boolean;
  agent: string;
  sandbox: string;
}

export const TERMINAL: CheckStatus[] = ["DONE", "FAILED", "CANCELLED"];
