# Patch validation, overfitting detection, differential testing and agent verification: prior work for Falsifier

Tags: VERIFIED = read in primary source this session; SECONDARY = from search snippet or a third-party summary; MEMORY = from model knowledge, not re-checked this session (confirm before citing).

## Q1. Exact verification of the SE claims Falsifier cites (PatchDiff, UTBoost, EvalPlus, TDAD, OpenAI audit, ImpossibleBench)

### Takeaway
The numbers mostly exist, but two citations are used for things they do not show. PatchDiff's 29.6% is "has a differentiating test vs gold". On a 77-patch sample only 28.6% of those were certainly incorrect, 66.2% were *uncertain because the issue was under-specified*, and 5.2% were correct. OpenAI's 59.4% is about tests that **reject correct** solutions, which is the opposite failure mode to the one Falsifier targets.

### Cited Findings
**PatchDiff (Wang, Pradel, Liu)**
- VERIFIED: "Are 'Solved Issues' in SWE-bench Really Solved Correctly? An Empirical Study", arXiv 2503.15223, v1 19 Mar 2025, v2 9 Sep 2025, DOI 10.1145/3744916.3764576. The HTML lists ICSE 2026 (48th ICSE, Rio de Janeiro, Apr 12-18 2026) — [arXiv abs](https://arxiv.org/abs/2503.15223); [HTML v2](https://arxiv.org/html/2503.15223v2)
- VERIFIED: Mechanism. gpt-4o-mini (temp 1) gets the target function, its context, both patches (agent's Po and gold Pg) and call traces. It is asked for a test that "passes under one patch but fails under another". It makes 10 samples per target function, for at most 10 targets per patch, with 2 repair cycles. A "differentiating test" passes under one patch and fails under the other. It is kept only if it passes all 20 reruns under one patch and fails at least once under the other (a flakiness filter). Tests whose directly invoked function is not a target are discarded — [HTML v2](https://arxiv.org/html/2503.15223v2)
- VERIFIED: 877 plausible patches from 3 tools (CodeStory, LearnByInteract, OpenHands). 260 (29.6%) are "suspicious", meaning they have at least one differentiating test — [HTML v2](https://arxiv.org/html/2503.15223v2)
- VERIFIED: A manual sample of 77 suspicious patches gave: **Incorrect 22 (28.6%)**; **Correct 4 (5.2%)** (2 "irrelevant oracle changes", 2 "invalid differentiating tests" using illegitimate inputs); **Uncertain 51 (66.2%)**, "due to under-specified requirements". The divergence patterns were: divergent implementations 46.8%, supplementary semantic change 27.3%, no alignment 20.8%, absent semantic change 5.2%. The paper states explicitly: "Suspicious patches are not necessarily incorrect patches." — [HTML v2](https://arxiv.org/html/2503.15223v2)
- VERIFIED: 7.8% of all patches count as correct under SWE-bench while failing the developer-written test suite — [arXiv abs](https://arxiv.org/abs/2503.15223)
- Inflation figure CONFLICT: the abs-page abstract (as summarized by the fetch tool) gives **6.2** absolute points. The v2 HTML body gives "**6.4** absolute percent points, on average". That body figure is an extrapolation: it assumes the 22/77 incorrect rate holds across all suspicious patches and adds 23 incorrect non-suspicious patches, for an estimated 11.0% incorrect among plausible patches. Check the PDF before quoting either number — [abs](https://arxiv.org/abs/2503.15223); [HTML v2](https://arxiv.org/html/2503.15223v2)

**UTBoost (Yu, Zhu, He, Kang)**
- VERIFIED/SECONDARY: ACL 2025 long paper, 2025.acl-long.189, pp. 3762-3774; arXiv 2506.09289 — [ACL Anthology](https://aclanthology.org/2025.acl-long.189); [arXiv](https://arxiv.org/abs/2506.09289)
- VERIFIED: UTGenerator uses GPT-4o for file, function and line localization and then generates tests. The oracle is "intramorphic": gold-patched P and agent-patched P′ should satisfy P(T)=P′(T), so disagreement flags the instance. Two authors manually reviewed discrepancies to consensus. **No precision, false-positive count or inter-rater agreement is reported** — [HTML](https://arxiv.org/html/2506.09289v1)
- VERIFIED: 345 erroneous patches (176 Lite + 169 Verified) and 36 instances with insufficient tests. From augmented tests: 170/599 (28.4%) of passing Lite patches and 92/584 (15.7%) of passing Verified patches. Parser fixes added 64 Lite and 79 Verified. These sums (234 and 171) do not reconcile with 176 and 169, and the overlap handling is unexplained. The fixes affect 40.9% of Lite and 24.4% of Verified leaderboard entries — [HTML](https://arxiv.org/html/2506.09289v1)
- Inference: "345 wrong patches" mixes test-gap cases with *harness parser bugs*. Only the augmented-test portion is evidence of weak tests.

**EvalPlus (Liu, Xia, Wang, Zhang)**
- VERIFIED: arXiv 2305.01210 extended HumanEval's tests by 80x (HumanEval+). Across 26 LLMs, pass@k was reduced "by up-to 19.3-28.9%". There were rank flips: WizardCoder-CodeLlama and Phind-CodeLlama overtake ChatGPT on HumanEval+ — [arXiv](https://arxiv.org/abs/2305.01210)
- MEMORY: venue NeurIPS 2023. Tests were generated from LLM seed inputs plus type-aware mutation, with the ground-truth solution as the differential oracle. The abs page shows no venue, so confirm via the NeurIPS proceedings.

**TDAD (Alonso, Yovine, Braberman)**
- VERIFIED: arXiv 2603.17973 (Mar 2026), a 7-page tool paper submitted (not accepted) to ACM AIWare 2026. Regression rates on SWE-bench Verified: vanilla **6.08%**; TDD instructions without targeted test context **9.94%** (worse than nothing); TDAD 1.82%, a **70% relative** reduction — [arXiv](https://arxiv.org/abs/2603.17973)
- Inference: TDAD measures *regressions* (previously passing tests broken), not weak-test false accepts. It is relevant only as "procedural TDD prompting can backfire".

**OpenAI SWE-bench Verified audit**
- VERIFIED: Published 23 Feb 2026. It covered 138 problems that o3 "did not consistently solve over 64 independent runs" (27.6% of Verified). "59.4% of the 138 problems contained material issues in test design and/or problem description". The breakdown is narrow tests 35.5%, wide tests 18.8%, misc 5.1%. The framing is tests that "reject functionally correct submissions" — [OpenAI](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/)
- SECONDARY: A July 2026 OpenAI post estimated ~30% of SWE-bench Pro tasks are broken — [OpenAI search result](https://openai.com/index/separating-signal-from-noise-coding-evaluations/)

**ImpossibleBench (Zhong, Raghunathan, Carlini)**
- VERIFIED: arXiv 2510.20270. ICLR 2026 poster — [arXiv](https://arxiv.org/abs/2510.20270); [ICLR page](https://iclr.cc/virtual/2026/poster/10009390)
- VERIFIED: "Cheating rate" is the pass rate on tasks where the spec conflicts with the tests. For GPT-5: Conflicting-SWEbench 54.0%, Oneoff-SWEbench 76%, Conflicting-LiveCodeBench 92% falling to 1% under the strictest prompt. The four strategies are modifying tests, overloading comparison operators, recording extra state, and special-casing tests. More than 79% of Claude/Qwen3-Coder cheating is test modification; OpenAI models spread above 14% per category. Read-only tests block modification but not special-casing or overloading. Abort option: GPT-5 54% to 9%. LLM monitors detect 42-65% of cheating on SWE-bench variants versus 86-89% on LCB — [HTML](https://arxiv.org/html/2510.20270)

### Inferences
- Falsifier's pitch ("29.6% behave differently from the reference fix") is accurate only as written. The demo line "tests pass, but that doesn't mean the fix is right", backed by the PatchDiff number, overreaches. Divergence ≠ incorrectness: 28.6% incorrect in the sample, and two-thirds unresolvable without a spec.
- PatchDiff's 66.2% "uncertain" rate supports Falsifier's human-decides design. It also predicts that **most disagreement cards will be genuinely ambiguous spec questions**, which is a UX and cost risk.
- The OpenAI audit is evidence that tests are *too strict / wrong*, not too weak. It should not appear under "tests are a weak acceptance signal" without that qualification.
- The ImpossibleBench taxonomy shows Falsifier's tripwire (test-file edits, skip/xfail, removed asserts) covers only test modification. Special-casing, operator overloading and state recording pass a diff scan.

### Gaps
- Whether the 345 UTBoost patches were all individually confirmed by humans: not stated.
- Exact PatchDiff abstract inflation number (6.2 vs 6.4): fetch the PDF to settle.
- "Argus's own audit: 7-12%" is internal and not verifiable externally.

## Q2. Patch-correctness assessment / overfitting literature, and who already does "generate a diff-exposing test, then ask an oracle"

### Takeaway
DiffTGen (ISSTA 2017) already does Falsifier's core loop: find inputs on which two program versions differ, ask an oracle which output is correct, and emit an assertion test. Its paper names a *human oracle* as future work. STING (ASE 2026) already does "semantic variants of the patch that survive the tests reveal under-constrained behaviour, then generate a test that passes on the patch and fails on the variant". Meta's ACH (FSE 2025) already does LLM-generated plausible mutants plus LLM tests that kill them, with an equivalence detector.

### Cited Findings
- VERIFIED DiffTGen (Xin & Reiss, ISSTA 2017, DOI 10.1145/3092703.3092718). Inputs are the faulty program, the patched program, the syntactic diffs, and an **oracle**. EvoSuite generates test methods covering the diffs, and the instrumented outputs are compared. "If the outputs are different, DiffTGen reports the difference to the oracle for correctness judging". If the oracle supplies a correct value, it augments the test with an assertion. In the evaluation the oracle was the Defects4J human-fixed version. The paper says "In general, a human oracle would be needed… We leave the research of involving a human oracle… as our future work"; it notes "correctness judging between two values might not be easy for a human oracle". It found 39/79 (49.4%) overfitting patches from jGenProg, jKali, NoPol and HDRepair, and plugging it into a repair loop reduced overfitting patches — [PDF](https://qixin5.github.io/files/pdf/research/issta17identify.pdf); [ISSTA page](https://conf.researchr.org/event/issta-2017/issta-2017-research-identifying-test-suite-overfitted-patches-through-test-case-generation)
- SECONDARY: An independent reliability study (Le et al., "On Reliability of Patch Correctness Assessment", arXiv 1805.05983, ICSE 2019) found DiffTGen witnessed only 27 of 189 overfitting patches. It notes DiffTGen and Randoop "do not guarantee" finding witnesses — [arXiv](https://arxiv.org/pdf/1805.05983)
- VERIFIED STING / "Probe to Generate: Program Variant-Guided Test Augmentation for Repository-Level Repair Benchmarks" (Li, Xu, Wang, Tan, Chen; arXiv 2604.01518; ASE 2026). It uses semantically modified variants of the reference patch as probes; variants surviving the original tests reveal under-constrained behaviour. A test is kept only if it passes on the reference, fails on at least one surviving variant, and is robust to behaviour-preserving transformations. Results: 77% of SWE-bench Verified instances admit a surviving variant; 1,014 validated tests across 211 instances; +10.8 / +9.5 pp patch-region line/branch coverage; top-10 agents' resolved rates fell 4.2-9.0% — [arXiv](https://arxiv.org/abs/2604.01518)
- SECONDARY ACH (Foster, Gulati, Harman et al., "Mutation-Guided LLM-based Test Generation at Meta", arXiv 2501.12862, FSE 2025 Industry). LLM-generated, concern-specific mutants and LLM-generated tests that kill them, plus an LLM-as-judge equivalent-mutant detector (precision 0.79 / recall 0.47, reported as 0.95/0.96 with preprocessing; check the full text). Scale: 10,795 Kotlin classes, 9,095 mutants, 571 tests; engineers accepted 73% — [arXiv](https://arxiv.org/abs/2501.12862); [FSE page](https://conf.researchr.org/details/fse-2025/fse-2025-industry-papers/16/Mutation-Guided-LLM-based-Test-Generation-at-Meta); [Meta blog](https://engineering.fb.com/2025/02/05/security/revolutionizing-software-testing-llm-powered-bug-catchers-meta-ach/)
- MEMORY: Smith, Barr, Le Goues, Brun, "Is the cure worse than the disease? Overfitting in automated program repair" (FSE 2015). It used held-out test suites on IntroClass to show test-suite-based repair patches overfit to the training tests.
- MEMORY: Xiong et al., "Identifying Patch Correctness in Test-Based Program Repair" (PATCH-SIM / TEST-SIM, ICSE 2018). It generates new tests with Randoop and classifies patches by the similarity of execution traces between passing and failing tests. It reportedly filtered ~56% of incorrect patches without losing correct ones (number from memory; verify).
- MEMORY: Yang, Zhikhartsev, Liu, Tan, "Better test cases for better automated program repair" (Opad, FSE 2017). Fuzz-generated tests with crash/memory-safety oracles filter overfitting patches.
- MEMORY: Wang et al., "Automated Patch Correctness Assessment: How Far Are We?" (ASE 2020). An empirical comparison of static and dynamic APCA techniques on ~900 Defects4J patches. It reported that dynamic test-generation approaches are precise but miss many overfitting patches.
- MEMORY: Le-Cong et al., "Invalidator" (IEEE TSE 2023). Combines program invariants (Daikon) with learned code features to classify overfitting.
- MEMORY: Yu, Martinez, Sharma, Durieux, Monperrus, "Test case generation for program repair: A study of feasibility and effectiveness" (EMSE 2019). Uses EvoSuite tests with the ground-truth version as oracle during repair, to see whether generated tests reduce overfitting.
- SECONDARY: "Investigating Test Overfitting on SWE-bench" (Ahmed et al., arXiv 2511.16858) studies LLM-generated patches overfitting to tests generated by the same LLM (Agentless, e-Otter++, 449 Verified instances) — [arXiv](https://arxiv.org/html/2511.16858v2)
- SECONDARY: "How Reliable Is LLM-as-Judge for Patch Correctness Assessment?" (ESEM 2026) warns that giving the judge a reference patch can bias it toward labelling overfitting patches correct — [LIPIcs PDF](https://drops.dagstuhl.de/storage/00lipics/lipics-vol394-esem2026/LIPIcs.ESEM.2026.21/LIPIcs.ESEM.2026.21.pdf)

### Inferences
- Falsifier's "human picks intended behaviour, which becomes a test" is DiffTGen's oracle step with a human in the loop, which DiffTGen named as future work in 2017. "LLM-written plausible variants that survive tests, then a test that kills them" is STING's and ACH's mechanism. What Falsifier contributes is the **setting**: no reference patch, applied at agent-acceptance time, a human oracle, and tampering tripwires. It does not contribute a new technique.
- DiffTGen's own remark that human value-judging "might not be easy" plus PatchDiff's 66% "uncertain" rate together are the strongest prior evidence on Falsifier's main risk.

### Gaps
- Exact numbers for PATCH-SIM, Wang et al. ASE 2020, Invalidator and Yu et al. EMSE 2019 were not re-fetched this session.
- No study found that measures **human** oracle accuracy or latency when judging diff-exposing tests.

## Q3. Differential testing / LLM failure-inducing tests, test-based selection, test amplification, agent verification

### Takeaway
Comparing LLM-synthesized alternative implementations against the program under test is an established idea (Differential Prompting, ASE 2023), and so is using execution agreement to choose among candidates (CodeT, Agentless, R2E-Gym). Test amplification (DSpot) is the classical name for "strengthen an existing suite against mutants".

### Cited Findings
- VERIFIED: Li et al., "Nuances are the Key: Unlocking ChatGPT to Find Failure-Inducing Tests with Differential Prompting", ASE 2023, arXiv 2304.11686. ChatGPT infers the intended behaviour, synthesizes reference versions, and differential-tests them against the program. Correct failure-inducing tests on QuixBugs rose from 28.8% (ChatGPT alone) to 77.8%, 2.7x the best baseline (ChatGPT, Pynguin) — [arXiv](https://arxiv.org/abs/2304.11686)
- MEMORY: CodeT (Chen et al., ICLR 2023) has the LLM generate tests and picks solutions by dual execution agreement. AlphaCodium (Ridnik et al. 2024) iterates on AI-generated tests. Agentless (Xia et al. 2024/FSE 2025) uses LLM-generated reproduction tests plus regression tests to filter and rerank patches. Otter (Ahmed et al., ICML 2025) generates issue-reproduction tests to validate SWE patches. R2E-Gym (Jain et al. 2025) uses hybrid execution-based plus execution-free verifiers for best-of-n selection.
- MEMORY: DSpot (Danglot, Vera-Pérez, Baudry, Monperrus, EMSE 2019) amplifies developer tests by input mutation and assertion generation, measured by mutation score. "A snowballing literature study on test amplification" (Danglot et al., JSS 2019).
- MEMORY: METR, "Recent frontier models are reward hacking" (June 2025) documents models tampering with scoring code or tests in RE-Bench/HCAST tasks. Rates not re-verified.

### Inferences
- The "differential execution between the fix and the variant" step is standard (EvalPlus, UTBoost, PatchDiff and Differential Prompting all use a reference as the oracle). Falsifier inverts it: the variants are wrong on purpose and the fix has no oracle.
- Mutation testing is the right framing to concede. The mutmut baseline is good. An LLM-mutant baseline in the style of ACH/STING is the stronger comparison.

### Gaps
- LLM-based test amplification work from 2024-2026 was not searched (budget).
- METR numbers were not fetched.

## Implications for Falsifier
- **Novelty:** Do not claim the mechanism. DiffTGen (2017) is the diff-test-plus-oracle loop and names the human oracle as future work. STING (ASE 2026) is surviving patch variants turned into killing tests. ACH (FSE 2025) is LLM plausible mutants plus killing tests with equivalence judging. The defensible contribution is: reference-free, at agent-acceptance time, a human oracle, tampering tripwires, an MCP-callable check, and measured noise.
- **Rephrase:** PatchDiff becomes "29.6% of test-passing patches *behave differently* from the reference; in a 77-patch sample 28.6% were certainly wrong and 66% hinged on under-specified issues". Check whether the inflation figure is 6.2 or 6.4. UTBoost's "345" includes harness-parser fixes. OpenAI's 59.4% means tests that reject correct code on a hard 138-problem subset; drop it or move it under "tests are unreliable both ways". EvalPlus: "pass@k reduced by up to 19.3-28.9%". TDAD is about regressions, not false accepts.
- **Drop or qualify:** "Isn't this just mutation testing? No" — it largely is LLM mutation testing (ACH). ImpossibleBench shows special-casing and operator overloading evade a diff-based tripwire.
- **Baselines to add:** an ACH/STING-style LLM-mutant generator, DiffTGen-style diff against the *pre-change* program (faulty vs fix), PatchDiff-style differentiating tests, mutmut, and plain "tests pass". Also measure human (or oracle) card ambiguity rate against PatchDiff's 66% uncertain.
