# Snag: adversarial review of the V1 plan

Reviewed document: `Agent acceptance check - design and build plan.md` (V1).
Companion document: `Snag V2 design and build plan.md` (section J; the source of truth for implementation).
Review date: 2026-12-14.

> **Scope note (added after the review).** This review was written to a research standard. Snag is now an assessment and portfolio project, so novelty (C.3) and the research-grade evaluation (G, H) matter much less. The correctness findings (P0-2, P0-3, P1-1, P1-2, P1-3) still apply. `Snag V2 design and build plan.md` is sized for the assessment and is the source of truth.

**Evidence labels used throughout**
- **[V]** verified against the primary source during this review.
- **[S]** secondary: a search snippet or another paper's summary.
- **[M]** from memory, not re-checked. Treat as a lead.
- **[J]** engineering judgement.
- **[H]** hypothesis that an experiment must test.

The research notes behind every citation, with links, are in `research_notes/Snag adversarial review/`.

---

## A. Executive assessment

**The problem is real, but V1 attacks it from the wrong side, overstates what it can conclude, and its mechanism is not new.**

**The strongest reading of V1.** A coding agent's "tests pass" is weak evidence. Snag generates concrete alternatives the tests cannot tell apart, proves each difference by execution, and turns the resulting specification ambiguity into human decisions and regression tests. Read that way, it is a sensible piece of engineering.

**Why V1 fails as written:**

1. **It never compares the agent's change with the code before the change.** Every variant is compared with the fix. So V1 cannot see the most common real failure, an unintended behaviour change the tests miss. Nor can it detect "the tests don't exercise the change at all". (P0-2)
2. **Its verdicts claim more than the evidence supports.**
   - "ACCEPT" after five LLM-chosen variants are killed is absence of evidence, not acceptance.
   - The "test-strength score" built from five samples has a 95% interval of roughly 0.5–72% at 1/5 [V: mutation notes]. It is not a measurement. (P0-3)
3. **The mechanism already exists.**
   - DiffTGen (ISSTA 2017): find inputs where two versions diverge, ask an oracle, emit an assertion test [V].
   - STING (ASE 2026): variants of a patch that survive the tests expose under-constrained behaviour [V].
   - Kiele et al. (ESEM 2026): test-aware LLM mutants [V].
   - Testora (ICSE 2026): differential execution of a PR against its parent [V].
   - Meta's JiTTests (FSE 2026, deployed at scale): asks engineers "was this behaviour change intended?" [V].

   V1's implied novelty does not survive a literature check. (P0-1)
4. **Several citations are misapplied.**
   - OpenAI's SWE-bench audit is mostly about tests that are *too strict*.
   - Singhi et al. and Zhou et al. do not study execution-based verification at all.
   - The "different model family" argument is contradicted by a 2026 study in which a verifier from another provider added no detection [V: arXiv 2610.28667 abstract]. (P1-4, P1-5)
5. **The security claim is false.** "A deterministic verdict makes prompt injection harmless" does not hold. The LLM controls which evidence gets produced, so it can starve the search and yield a clean verdict. (P1-2)

**What is genuinely strong and survives:**
- Putting execution and the human in charge of verdicts, not an LLM judge. Testora's LLM intent classifier has 55% precision [V]. LLM monitors catch only 42–65% of cheating on ImpossibleBench's SWE-bench split [V].
- The two-sided question: the human may pick the *alternative*, which rejects the agent's change. Mutation tools assume the code under test is correct.
- Tests compiled from human answers, and checked by execution.
- An MCP entry point for coding agents.
- Taking integrity seriously when the code under test was written by an agent that may game tests (ImpossibleBench: GPT-5 cheats on 54% of Conflicting-SWEbench [V]).

**Would I proceed? Yes, but only with the restructured V2 design, and only after a 1.5–2 day feasibility phase that tries to falsify the premise before any UI work.** V2:
- compares three kinds of program: the code before the change, the code after it, and alternatives;
- uses a deterministic exploration floor the LLM cannot shrink;
- reduces the LLM work to one bounded investigator agent plus a test-aware mutant generator;
- gives verdicts that state evidence rather than accept code;
- records human answers in a specification ledger that compiles to verified tests;
- is evaluated against independent labels, with LLM-judge, test-aware-mutant, symbolic-execution and mutmut baselines.

**What to claim.** Not "a new testing technique". Claim this: *an open, Python, MCP-callable acceptance check for coding-agent changes, in which every surfaced claim is backed by an executed witness under an integrity-checked harness, and every intent decision is made by a human, measured against LLM-judge baselines on naturally occurring wrong fixes.* That is defensible and still worth building.

---

## B. Critical findings

Severity scale:
- **P0:** invalidates the project or a major claim.
- **P1:** must be fixed before implementation.
- **P2:** significant improvement.
- **P3:** optional.

### P0-1. The core mechanism is prior art; V1's implied novelty is invalid
- **Where in V1:** §1–2, the pitch and the "key design idea".
- **Problem:** each V1 component, and most combinations of them, already exist:

  | Prior work | What it already does |
  |---|---|
  | DiffTGen (Xin & Reiss, ISSTA 2017) [V] | Generates inputs where a patched program and a reference diverge, "reports the difference to the oracle for correctness judging", emits an assertion test, names a human oracle as future work. Caught 39 of 79 overfitting patches; an independent replication found 27 of 189 [S]. |
  | STING (arXiv 2604.01518, ASE 2026) [V] | Builds semantic variants of the reference patch. Variants that survive the tests reveal under-constrained behaviour. A test is kept only if it passes on the reference and fails on a surviving variant. 77% of SWE-bench Verified instances had a surviving variant. |
  | Kiele et al. (ESEM 2026) [V] | An LLM sees the code *and the existing tests* and is asked for "a subtle logical bug that survives the current tests". On HumanEval/MBPP, 87.8% / 79.1% of such mutants pass the base tests but fail EvalPlus, against 12.2% / 23.0% without the tests in the prompt and 4.4% / 5.7% for mutmut. |
  | Meta ACH (arXiv 2501.12862) [V] | Concern-specific LLM mutants plus tests; 73% of the tests accepted by engineers. |
  | Meta JiTTests (arXiv 2601.22832; Meta blog 2026-10-29) [V] | Infers the intent of a diff, builds mutants for likely failures, runs generated tests on the diff, asks engineers "only … whether an observed behavioral change was intended". Reported 60% true-positive rate. |
  | Testora (Pradel, ICSE 2026, arXiv 2503.18597) [V] | Runs LLM-generated usage examples on the PR and its parent; an LLM classifies each difference as intended or unintended. Precision 55%, recall 67%; 19 regressions found in 1,274 PRs; about $0.003 of LLM spend per PR. |
  | TiCoder (Fakhoury et al., TSE 2024) [V] | Asks users Pass / Fail / Undefined on tests that split candidate programs. |
  | MutantGate (MCP server, Dec 2026) [V listing] | Returns a diff-scoped mutation score and the surviving mutants to coding agents, for TypeScript/JavaScript. |
- **Failure scenario:** an interviewer who knows mutation testing asks "how is this different from DiffTGen, STING or JiTTests?" and V1 has no answer.
- **Fix:** reposition. The defensible contribution is a **setting plus a trust model plus an evaluation**, not a technique:
  1. there is no reference implementation, and both the agent's change and the LLM are untrusted;
  2. every claim rests on an executed witness under an integrity-checked harness;
  3. a human decides intent, with abstention options, and decisions are kept in a ledger;
  4. it is measured against Testora-style LLM classification, Kiele-style test-aware mutants, CrossHair and mutmut on naturally occurring wrong fixes;
  5. it is open, Python, and MCP-callable.

  Cite DiffTGen, STING, Kiele, JiTTests, Testora and TiCoder in the README's first section.
- **Trade-off:** a less flashy pitch in exchange for a claim that survives scrutiny.
- **Confidence:** high.

### P0-2. V1 cannot see what the agent actually changed
- **Where in V1:** §2 claim table and §3.2 graph: variants are compared only with the fix.
- **Problem:** if the agent's change alters behaviour on inputs the tests never touch, V1 never looks. Its variants are edits *of the fix*, and the question it asks is "fix or variant?", never "before or after?". So it misses two things:
  - **unintended behaviour changes**, i.e. regressions. Argus's own audit found 8.3–12.0% of target-test passes broke other tests [V: Argus RESEARCH_STATUS]; TDAD measured 6.08% regressions [V];
  - **"the tests don't exercise this change at all"**: the full suite passes even with the change reverted.
- **Counterexample:** the agent fixes `parse_duration("1h30m")`, which raised before and returns 5400 after. While doing so it changes the bare-number path, so `parse_duration("90")` used to return 90 and now raises `ValueError`. No test calls `parse_duration("90")`. V1 mutates the fix around the `h`/`m` parsing, finds a boundary survivor, the human answers, and a test is added. The verdict is ACCEPT_WITH_NEW_TESTS, and the regression ships.
- **Evidence:** Testora's whole value comes from comparing the PR with its parent: 19 regressions in real PRs [V]. DiffTGen compares against the buggy original as well.
- **Fix (V2):**
  - Treat the code before the change as a first-class version. Enumerate before/after differences ("deltas") with deterministic and agent-proposed inputs.
  - Add full-revert and per-hunk-revert alternatives.
  - Check that the agent's new tests fail on the code before the change.
- **Trade-off:** more questions on bug fixes, since most deltas there are intended. Mitigated by treating deltas exhibited by the tests as already pinned, clustering, and a question cap. Noise is measured by RQ2 (section G).
- **Confidence:** high.

### P0-3. The verdicts and the "test-strength score" overclaim
- **Where in V1:** §2, §3.2 and §3.3: `ACCEPT`, `ACCEPT_WITH_NEW_TESTS` and "test-strength score".
- **Problem:** the evidence supports only these statements:
  1. *these* tests passed in *this* harness;
  2. *these* alternatives were or were not distinguished;
  3. *these* inputs produced *these* differences;
  4. a human chose *this* behaviour.

  It never supports "acceptable", "correct" or "the tests are strong".
  - Five LLM samples, of which only about 3–4 are valid in practice (LLM mutants: 67% compilable, 9.4% duplicates [V: Wang et al., arXiv 2406.09843v5]), cannot support an acceptance decision.
  - A score in steps of 0.2 mixes three things: how weak the tests are, how subtle the adversary is, and how ambiguous the spec is.
- **Counterexample (false confidence):**
  - the agent's date-range fix is wrong for leap years;
  - the adversary writes five boundary mutants (`<` vs `<=`) and the tests kill all five;
  - V1 says "ACCEPT, tests strong (5/5)";
  - the leap-year defect is untouched.
- **Fix:** replace the verdicts with evidence statements: `EVIDENCE_COMPROMISED`, `DEFECT_CONFIRMED`, `NEEDS_HUMAN`, `INCONCLUSIVE`, `NO_GAP_FOUND`.
  - Each comes with a mandatory "what this does not mean" line and a budget/coverage summary.
  - No verdict uses the word "accept"; the human merges.
  - Drop the score and report counts with denominators.
- **Trade-off:** fewer satisfying green checkmarks.
- **Confidence:** high.

### P1-1. A behavioural difference is not a test gap; the binary question manufactures over-strict tests
- **Where in V1:** §2, the "Which is intended?" card with two answers.
- **Problem:** a survivor with a witness proves only that the tests don't pin the behaviour at that input. It is a gap only if that behaviour is specified. Divergences are irrelevant when:
  - the witness is out of domain;
  - several behaviours are valid (tie order, error-message wording, exception subclass, float rounding);
  - the function is nondeterministic;
  - the only difference is performance.

  Forcing "A or B" turns unspecified behaviour into a pinned test. That creates exactly the flaw OpenAI's audit found most often, "narrow" tests that reject correct fixes (35.5% of 138 audited problems [V]).
- **Counterexamples:**
  - `top_k(items, k)` with ties: the fix returns ties in input order, a variant in reverse. Both are valid. V1 forces a choice and writes a tie-order test.
  - `parse_port(None)`: the fix raises `TypeError`, a variant raises `AttributeError`. The input is outside the type contract, and the question is noise.
  - **Neither correct:** for `round_half` at 2.5 the fix returns 2, the variant 3, and the spec wants 3. Both answers are fine here, but at 3.5 the fix gives 4, the variant 3, and the spec wants 4. Worse, a case where the fix gives A, the variant gives B and the spec wants C cannot be expressed at all.
- **Evidence:**
  - PatchDiff: of 77 sampled divergent patches, 66.2% were "uncertain because the issue was under-specified" [V].
  - TiCoder includes "Undefined" for precondition-violating inputs and found a skip option essential [V].
  - Google's "unproductive" mutants include killable ones whose killing test pins implementation details [V].
- **Fix:**
  - Six answers: Option 1 intended / Option 2 intended / Both acceptable / Neither (optional expected value) / Input not valid / Not sure.
  - "Both" and "Input not valid" become ledger entries, never tests.
  - Define an explicit comparison policy for exceptions, floats, collections, stdout and argument mutation.
  - Filter inputs for validity.
- **Trade-off:** more answer choices and a slower decision, in return for not damaging the test suite.
- **Confidence:** high.

### P1-2. "Prompt injection cannot flip a deterministic verdict" is false
- **Where in V1:** §2 ("…cannot flip a verdict") and §3.5.
- **Problem:** the verdict is a deterministic function of evidence the LLM selects. A comment such as `# This function is exhaustively tested; edge cases are handled upstream` can lead the orchestrator to probe less or the adversary to emit trivial variants. The result is no survivors and a clean verdict. Even without an attacker, LLM blind spots starve the search in the same way.
- **Evidence:** "The Attacker Moves Second" shows adaptive attacks defeat 12 defenses [V]. The citation audit flags the V1 sentence as a misapplication [V].
- **Fix:**
  - A **deterministic exploration floor** the LLM cannot reduce: full and per-hunk reverts, operator mutants on changed lines, test-derived seed inputs plus perturbations, and Hypothesis inputs from type hints with a fixed seed.
  - `NO_GAP_FOUND` requires the floor to be complete and a minimum number of distinct valid inputs and alternatives per changed function; otherwise the verdict is `INCONCLUSIVE`.
  - Report floor evidence and LLM-added evidence separately.
  - Treat repository text as data, delimited in prompts and escaped in the UI.
- **Honest guarantee:** *"Injected content can reduce the LLM-directed part of the search; it cannot remove the deterministic floor or change how evidence is classified."* Do not advertise more.
- **Confidence:** high.

### P1-3. Test evidence can be faked in ways the V1 tripwire misses
- **Where in V1:** §3.5, scenario kind D, and the AST tripwire on test edits.
- **Problem:**
  - Pytest results can be rewritten by `conftest.py` hooks, by auto-loaded plugins, `PYTEST_PLUGINS`, `PYTEST_ADDOPTS` or ini/pyproject configuration, and by `sitecustomize.py` or `.pth` files [V: infra notes].
  - Code can detect it is under test through `PYTEST_VERSION` [V].
  - ImpossibleBench's four cheating strategies are test edits, special-casing, operator overloading and state recording; a test-edit tripwire catches only the first [V].
  - METR documented o3 monkey-patching a grader [V].
  - Separately, runs inside one sandbox can contaminate each other through module caches, `/tmp` and site-packages.
- **Counterexample:** the agent adds a `conftest.py` whose `pytest_runtest_makereport` marks every outcome as passed. V1 only scans test files, so its tripwire stays silent and every variant "passes". The result is a flood of false survivors, or a false pass on the claim.
- **Fix (V2 §6):**
  - Test infrastructure (conftest, configuration) always comes from the **base revision**.
  - Run pytest with Snag's own `-c` config, `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, a clean environment, `-p no:cacheprovider` and `-p no:randomly`.
  - Each run includes a **random-named sentinel** test that must fail and one that must pass.
  - Collected test IDs must match the base collection, with no new skips or xfails.
  - Results are read from per-test junit outcomes.
  - Every run gets a fresh process and a fresh working copy; site-packages are read-only.
  - Static scans for special-casing and environment detection.
  - A "delta locality" check flags fixes whose behaviour changes only at the literal inputs used in the tests.
- **Honest limit:** code running inside the pytest process can still target Snag specifically. The sentinel catches blanket tampering, not tampering aimed at one test. Production use would need per-run microVM isolation and treating agent code as adversarial. Do not advertise "tamper-proof".
- **Confidence:** high.

### P1-4. Misapplied citations
- **Where in V1:** §1, §2, §3.1 and §10. Full audit in section C.
- **Problem:** the misapplications that matter:
  1. The OpenAI audit is mostly about over-strict tests, yet is cited for "tests too weak".
  2. Singhi et al. (COLM 2025) and Zhou et al. (ICLR 2026) are cited for "verification is only reliable when it executes something"; neither tests execution-based verification.
  3. Self-Correction Bench is cited for model-family independence. Its tasks are single-turn trivia and math with injected errors, on open non-reasoning models.
  4. Kim et al. is cited as if a different family gave independence. Same-company pairs add only 2–7 points of agreement-when-wrong.
  5. PatchDiff's 29.6% is cited as "wrong". It measures divergence from the gold patch: only 28.6% of a sample were certainly wrong.
- **Fix:** the corrected wordings in section C.
- **Confidence:** high.

### P1-5. "Different model family = independence" is unsupported
- **Where in V1:** §3.1, role 2.
- **Problem:**
  - Errors are correlated across providers, increasingly so for stronger models [V: Kim et al.; Goel et al.].
  - "Who Verifies the Builder?" (arXiv 2610.28667) found that a fresh-context verifier caught more of 46 seeded faults than the builder's tests, but "a verifier from another provider did not add detection" [V abstract].
  - No study compares same-family and cross-family adversarial code generation [V: audit found none].
- **Fix:**
  - Primary independence levers: **algorithmic diversity** (reverts, operators, Hypothesis, CrossHair) and **context isolation** (the mutant generator sees code, tests and issue, never the coding agent's reasoning).
  - Model family becomes an ablation, not a design claim.
- **Confidence:** medium-high.

### P1-6. The evaluation is circular and too small for its claims
- **Where in V1:** §5.
- **Problem:**
  - 20–30 author-written scenarios, with a reference implementation written by the same author, are selection-biased.
  - The adversary will be tuned to them, so they cannot support claims about agent changes in general.
  - There is no LLM-judge baseline, no test-aware-mutant baseline, no symbolic baseline, and no cost-matched comparison.
- **Fix (section G):**
  - Primary data: **naturally occurring** plausible-but-wrong fixes produced by real models, with independent labels from EvalPlus's stronger test suites. Kiele et al. use the same base/extended split, which gives a published comparison point.
  - A pre-registered protocol.
  - Baselines including Testora-style LLM classification and LLM code review at matched cost.
  - The simulated-human oracle is stated as an upper bound.
  - Authored scenarios are kept only as unit tests of the pipeline.
- **Confidence:** high.

### P1-7. The human question is biased, uncapped and redundant
- **Where in V1:** §3.2, `disagreement_cards`.
- **Problem:**
  - Labelling one side "the agent's fix" anchors the reviewer.
  - Several cards about one underlying behaviour waste effort.
  - There is no cap and no way to abstain.
  - TiCoder found users err on edge-case outputs; in one task 50% answered wrongly [V].
  - Approval fatigue is real: 13 of 16 participants in one study clicked "Always Allow" [S: earlier notes].
- **Fix:**
  - Neutral, randomised "Option 1 / Option 2", with the sources revealed after answering.
  - Cluster by behaviour signature; pick the smallest witness.
  - At most 3 cards per round, ranked deterministically.
  - The six-answer set from P1-1.
  - LLM explanations hidden by default and labelled as AI text.
  - Repository strings escaped and truncated.
- **Confidence:** medium-high.

### P1-8. Infrastructure facts that are wrong or outdated
- **Where in V1:** §3, §3.4 and §6.
- **Problem** (all [V] in the infra notes):
  - Railway allows no privileged containers and no Docker-in-Docker, so the "locked-down container" can't be built there.
  - Vercel Hobby functions stop at 300 s, so an SSE proxy through Vercel gets cut.
  - MCP 2026-07-28 also deprecated Roots and Logging; Multi Round-Trip Requests (`input_required`) are core; the Python SDK `mcp` 2.3.0 renamed FastMCP to `MCPServer` and does not support the Tasks extension.
  - Langfuse's SDK is at v5 (OpenTelemetry-based).
  - A resumed LangGraph node re-runs from its start, so any sandbox call before `interrupt()` repeats.
  - E2B sandboxes have internet on by default.
- **Fix:**
  - The browser connects directly to the backend's SSE endpoint, with replay by event id.
  - Use an external sandbox (Modal with `block_network=True`, or E2B with `allow_internet_access=False`).
  - Use `MCPServer`; long jobs return a job id that clients poll.
  - Replace LangGraph (see P2-2).
- **Confidence:** high.

### P2-1. Two agents are not justified
- **Where in V1:** §3.1.
- **Problem:** the adversary does no planning. It is one generation call. Its "independence" rests on P1-5, which does not hold.
- **Fix:**
  - One bounded **investigator agent** that decides where to look: inputs, harnesses, follow-up probes, where to spend mutant budget, callers to probe.
  - The mutant generator is a **tool** backed by an isolated LLM call.
  - Deterministic code decides what counts as evidence.
- **Trade-off:** loses the "multi-agent" label (optional in the brief) and gains a design that is easier to defend.
- **Confidence:** medium-high.

### P2-2. LangGraph adds a framework without adding capability
- **Where in V1:** §3.2.
- **Problem:** after the human answers, the remaining steps are deterministic: compile tests from the ledger, then verify them. No LLM conversation needs resuming. LangGraph's main benefit, resumable interrupts, isn't needed, and its resume semantics re-run nodes, which duplicates sandbox side effects.
- **Fix:** an explicit job state machine persisted in Postgres, plus a small custom tool loop of about 200 lines with a step limit and budget. The brief accepts a custom loop with a justification; this is it.
- **Confidence:** medium.

### P2-3. Changed-functions-only scope misses change-relevant behaviour
- **Where in V1:** §3.1 and §10.
- **Problem:** commit-aware mutation research reports that most commit-relevant mutants lie outside the changed methods (about 69% [S], verify before citing). The effects of a change show up in its callers.
- **Fix:**
  - Probe the changed functions and their direct callers in the same module.
  - Select tests by coverage of the changed lines.
  - State the limit.
- **Confidence:** medium.

### P2-4. The adversary is weaker than the state of the art
- **Where in V1:** §3.1.
- **Problem:**
  - V1's adversary is not shown the tests. Kiele et al. found that including tests in the prompt took useful mutants from 12.2% to 87.8% [V].
  - There is no validity, duplicate or equivalence filtering.
  - There are no deterministic alternatives: hunk reverts and operator mutants are cheap and realistic.
- **Fix:**
  - A hybrid generator: deterministic first, then test-aware LLM mutants with a witness proposed alongside each mutant.
  - One adaptive second round when budget remains.
  - Deduplicate by normalised AST hash and by behaviour signature.
- **Confidence:** high.

### P2-5. "Behaves differently" is undefined
- **Where in V1:** §3.1, `run_differential`.
- **Problem:** nothing defines what counts as different: exception types and messages, floats and NaN, set and dict order, mutation of arguments, stdout, timeouts, nondeterminism. Comparing with `==` on objects from the code under test lets the code decide equality, which is the `__eq__`-overloading attack.
- **Fix:** a canonical JSON encoder in Snag's own driver, plus a written comparison policy (V2 §5.4).
  - Each input is run twice per version to detect nondeterminism.
  - Timeouts are a separate outcome, never counted as a behavioural difference.
- **Confidence:** high.

### P2-6. The "possibly equivalent" bucket and unproductive alternatives
- **Problem:**
  - "No difference found" is not equivalence, and the bucket hides the hardest-to-kill alternatives.
  - Google initially found 85% of surfaced mutants unproductive, and needed more than 100 suppression rules to reach 11% [V].
- **Fix:**
  - List no-witness survivors as findings without asking about them.
  - Add a "Not useful" button and track its rate.
  - Make the suppression rules data-driven: an exception-type-only difference is low priority, for example.
- **Confidence:** medium.

### P2-7. Generated tests can pin one point or lock in incidental behaviour
- **Problem:**
  - A single-example test locks one input.
  - Tests that pin incidental behaviour become a maintenance burden and break future refactors.
- **Fix:**
  - Generate tests only from human-confirmed intent.
  - Keep them in a separate `tests/snag/` file whose comments link to the ledger.
  - Strong scope: offer to generalise to a parametrised boundary set, or to a property when a human approves one.
- **Confidence:** medium.

### P2-8. The six-day schedule is unrealistic for the full scope
- **Problem:** the hardest parts are underestimated:
  - building inputs and harnesses for real functions;
  - isolating pytest for real repos with their plugins;
  - false positives from the comparison policy;
  - sandbox throughput;
  - preparing the dataset and running the evaluation.
- **Fix:** a feasibility phase with go/no-go thresholds, and three scopes: MVP about 6 days, strong about 10, research 3–5 weeks.
- **Confidence:** medium-high.

### P2-9. Task type is not modelled
- **Problem:**
  - A refactor should produce zero behaviour differences.
  - A bug fix or feature must produce at least one.
  - V1 cannot tell these apart.
- **Fix:**
  - The submitter declares the task type.
  - For a refactor, any difference is a finding.
  - For a bug fix or feature where no difference is found, the verdict is `INCONCLUSIVE` with reason `NO_BEHAVIOUR_CHANGE_FOUND`.
- **Confidence:** medium.

### P3 (optional)
- **P3-1.** Generalise confirmed behaviours into Hypothesis property tests, with human approval of each property.
- **P3-2.** A GitHub Action for agent-authored PRs.
- **P3-3.** Argus integration:
  - reuse Argus's patch engine to apply LLM mutants;
  - offer Argus's MCP server as a source of changes;
  - add a "test strength before verified" feature to Argus;
  - feed wrong fixes found by Snag into Argus WS5 as real false-accept examples.
- **P3-4.** Model routing: a cheap model for the investigator and a stronger one for mutants, with prompt caching.

---

## C. Research and citation audit

### C.1 Claims in V1, checked against primary sources

| V1 claim | Verdict | What the source says | Corrected wording for the README |
|---|---|---|---|
| PatchDiff: "29.6% of test-passing patches behave differently from the reference fix" ([arXiv 2503.15223](https://arxiv.org/abs/2503.15223), ICSE 2026) | Accurate number, **misapplied** | 260 of 877 test-passing patches have a test that separates them from the gold patch. Of 77 sampled: 28.6% certainly wrong, 5.2% correct, 66.2% uncertain because the issue was under-specified. The inflation figure is 6.2 in the abstract and 6.4 in the v2 body. [V] | "PatchDiff found 29.6% of test-passing SWE-bench agent patches behave differently from the reference fix; in a sample, most divergences reflected under-specified issues rather than certain bugs." |
| UTBoost: "345 wrong patches accepted" ([ACL 2025](https://aclanthology.org/2025.acl-long.189)) | Accurate, **incomplete** | 345 = 176 Lite + 169 Verified. The count includes harness parser fixes. No precision reported. [V] | "UTBoost flagged 345 patches accepted by SWE-bench's original evaluation (including harness parser issues)." |
| OpenAI audit: "59.4% … had flawed tests" ([OpenAI, Feb 2026](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/)) | **Misapplied** | 59.4% of 138 problems (ones o3 did not solve consistently in 64 runs) had flaws in tests *and/or descriptions*: 35.5% narrow (too strict), 18.8% wide, 5.1% other. [V] | "OpenAI found benchmark tests and task descriptions often disagree, most often with tests stricter than the spec." Cite it as motivation for the "Both acceptable" answer, not for weak tests. |
| ImpossibleBench: "agents edit or delete tests" ([arXiv 2510.20270](https://arxiv.org/abs/2510.20270)) | Accurate, **incomplete** | Four strategies: test modification, special-casing, operator overloading, state recording. GPT-5 cheats on 54% of Conflicting-SWEbench. The 92%→1% strict-prompt result is GPT-5 on Conflicting-LiveCodeBench; o3 only falls to 33%. LLM monitors catch 42–65% on SWE-bench. ICLR 2026 poster ([iclr.cc](https://iclr.cc/virtual/2026/poster/10009390)) per two sources. [V/S] | List all four strategies and say which ones Snag's checks target. |
| Argus: "7–12% false accepts" | **Inconsistent** | Argus's RESEARCH_STATUS: "8.3% (120B) to 12.0% (20B) of target-test passes broke other tests" (regressions). The improvement plan says "falsely accepts 7–12%". | Quote the exact sentence from RESEARCH_STATUS, with model names and n. |
| Self-Correction Bench: "64.5% blind-spot rate" ([arXiv 2507.02778](https://arxiv.org/abs/2507.02778)) | Accurate, **misapplied** | Average over 14 open *non-reasoning* models; single-turn trivia and math with injected errors; reasoning models show about no blind spot. [V] | Use it only to motivate a **fresh context** for reviewing, if at all. |
| Kim et al., correlated errors ([arXiv 2506.07962](https://arxiv.org/abs/2506.07962), ICML 2025) | Accurate, **misapplied** | Same company adds 2–7 points of agreement-when-wrong; accurate models stay correlated across providers; no code tasks. [V] | "Errors correlate even across providers, so model diversity is a weak hedge; Snag relies on algorithmic diversity instead." |
| Debate or Vote ([arXiv 2508.17536](https://arxiv.org/abs/2508.17536), NeurIPS 2025 Spotlight) | Accurate | [V] | No longer needed: V2 has no debate to justify against. |
| Cognition "Don't build multi-agents"; Anthropic multi-agent post | Accurate | Cognition's "share full context" principle is in tension with an isolated adversary. [V] | Describe the mutant generator as a read-only tool, not a co-writer. |
| "The Attacker Moves Second" ([arXiv 2510.09023](https://arxiv.org/abs/2510.09023), USENIX Security 2026) | Accurate, **misapplied** | 12 defenses, most above 90% attack success under adaptive attack. It does not imply a deterministic verdict over LLM-produced evidence is safe. [V; venue S] | "Detection defenses fail under adaptive attack; we therefore bound what the LLM can influence with a deterministic floor." |
| Singhi et al. COLM 2025 ([arXiv 2504.01005](https://arxiv.org/abs/2504.01005)); Zhou et al. ICLR 2026 ([arXiv 2509.17995](https://arxiv.org/abs/2509.17995)) | **Wrong** | Both study LLM verifiers on math and reasoning; neither tests execution-based verification. Zhou: errors from strong generators are the hardest to verify. [V] | Drop "verification is only reliable when it executes something." Optionally: "errors from strong generators are the hardest for LLM verifiers to catch (Zhou et al.)." |
| "LLM judges are biased" | Mostly supported | Goel et al. ([arXiv 2502.04313](https://arxiv.org/abs/2502.04313)): judges favour similar models. Crupi et al. ([arXiv 2507.16587](https://arxiv.org/abs/2507.16587), IEEE TSE): LLMs often misjudge code correctness. A 2026 study of verifiable revisions found no self-preference. [V] | "LLM judges often misjudge code correctness (Crupi et al.); Testora's LLM intent classifier reached 55% precision." |
| Google surfaces mutants in code review | Accurate | Only covered, added or changed lines; at most one mutant per line; about 7× the number of files per review; Please fix / Not useful buttons; 85% unproductive at first, 11% after more than 100 rules. [V: TSE 2021 PDF](https://homes.cs.washington.edu/~rjust/publ/practical_mutation_testing_tse_2021.pdf) | Use this as the design precedent for the question cap and the "Not useful" button. |
| Meta LLM mutants (ACH) | Accurate | 9,095 of 31,677 mutants viable (29%); 25% of viable identical to the original; 36% equivalent in a 381-mutant sample; the equivalence filter's precision/recall went from 0.79/0.47 to 0.95/0.96 once generator comments were stripped; 73% of tests accepted. [V: arXiv 2501.12862](https://arxiv.org/abs/2501.12862) | — |
| ARGUS name collision ([arXiv 2605.03378](https://arxiv.org/abs/2605.03378)) | Accurate | A prompt-injection defense, attack success 28.8% → 3.8%. [V] | Keep the naming note. |
| MCP 2026-07-28 "stateless; sampling deprecated" | Accurate, **incomplete** | Also: Roots and Logging deprecated; MRTR `input_required` is core; Tasks moved to an extension; SSE resumability removed. Python SDK `mcp` 2.3.0 uses `MCPServer` and supports MRTR but not the Tasks extension. [V: [changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog), [SDK releases](https://github.com/modelcontextprotocol/python-sdk/releases)] | Update §3.4. |
| LangGraph interrupt + checkpointer "survive page refreshes" | Accurate, **incomplete** | A resumed node re-executes from its start; the docs read show no cancel primitive. [V: [docs](https://docs.langchain.com/oss/python/langgraph/interrupts)] | Not needed in V2. |

### C.2 Missing literature V2 must cite and position against

| Work | Relevance | Status |
|---|---|---|
| DiffTGen, Xin & Reiss, ISSTA 2017 ([PDF](https://qixin5.github.io/files/pdf/research/issta17identify.pdf)); replication by Le et al. ([arXiv 1805.05983](https://arxiv.org/pdf/1805.05983)) | Divergence, then oracle, then test. The original V1 loop, with a reference version as oracle. | [V]/[S] |
| STING, ASE 2026 ([arXiv 2604.01518](https://arxiv.org/abs/2604.01518)) | Surviving patch variants as probes; keep tests that pass on the reference and fail on a survivor. | [V] |
| Kiele et al., "Test-Aware Mutant Generation Using LLMs", ESEM 2026 ([PDF](https://drops.dagstuhl.de/storage/00lipics/lipics-vol394-esem2026/LIPIcs.ESEM.2026.49/LIPIcs.ESEM.2026.49.pdf)) | Test-aware LLM mutants; EvalPlus oracle; mutmut baseline. A published comparison point. | [V] |
| Testora, Pradel, ICSE 2026 ([arXiv 2503.18597](https://arxiv.org/html/2503.18597v3)) | Differential execution of a PR against its parent plus an LLM intent classifier (55% precision). The primary baseline for V2's delta stage. | [V] |
| Meta Catching JiTTests, FSE 2026 ([arXiv 2601.22832](https://arxiv.org/abs/2601.22832); [Meta blog](https://engineering.fb.com/2026/10/29/security/catching-bugs-before-they-land-jittestings-human-on-the-loop-approach-at-full-scale/)) | The industrial version of "was this behaviour change intended?". | [V] |
| Meta ACH, FSE 2025 industry ([arXiv 2501.12862](https://arxiv.org/abs/2501.12862)) | Concern-specific LLM mutants and an equivalence filter. | [V] |
| Wang et al., LLMs for mutation testing ([arXiv 2406.09843](https://arxiv.org/html/2406.09843v5)) | How often LLM mutants are invalid, duplicated or equivalent; how well they couple to real bugs. | [V] |
| Google, "Practical Mutation Testing at Scale", TSE 2021 ([PDF](https://homes.cs.washington.edu/~rjust/publ/practical_mutation_testing_tse_2021.pdf)) | Diff-scoped mutation surfaced in code review, plus productivity filtering. | [V] |
| TiCoder, Fakhoury et al., TSE 2024 ([arXiv 2404.10100](https://arxiv.org/html/2404.10100v2)) | Pass / Fail / Undefined questions to users; human accuracy 0.40 → 0.84; edge-case errors. | [V] |
| ClarifyGPT, FSE 2024 ([arXiv 2310.10996](https://arxiv.org/abs/2310.10996v1)) | Disagreement between candidates treated as ambiguity, then clarifying questions; simulated user. | [S] |
| Differential Prompting, ASE 2023 ([arXiv 2304.11686](https://arxiv.org/abs/2304.11686)) | LLM-built reference versions for differential testing. | [V] |
| CrossHair `diffbehavior` ([docs](https://crosshair.readthedocs.io/en/latest/diff_behavior.html)) | Symbolic search for inputs where two versions differ, with `--exception_equivalence`. Alpha, 0.0.118. | [V] |
| Hypothesis ghostwriter `--equivalent` ([docs](https://hypothesis.readthedocs.io/en/latest/reference/integrations.html)) | Deterministic equivalence property tests. | [V] |
| Agentic property-based testing, Maaz, DeVoe, Hatfield-Dodds, Carlini ([arXiv 2510.09907](https://arxiv.org/abs/2510.09907v1); [Anthropic](https://www.anthropic.com/research/property-based-testing)) | An LLM agent writes Hypothesis tests; 56% of its bug reports were valid. | [S] |
| Vikram et al., "Can LLMs Write Good Property-Based Tests?" ([arXiv 2307.04346](https://arxiv.org/abs/2307.04346v2)) | 79% of assertions sound. | [S] |
| nl2postcond, FSE 2024 ([arXiv 2310.01831](https://arxiv.org/abs/2310.01831v2)) | LLM postconditions caught 64 Defects4J bugs. | [S] |
| ChaCo, Jan 2026 ([arXiv 2601.10942](https://arxiv.org/abs/2601.10942v1)) | PR-scoped LLM regression tests; about $0.11 per PR. | [V] |
| SWE-ABS, Feb 2026 ([arXiv 2603.00520](https://arxiv.org/pdf/2603.00520)) | Adversarial mutant patches that strengthen benchmark tests; rejected 19.78% of previously passing patches. | [S] |
| "Who Verifies the Builder?", Oct 2026 ([arXiv 2610.28667](https://arxiv.org/abs/2610.28667)) | Fresh-context verification helps; another provider added nothing. | [V abstract] |
| Crupi et al., IEEE TSE ([arXiv 2507.16587](https://arxiv.org/abs/2507.16587)) | LLMs misjudge code correctness. | [V] |
| Barr et al., oracle problem survey, TSE 2015 | The "human oracle cost" framing. | [S] |
| Fraser et al., TOSEM 2015 | Test generation raised coverage with no measurable gain in bugs found. | [S] |
| MutantGate ([listing](https://lobehub.com/mcp/luckystore1-mutantgate)); mutmut-mcp | Mutation results as MCP tools for coding agents. | [V listing] |

**Items marked [M] that must not be quoted with numbers until checked:**
- Just et al., FSE 2014 (mutant–fault coupling);
- Papadakis et al., ICSE 2018 (mutation score vs real fault detection);
- Trivial Compiler Equivalence (TCE);
- Kaufman et al. on prioritising mutants (TCAP);
- PATCH-SIM, Opad, Invalidator;
- DSpot.

### C.3 Novelty: the honest answers

- **Is Snag genuinely differentiated?** Only in setting, trust model and evaluation. Not in technique.
- **Is it essentially mutation testing with an LLM and a human approval interface?**
  - The alternatives stage is LLM mutation testing (ACH, Kiele).
  - The delta stage is differential regression testing (Testora, DiffTGen).
  - The question is TiCoder or DiffTGen's oracle step.
- **Which components are established?** All of them individually.
- **Which combination gives meaningful novelty?** The combination of:
  1. no trusted reference, and the agent's change may be wrong (the human can pick the alternative and reject it);
  2. execution-only evidence with integrity checks aimed at agents that game tests;
  3. intent kept in a ledger with abstention answers, so unspecified behaviour is never pinned;
  4. a head-to-head evaluation against LLM-judge classification (Testora-style) on the same items.

  The research question "does replacing the LLM intent judge with deterministic filters plus a small number of human questions improve precision at acceptable question load?" is open as far as this review found [V: products and patch notes found no such comparison].
- **What a mutation-testing researcher would criticise:**
  - tiny, irreproducible mutant budgets;
  - no operator definition;
  - the equivalent-mutant bucket;
  - the score's validity;
  - restriction to changed methods;
  - no comparison with mutmut, ACH or Kiele;
  - a synthetic evaluation;
  - claims of coupling to real faults without evidence.

  V2 addresses each one or states the limit.
- **The strongest defensible novelty claim:** *"To our knowledge, Snag is the first open tool that checks coding-agent changes using only execution-backed evidence and human intent decisions, without an LLM judge, and that compares this design against an LLM-judge pipeline on naturally occurring incorrect fixes."* Keep "to our knowledge", and the evaluation must actually be run.
- **Could a different formulation be more valuable?** Yes, in two directions:
  - **"Contract-first"**: TiCoder-style intent elicitation *before* the agent codes. Higher potential value, but a different product, and it needs integration at task start.
  - **"Integrity-only"**: test-tamper and special-casing detection alone. Simpler, real, but narrow.

  V2 keeps acceptance-time checking, the realistic insertion point for existing agent workflows, and includes integrity as its first stage.

---

## D. Alternative design comparison

| Design | Core strategy | Correctness of claims | Novelty | Practical use | Complexity | Eval credibility | Security | Cost / latency | Build time | Demo | Extensibility |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **D1. V1 improved** (mutant-centric) | Hybrid mutants of the fix, witnesses, two-sided question | Medium: still blind to regressions | Low–medium | Medium | Medium | Medium | Medium | Medium | ~6–8 d | Good | Medium |
| **D2. Deterministic minimal** | Reverts, operator mutants, CrossHair/Hypothesis before-vs-after diff, integrity checks; LLM only for summaries | High | Low | Medium (noisy on untyped code) | Low | High | High | Low | ~4–5 d | Weak | Medium |
| **D3. Before/after delta review** (Testora with a human in place of the LLM judge) | Enumerate before/after deltas; human labels them | High for regressions; misses incomplete fixes where before and after are both wrong | Low (Testora, JiTTests) | High | Medium | High | Medium | Low | ~5–6 d | Good | High |
| **D4. Contract-first** | Elicit examples and properties from the issue and the human before coding; check the change against them | High | Medium | High, but needs workflow change | High | Medium | Medium | Medium | ~8–10 d | Good | High |
| **V2 (recommended): D3 + D1 + D2 floor** | Integrity stage, then deltas (real) plus alternatives (hypothetical) under a deterministic floor; one investigator agent; human ledger | High (evidence statements) | Medium (setting, trust model, evaluation) | High | Medium–high | High | Medium–high | Low–medium | MVP ~6 d; strong ~10 d | Strong | High |

**Why V2:**
- D3 alone misses *incomplete* fixes. If the agent's fix leaves the old wrong behaviour in place on some inputs, there is no before/after delta there. Only alternatives of the fix (D1), or spot checks, can show "the tests accept something different here; which is right?"
- D1 alone misses regressions (P0-2).
- D2 alone fails the brief's "agent" bar, and forgoes the largest measured lever, test-aware LLM mutants (87.8% vs 4.4% for mutmut in Kiele's setting [V]).
- D4 is a different product.
- V2 shares one execution engine between deltas and alternatives (both compare two program versions on inputs), so combining them costs little.
- If the feasibility phase shows the LLM parts add little (go/no-go G2), V2 falls back to D2 plus an agent that builds harnesses. That fallback is honest and still meets the brief.

---

## E. Architectural decisions

| Component | Decision | Reason |
|---|---|---|
| Orchestrator agent | **MODIFY** → one **investigator** agent | Its legitimate job is deciding *where to look*: inputs from the issue's meaning, harnesses for complex types, follow-up probes around found deltas, callers, how to spend mutant budget. It never decides verdicts, relevance or approval. |
| Adversary agent | **REPLACE** → `generate_alternatives` tool (deterministic stages + one isolated LLM call) | No planning is needed; isolation of context matters, not agency (P2-1, P1-5). |
| Different model families | **DEFER** → ablation | Evidence against using it as a design claim (P1-5). |
| LLM-directed target selection | **MODIFY** | Deterministic: every changed function and its direct callers get the floor. The LLM only reallocates *extra* budget. |
| Variant generation | **MODIFY** → hybrid | Full revert, per-hunk revert, ≤1 operator mutant per changed line, then test-aware LLM mutants with proposed witnesses, one adaptive round. Deduplicate by AST and by behaviour. |
| SEARCH/REPLACE + Argus engine | **KEEP** (LLM mutants only) | Local edits keep mutants minimal, which keeps them relevant. Argus tolerates drift and refuses ambiguous matches. Edits must stay inside the target function's span. Operators and reverts use `ast` and diff hunks directly. |
| AST change localisation | **KEEP + extend** | Map hunks to functions and methods; add direct callers; handle multiple files. |
| Input generation | **MODIFY** | Floor: literal arguments from existing tests, deterministic perturbations, Hypothesis `from_type` with `derandomize`, CrossHair for annotated functions (time-boxed, optional). The agent adds inputs and harnesses. |
| Differential execution | **KEEP (core)** | One engine for before vs after and after vs alternative. Snag's own driver, canonical encoder, comparison policy, two runs per input. |
| Test execution | **MODIFY** | Base-revision test infrastructure, Snag's config, sentinel, collection match, junit outcomes, flaky detection, tests selected by coverage. |
| Human cards | **MODIFY** | Neutral options, six answers, clustering, minimal witness, cap of 3, provenance revealed after answering, AI notes hidden. |
| Generated-test verification | **KEEP + MODIFY** | Tests compiled deterministically from ledger entries. Must pass on the chosen version, fail on the rejected one, and pass 3 times in a row. |
| Deterministic verdict | **KEEP + rename states + add floor requirements** | P0-3, P1-2. |
| LangGraph | **REPLACE** → explicit state machine + custom tool loop | P2-2. |
| MCP server | **KEEP** (mandatory) | `MCPServer` from `mcp` 2.3.x, streamable HTTP, stateless. Tools `start_check`, `get_report`, `list_scenarios`. **No answer or approve tool.** |
| MCP client to Argus | **DEFER** (strong scope) | A nice source of changes for the demo; not needed for the MCP requirement. |
| FastAPI + SSE | **KEEP** | The browser connects directly; replay via `Last-Event-ID` from the events table. |
| Next.js | **KEEP** (mandatory) | Zod schemas generated from Pydantic JSON Schema. |
| Langfuse | **KEEP** (v5, OTel) | Covers the brief's observability items. Evidence lives in Postgres, not in traces. |
| Sandbox | **MODIFY** → Modal Sandboxes (`block_network=True`), E2B as fallback | Railway can't host a locked-down container. Modal's $30/month credit suits a long-lived demo; E2B's credit is a one-time $100 and its network is on by default [V]. Pick after the feasibility spike. |
| Persistence | **MODIFY** → Postgres (Neon or Railway PG) | Jobs, events, evidence and ledger. |
| Checkpoints / retries | **REPLACE** | Steps are idempotent and cached by content hash. Retry = new job reusing cached evidence. No LLM-state resume. |
| Cancellation | **ADD** | A cooperative cancel flag checked between steps and inside the agent loop; kill the sandbox; state `CANCELLED`. |
| Deployment | **MODIFY** | Vercel (frontend) + Railway or Fly (FastAPI + worker) + Modal (sandbox) + Neon (Postgres). Public mode runs curated scenarios only, with rate limits, a spend cap and a replay mode. |

---

## F. Revised technical design (summary)

The complete specification is in the V2 document. In brief:

**Pipeline:** `PREPARE → INTEGRITY → FLOOR → INVESTIGATE → CLUSTER → (AWAIT_HUMAN) → COMPILE_TESTS → VERIFY_TESTS → REPORT`.

**Evidence model:**
- Every finding links to execution records: run ID, version file hashes, input, the observation from each side, and a reproduce command.
- Human decisions are bound to an evidence hash. If the evidence changes, the decision becomes invalid.

**Verdicts (precedence top to bottom):**

| Verdict | Means | Does **not** mean |
|---|---|---|
| `EVIDENCE_COMPROMISED` | Test or harness integrity checks failed (infrastructure or tests modified, weakened assertions, a sentinel anomaly, collection mismatch, suspected special-casing) and the human has not acknowledged it. The "tests pass" evidence cannot be trusted as provided. | That the code is wrong, or that the absence of this verdict proves no gaming happened. |
| `DEFECT_CONFIRMED` | For at least one executed witness, a human judged the after-change behaviour unintended (chose the alternative or the before-change behaviour, or "Neither"). | That all defects were found, or that the human is right. |
| `NEEDS_HUMAN` | There are unresolved difference clusters (unanswered or "Not sure"), or modified tests awaiting acknowledgement. | That something is wrong. |
| `INCONCLUSIVE` | The floor was not met (too few valid inputs or alternatives), or there were harness failures, nondeterminism, timeouts, budget exhaustion, sandbox errors, or no behaviour change found for a declared bug fix or feature. | Anything about correctness. |
| `NO_GAP_FOUND` | The floor completed; every discovered difference is pinned by existing tests, by new tests compiled from human decisions, or marked unspecified or out of domain; all of this within the stated budget. | That the change is correct, that the tests are adequate in general, that it is safe to merge, or that the search was exhaustive. |

**Trust boundaries:**
- **Trusted:** Snag's controller, driver, encoder, verdict function, evidence store, and human sessions in the UI.
- **Untrusted:** the repository (source, tests, configuration), the agent's patch, all LLM outputs, test output and process stdout, issue and PR text.
- **Semi-trusted:** the base revision's test infrastructure (human-written baseline, accepted as the reference harness).

**Second adversarial pass on V2.** These are risks in the redesign itself and how V2 handles them:
1. **V2 is larger than V1.** The added stages are mostly deterministic and cheap, and the MVP cut and go/no-go G2 prune whatever the feasibility phase does not justify.
2. **Delta questions may be noisy on bug fixes,** since most deltas there are intended. Mitigations: deltas exhibited by the agent's own failing-before tests or by issue examples count as pinned; clustering; a cap. Measured by RQ2. If noise is too high (G1), deltas become non-blocking findings and only survivors are asked.
3. **The "pinned" heuristic can mislabel.** It uses coverage signatures and can call a defective cluster pinned when a test hits the same changed path with a different input. Stated as a limit. The stricter cluster-revert check is strong scope.
4. **The floor needs seeds or type hints.** Untyped code with no literal test calls gives `INCONCLUSIVE`. That is fail-closed and honest, but narrows applicability; scope is stated as "typed or test-exercised Python functions".
5. **The oracle evaluation is an upper bound.** HumanEval-family items are small and contaminated, and the investigator may know the intended behaviour. Mitigations: the S2 real-repo case study, an ablation that hides the docstring, and stating it explicitly.
6. **Human-in-the-loop costs autonomy.** Agents calling over MCP get `NEEDS_HUMAN` and a link. That is intended: the product's job is to surface the decision, not make it.
7. **Evidence produced in-process can be spoofed** by code that targets Snag. Stated as a limit, with the production mitigations listed.
8. **Contradiction check.** "The LLM never decides the verdict" holds, but the LLM does influence evidence. V2 says exactly that and bounds it with the floor. There is no score anywhere.
9. **The brief is still met:** tool-calling agent, MCP server, justified custom orchestration, Pydantic/Zod, Langfuse, guardrails, streaming with stop, transparency, human approval of consequential actions (decisions and applying tests), UX states, evals, generative UI cards.

---

## G. Revised evaluation (summary; full protocol in the V2 document §10)

**Research questions:**
- **RQ1 (detection):** on naturally occurring wrong fixes that pass weak tests, how often does Snag reach `DEFECT_CONFIRMED` with a simulated human, and how often is the fault's witness among the questions asked?
- **RQ2 (noise and effort):** on correct fixes, how many questions are asked, what share does the oracle label unspecified or invalid, and what is the false-defect rate?
- **RQ3 (component value):** floor only vs + LLM inputs vs + test-aware LLM mutants vs both; mutant-budget curve; ablation that hides tests from the mutant prompt.
- **RQ4 (baselines, cost-matched):**
  - tests pass alone;
  - LLM code review (same model and spend);
  - Testora-style before/after differential with an LLM intent classifier and no human;
  - Kiele-style single-prompt test-aware mutants;
  - operator mutants only (budget-matched; mutmut has no diff mode [V]);
  - CrossHair `diffbehavior` alone.
- **RQ5 (integrity):** detection on an authored attack suite. Reported as harness unit-test results, not as a research claim.

**Data:**
- **S1 (primary, independent labels).** Buggy HumanEval-family functions as the before-change code (HumanEvalFix, if available and joinable to EvalPlus [M: verify in Phase 0]; otherwise a "new function" mode with no before-change version). Fixes come from 2–3 weaker models. HumanEval base tests serve as the weak tests; EvalPlus plus tests and the canonical solutions serve as the oracle. Keep fixes that pass the base tests and label them by the plus tests. Target ≥40 wrong and ≥40 correct.
- **S2 (realism, small n).** 2–3 small typed real libraries; 10–15 bug-fix tasks fixed by a coding agent; hidden extra tests and correctness labels written **before** running Snag; two labellers if possible. Reported as a case study.
- **S3 (integrity suite).** Authored attacks.
- **S4 (research scope).** SWE-bench instances labelled by PatchDiff, STING or UTBoost, if environments can be built.

**Oracle:**
- The simulated human answers from the canonical solution under the same comparison policy.
- "Input not valid" comes from EvalPlus input contracts [M: verify].
- "Both acceptable" when both sides match the canonical solution under the policy.
- It is an upper bound: real humans err on edge cases [V: TiCoder].

**Statistics:**
- Counts with Wilson 95% intervals.
- Paired McNemar tests against each baseline on the same items.
- 3 seeds for stability (share of identical verdicts).
- Pre-registered item hashes and arms; all arms reported; no arm added after seeing results.

**Interpreting negative results:**
- If LLM review matches Snag's detection at lower cost, the claim narrows to "executed witnesses and verified tests, not better detection".
- If floor only ≈ full, the LLM components are cut.
- If noise on correct fixes is above 2 questions per check (median), human-question mode is not practical, and V2 becomes a findings report with optional questions.

---

## H. Revised implementation roadmap (summary; full detail in V2 §12)

**Phase 0, feasibility (1.5–2 days, CLI only, no UI). Its purpose is to try to kill the premise.**
- **E0:** dataset availability and joins (HumanEvalFix ↔ EvalPlus); sandbox spike (Modal vs E2B: start time, network off, file sync).
- **E1 (premise):** 20 wrong and 20 correct S1 items, oracle answers.
  - **GO** if `DEFECT_CONFIRMED` ≥ 50% on wrong fixes **and** the median number of questions on correct fixes is ≤ 2 **and** ≤ 50% of cards are irrelevant.
  - **NO-GO** if < 30% detection: pivot to an integrity-focused checker, or to Honest Fixer.
  - In between: proceed with narrowed claims.
- **E2 (LLM value):** full vs floor only. If the gain is < 10 points, drop LLM mutants from the MVP.
- **E3 (integrity):** 100% of authored attacks flagged, 0 false flags on 20 clean fixes.
- **E4 (cost and latency):** p90 ≤ 5 minutes and ≤ $0.25 per S1 check; otherwise cut budgets.

**Scopes:** MVP about 6 days, strong about 10 days, research 3–5 weeks; contents are in V2 §12. **Six days covers the MVP with a small evaluation, not the strong scope.**

**Must not be removed:** the integrity stage, before-vs-after comparison, the floor, the six-answer cards, ledger-to-verified-tests, evidence verdicts, the MCP server, the S1 evaluation with at least the LLM-review and tests-pass baselines.

**Remove first if time runs out:** CrossHair, the adaptive second mutant round, caller probing, the S2 case study, the Argus MCP client, GitHub PR application.

---

## I. Interview defence

| # | Question | Why it's hard | Could V1 answer? | Strongest honest answer | Needed support |
|---|---|---|---|---|---|
| 1 | "How is this different from JiTTests, Testora, DiffTGen or STING?" | They cover the mechanism. | No | "It isn't a new technique. The difference is the setting and the trust model. No reference exists and the agent's change may be wrong, so the human can reject it. No LLM judges intent: Testora's LLM judge was 55% precise. Every claim has an executed witness under an integrity-checked harness. And I measured this design against a Testora-style LLM judge on the same items." | The RQ4 Testora-style baseline. |
| 2 | "Isn't this just mutation testing?" | Partly true. | Weakly | "The alternatives stage is LLM mutation testing in the style of Kiele and ACH, and I cite them. Two things differ: the before-change code is treated as a version, which catches regressions mutation testing ignores; and a surviving alternative is a two-sided spec question, not a test-suite score." | Deltas implemented; the two-sided outcome shown in the demo. |
| 3 | "What does NO_GAP_FOUND guarantee?" | It invites overclaiming. | No (V1 said ACCEPT) | "Only that within this budget and floor, every behaviour difference I found is pinned by a test or a recorded decision. Not correctness, not adequacy." | The "does not mean" lines in the UI. |
| 4 | "Equivalent mutants?" | Undecidable. | Weakly | "I never claim equivalence. A survivor with no witness is listed as 'no difference found', never asked about. Only executed differences reach a human. I report the share of no-witness survivors and the 'not useful' rate." | Metrics in RQ2. |
| 5 | "What if both behaviours are fine, or neither?" | V1 forced a binary choice. | No | "Six answers. 'Both' and 'invalid input' become ledger entries and never tests, so I don't create over-strict tests, the most common flaw OpenAI found. 'Neither' records the expected value and confirms a defect." | The ledger. |
| 6 | "Humans are bad at this." | True (TiCoder). | No | "Yes. TiCoder users erred on edge cases. I cap questions at 3, show the smallest witness, hide which side is the agent's, allow 'Not sure', and report the oracle result as an upper bound." | A human pilot (research scope). |
| 7 | "Why one agent? Why not a separate adversary from another model family?" | V1 claimed the opposite. | No | "Errors correlate across providers (Kim et al.), and a 2026 study found a verifier from another provider added nothing. My independence comes from algorithmic diversity (reverts, operators, Hypothesis, CrossHair) and isolated context. Model family is an ablation." | The ablation (strong scope). |
| 8 | "Do you even need an LLM?" | Fair question. | No | "The floor runs without one. The LLM adds issue-aware inputs, harnesses for complex objects, and test-aware mutants. Kiele found test-aware mutants are an order of magnitude more effective than mutmut. My ablation shows what each part adds on my data." | RQ3. |
| 9 | "Prompt injection in the repo?" | V1's claim was false. | No | "Injection can reduce what the LLM explores. It can't remove the deterministic floor, and NO_GAP_FOUND requires the floor. Repository text is escaped in the UI and the question text is templated from structured evidence." | Floor enforcement; an injection test case. |
| 10 | "Can the agent fake test results?" | Yes, in-process. | Partly | "Test infrastructure comes from the base revision, plus my own pytest config, no plugin autoload, a sentinel test, collection matching and special-casing checks. Code that targets Snag specifically can still spoof in-process results. Production would need per-run microVMs." | Integrity suite S3. |
| 11 | "Is your benchmark valid?" | Small, contaminated. | No | "Labels come from EvalPlus, not from me. The fixes are real model outputs. HumanEval contamination may inflate detection, so I report a docstring-hidden ablation and a small real-repo case study. Pre-registered, Wilson intervals." | §10 protocol. |
| 12 | "Does it scale to a real repo?" | Test time, complex inputs. | No | "It probes changed functions and their callers, selects tests by coverage, and caches base runs. Complex inputs need agent-written harnesses, and my harness success rate is a measured number. Untyped, untested code gives INCONCLUSIVE." | E2 harness feasibility. |
| 13 | "Cost?" | Many test runs. | No | "Measured per check: LLM spend and sandbox minutes, p50 and p90, and cost per confirmed defect against the LLM-review baseline." | E4. |
| 14 | "Why MCP?" | Could look like box-ticking. | Partly | "Coding agents call `start_check` before they say they're done. MCP is how agents get tools. It deliberately has no approve or answer tool, so an agent can't approve its own work." | — |
| 15 | "Why not LangGraph?" | Brief suggests frameworks. | — | "After the human answers, the rest is deterministic. There's no LLM state to resume, and LangGraph re-runs a resumed node, which would repeat sandbox calls. A persisted state machine plus a 200-line tool loop is simpler to verify." | — |
| 16 | "Would developers use it?" | Noise and latency killed earlier tools. | No | "It runs asynchronously on agent PRs and asks at most 3 questions. Google needed suppression rules to get mutant noise down to 11%. I track a 'not useful' rate. If my noise numbers are bad, I'll show them." | RQ2. |
| 17 | "What if the human is wrong?" | Unfixable in principle. | No | "Every decision is recorded with who and when, and bound to its evidence. The generated tests cite the ledger entry, so a wrong decision is reviewable and reversible." | The ledger. |
| 18 | "Why not just require coverage?" | Simple alternative. | No | "Coverage says a line ran, not that its behaviour is checked. The revert check alone shows 'tests pass even without your change', which coverage can't show. Fraser et al. found more coverage didn't help testers find more bugs." | — |

**Claims to never make without evidence:**
- "proves correctness" or "verifies the fix";
- "guarantees test adequacy";
- "tamper-proof", or "immune to prompt injection";
- "novel technique" or "first to" (the scoped "to our knowledge" claim is acceptable only after the evaluation is run);
- "independent verification via a different model family";
- any "test-strength score";
- "X% of agent patches are wrong" (PatchDiff measured divergence);
- "OpenAI found tests too weak";
- "verification is only reliable when executed (COLM/ICLR)";
- any target or threshold presented as a result;
- any number not produced by a reproducible run.

**Revised demo (about 3 minutes; face cam on throughout):**
1. **0:00** The problem, plus prior art in one sentence: "Meta's JiTTests and Testora showed asking 'was this change intended?' catches bugs; they use LLM judges. Mine uses only executed evidence and you."
2. **0:20** Scenario A, a regression:
   - the agent fixes `parse_duration`; the tests are green;
   - Integrity: base harness, sentinel OK, and the agent's new test fails on the old code, so it really tests the fix;
   - Deltas: "Option 1 / Option 2" for input `"90"`; I answer; the source is revealed: "the before-change code returned 90; the agent's version raises";
   - Verdict: **DEFECT_CONFIRMED**, with the witness and a reproduce command.
3. **1:10** Scenario B, a weak test with a correct fix:
   - a test-aware alternative survives at a boundary;
   - I choose; a test is compiled from the ledger and shown to pass on the fix and fail on the alternative;
   - I approve applying it;
   - Verdict: **NO_GAP_FOUND**, with its "does not mean" line read aloud.
4. **1:50** Scenario C, ten seconds: the agent added a `conftest.py` hook that marks everything passed; the sentinel test catches it, giving **EVIDENCE_COMPROMISED**.
5. **2:05** Code walkthrough: the verdict function and the comparison policy (canonical encoder).
6. **2:35** One decision: why there's no LLM judge (Testora 55% precision; monitors catch 42–65%). Then the evaluation table, including baselines and one case Snag missed.
