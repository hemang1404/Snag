# Falsifier: competitive and research landscape (as of 2026-12-14)

Tag legend: **VERIFIED** = fetched the primary page/paper this session. **SECONDARY** = search-result snippet or third-party aggregator, not opened at source. **MEMORY** = from model training knowledge (cutoff mid-2026), not re-checked; treat as unconfirmed.

Research budget note: about 20 tool calls. Several named products (Stryker dashboard, Codecov AI, Keploy, EarlyAI, Graphite Diamond, Sourcery, Ellipsis, Devin/Factory review) were not fetched; they are marked MEMORY or listed under Gaps.

## Q1. LLM test generation and mutation products: what each does, mutants used to judge tests?, diff-scoped?, asks humans about behaviour?

### Takeaway
Two pieces of Falsifier are now standard. Diff-scoped mutation scoring is available as tools, including one MCP server built for coding agents (MutantGate). LLM-generated "plausible" mutants used to drive test generation are shipped in open-source tools (Mutahunter) and run at scale inside Meta (ACH). Meta's Catching JiTTests is the closest existing system to Falsifier. It is diff-scoped, builds intent-aware mutants, runs tests against the diff, and asks engineers only "was this behaviour change intended?". It is internal and not available as a product.

### Cited Findings
- **Meta ACH (Automated Compliance Hardening):** it uses LLMs to generate mutants for a chosen class of faults (privacy), with "fewer, more realistic, and highly specific mutants". An LLM equivalence detector filters the mutants, with precision 0.79 and recall 0.47 alone, rising to 0.95 and 0.96 with simple preprocessing. Tests that kill the surviving mutants are generated, and engineers review the tests. Engineers accepted 73% of the generated tests, and 36% were judged privacy-relevant (Oct–Dec 2024 trial, mainly Kotlin). The system is scoped to an issue of concern, not to a diff, and no open-source release is stated. VERIFIED: [Meta Engineering, 2025-09-30](https://engineering.fb.com/2025/09/30/security/llms-are-the-key-to-mutation-testing-and-better-compliance/); paper [arXiv 2501.12862](https://arxiv.org/abs/2501.12862) (FSE Companion '25, SECONDARY).
- **Meta Catching JiTTests (closest analogue):** it runs overnight on diffs flagged as risky, using a mechanism like Diff Risk Score. In the "dodgy diff" workflow it "treats every code change as if it were a mutant/bug" and generates tests that separate the diff from its parent. In the "intent-aware" workflow an LLM infers the change's intent, builds mutants for the likely failure modes, generates tests to kill them, then runs those tests on the actual diff, and failures become "weak catches". False positives are ranked by an LLM-as-Judge ensemble plus a rule-based assessor (RubFake). It is "human-on-the-loop": engineers "only need to confirm whether an observed behavioral change was intended." Meta's figures: 589 engineers engaged (64% of outreach), a reported 60% true-positive rate, 74 serious privacy bugs caught at diff time in H1 2026, and a 20% drop in privacy SEVs. Internal only. VERIFIED: [Meta Engineering, 2026-10-29](https://engineering.fb.com/2026/10/29/security/catching-bugs-before-they-land-jittestings-human-on-the-loop-approach-at-full-scale/). Paper: [arXiv 2601.22832](https://arxiv.org/abs/2601.22832) (FSE 2026; it reports about 4x more candidate catches for change-aware methods than for hardening tests, across 22,126 tests; SECONDARY).
- **Meta TestGen-LLM (2024):** it generates tests that extend existing classes and keeps only those that build, pass reliably and raise coverage. The paper reported 75% of test cases building correctly, 57% passing reliably and 25% increasing coverage, with 73% of its recommendations accepted at Instagram/Facebook test-a-thons. It does not use mutants or diffs. MEMORY (arXiv 2402.09171).
- **Qodo Cover / qodo-cover (formerly cover-agent):** an open-source, coverage-driven LLM test generator in the TestGen-LLM style. The README says "This repository is no longer maintained" (notice dated 2025-06-15); last release 0.3.10, May 2025. SECONDARY: [github.com/qodo-ai/qodo-cover](https://github.com/qodo-ai/qodo-cover), [qaskills guide](https://qaskills.sh/blog/qodo-cover-ai-test-generation-guide). It drives on coverage, not on mutants. MEMORY.
- **Diffblue Cover / Diffblue Testing Agent:** it writes regression tests that capture *current* behaviour (Java, now Python). On PRs it "automatically updates these tests to align with the new code behavior". In other words, it bakes the agent's behaviour in and does not question it. The Testing Agent went GA in March 2026 and is marketed as working alongside Copilot and Claude Code. Diffblue's own benchmark: 80.7% line coverage vs 32.3% for Claude Code. SECONDARY: [BusinessWire 2026-03-24](https://www.businesswire.com/news/home/20260324227278/en), [Diffblue GitHub page](https://www.diffblue.com/github/), [benchmark PDF](https://www.diffblue.com/wp-content/uploads/2026/03/Diffblue_AI-Testing-Agents_Benchmark-Report_v4.pdf).
- **Mutahunter (codeintegrity-ai):** an open-source, language-agnostic tool for "LLM-based mutation testing" that injects context-aware faults with any LiteLLM model. It has a GitHub Actions example and Cobertura output, and PyPI lists releases up to 1.3.1. Star counts in third-party listings (~295) are stale. SECONDARY: [GitHub](https://github.com/codeintegrity-ai/mutahunter), [PyPI](https://pypi.org/project/mutahunter/). Its README also claims diff/changed-file scoping. MEMORY.
- **Arcmutate (PIT for Java/Kotlin):** puts mutation testing into PRs on GitHub, GitLab, Bitbucket and Azure DevOps, mutating "only modified code", with PR annotations. Mutants are syntactic operators (PIT), not LLM-generated. SECONDARY: [pitest blog](https://blog.pitest.org/dont-let-your-code-dry); the product page was only seen via a mirror, so it is unverified.
- **Other diff-scoped syntactic mutation:** cargo-mutants has `--in-diff` for PRs, SECONDARY: [mutants.rs](https://mutants.rs/pr-diff.html). Google's mutation testing at code review mutates only changed lines, SECONDARY: [Google paper PDF](https://web.eecs.umich.edu/~weimerw/2022-481W/readings/mutation-google.pdf). Stryker supports incremental/changed-file runs, and its dashboard hosts reports. MEMORY.
- **mutmut:** Python syntactic mutation testing (the Falsifier plan's baseline), with no LLM and no diff awareness by default. MEMORY. An MCP wrapper exists (see Q3).
- **Codecov AI (Sentry), Keploy, EarlyAI:** not fetched. From memory: Codecov AI generates unit tests for a PR when asked (`@codecov-ai-reviewer test`) and is coverage-oriented. Keploy records API traffic into tests/mocks and has an LLM unit-test generator derived from the cover-agent approach. EarlyAI is an IDE extension that generates JS/TS/Python unit tests. As far as I know, none uses mutants to judge adequacy or asks humans about intended behaviour. MEMORY.

### Inferences
- "LLM writes plausible wrong variants of the changed code" is no longer novel. It is the core of ACH, the intent-aware JiTTest workflow, Mutahunter, and several 2026 papers (Q4).
- "Diff-scoped mutation score for a PR" is commoditised for Java (Arcmutate), Rust (cargo-mutants) and JS/TS (MutantGate/Stryker). Python has mutmut but no polished diff-scoped PR product was found.
- Diffblue-style tools are the opposite of Falsifier. They freeze whatever the agent did into tests. That is a useful contrast for positioning.

### Gaps
- Could not confirm Mutahunter's current maintenance status or star count, or whether Arcmutate has an LLM mode.
- Codecov AI, Keploy, EarlyAI and the Stryker dashboard were not checked at source.

## Q2. AI code review and verification products: do any execute code to find counterexamples or check test adequacy of agent changes?

### Takeaway
Late 2026 review products have started *executing* PR code (Greptile TREX, CodeRabbit Verify, Jazzberry). Their aim is runtime bug finding and end-to-end checks, not measuring whether the tests constrain the change. No mainstream reviewer was found that uses mutants or asks the human to pick the intended behaviour.

### Cited Findings
- **Greptile TREX:** "runs your PR branch in a sandbox", starts services, dev servers and mocks, uses computer use on apps, and posts logs, screenshots and traces. Claim: "catches ~20% more bugs than review alone" (no methodology given). Mutants and test-adequacy judgement are not mentioned. VERIFIED: [greptile.com/trex](https://www.greptile.com/trex.md).
- **CodeRabbit Verify:** said to write test scenarios from a PR, run the app in a CodeRabbit sandbox (mostly via browser) and post recordings. It was reportedly added 2026-11-18. CodeRabbit also generates unit tests on request. SECONDARY: [HackerNoon](https://hackernoon.com/coderabbit-and-greptile-alternatives-how-to-test-prs-beyond-the-code-review).
- **Jazzberry:** clones the repo into a sandbox and writes and executes code to find bugs on each PR. SECONDARY: [Product Hunt](https://www.producthunt.com/products/jazzberry).
- **Anthropic Claude Agent SDK "PR review crew" cookbook:** every finding needs a test that shows the bug, the harness runs the test itself, and it checks that the test fails against the old code. This is execution-backed review as a public recipe. SECONDARY: [Claude cookbook](https://platform.claude.com/cookbook/claude-agent-sdk-pr-review-crew-pr-review-crew).
- **Cursor Bugbot, GitHub Copilot code review:** LLM review of PRs for logic, performance and security bugs. No evidence found of test generation or mutation features. SECONDARY: [Cursor guide](https://cursor.com/guides/ai-code-review), [Cursor blog](https://cursor.com/blog/building-bugbot).
- **Qodo (Merge / PR-Agent):** rebuilt its reviewer as a multi-agent system in Feb 2026, including a test-coverage agent. SECONDARY: aggregator results in the same search ([composio](https://composio.dev/blog/best-ai-powered-code-review-tools-in-2026)). PR-Agent has a `/test` command that generates tests. MEMORY.
- **Claude Code `/security-review`, Graphite Diamond, Sourcery, Ellipsis, Devin/Factory review:** from memory, these are LLM read-only review with no mutation-based adequacy check. MEMORY, not verified.

### Inferences
- "We actually run the code" is quickly becoming table stakes for premium reviewers, so execution alone is not a differentiator.
- None of these tools reports "your tests would also accept these wrong versions." That adequacy framing remains open in commercial review.
- These vendors could add it cheaply. Greptile and CodeRabbit already have sandboxes and test generation.

### Gaps
- Did not open CodeRabbit, Copilot, Graphite, Sourcery, Ellipsis or Devin/Factory changelogs; capabilities beyond the above are unverified.

## Q3. MCP servers for testing, mutation and verification: does any expose "do the tests constrain this change"?

### Takeaway
Yes, in syntactic form. MutantGate is an MCP server pitched at coding agents that returns a diff-scoped mutation score and the surviving mutants, and it has a paid tool that writes an agent fix prompt for each survivor. Python has a mutmut MCP wrapper. None found uses LLM-plausible variants, differential witnesses or human intent questions.

### Cited Findings
- **MutantGate (luckystore1/mutantgate, MIT):** "Diff-scoped mutation testing for pull requests and coding agents." MCP tools are `mutantgate_scope`, `mutantgate_scan` (diff score, verdict, survivors; free) and `mutantgate_fix_prompt` (Pro). It is TS/JS only via StrykerJS; "Python, Go, and Java adapters are not shipped". It ships as a CLI, GitHub Action, MCP server and agent skill for Claude Code, Codex and Cursor. Listing dated 2026-12-06. Self-reported diff score rises from 52.9% to 91.2%. VERIFIED (listing page): [LobeHub](https://lobehub.com/mcp/luckystore1-mutantgate).
- **mutmut-mcp (wdm0006):** wraps mutmut. It runs sessions, lists surviving mutants, suggests coverage gaps and reruns survivors. SECONDARY: [Glama](https://glama.ai/mcp/servers/@wdm0006/mutmut-mcp/blob/3087349d677cf1a765cbfa3186e3e1df84c0c664/README.md).
- **Chaos-MCP (AraneaDev):** runs sandboxed mutation tests on a copy of the workspace. Tools are `audit_code_resilience`, `triage_test_coverage` and `estimate_audit`; installed from source only. SECONDARY: [Glama](https://glama.ai/mcp/servers/AraneaDev/Chaos-MCP).
- **PMAT (paiml):** a code-quality toolkit with MCP tools `mutation_test` and `mutation_predict`. SECONDARY: [docs.rs](https://docs.rs/crate/pmat/3.28.2/source/examples/cli-usage/mutation-testing-example.md).
- **Official MCP registry:** a search for "mutation" returned only one keyword-stuffed entry (`ai.homouniversalis/...mutation-testing...`, a "cryptographic notary and AST verifier", v1.14.1, 2026-12-02). None of the servers above appeared on that page. VERIFIED: [registry API query](https://registry.modelcontextprotocol.io/v0/servers?search=mutation) (first page only).
- **Blog pattern "Kill mutants in the agent's diff":** a CI gate for agent patches. It uses rule-based mutations on changed lines, coverage contexts to choose tests, a flaky-test quarantine, and verdicts `killed_all` / `survivors` / `no_evidence`. It is MonkeyCode product outreach and gives no repo link. VERIFIED: [DEV.to](https://dev.to/gitpy_4124/kill-mutants-in-the-agents-diff-3ji8).

### Inferences
- A `check_acceptance` MCP tool that returns "surviving mutants on the diff" overlaps directly with MutantGate's `mutantgate_scan`. The MCP surface on its own is not a differentiator.
- The gap left open is Python, LLM-plausible variants with a proven behavioural witness, and a human intent decision that turns into a test.

### Gaps
- Did not search the awesome-mcp-servers lists directly or page through the registry. Stars and real adoption of MutantGate and Chaos-MCP are unknown.

## Q4. Research prototypes 2024–2026: agents verifying agents' changes, test adequacy for AI code, mutants plus human intent

### Takeaway
Academia has covered most of Falsifier's mechanics. The closest are Testora (differential execution of the PR versus its parent, with the LLM deciding intended vs unintended), JiTTests (above), SWE-ABS and mutation-guided augmentation (adversarial mutant patches to harden benchmark tests), and "Who Verifies the Builder?" (an independent verifier with mutation, PBT and fuzzing, and a human making the release decision). One combination is still uncommon in what I found: a *human* answers a concrete witness-based intent question, and the answer becomes a test.

### Cited Findings
- **Testora (Pradel, ICSE 2026):** an LLM generates usage examples for the changed code, which are run on the pre-PR and PR builds and compared. An LLM uses the PR title, description and discussion to classify each difference as intended or unintended. Over 1,274 PRs (keras, marshmallow, pandas, scipy) it found 19 regressions and 11 coincidental fixes; 11 of 13 reported were confirmed and 9 fixed. The classifier scored precision 55% and recall 67%. Cost was "$0.003 per PR" in LLM spend, plus about 12.3 min of compute. VERIFIED: [arXiv 2503.18597](https://arxiv.org/html/2503.18597v3).
- **ChaCo, Change And Cover (Zhou, Paltenghi, Kim, Pradel; Jan 2026):** PR-scoped, LLM-written regression tests for untested changed lines, with a reviewer summary. Over 145 PRs, about 30% reached full patch coverage at about $0.11 per PR, and 8 of 12 submitted tests were merged. It does not use mutants. VERIFIED: [arXiv 2601.10942](https://arxiv.org/abs/2601.10942v1).
- **SWE-ABS (Feb 2026):** coverage-driven augmentation plus adversarial mutant patches. It strengthened 50.2% of SWE-bench Verified instances, rejected 19.78% of previously passing patches, and dropped the top agent's score from 78.80% to 62.20%. SECONDARY: [arXiv 2603.00520](https://arxiv.org/pdf/2603.00520).
- **Mutation-guided test augmentation for SWE-bench (Apr 2026):** a passing agent patch can still be wrong under weak tests, and benchmark reliability "depends … equally on test adequacy". SECONDARY: [arXiv 2604.01518](https://arxiv.org/abs/2604.01518).
- **SWE-Mutation (ACL Findings 2026):** a benchmark of whether LLM- or agent-written tests catch mutated solutions; Claude Code is among the frameworks evaluated. The best model reaches only 10.20% verification and 36.15% detection. SECONDARY: [arXiv 2605.22175](https://arxiv.org/html/2605.22175v1).
- **"All Smoke, No Alarm" (Jun 2026):** counts of agent-authored test files overstate how much they actually verify. SECONDARY: [arXiv 2606.18168](https://arxiv.org/html/2606.18168v1).
- **"Who Verifies the Builder?" (Sion and April, Oct 2026):** proposes an "assurance plane that is structurally independent of the build plane", with a Verification Contract, spec-first and implementation-aware phases (mutation, PBT, fuzzing), and a human release decision. A fresh-context verifier found more of 46 seeded faults than the builder's own tests. **"A verifier from another provider did not add detection."** The code is at github.com/besionisrael/assure-harness. VERIFIED (abstract): [arXiv 2610.28667](https://arxiv.org/abs/2610.28667).
- **Test-aware LLM mutant generation (ESEM 2026):** feeding the existing tests to the LLM produces fewer, more informative mutants. SECONDARY: [LIPIcs ESEM 2026](https://drops.dagstuhl.de/storage/00lipics/lipics-vol394-esem2026/LIPIcs.ESEM.2026.49/LIPIcs.ESEM.2026.49.pdf).
- **Meta "Harden and Catch" research agenda:** sets out the hardening vs catching distinction and the open problem of judging which failing tests are true catches. SECONDARY: [arXiv 2504.16472](https://arxiv.org/pdf/2504.16472).

### Inferences
- The "Who Verifies the Builder?" result directly challenges Falsifier's design choice that the adversary must come from a different model family. That paper found no added detection from another provider; context independence mattered. Falsifier should run that ablation and not assert the claim.
- Testora's 55% classifier precision is the best argument for Falsifier's human-decides step. When an LLM decides intent, about half of its flags are false positives.
- PatchDiff, UTBoost and SWE-ABS make the problem statement well supported. They also mean "tests pass ≠ correct" is now a familiar point, not a new insight.

### Gaps
- Did not read the full JiTTest paper or the assure-harness repo. The search found no prototype that pairs LLM mutants with a per-witness human intent question; that is absence of evidence, not proof.

## Q5. Adoption signals: complaints about mutation testing and AI test generation

### Takeaway
The pain points are consistent: equivalent mutants (noise), compute cost, tests that mirror the bug or are tautological, and coverage numbers that overstate test strength. Meta's own systems needed LLM judges plus rule-based filters to reach a reported ~60% true-positive rate. Falsifier's false-alarm rate will decide whether people adopt it.

### Cited Findings
- Equivalent mutants remain a core obstacle. Meta built a dedicated equivalence detector (0.79 precision and 0.47 recall before preprocessing). VERIFIED: [Meta Engineering](https://engineering.fb.com/2025/09/30/security/llms-are-the-key-to-mutation-testing-and-better-compliance/).
- JiTTests needed an LLM-judge ensemble plus a rule-based assessor to rank catches, and engineers still report only a "60% rate of true positives". VERIFIED: [Meta Engineering](https://engineering.fb.com/2026/10/29/security/catching-bugs-before-they-land-jittestings-human-on-the-loop-approach-at-full-scale/).
- LLM-generated tests can reach 100% line and branch coverage with a 4% mutation score (HumanEval-Java subject). SECONDARY: [arXiv 2506.02954](https://arxiv.org/html/2506.02954v4).
- A practitioner anecdote: AI-written code had 92% coverage, but its AI-written tests encoded the same bug, so the author recommends diff-only mutation in CI. This is a single anecdote, and its "15–25% higher survival" figure has no data behind it. SECONDARY: [HackerNoon](https://hackernoon.com/your-ai-generated-code-tests-might-be-lying-to-you).
- In a study of AI coding agents in scientific research, falsification (mutation-style) testing was "likely the bottleneck" for cost, and intentionally broken code could still produce the expected outputs. SECONDARY: [arXiv 2611.23334](https://arxiv.org/pdf/2611.23334).
- The DEV.to agent-diff gate author lists equivalent-mutant noise, syntax-breaking text mutations, and the cost of a full coverage run per patch. VERIFIED: [DEV.to](https://dev.to/gitpy_4124/kill-mutants-in-the-agents-diff-3ji8).
- Qodo stopped maintaining its open-source coverage agent in June 2025. This is a weak signal that standalone LLM test generation did not hold up as an open-source product. SECONDARY: [qodo-cover README](https://github.com/qodo-ai/qodo-cover).

### Inferences
- Developers will judge Falsifier on how often a card is a real question versus noise. A false-alarm rate measured on control kind B is the number that matters most.
- Asking a human for every survivor does not scale. Meta deliberately moved to "human-on-the-loop" and only contacts engineers for high-ranked catches.

### Gaps
- Found no developer survey or HN/Reddit thread data quantifying mutation-testing or AI-test complaints.

## Implications for Falsifier

**Commoditised or done by others:**
- Diff-scoped mutation scoring (Arcmutate, cargo-mutants, MutantGate).
- An MCP tool that tells a coding agent which mutants survived on its diff (MutantGate `mutantgate_scan` plus `fix_prompt`, built for Claude Code, Codex and Cursor).
- LLM-generated realistic mutants (ACH, Mutahunter, ESEM 2026).
- Differential execution of a PR against its parent (Testora).
- PR-scoped LLM test augmentation (ChaCo, Codecov AI, Diffblue).
- Running PR code in a sandbox during review (Greptile TREX, CodeRabbit Verify, Jazzberry).
- The overall idea of asking "was this behaviour change intended?" (Meta JiTTests, at scale but internal).

**Strongest defensible differentiation (narrow):**
1. The verdict is decided by execution and a human, never an LLM judge. Testora (55% precision) and JiTTests (LLM-judge ensemble, 60% true positives) both rely on LLM judgement. Falsifier's only LLM outputs are proposals, and every card carries a witness input proved by execution.
2. The human's answer turns into a test that has been verified to kill the variant (it passes on the chosen behaviour and fails on the other). That closes the loop where JiTTests stops at reporting.
3. Bidirectional rejection: the human can pick the variant's behaviour, which REJECTs the agent's fix. Mutation tools assume the code is right and only judge the tests.
4. It is packaged for Python agent workflows with a test-tampering tripwire. MutantGate is TS-only and syntactic.

**Risks to state honestly:**
- The cross-family adversary claim is contradicted by arXiv 2610.28667.
- The idea is close to unpublished-product versions of Meta JiTTests.
- MutantGate could add LLM mutants cheaply.

**Recommended positioning:** do not pitch it as "LLM mutation testing" or "AI test generation". Pitch it as "an open, Python, MCP-callable version of Meta's JiTTest idea in which no LLM decides the verdict: every flag is a witness proved by execution, the human resolves the spec question, and the answer becomes a verified test." Lead the evaluation with the false-alarm rate (kind B) and compare against mutmut and a MutantGate/Testora-style LLM-judge baseline. Cite JiTTests and Testora as prior art rather than leaving reviewers to find them.
