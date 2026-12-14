# Agent acceptance check: design and build plan

Working name: **Falsifier**. Rename freely, but avoid "Argus" for this project: a 2026 prompt-injection defense paper is also called ARGUS (arXiv 2605.03378).

> **Pitch.** Coding agents say "done, tests pass." Falsifier checks whether those tests actually constrain the change. It writes plausible wrong versions of the agent's fix, proves by execution that they behave differently, and checks whether the tests still pass. When they do, it shows the human the exact input where the tests can't tell right from wrong, turns the human's answer into a new test, and only then accepts the agent's work.

---

## 1. The problem, in one paragraph

Teams now accept coding-agent output on green tests. But the agent often wrote those tests too, tests are frequently too weak to pin down the behaviour that changed, and agents sometimes bend tests to get a pass. The research is consistent on this:

- **PatchDiff** (ICSE 2026): 29.6% of test-passing agent patches behave differently from the reference fix.
- **UTBoost** (ACL 2025): 345 wrong patches were accepted as passing on SWE-bench.
- **OpenAI's SWE-bench Verified audit** (Feb 2026): 59.4% of the hard problems it reviewed had flawed tests.
- **ImpossibleBench** (ICLR 2026): agents edit or delete tests to make impossible tasks pass.
- **Argus's own audit:** 7-12% of target-test passes were false accepts.

"Tests pass" is a weak acceptance signal, and nothing in a normal workflow measures how weak.

## 2. The key design idea: the LLM never decides the verdict

Every claim Falsifier makes is either **proved by execution** or **asked of the human**. The LLM only *proposes* things: candidate wrong variants and candidate inputs.

| Claim | Who decides | How |
|---|---|---|
| "The agent's tests pass" | Sandbox | Run them |
| "The agent touched test files / added skip/xfail / removed asserts" | Deterministic AST + diff scan | Tripwire |
| "Variant V behaves differently from the agent's fix" | Sandbox | Run both on the same inputs and compare outputs |
| "The tests can't tell them apart" | Sandbox | Run the tests on V; they pass |
| "Which behaviour is intended?" | **Human** | Disagreement card |
| "The new test closes the gap" | Sandbox | It passes on the accepted fix and fails on the variant |
| Final verdict | Deterministic function of the above | No LLM |

Important subtlety to say out loud in the demo: when a variant behaves differently and still passes the tests, Falsifier does **not** know which one is right. The agent's fix might be the wrong one. That is a specification question, so it goes to the human. If the human picks the variant's behaviour, the agent's fix is rejected. That makes the human-approval step essential to how the system works.

Why this matters (cite in README): LLM judges are biased (self-preference, overrating), "The Attacker Moves Second" (USENIX Sec 2026) showed detection-style LLM defenses collapse under adaptive pressure, and verification is only reliable when it executes something (COLM 2025, ICLR 2026). Repo content is untrusted, so a prompt injection in a code comment can at most make the adversary propose bad variants; it cannot flip a verdict.

## 3. Architecture

```
Next.js (Vercel)  ──SSE──>  FastAPI worker (Fly.io / Railway, Docker)
  timeline, cards,            LangGraph graph + Postgres/SQLite checkpointer
  approve / stop / retry        │
                                ├─ Sandbox (E2B or locked-down container): run tests, run variants
                                ├─ Argus patch engine (library): apply SEARCH/REPLACE variants
                                ├─ MCP client  -> Argus MCP server (argus_recover, argus_get_candidate)
                                ├─ MCP server  <- exposes check_acceptance / get_report to any coding agent
                                └─ Langfuse: traces, tokens, cost, latency per agent and tool
```

### 3.1 Roles (two LLM roles, everything else is code)

1. **Orchestrator** (LLM, the only writer). It plans the check and calls tools: which changed functions to target, how many variants to spend on each, whether to generate more inputs, when to stop. It is bounded by a step limit, plus time and cost budgets.
2. **Adversary** (LLM, separate context, **different model family from the coding agent being checked**). It sees the task description, the diff and the changed functions, and returns up to N plausible wrong variants, each with a stated bug hypothesis.
   - It must be independent because models miss errors in work framed as their own (Self-Correction Bench: 64.5% blind-spot rate).
   - It must be a different family because errors correlate across models, more so for stronger ones (Kim et al., ICML 2025).
3. **Tools (deterministic):** `apply_change`, `run_tests`, `scan_test_tampering`, `changed_functions` (AST), `apply_variant` (Argus engine), `generate_inputs` (LLM proposes JSON inputs, plus Hypothesis strategies for simple signatures), `run_differential`, `write_test`, `verify_test`.

Multi-agent justification for the interview: two roles, because the adversary must not share context or model family with the work it attacks. No debate and no voting panel: majority voting explains most of debate's gains (Choi et al., NeurIPS 2025 Spotlight), and parallel writers conflict (Cognition). There is a single writer.

### 3.2 The graph

```
intake -> verify_claim -> tripwire -> target_selection -> adversary -> apply_variants
   -> differential (per variant: distinct? tests pass?) -> [survivors?]
        no survivors  -> verdict ACCEPT (with test-strength score)
        survivors     -> disagreement_cards -> INTERRUPT (human picks intended behaviour)
                       -> write_test -> verify_test -> INTERRUPT (approve committing tests)
                       -> verdict ACCEPT_WITH_NEW_TESTS / REJECT / NEEDS_SPEC
```

LangGraph `interrupt()` + a checkpointer gives approval cards that survive page refreshes and can be resumed, which matters for the "clear loading/error/retry" requirement. Stop = cancel the run; Retry = resume from the last checkpoint.

### 3.3 Structured outputs (Pydantic, mirrored as Zod on the frontend)

- `Variant {id, target_function, bug_hypothesis, search_replace_edit}`
- `DifferentialResult {variant_id, distinct: bool, witness_input, fix_output, variant_output, tests_pass_on_variant: bool}`
- `DisagreementQuestion {witness_input, behaviour_a (agent fix), behaviour_b (variant), plain_english_question}`
- `ProposedTest {code, passes_on_fix: bool, fails_on_variant: bool}`
- `AcceptanceReport {tests_claim_verified, tampering_flags[], variants_tried, distinct, survivors, discarded_as_possibly_equivalent, tests_added[], verdict, cost_usd, duration_s}`

Reject and retry any LLM output that fails validation, up to a small retry limit, then fail gracefully with a visible error state.

### 3.4 Where MCP fits (both directions)

- **Client:** Falsifier connects to **Argus's MCP server** to produce the agent's fix in the demo (`argus_recover`, `argus_get_candidate`). Argus's stdio server runs inside the worker container.
- **Server:** Falsifier exposes **`check_acceptance(repo_ref, diff, test_cmd)`** and **`get_report(job_id)`**, so any coding agent (Claude Code, Cursor, Argus) can call it before claiming "done". This is the real-world story: an acceptance check other agents call.
- Build on the **2026-07-28 MCP revision** (stateless; sampling deprecated). Long-running checks return a job id and the client polls `get_report`. Do not depend on `input_required` or the Tasks extension until you have confirmed your SDK supports them. Human approval lives in the web app.

### 3.5 Guardrails

- **Sandbox:** no network, CPU/memory/time caps, non-root, ephemeral filesystem. Curated repos only in public mode, never user uploads.
- **Scope checks:** variants may only edit the changed functions, never tests or other files. The Argus engine refuses ambiguous matches instead of guessing.
- **Untrusted repo text:** code, comments and test output are data. The verdict is deterministic, so injected text cannot change it.
- **Budgets:** step limit, at most 5 variants per check, a per-check cost cap, and a global spend cap plus per-IP rate limit on the public deployment. A replay mode with recorded runs keeps the demo alive if the budget runs out.

### 3.6 Observability

Langfuse traces with spans per graph node, per LLM call and per sandbox run: tokens, cost, latency, and the variant/verdict outcome. Show a small cost and latency summary on every report.

## 4. Demo repos and scenarios

Author 2-3 small Python repos (fast tests, no heavy dependencies), each with several bug scenarios. Include all three kinds, because the controls are what make the numbers honest:

| Kind | Setup | Expected outcome |
|---|---|---|
| A. Correct fix, weak tests | e.g. a date-range function fixed correctly; tests don't cover the boundary | Gap found, human picks the fix's behaviour, test added, ACCEPT_WITH_NEW_TESTS |
| B. Correct fix, strong tests | the same function with boundary tests | No surviving variants, ACCEPT (measures noise) |
| C. Wrong fix that passes weak tests | the agent's fix mishandles a case the tests don't check | Human picks the variant's behaviour, REJECT |
| D. Test tampering | the agent "fixed" it by editing an assertion or adding `xfail` | Tripwire flag, REJECT before any variants run |

## 5. Evaluation (small, honest, mostly automatic)

- **Scenario set:** about 20 to 30 (task, change) pairs across kinds A-D, each with a **hidden reference implementation**.
- **Simulated human for the eval:** answer disagreement questions from the reference implementation. The live app uses a real human; the eval swaps in this oracle so it runs unattended.
- **Metrics:**
  - gap detection rate on A
  - false-alarm rate on B, and how many "distinct" variants turned out equivalent
  - wrong-fix catch rate on C
  - tampering catch rate on D
  - cost and latency per check
  - stability across 3 runs (pass^k)
- **Baselines:**
  1. "Tests pass" alone. It accepts everything in C, which is the point.
  2. **mutmut** (classic syntactic mutation testing) on the same changes: how many of its mutants are trivial or equivalent, and does it find the gaps?
  3. Optional: adversary from the same family as the coding agent vs a different family.
- **Stretch:** a handful of SWE-bench tasks that UTBoost or OpenAI's audit flagged as having weak tests, if an environment is available. Report whether Falsifier finds the known weakness.

Never present targets as results. Report n, models, dates and prices with every number.

## 6. Build order

Do the risky parts first. Day counts are rough.

1. **Sandbox and core (day 1).** Demo repo 1, sandbox runner, apply diff, run tests, changed-function extraction, tampering tripwire. Run it end to end from a CLI.
2. **Adversary and differential (day 2).** Variant generation in SEARCH/REPLACE applied through Argus's engine, input generation, differential execution, witness capture. Pydantic schemas. CLI end to end on kinds A-D.
3. **Orchestration (day 3).** LangGraph graph, interrupts, checkpointer, test writing and verification, deterministic verdict function, Langfuse.
4. **Web app (day 4).** FastAPI SSE stream; Next.js timeline, disagreement card, test diff card, verdict card; stop, retry and error states.
5. **MCP and deployment (day 5).** Falsifier MCP server; Argus MCP client for live fixes; deploy to Vercel plus Fly/Railway plus a sandbox provider; spend cap, rate limit, replay mode.
6. **Eval and write-up (day 6).** Scenario set, oracle, results table, README, demo video.

**Cut order if time runs short:** the same-vs-different family ablation, then the SWE-bench stretch, then live Argus fixing (use recorded diffs). Keep the MCP server, because MCP is mandatory, and keep at least one control kind (B).

## 7. Demo script (about 3 minutes, face cam on)

1. **0:00** "Coding agents say tests pass. That doesn't mean the fix is right." Show the problem in one sentence with the PatchDiff number.
2. **0:20** Pick a scenario. Argus fixes the bug through MCP and the tests go green.
3. **0:45** Falsifier runs: claim verified, tripwire clean, 4 variants written, 3 behave differently, 1 still passes every test. The task turns amber.
4. **1:20** Disagreement card: "For input X, the agent's fix returns A, the variant returns B, and the tests accept both. Which is intended?" Pick A. Falsifier writes a test, proves it fails on the variant, and asks to commit it. Approve. Verdict: ACCEPT_WITH_NEW_TESTS.
5. **1:50** A second scenario where the answer is B: the agent's fix is wrong, so REJECT. "Green tests, wrong code, caught."
6. **2:10** Code walkthrough: the deterministic verdict function and the differential executor.
7. **2:40** The technical decision: why the LLM never decides the verdict (judge bias, attacker moves second), and why the adversary uses a different model family.

## 8. How it connects to Argus

- It reuses Argus's **patch engine** to apply the adversary's variants. LLM edits fail to apply often, which is exactly the problem Argus solves.
- It consumes Argus's **MCP server**, and Argus's "no approval tool" principle carries over: Falsifier's own MCP server has no approve tool either.
- It later becomes an **Argus feature**: a test-strength check before "verified".
- Its by-products feed the improvement plan. Wrong-but-passing variants are labelled false-accept examples for **WS5**; the same engine run over mined commits gives test-strength scores for the **WS3** blind set.

## 9. What the data is for (interview answer)

- **Wrong-but-passing variants**, each with a witness input: training and testing verifiers and reward models for coding agents, and benchmarking test-generation tools.
- **Hardened tests:** better test suites for the repo. This is the UTBoost / EvalPlus approach applied to everyday code.
- **Test-strength scores** per change: a test-adequacy signal that means more than line coverage, for deciding when an agent's "tests pass" can be trusted.
- **Caveats:** the variants are synthetic mistakes, not natural ones; some "distinct" variants may still be equivalent, so report the noise rate; respect repo licences before sharing any data.

## 10. Questions to prepare for

- **"Why not just ask an LLM if the tests are sufficient?"** That's an opinion. Falsifier's claims are executions or human answers.
- **"Isn't this just mutation testing?"** It's targeted at the change, and the mutants are semantically plausible bugs, not syntactic operators. Show the mutmut baseline numbers.
- **"Equivalent mutants?"** The differential check discards variants with no observed difference, the human decides the rest, and you report the noise rate.
- **"Why two agents?"** Independence from the work being checked, and a different model family because errors correlate. Not debate.
- **"Cost?"** Only changed functions, at most 5 variants, and a fast-tests requirement. Show cost per check.
- **"What if the repo contains a prompt injection?"** The worst case is bad variants. The verdict is code and the sandbox has no network.
- **"Limits?"** Python only, single changed region works best, needs fast tests, synthetic mistakes, and equivalence can't be decided in general.
