# Mutation testing (classical and LLM-generated) as prior work for Falsifier

Tags: VERIFIED = I read the primary source (abstract, HTML full text, or text extracted from the author PDF) in this session. SECONDARY = search-engine summary or a citing paper, not the original. MEMORY = from training knowledge, not re-checked this session; treat the numbers as approximate and check them before quoting.

Note on method: two author PDFs (Google TSE 2021, Kiele et al. ESEM 2026) were downloaded by WebFetch and their text was pulled out with a stdlib zlib parser. Ligatures such as "fi" and some symbols (×, ~, –) were lost, so a few numbers are flagged as garbled where that matters.

---

## Q1. LLM-generated mutants: what primary sources report (realism, equivalents, non-compiling, duplicates, cost, targeting)

### Takeaway
LLM mutants detect or couple to more real faults than rule-based operators. They are also much less valid: about a third do not compile, they have several times more duplicates, and they have somewhat more equivalents. Industry practice (Meta ACH) and a 2026 study (Kiele et al.) already do what Falsifier proposes: a few targeted, "plausible" LLM mutants made relevant by giving the model the concern and the existing tests. That leaves little room for a novelty claim about the variants themselves.

### Cited Findings
**Meta ACH, "Mutation-Guided LLM-based Test Generation at Meta" (Foster, Gulati, Harman, Harper, Mao, Ritchey, Robert, Sengupta; arXiv 2501.12862, Jan 2025; comments say submitted to FSE 2025 Industry Track)**
- VERIFIED: ACH ran on 10,795 Android Kotlin classes across 7 Meta platforms. It generated 31,677 mutants, of which 9,095 (29%) "build and pass", and it produced 571 privacy-hardening tests. The paper does not report the build-failure count separately. — [arXiv HTML](https://arxiv.org/html/2501.12862)
- VERIFIED: Of the 9,095 viable mutants, 2,246 (25%) were syntactically identical to the original, 1,016 (11%) were judged equivalent by the LLM agent, 1,173 (13%) got no answer, and 4,660 (51%) were judged non-equivalent. In a 381-mutant human-labelled sample, 137 (36%) were truly equivalent. — [arXiv HTML](https://arxiv.org/html/2501.12862)
- VERIFIED: The LLM equivalence detector scored precision 0.79 / recall 0.47 (with "unsure" counted as equivalent). With "simple pre-processing", which strips the comments the generator inserted (called "misleading comments", 24% of the sample), it scored 0.95 / 0.96. — [arXiv abs](https://arxiv.org/abs/2501.12862); [HTML](https://arxiv.org/html/2501.12862)
- VERIFIED: How mutants are made concern-specific: a "Make a fault" agent is prompted with a text summary of the concern (privacy), the class under test, the existing test class, and an example diff of a past fault ("similar to {diff}"). The paper describes the result as "relatively few, highly specific mutants, by design". — [HTML](https://arxiv.org/html/2501.12862)
- VERIFIED: Humans judge the tests, not the mutants. In test-a-thons, engineers accepted 140/191 tests (73%) and rated about 36% privacy-relevant. 277/571 tests (49%) added no line coverage. Researchers, not engineers, labelled the equivalence sample. The model was Llama 3.1 70B, and no cost was reported. — [HTML](https://arxiv.org/html/2501.12862)
- VERIFIED: The paper says LLM mutants have more trivially equivalent cases than rule-based ones (25% syntactically identical versus roughly 10–15% for rule-based, per the paper). Generated faults are "bimodal", and some were "related to the general class of fault" but not the specific instance. — [HTML](https://arxiv.org/html/2501.12862)

**Wang, Chen, Deng, Lin, Harman, Papadakis, Zhang, "A Comprehensive Study on Large Language Models for Mutation Testing" (arXiv 2406.09843; v1 June 2024 titled "An Exploratory Study on Using LLMs for Mutation Testing"; v5 revised 22 Jan 2026; no peer-reviewed venue listed on arXiv)**
- VERIFIED: The study uses 851 real Java bugs (605 from Defects4J 2.0, 246 from ConDefects, the latter collected Mar–Jun 2024 to reduce leakage). Models: GPT-3.5-Turbo, GPT-4o, GPT-4o-mini, StarChat-β-16b, CodeLlama-13b, DeepSeek-Coder-V2-236b, and DeepSeek-V3-671b. Baselines: PIT, Major, LEAM, μBERT, BugFarm, and LLMorpheus. — [arXiv HTML v5](https://arxiv.org/html/2406.09843v5)
- VERIFIED, with an internal discrepancy: the v5 abstract says real-fault detection is 87.98% (LLM) vs 41.64% (rule-based), and that LLM mutants are worse on non-compilability (+26.60 pp), duplicates (+10.14 pp) and equivalents (+3.51 pp). The v5 HTML body says 76.47% vs 44.15%, +32.73 pp non-compilable, +9.38 pp duplicates, +3.64 pp equivalents. Weighted averages in the body: rule-based approaches have 99.90% compilable, 0.00% duplicates and 1.10% equivalents; LLM approaches have 67.17%, 9.38% and 4.74%. — [abs](https://arxiv.org/abs/2406.09843); [HTML v5](https://arxiv.org/html/2406.09843v5)
- VERIFIED (Table 4/10 of v5), per approach (real-bug detection / coupling rate / compilable / duplicate / equivalent / seconds per mutant):
  - PIT: 40.1% / 23.5% / 100% / 0% / 1.0% / 0.02 s
  - Major: 66.9% / 38.9% / 97% / 0% / 2.1% / 0.08 s
  - μBERT: 60.5% / 47.3% / 26.5% / 1.7% / 6.4% / 2.34 s
  - LLMorpheus (GPT-4o): 68.5% / 51.7% / 67.8% / 7.1% / 4.2% / 3.41 s
  - BugFarm (GPT-4o): 58.6% / 47.9% / 74.1% / 7.5% / 3.1% / 5.35 s
  - LLMut (GPT-4o): 89.9% / 50.6% / 76.4% / 7.8% / 3.1% / 1.31 s
  - LLMut (CodeLlama-13b): 37.1% duplicates
  - The paper's own text and tables disagree in places (e.g., Major compilability 97.60% vs 97%). — [HTML v5](https://arxiv.org/html/2406.09843v5)
- VERIFIED: Equivalence was estimated by manual sampling (95% confidence, 10% margin): 577 surviving mutants were checked by two authors, κ = 0.8, about 13 person-hours each. — [HTML v5](https://arxiv.org/html/2406.09843v5)
- VERIFIED: Their best prompt (LLMut) uses six few-shot real-bug examples from QuixBugs, the whole enclosing method as context, and one mutant per line. It averages about 126 input and about 60 output tokens per mutant. — [HTML v5](https://arxiv.org/html/2406.09843v5)

**LLMorpheus (Tip, Bell, Schäfer; arXiv 2404.09952, v2 Mar 2025)**
- VERIFIED: LLMorpheus puts placeholders into JavaScript code and asks an LLM to fill them with mutations. It was evaluated on 13 npm packages against StrykerJS. The abstract claims it produces mutants resembling real bugs that StrykerJS cannot. The numbers are not in the abstract. — [arXiv abs](https://arxiv.org/abs/2404.09952)
- MEMORY: published in IEEE TSE (2025). Not re-checked.

**Kiele, Saad, Wang, Drew, Ebrahimi Kahou, "Test-Aware Mutant Generation Using LLMs" (ESEM 2026, LIPIcs vol. 394, paper 49; University of Calgary). This is the closest prior work to Falsifier's adversary.**
- VERIFIED: The LLM gets the source and the existing tests in one prompt and is asked for "a subtle logical bug that survives the current tests". Python, HumanEval and MBPP; the EvalPlus extended suites serve as the oracle. A "Success" mutant passes the base tests and fails the oracle. — [PDF](https://drops.dagstuhl.de/storage/00lipics/lipics-vol394-esem2026/LIPIcs.ESEM.2026.49/LIPIcs.ESEM.2026.49.pdf)
- VERIFIED: Test-aware Success rate was 87.7–87.8% on HumanEval and 79.1% on MBPP (Gemini 3.1 Pro). Matched test-blind prompting reached 12.2% / 23.0%; **mutmut reached 4.4% / 5.7%**. Five models were tested: Gemini 3.1 Pro, Gemini 3 Flash, GPT-5.1 Codex Mini, GPT-4.1 Mini, and Qwen3-32B. One mutant was generated per model-prompt-task at temperature 0. — [PDF](https://drops.dagstuhl.de/storage/00lipics/lipics-vol394-esem2026/LIPIcs.ESEM.2026.49/LIPIcs.ESEM.2026.49.pdf)
- VERIFIED: The authors manually classified 65 mutants that survived both the base tests and the oracle. 9 (13.8%) were equivalent, made up of identical/cosmetic (1), semantic refactoring (5), and out-of-spec faults, i.e. wrong only on inputs the spec excludes (3). 49 (75.4%) were true oracle gaps and 7 were "ambiguous" faults caused by an underspecified task. — [PDF](https://drops.dagstuhl.de/storage/00lipics/lipics-vol394-esem2026/LIPIcs.ESEM.2026.49/LIPIcs.ESEM.2026.49.pdf)
- VERIFIED: Cost. mutmut took about 2.4 s per mutant and 41.9–54.0 s per verified mutant, producing 2,841 mutants for HumanEval (about 18 per task) and 3,427 for MBPP. GPT-5.1 Codex Mini took 16.4–29.7 s per problem. The single-candidate slowdown versus mutmut is printed as "roughly 712" (symbol lost in extraction; likely "7–12×"). The paper says the ranking reverses per useful fault, and that test-aware prompting has a lower token cost per verified fault than test-blind. Fault subtlety (oracle kill rate) was comparable to mutmut. — [PDF](https://drops.dagstuhl.de/storage/00lipics/lipics-vol394-esem2026/LIPIcs.ESEM.2026.49/LIPIcs.ESEM.2026.49.pdf)
- VERIFIED: Their related work cites an adversarial two-agent loop (one LLM generates mutants that target blind spots, another generates tests) and MutGen, an iterative mutation-guided LLM test generator. Reference numbers were not legible in the extraction. — [PDF](https://drops.dagstuhl.de/storage/00lipics/lipics-vol394-esem2026/LIPIcs.ESEM.2026.49/LIPIcs.ESEM.2026.49.pdf)

**Equivalent-mutant detection with LLMs (Tian, Shu, Wang, Cao, Kamei, Chen, "LLMs for Equivalent Mutant Detection: How Far Are We?", ISSTA 2024, arXiv 2408.01760)**
- VERIFIED: Uses 3,302 method-level Java mutant pairs. LLM-based techniques beat prior techniques by 35.69% average F1, and fine-tuned code embeddings were the best strategy. — [arXiv abs](https://arxiv.org/abs/2408.01760)
- SECONDARY: A July 2026 follow-up studies LLM equivalent-mutant detection across several languages. — [arXiv 2607.00511](https://arxiv.org/abs/2607.00511) (abstract not read)
- SECONDARY: A FORGE '26 study on Simulink/Stateflow (38,400 LLM mutants) reports fewer equivalent and duplicate mutants than a hand-engineered baseline, with few-shot prompting and low-to-medium temperature working best. — [arXiv 2602.04066](https://arxiv.org/html/2602.04066v2) (not read in full)

**Other LLM and test-generation work**
- MEMORY: Meta TestGen-LLM (Alshahwan et al., FSE 2024 industry track, arXiv 2402.09171): 75% of generated test classes built, 57% passed reliably, 25% increased coverage, and engineers accepted 73% of recommendations. Not mutation-based, but it is the "assured LLM-based SE" filter pipeline ACH builds on. Not re-checked.
- MEMORY: MuTAP (Dakhel et al., Information and Software Technology 2024, arXiv 2308.16557) feeds surviving rule-based (MutPy) mutants back into the prompt to improve LLM-generated Python tests, evaluated on HumanEval and Refactory. Its exact numbers were not re-checked; do not quote them.
- MEMORY: μBERT (Degiovanni & Papadakis, ICST 2022) masks tokens and lets CodeBERT predict replacements. Its low compilability (26.5%) is VERIFIED above via Wang et al.
- SECONDARY: The Kiele et al. citation summary describes MuTAP as using rule-based mutants to iteratively improve LLM-generated tests. — [Kiele PDF](https://drops.dagstuhl.de/storage/00lipics/lipics-vol394-esem2026/LIPIcs.ESEM.2026.49/LIPIcs.ESEM.2026.49.pdf)

### Inferences
- Expect roughly a quarter to a third of raw LLM variants to be invalid (non-applying, non-compiling, or crashing), and about 7–10% duplicates. ACH found 25% of viable mutants syntactically identical, and about 36% equivalent in a human sample, though ACH mutates whole classes. With N ≤ 5, one or two of five variants may be wasted per check, so the "distinct" denominator will be tiny and noisy.
- ACH and Kiele et al. both show that conditioning on existing tests and on a concern raises the yield of surviving, real faults a lot (Kiele: about 7× over test-blind). Falsifier's adversary sees the diff and task but, per the plan, not explicitly the tests. That is a design gap and a free improvement.
- ACH's 0.79 → 0.95 precision gain from stripping generator comments is directly relevant: Falsifier's variants carry a "bug hypothesis", and comments in variant code can mislead any LLM-based step. They do not affect the execution-based check.

### Gaps
- No per-mutant dollar cost found for ACH (Meta did not report it). LLMorpheus counts and cost not extracted.
- Not found: a study of LLM mutants scoped to a single diff or commit with ≤5 mutants. That is the exact regime Falsifier occupies.
- TestGen-LLM and MuTAP numbers were not re-verified.

---

## Q2. Classical findings that constrain Falsifier (coupling, mutation score vs real faults, subsumption, equivalence, TCE)

### Takeaway
Mutants are a valid proxy for real faults when there are many mutants from a defined operator set and the analysis controls for test-suite size. The mutation score's link to real-fault detection weakens sharply once size is controlled, and redundant mutants inflate scores. A 5-variant LLM sample with no operator definition inherits none of these validity results, and its survival fraction is not comparable to a mutation score.

### Cited Findings
- MEMORY: Just, Jalali, Inozemtseva, Ernst, Holmes, Fraser, "Are mutants a valid substitute for real faults in software testing?" (FSE 2014). 357 real Defects4J faults; about 73% of real faults were coupled to common mutants; mutant detection correlated with real-fault detection more strongly than statement coverage did, controlling for coverage. Some real faults (about 27%) were not coupled to any mutant, often because the fix was more complex than a single-token change. Not re-checked.
- MEMORY: Papadakis, Shin, Yoo, Bae, "Are Mutation Scores Correlated with Real Fault Detection? A large-scale empirical study on the relationship between mutants and real faults" (ICSE 2018). Mutation score correlates with real-fault detection, but the correlation is mostly explained by test-suite size. Once size is controlled the correlation is weak, though higher mutation-score levels still go with better fault detection. Not re-checked.
- MEMORY: Papadakis et al., "Trivial Compiler Equivalence" (ICSE 2015). Comparing compiled binaries (gcc -O) found about 7% of mutants equivalent and about 21% duplicates in C programs, cheaply. Not re-checked.
- MEMORY: Papadakis, Henard, Harman, Jia, Le Traon, "Threats to the validity of mutation-based test assessment" (ISSTA 2016), and Kurtz, Ammann et al. on mutant subsumption: redundant or subsumed mutants inflate mutation scores, so scores should be computed over subsuming mutants. Not re-checked.
- VERIFIED: Wang et al. report "coupling rate" and Ochiai similarity to real bugs per approach (Q1 table). LLM coupling rates are about 47–52% versus 23.5% (PIT) and 38.9% (Major). — [arXiv HTML v5](https://arxiv.org/html/2406.09843v5)
- VERIFIED: Kiele et al. cite empirical estimates that 5–20% of generated mutants are equivalent (the extracted text reads "520%", read as 5–20%). — [Kiele PDF](https://drops.dagstuhl.de/storage/00lipics/lipics-vol394-esem2026/LIPIcs.ESEM.2026.49/LIPIcs.ESEM.2026.49.pdf)
- VERIFIED: Google: "Equivalent mutants... are a plague in mutation testing and cannot generally be detected automatically". Google suppresses some classes with sound type-based rules, e.g. `collection.size() == 0 → <= 0` is always equivalent, plus memoization and cache-lookup patterns. — [Petrović et al. TSE 2021 PDF](https://homes.cs.washington.edu/~rjust/publ/practical_mutation_testing_tse_2021.pdf)

### Inferences
- "Test-strength score = fraction of surviving variants" is a mutation score over at most 5 mutants, with variants that are not reproducible across runs (LLM sampling), possibly redundant, and of unknown subsumption structure. The 2016 and 2018 results imply such a score is dominated by noise and test-suite size. It should not be presented as a test-adequacy measure without a validation study.
- Equivalence is undecidable. Differential execution on sampled inputs can only show non-equivalence (one witness). Lack of a witness does not prove equivalence. Falsifier's handling is directionally right: it discards variants with no observed difference. But the discarded set mixes equivalent mutants with "hard to kill" mutants, which are the most interesting ones for test strength. Fewer than 0.5% of random inputs may reach a boundary fault. This is the classic stubborn-mutant problem.

### Gaps
- I did not re-fetch Just 2014 or Papadakis 2018 this session; their exact numbers are MEMORY. Check them before quoting.
- Not found: any coupling study for mutants restricted to a single changed function.

---

## Q3. Google's practice (diff-based mutants, arid nodes, surfacing in code review)

### Takeaway
Google already does change-scoped mutation testing in code review at very large scale. It mutates only covered, changed lines, generates at most one mutant per line, caps surfaced mutants at 7× the number of files, and spent years building more than 100 suppression rules. The reason was that 85% of surfaced mutants were initially judged unproductive. Unproductive includes killable mutants whose tests would be change-detector tests. Differential execution cannot filter those.

### Cited Findings
- VERIFIED: "Our approach performs mutation testing on code changes: it considers only changed lines of code and reports mutants during code review." Specifically, it generates and evaluates mutants only for lines that are covered and "added or modified in the changelist". Uncovered lines are skipped because their mutants "would inevitably survive". — [Petrović, Ivanković, Fraser, Just, "Practical Mutation Testing at Scale: A view from Google", IEEE TSE 2021, DOI 10.1109/TSE.2021.3107634](https://homes.cs.washington.edu/~rjust/publ/practical_mutation_testing_tse_2021.pdf); [arXiv 2102.11378](https://arxiv.org/abs/2102.11378)
- VERIFIED: "The Mutation Testing Service generates at most one mutant per line", because mutants on a line mostly share the same fate. "We limit the number of reported mutants to at most 7 times the number of total files in a changelist", where 7 was empirically tuned for cognitive load. Mutants are selected from survivors only, and the same lines are kept across changelist snapshots for consistency. — [TSE 2021 PDF](https://homes.cs.washington.edu/~rjust/publ/practical_mutation_testing_tse_2021.pdf)
- VERIFIED: "Developers at Google initially classified 85% of reported mutants as unproductive." Suppression heuristics built from developer feedback cut this to 11%, with feedback from more than 20,000 developers on thousands of mutants over six years. Early heuristics for logging, time, deadlines and config flags lifted productivity from about 15% to about 80%, and later rules reached 89%. Google keeps "more than one hundred rules" for arid nodes, many of them unsound fuzzy name matching. — [TSE 2021 PDF](https://homes.cs.washington.edu/~rjust/publ/practical_mutation_testing_tse_2021.pdf)
- VERIFIED: Definition: "An unproductive mutant is either trivially equivalent to the original program or it is detectable, but adding a test for it would not improve the test suite." Example: changing `new ArrayList(64)` to `16`. Such tests are "change-detector" tests that check the implementation rather than the specification and make tests brittle. — [TSE 2021 PDF](https://homes.cs.washington.edu/~rjust/publ/practical_mutation_testing_tse_2021.pdf)
- VERIFIED: The arid-heuristic categories (Table 2) are uncompilable (1 group), equivalent (13 groups), unproductive killable (16 groups, "very common"), and redundant (2 groups). Google dropped the ABS operator as mostly unproductive. Mutants surface in the Critique code review UI with "Please fix" and "Not useful" links. Probabilistic operator selection is based on historical performance. — [TSE 2021 PDF](https://homes.cs.washington.edu/~rjust/publ/practical_mutation_testing_tse_2021.pdf)
- VERIFIED: "Does mutation testing improve testing practices?" (Petrović, Ivanković, Fraser, Just, ICSE 2021) analyses almost 15 million mutants. It reports that developers exposed to mutants write more tests and that mutants are "indeed coupled with real faults"; the abstract does not quantify the coupling. — [arXiv 2103.07189](https://arxiv.org/abs/2103.07189)
- SECONDARY: "State of Mutation Testing at Google" (Petrović & Ivanković, ICSE-SEIP 2018) reports that about 82% of surfaced mutants with feedback were labelled productive. — via search summary of [research.google PDF](https://research.google.com/pubs/archive/46584.pdf) (not read directly)
- SECONDARY: An ICSE 2023 Google study (Petrović, Ivanković, Fraser, Just, mutation testing resolution) reports that 38% of all surfaced mutants and 60% of "please fix" mutants are resolved during code review. — via search summary of [ICSE 2023 PDF](https://homes.cs.washington.edu/~rjust/publ/mutation_testing_resolution_icse_2023.pdf) (not read directly)

### Inferences
- Google's design is Falsifier's design minus the LLM and the differential oracle. It already has change-scoped mutants, a small number surfaced per review, humans judging each mutant in the review UI, and feedback turning into tests. The "targeted at the change" part of Falsifier's answer to "Isn't this just mutation testing?" is therefore not a differentiator.
- Google's biggest problem was unproductive killable mutants (16 rule groups, "very common"), not equivalent ones. Falsifier's pipeline only filters equivalence (no witness found). A variant that differs on, say, an error message string, a logging side effect, a float rounding detail or a dict ordering will be "distinct", survive, and turn into a disagreement card asking the human. That is exactly the 85% noise Google had to engineer away. The "human decides" step moves this cost onto the user.
- Google needs coverage before mutating. Falsifier should likewise check whether the tests even execute the changed function, or it will "find gaps" that are just missing coverage. Coverage is a much cheaper baseline.

### Gaps
- The 2018 SEIP and 2023 ICSE numbers were not read in the original. The fraction of surfaced mutants that are equivalent versus unproductive-killable after heuristics was not found in the extracted text.

---

## Q4. Change-aware / commit-aware mutation, relevant-mutant prediction, predictive, higher-order and semantic mutation

### Takeaway
Commit-aware mutation testing is an established research line, and its central finding is that most commit-relevant mutants lie outside the changed methods. Falsifier's restriction to the changed functions therefore misses most change-relevant behaviour by construction. Mutant prioritisation and prediction work gives cheaper baselines than an LLM.

### Cited Findings
- SECONDARY: Ma, Papadakis et al., commit-aware mutation testing (ICSME 2020, "Commit-Aware Mutation Testing") and a follow-up empirical study (Ojdanic et al., EMSE 2022 / arXiv 2112.14566, "Mutation testing in evolving systems: studying the relevance of mutants to code evolution"):
  - "commit-relevant" mutants are those that interact with the changed behaviour
  - traditional mutation score correlates only weakly with the commit-relevant score (about 0.15–0.4)
  - selecting subsuming commit-relevant mutants cut the count by about 93%
  - most commit-relevant mutants (about 69%) lie outside the changed methods
  - commit-aware mutants had about 30% higher chance of revealing commit-introducing faults at equal mutant budget
  - most simple proxy features do not reliably predict relevance
  — [arXiv 2112.14566](https://arxiv.org/abs/2112.14566v1); [EMSE 10.1007/s10664-022-10138-1](https://link.springer.com/article/10.1007/s10664-022-10138-1); [orbilu](https://orbilu.uni.lu/bitstream/10993/53860/1/mutation_testing_in_evolving_systems.pdf). Numbers come from the search summary, not a full read; check which paper each one belongs to.
- MEMORY: Kaufman, Featherman, Alvin, Kurtz, Ammann, Just, "Prioritizing Mutants to Guide Mutation Testing" (ICSE 2022). It introduces test-completeness advancement probability (TCAP) and predicts which mutants are likely to lead to valuable tests. Ranked mutants beat random selection. Not re-checked.
- MEMORY: Zhang et al., "Predictive Mutation Testing" (ISSTA 2016). Machine learning predicts kill or survive without executing mutants. Not re-checked.
- MEMORY: Higher-order mutation (Jia & Harman, 2008–2009) searches for subtle higher-order mutants that are harder to kill than their first-order parts. Semantic mutation testing (Clark, Dan, Hierons) mutates the semantics of language constructs to model misunderstandings. Both predate LLMs as ways to get "more plausible / subtle" faults. Not re-checked.
- SECONDARY: MuRS (arXiv 2306.09130) ranks and suppresses mutants using identifier templates learned from feedback, a lighter alternative to Google's hand-written rules. — [arXiv 2306.09130](https://arxiv.org/html/2306.09130.pdf) (not read)

### Inferences
- The plan's scope check says variants "may only edit the changed functions, never tests or other files". This is in tension with the commit-aware finding: the change's effect propagates to callers, and the weak test might be on a caller. A researcher will ask why not mutate the dependency neighbourhood and use the change-relevance criterion (does the variant change the behaviour of the post-change program on inputs that also exercise the change?).
- Mutant selection and prediction (TCAP, predictive mutation testing) are relevant baselines for "which 5 variants to spend budget on". Spending the budget on an LLM sample is a choice that needs comparison against rule-based mutants ranked by TCAP or a heuristic.

### Gaps
- Primary text of the ICSME 2020 paper and of Kaufman ICSE 2022 not read. I did not find a 2025–2026 paper on LLM-based commit-aware mutation; it may exist, but not found.

---

## Q5. Python mutation tools today

### Takeaway
mutmut 3.x is the obvious baseline. It is fast for a syntactic tool, but it has no git-diff mode and only re-tests functions changed since its last run. A diff-scoped baseline is easy to build with its per-function incremental model or by restricting the mutated paths. Mutahunter is an existing open-source LLM mutation tool. Kiele et al. already published an LLM-vs-mutmut comparison in Python.

### Cited Findings
- VERIFIED: mutmut (boxed/mutmut) README describes "mutmut 3+":
  - parallel, fast execution, with no benchmark given
  - incremental: "only re-tests mutants in functions whose source changed"
  - per-mutant test selection via `sys.monitoring` on Python 3.12+
  - optional `mutate_only_covered_lines`
  - optional type-checker filtering with mypy or pyrefly ("can also hide a few relevant mutations")
  - runs on Windows but slower ("no fork... starts a new Python process for every mutant")
  - operator families include `operator`, `number` (int + 1), comparison (`<` → `<=`), `keyword` (break ↔ continue), `string.*`, `argument.removal`, `match`, `lambda`, `assignment`
  - no git-diff / changed-lines mode is documented
  — [GitHub boxed/mutmut](https://github.com/boxed/mutmut)
- Not found: the exact current mutmut release number. The GitHub releases section was empty, and PyPI was not checked.
- VERIFIED: mutmut throughput in Kiele et al.: about 2.4 s per mutant and about 18 mutants per HumanEval task (2,841 total) or about 9 per MBPP task, with a 4.4% / 5.7% Success rate under their oracle. — [Kiele PDF](https://drops.dagstuhl.de/storage/00lipics/lipics-vol394-esem2026/LIPIcs.ESEM.2026.49/LIPIcs.ESEM.2026.49.pdf)
- VERIFIED: Mutahunter (codeintegrity-ai/mutahunter) is "Open-Source Language Agnostic LLM-based Mutation Testing":
  - needs an OpenAI key (example model gpt-4o-mini)
  - documented flags are `--test-command`, `--model`, `--source-path` and `--test-path`, with no diff-scoped flag documented on the current README
  - the README sample run shows 7 mutants, 3 surviving, 1 compile error, $0.0006 and about 29 s for one file
  - AGPL-3.0; 305 stars; Python 3.11+; no archive notice
  — [GitHub](https://github.com/codeintegrity-ai/mutahunter)
- MEMORY: cosmic-ray (sixty-north) is a distributed Python mutation tool with a session database and multiple execution engines, and is slower to set up. mutatest is largely unmaintained (no releases for several years). mutpy is abandoned (Python ≤3.7 era). Earlier Mutahunter versions advertised a modified-files-only option, but the current README does not show one. All not re-checked.

### Inferences
- The plan's mutmut baseline is necessary but is the weakest strawman. Kiele et al. already show that LLMs beat mutmut heavily on "verified surviving faults". A reviewer will want (a) mutmut restricted to the changed functions and to covered lines, with Google-style survivor sampling capped at 5 (the matched budget), and (b) a test-aware LLM mutant baseline (Kiele-style single prompt, or Mutahunter) without Falsifier's orchestration. That isolates what the extra machinery buys.
- On Windows, mutmut is markedly slower; the eval sandbox should be Linux.

### Gaps
- mutmut version and wall-clock on a typical small repo not measured. cosmic-ray and mutatest status not re-verified.

---

## Q6. What a mutation-testing researcher would criticize

### Takeaway
The main objections:
- (1) "Novel" is not defensible for LLM mutants, change-scoping, test-awareness, or human-in-the-loop survivor triage. ACH, Google and Kiele et al. cover each.
- (2) N ≤ 5 and an operator-free LLM sampler make the "test-strength score" a non-reproducible, unvalidated statistic.
- (3) Differential execution on sampled inputs filters non-equivalence only one way and does nothing against unproductive-but-killable mutants.
- (4) The evaluation baselines are too weak.

### Cited Findings (the evidence each criticism rests on)
- Not novel: Meta ACH already does concern-specific LLM mutants, an equivalence filter, and turning killing tests into human-reviewed changes at industrial scale. — [arXiv 2501.12862 HTML](https://arxiv.org/html/2501.12862) (VERIFIED). Google already does diff-scoped mutants, a small capped number surfaced, and human Please-fix / Not-useful triage. — [TSE 2021](https://homes.cs.washington.edu/~rjust/publ/practical_mutation_testing_tse_2021.pdf) (VERIFIED). Kiele et al. already do test-aware "subtle bug that survives the current tests" generation in Python against mutmut. — [ESEM 2026](https://drops.dagstuhl.de/storage/00lipics/lipics-vol394-esem2026/LIPIcs.ESEM.2026.49/LIPIcs.ESEM.2026.49.pdf) (VERIFIED)
- Plausibility claim: LLM mutants are "behaviorally closer to real bugs" on Java bug benchmarks, but they pay +26–33 pp non-compilability and +9–10 pp duplicates. Possible training-data leakage on Defects4J is acknowledged. — [Wang et al. v5](https://arxiv.org/html/2406.09843v5) (VERIFIED)
- Equivalence: undecidable in general (Google: "cannot generally be detected automatically"). — [TSE 2021](https://homes.cs.washington.edu/~rjust/publ/practical_mutation_testing_tse_2021.pdf) (VERIFIED). LLM-generated "equivalents" include out-of-spec differences, i.e. wrong only on inputs the specification excludes. — [Kiele et al.](https://drops.dagstuhl.de/storage/00lipics/lipics-vol394-esem2026/LIPIcs.ESEM.2026.49/LIPIcs.ESEM.2026.49.pdf) (VERIFIED)
- Unproductive mutants dominate the noise (85% initially at Google), and their tests are change-detector tests. — [TSE 2021](https://homes.cs.washington.edu/~rjust/publ/practical_mutation_testing_tse_2021.pdf) (VERIFIED)
- Score validity: mutation-score correlation is mostly explained by suite size, and redundant mutants inflate scores. (MEMORY: Papadakis et al. ICSE 2018; ISSTA 2016)
- Commit scope: most commit-relevant mutants sit outside the changed methods (about 69%). — [arXiv 2112.14566](https://arxiv.org/abs/2112.14566v1) (SECONDARY)

### Inferences (the critique, stated as a reviewer would)
1. **"≤5 variants" is a sample, not a measure.** With 5 draws, a survival fraction moves in steps of 0.2. A 95% interval on 1/5 is roughly 0.5%–72% (Clopper-Pearson). This is my calculation; check it. Expect about 1 in 4 to 1 in 3 raw LLM variants to be invalid, so the effective N is about 3–4. LLM sampling also makes the set differ across runs. The plan's own pass^k stability metric will likely show this. Recommendation: report survivors as concrete findings (witness and question), not as a score. If a score is kept, define it over a fixed, seeded, larger pool, or report per-hypothesis outcomes with confidence intervals.
2. **No operator definition means no reproducibility and no comparability.** Classical mutation scores are defined relative to an operator set, so studies can compare them. "Plausible wrong variants" written by a sampled LLM have no fixed fault model, change with model version and temperature, and cannot be compared across repos or over time. Mitigation: log a bug-hypothesis taxonomy per variant (e.g., boundary / off-by-one, wrong branch, missing case, wrong default, type or None handling) and report the distribution; seed and cache; pin model versions.
3. **"Test-strength score = fraction of surviving variants" conflates three things:** test weakness, variant subtlety (which the adversary is explicitly told to maximise), and spec ambiguity (Kiele's "ambiguous" class; Falsifier's case where the human picks B). A stronger adversary lowers the score of the same tests. The denominator is also chosen by the adversary, so the score is not a property of the tests alone.
4. **Differential "distinct" check.** A witness proves non-equivalence, but only for the inputs generated. Specific failure modes:
   - Out-of-precondition inputs, e.g. negative where the spec says positive, produce "distinct" variants that are really equivalent within the spec. That gives spurious disagreement cards.
   - Behaviours outside the comparison: exception type vs message, floating-point tolerance, non-determinism (dict/set order, time, random), mutation of arguments, side effects, I/O. The output comparison must define what counts as observable, or false "distinct" verdicts follow.
   - Failing to find a witness does not show equivalence. The discarded bucket will contain the hardest, most valuable mutants (stubborn mutants), and reporting them as "possibly equivalent noise" understates test weakness.
   - The differential check is weak for exactly the boundary faults the demo targets, unless inputs are boundary-directed. Hypothesis helps here; LLM-proposed JSON inputs are not obviously enough.
   - A researcher will ask for the equivalence ground truth to be measured by manual labelling of a sample, as in Wang et al. and ACH.
5. **Unproductive-but-killable variants are unaddressed.** Google's experience shows these are the majority of noise. Falsifier will turn them into human questions and possibly change-detector tests, which hurt test quality. Need a productivity filter (e.g., ignore differences only in logging, messages, or ordering) and a metric: fraction of disagreement cards the human or oracle deems "not useful". Google tracks exactly this as Not-useful.
6. **Scope restricted to changed functions** contradicts commit-aware findings that most relevant mutants sit outside changed methods. It also cannot catch a correct-looking fix whose bug is in how callers use it.
7. **Oracle circularity in the eval.** The simulated human answers from a hidden reference implementation the authors wrote alongside the scenarios, on 20–30 self-authored repos. That is a small, author-constructed benchmark with high risk of the adversary being tuned to it. Kiele et al. had an independent oracle (EvalPlus) with more than 500 problems. A reviewer will ask for an external benchmark (EvalPlus HumanEval+/MBPP+, SWE-bench subsets with PatchDiff or UTBoost labels, Defects4J or BugsInPy) and for the 20–30 scenarios to be frozen before tuning.

### Gaps
- No primary source found that evaluates the specific "survivor → human disagreement card → new test" loop on coding-agent patches. That is the one place Falsifier may have room for a contribution (see below).

---

## Implications for Falsifier (design, novelty claim, evaluation baselines)

### Takeaway
Drop "novel mutation testing" and the claim that "semantically plausible, not syntactic" distinguishes it. Claim instead a specific integration: an acceptance gate for coding-agent patches, in which execution-verified surviving LLM variants become specification questions whose answer can REJECT the agent's patch. Adopt Google's and ACH's hard-won filters, and evaluate against matched-budget mutmut and a test-aware single-prompt LLM baseline on an external oracle.

### Cited Findings
- Prior art to cite and position against: ACH ([arXiv 2501.12862](https://arxiv.org/abs/2501.12862)), Google diff-based mutation testing ([TSE 2021](https://homes.cs.washington.edu/~rjust/publ/practical_mutation_testing_tse_2021.pdf); [ICSE 2021](https://arxiv.org/abs/2103.07189)), Kiele et al. test-aware LLM mutants ([ESEM 2026](https://drops.dagstuhl.de/storage/00lipics/lipics-vol394-esem2026/LIPIcs.ESEM.2026.49/LIPIcs.ESEM.2026.49.pdf)), Wang et al. ([arXiv 2406.09843](https://arxiv.org/abs/2406.09843)), LLMorpheus ([arXiv 2404.09952](https://arxiv.org/abs/2404.09952)), commit-aware mutation ([arXiv 2112.14566](https://arxiv.org/abs/2112.14566v1)), and Mutahunter ([GitHub](https://github.com/codeintegrity-ai/mutahunter)). All are VERIFIED or SECONDARY as tagged above.

### Inferences
**Novelty claim, honest version.** Prior work treats a surviving mutant as a test-suite gap and assumes the original program is correct. Falsifier's distinct angle is that for an agent patch the original is not trusted. A surviving variant is a two-sided specification question, so the human answer can reject the patch (scenario C). I found no mutation-testing paper evaluated on this "which one is right" framing for agent patches. Kiele's "ambiguous fault" class and Meta's human test review are the nearest. Also, PatchDiff and UTBoost (outside my scope) do differential checks against a reference patch; Falsifier has no reference. State the novelty as that "gate plus spec question" combination and make the evaluation measure it, especially the wrong-fix catch rate on C.

**Design changes a mutation-testing researcher would expect:**
- Give the adversary the existing tests (test-aware prompting; about 7× yield in Kiele et al.) and the concern (task text), as ACH does.
- Strip comments from variants before any LLM-side processing (ACH's precision jump). Normalise and AST-hash variants to drop syntactic duplicates and identical code (25% of viable ACH mutants were identical).
- Run a cheap TCE-like pre-filter: AST or bytecode equality after normalisation, before spending sandbox time.
- Check coverage first. If the tests do not execute the changed function, report "uncovered" instead of spending LLM budget (Google mutates only covered lines).
- Define observability explicitly for the differential check (return value, raised exception type, argument mutation). Constrain inputs to the stated preconditions. Use boundary-directed Hypothesis strategies, not only LLM-proposed JSON.
- Add a productivity filter, Google arid-node style: ignore variants touching only logging, messages, timing or config. Track a "not useful" rate on disagreement cards.
- Consider widening the scope to direct callers, or justify the restriction (commit-aware findings).
- Replace the scalar "test-strength score" with a list of survivors and their hypothesis categories. If a number must exist, report k/N with N and the confidence interval, fix seeds and model versions, and report run-to-run variance.

**Evaluation baselines and metrics to add:**
1. mutmut restricted to the changed functions and covered lines, with a random or Google-style sample of 5 survivors (matched budget), plus the full mutmut run. Report the noise rate of each.
2. A single-prompt test-aware LLM mutant generator (Kiele-style) with the same model and N, plus the same differential and oracle stages. This isolates the value of orchestration, the different-family adversary, and input generation.
3. Coverage-only (are the changed lines covered?) and "tests pass" alone.
4. Optional: Mutahunter on the changed file.
5. External oracle benchmark: EvalPlus HumanEval+/MBPP+, the base/extended split exactly as Kiele et al. use it. That allows a direct comparison with a published number (87.8% / 79.1% Success for test-aware Gemini 3.1 Pro; 4.4% / 5.7% for mutmut). Add SWE-bench patches with PatchDiff or UTBoost labels for the agent-patch setting.
6. Manual equivalence and usefulness labelling of a sample of "distinct" and "discarded" variants. Report the equivalent rate, out-of-spec rate, unproductive rate, and the stubborn rate among discarded variants, with κ between two labellers, as in Wang et al. and ACH.
7. Cost per verified surviving fault, not per check (Kiele's amortised metric), with model, date and price.

### Gaps
- No published result on LLM mutants for coding-agent patches with N ≤ 5 was found, so a Falsifier result here would be new data. The absence of literature also means no external number exists to compare the 5-variant regime against; Kiele et al. (1 mutant per task) is the closest.
- Exact numbers from Just 2014, Papadakis 2018, TCE 2015, Kaufman 2022, TestGen-LLM and MuTAP are MEMORY and must be checked before they appear in a README or slide.
