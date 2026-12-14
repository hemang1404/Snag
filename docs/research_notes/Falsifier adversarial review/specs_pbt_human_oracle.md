# Prior work for Falsifier: spec inference, PBT and differential tools, intent clarification, and the human oracle

Tags: **VERIFIED** means I fetched the primary page (official docs, repo or paper full text) on 2026-12-14. **SECONDARY** means it comes from search-result abstracts or snippets, or from another paper's summary, and I did not read the primary text. **MEMORY** means it comes from my training knowledge and was not re-checked this session, so treat it as a lead to verify.

## Q1. Python tools that already find behavioural differences between two versions of a function

### Takeaway
Falsifier's core primitive, "show that variant V behaves differently from fix F on some input", already exists off the shelf in Python. CrossHair's `diffbehavior` searches for such an input symbolically, and Hypothesis's `ghostwriter.equivalent` generates the differential property test. Both are deterministic and need no LLM. Falsifier needs an LLM only to propose the variants, and even there it must beat cheap syntactic mutants (mutmut) and Meta's ACH-style LLM mutants.

### Cited Findings
- **CrossHair `diffbehavior`** (VERIFIED): `crosshair diffbehavior <mod>.<fn> <mod>.<fn>` uses an SMT solver to search for inputs on which two functions behave differently, and reports counterexamples such as `a=[9, 0], i=-1` — [CrossHair docs: diff_behavior](https://crosshair.readthedocs.io/en/latest/diff_behavior.html)
  - Options include `--exception_equivalence {ALL, SAME_TYPE, TYPE_AND_MESSAGE}`, `--per_path_timeout`, `--per_condition_timeout` and `--max_uninteresting_iterations` (default 5). Side effects are blocked unless `--unblock` is passed. Same source.
  - The docs show the intended workflow, which is essentially Falsifier's "compare the fix to a variant" step. You check out a clean copy with `git worktree add --detach clean` and run `crosshair diffbehavior foo.cut clean.foo.cut`. Results are ordered "by added coverage, descending", which makes them usable as test-input suggestions. Same source.
  - Stated limits: it is a "work in progress". "The absence of an example difference does not guarantee that the functions are equivalent." It "likely won't be able to detect differences in complex code". Arguments need type annotations and must be deep-copyable and equality-comparable. It treats NaN as equal to NaN, and iterators that yield the same values as equal. It handles deterministic behaviour only, needs CPython 3.9+, and actually runs the code. Same source.
  - The docs credit the idea to Hillel Wayne's post on cross-branch testing. Same source.
- **CrossHair maturity** (VERIFIED): `crosshair-tool` 0.0.118 was released on 2026-12-11. Its classifier is "Development Status :: 3 - Alpha", and it supports CPython 3.9–3.15 — [PyPI crosshair-tool](https://pypi.org/project/crosshair-tool/)
- **Hypothesis ghostwriter `equivalent`** (VERIFIED): the signature is `equivalent(*funcs, allow_same_errors=False, except_=(), style='pytest', annotate=None)` and the CLI form is `hypothesis write --equivalent` (`--errors-equivalent` sets `allow_same_errors`). It writes a test asserting that every function returns an equal value. With `allow_same_errors=True` the test also passes when all the functions raise exceptions of the same type, and the docs say this "relaxed mode can be useful for code synthesis projects". Only the common parameters get the same arguments. — [Hypothesis integrations reference (ghostwriter)](https://hypothesis.readthedocs.io/en/latest/reference/integrations.html)
  - The ghostwriter "inspects the function name, argument names and types, and docstrings". It does not require annotations, but it can leave `# TODO` placeholders for strategies it cannot infer. Other ghostwriters write `roundtrip`, `idempotent` and `binary_operation` property tests, and `magic()` picks among them automatically. Same source.
- **Hypothesis strategies from types** (VERIFIED): `from_type()` resolves a strategy from registered mappings, then `typing` types, and falls back to `builds()` when the type is concrete and has annotations for every required argument. `builds()` infers required arguments from type hints, and dataclasses are inferred natively. `register_type_strategy()` adds custom mappings. `filter()` with a condition that is hard to satisfy "might result in your tests failing with an Unsatisfiable exception". — [Hypothesis strategies reference](https://hypothesis.readthedocs.io/en/latest/reference/strategies.html)
- **Pynguin** (VERIFIED): this is automated unit-test generation for Python. The README says "Pynguin is only a research prototype! … not tailored towards production use whatsoever" and warns that "Pynguin executes the module under test!", recommending Docker. It needs Python 3.10, and 3.11–3.15 support is "experimental". — [se2p/pynguin GitHub](https://github.com/se2p/pynguin). (MEMORY: it uses DynaMOSA, MIO and other search algorithms, and generates assertions by filtering them through mutation analysis. Lukasczyk & Fraser, ICSE 2022 tool demo; EMSE 2023.)
- **Atheris** (VERIFIED): "a coverage-guided Python fuzzing engine" based on libFuzzer that also fuzzes native extensions. It supports Linux and macOS and Python 3.11–3.14, and the README does not mention Windows. It is "fully supported by OSS-Fuzz". — [google/atheris GitHub](https://github.com/google/atheris)
- **Meta ACH** (SECONDARY): this is the closest industrial precedent for "LLM writes plausible faults, then tests are generated to kill them". It generates LLM mutants for specific concerns (privacy) and then LLM tests that kill them. Engineers accepted 73% of the generated tests, and 36% were judged privacy-relevant (deployment 28 Oct–31 Dec 2024). It has an LLM "Equivalence Detector" agent, and engineers "only ever need to look at tests and … mutants that are guaranteed to be non-equivalent". — [Foster et al., arXiv 2501.12862 / FSE 2025 Industry](https://arxiv.org/abs/2501.12862); [Meta engineering blog, Feb 2025](https://engineering.fb.com/2025/02/05/security/revolutionizing-software-testing-llm-powered-bug-catchers-meta-ach/)
- **LLM mutants vs syntactic mutants** (SECONDARY): Wang et al. (TOSEM 2025) found that GPT-4o mutants had 76.4% compilability, 7.8% duplicates and 3.1% equivalent mutants. The rule-based Major tool had 97.6% compilability, 0% duplicates and 2.0% equivalent mutants. — [arXiv 2406.09843](https://arxiv.org/html/2406.09843v4)
- **LLM equivalent-mutant detection** (SECONDARY): Tian et al. (ISSTA 2024) used 3,302 Java mutant pairs, and a fine-tuned UniXCoder beat every prompted-LLM configuration, by 1.16%–78.85% in F1. — [arXiv 2408.01760](https://arxiv.org/html/2408.01760v1)
- **Patch-correctness precedent: DiffTGen** (SECONDARY): Xin & Reiss (ISSTA 2017) used EvoSuite to generate inputs that expose semantic differences between an APR-patched program and the human (ground-truth) fix, and judged a patch overfitting if any difference appeared. It identified 39 of 79 (49.4%) overfitting patches. — [Xin & Reiss ISSTA 2017 PDF](https://qixin5.github.io/files/pdf/research/issta17identify.pdf). One later study reports that DiffTGen only handles value differences in assertions — [arXiv 2301.01113 (Invalidator)](https://arxiv.org/pdf/2301.01113)
- (MEMORY) Other symbolic and concolic Python options: PyExZ3, a research concolic tester that is old and unmaintained, and CrossHair itself, which is the only actively released one I know of. I did not verify any others this session.

### Inferences
- The `run_differential` and `generate_inputs` tools can be CrossHair `diffbehavior` (symbolic) plus a Hypothesis `equivalent`-style property test (random or type-driven), both deterministic. Falsifier's plan says "LLM proposes JSON inputs". A reviewer will ask why that is better than `from_type`/`builds` plus CrossHair, so make it a fallback for signatures neither tool can handle.
- CrossHair's `--exception_equivalence` and Hypothesis's `allow_same_errors` show that "what counts as a difference" is a policy choice with established knobs. Falsifier should expose the same policy rather than invent one.
- "Isn't this just mutation testing?" The honest framing is "change-targeted LLM mutation testing with a human oracle on survivors". ACH (LLM mutants, tests killing them, human review of tests) is the nearest prior art and should be cited and differentiated. Falsifier differs from it in two ways: it targets an agent's diff, and it asks the human about behaviour rather than approval of a test.
- DiffTGen is the closest academic precedent for "generate inputs on which a candidate patch and a reference diverge". Falsifier swaps the ground-truth fix for an LLM variant plus a human oracle.

### Gaps
- I did not verify Pynguin's current release number or date, because PyPI failed to render and GitHub shows no releases. I also did not find whether Pynguin has an LLM mode in 2026.
- No Atheris release date was visible on the repo page.
- I found no published evaluation of CrossHair `diffbehavior` (false negatives, scalability) beyond its own docs.
- I did not fetch ACH's own figures for how accurate its equivalence detector is.

## Q2. Specification inference and LLM-written properties

### Takeaway
LLMs can write useful but incomplete specifications. Postconditions and property-based tests are "generally correct" but have low coverage, about 21% of documented properties for the best model in one study, and 20–25% of generated assertions are unsound. Either kind of artifact could stand in for, or complement, Falsifier's "variant" step, by checking the fix against an inferred spec instead of against a mutant.

### Cited Findings
- **nl2postcond** (SECONDARY): Endres, Fakhoury, Chakraborty & Lahiri, FSE 2024, "Can LLMs Transform NL Intent into Formal Method Postconditions?" LLM-generated postconditions were "generally correct and able to discriminate incorrect code", and they caught 64 real historical Defects4J bugs. Code is at github.com/microsoft/nl-2-postcond. — [MSR publication page](https://www.microsoft.com/en-us/research/publication/formalizing-natural-language-intent-into-program-specifications-via-large-language-models/); [arXiv 2310.01831](https://arxiv.org/abs/2310.01831v2)
- **Intent formalization agenda** (SECONDARY): Lahiri, FMCAD 2024, "Evaluating LLM-driven User-Intent Formalization for Verification-Aware Languages". It proposes symbolically testing Dafny specifications against tests as a metric that correlates with human labels, and frames this as a step toward a research agenda and benchmark for intent formalization. — [arXiv 2406.09757](https://arxiv.org/abs/2406.09757)
- **LLM-written PBTs** (SECONDARY): Vikram, Lemieux, Sunshine & Padhye, "Can LLMs Write Good Property-Based Tests?" covered 40 Python API methods with GPT-4, Gemini-1.5-Pro and Claude-3-Opus. A valid and sound PBT took 2.4 samples on average with the best setup. 173 of 219 labelled assertions (79%) were sound, ranging from 74–83% by model. The best model covered only 21% of the properties extractable from the documentation. Unsound tests came from hallucinated properties and edge cases. — [arXiv 2307.04346](https://arxiv.org/abs/2307.04346v2). (MEMORY: an earlier version called the approach "PBT-GPT".)
- **Agentic PBT** (SECONDARY): Maaz, DeVoe, Hatfield-Dodds & Carlini, arXiv 2510.09907, NeurIPS 2025 DL4Code workshop. An LLM agent infers properties from code and docs, writes Hypothesis tests, runs them, and reflects to confirm bugs across 100 Python packages. After manual review, 56% of reports were valid bugs and 32% were worth reporting. 5 bugs were reported and 3 patches merged. — [arXiv 2510.09907](https://arxiv.org/abs/2510.09907v1); [Anthropic post](https://www.anthropic.com/research/property-based-testing)
- (SECONDARY, title only) A 2026 follow-up, "Spec-Driven PBT: Deriving Semantic Invariants from Code Specifications for Agentic Property-based Testing", exists — [arXiv 2611.15920](https://arxiv.org/pdf/2611.15920). Not read.
- (MEMORY) Daikon (Ernst et al.) infers likely invariants dynamically from execution traces — [Daikon](https://plse.cs.washington.edu/daikon/). SpecGen (Ma et al., ICSE 2025, arXiv 2401.08807) uses LLMs plus mutation-based repair to generate JML specs. I did not verify either this session.

### Inferences
- "Bug hypothesis to variant" and "property to PBT" are two ways of probing the same specification gap. An LLM-written property makes a falsifiable claim about the fix directly, and a variant makes one indirectly. A reviewer may ask why Falsifier needs mutants at all instead of generating properties and having the human approve properties. One answer: concrete input/output pairs are easier for humans to judge than quantified properties (see Q3). That answer is untested for this setting.
- At a 56% valid-bug rate, even the best agentic PBT pipeline needed manual review. This supports Falsifier's choice to put a human on the verdict rather than an LLM.

### Gaps
- I did not find a maintained Python port of Daikon. I have heard of "daikon-python"-style front ends, but could not confirm one, so treat this as unknown.
- Nothing specific turned up on LLM-driven metamorphic testing for Python in my searches.

## Q3. Interactive intent clarification by asking users about distinguishing inputs

### Takeaway
TiCoder is direct prior art for Falsifier's disagreement card. It generates tests, ranks them by how well they split candidate implementations, and asks the user Pass/Fail/Undefined. ClarifyGPT detects ambiguity by finding inputs on which candidate programs disagree. Both show large gains with simulated users, but the real-user data shows that people make errors, especially on edge cases.

### Cited Findings
- **TiCoder mechanism** (VERIFIED): it executes every generated test against every code suggestion and ranks tests by a discriminative score, the ratio of the smaller to the larger group of passing/failing suggestions. The user answers **Pass, Fail, or Undefined**, where Undefined is for precondition-violating inputs. In TiCoder-Output, the user supplies the correct output on Fail. — [Fakhoury et al., TSE 2024, arXiv 2404.10100v2](https://arxiv.org/html/2404.10100v2)
- **TiCoder user study** (VERIFIED, same source): 15 participants plus 3 pilots, within-subjects design, three MBPP tasks, 15-minute limit per task.
  - Correct evaluation of AI code: 0.40 for the control, 0.84 for PassFail (p=0.001), and 0.64 for Output, which was not significant.
  - Time: 327.7 s, 284.15 s and 253.88 s, a difference the authors call not significant.
  - Cognitive load: 45.46, 28.00 and 29.52, with both TiCoder variants significantly lower.
- **Human errors in TiCoder** (VERIFIED, same source): in one task, "50% of the participants" gave a wrong output (0 instead of 3). The authors say "participants are more prone to making mistakes while providing test outputs that dealt with edge cases". Because one wrong judgment can prune all valid programs, they call the skip option "imperative to the usability of the workflow".
- **TiCoder simulated-user results** (VERIFIED, same source): the oracle is the reference implementation, which the authors call an idealized proxy. Average absolute pass@1 gain was about 46 points within 5 interactions. The paper's text says 45.73% and the abstract 45.97%, an internal inconsistency. PassFail "always stays within 9%" of Output. The source has another text/table mismatch, so quote numbers from the tables.
- **TiCoder original preprint** (SECONDARY): Lahiri et al. 2022, Codex on MBPP, went from 48.39% to 70.49% pass@1 with one query and to 85.48% with up to 5 queries. — [MSR page](https://microsoft.com/en-us/research/?p=879321)
- **ClarifyGPT** (SECONDARY): Mu et al., FSE 2024. It generates several solutions and test inputs, treats disagreeing outputs as ambiguity, then asks LLM-generated clarifying questions. GPT-4's pass@1 on MBPP-sanitized went from 70.96% to 80.80% with a *simulated* user. A 10-person human study rated question quality. — [arXiv 2310.10996](https://arxiv.org/abs/2310.10996v1)
- (MEMORY) CEGIS (Solar-Lezama, Sketch) and "oracle-guided inductive synthesis" query a user or oracle on distinguishing inputs. InPaFer (Liang et al., ISSTA 2021, "Interactive Patch Filtering as Debugging Aid") asks developers questions to filter candidate APR patches. Verify both before citing.

### Inferences
- Falsifier's card ("for X the fix returns A, the variant returns B — which is intended?") is a two-candidate TiCoder query. Ranking witnesses by how well they discriminate is the established way to choose which question to ask.
- TiCoder and ClarifyGPT headline numbers rely on simulated oracles. Falsifier's eval does the same (reference implementation as oracle), so it measures an upper bound and should say so explicitly.
- Neither Falsifier's card nor its graph has an "Undefined / out of domain / don't care" answer. TiCoder found that answer necessary.

### Gaps
- I did not find a user study of the specific "A vs B, pick one" format, as opposed to Pass/Fail on a single asserted output.
- I did not find accuracy data for ClarifyGPT's human study.

## Q4. The human oracle problem: can humans reliably answer?

### Takeaway
The literature names this the "human oracle cost" problem. Its evidence says humans are an imperfect oracle: tool-generated tests did not help people find more bugs, crowds judging assertions needed taming, and TiCoder users erred on edge cases. Direct evidence on anchoring when judging generated test outputs is thin, though anchoring effects on developer judgment are well documented.

### Cited Findings
- **Barr et al. survey** (SECONDARY): "The Oracle Problem in Software Testing: A Survey", IEEE TSE 41(5):507–525, 2015, DOI 10.1109/TSE.2014.2372785. One of its categories is the *human oracle cost* problem, where no automated oracle exists and research tries to reduce the human's effort. — [UCL Discovery](https://discovery-pp.ucl.ac.uk/id/eprint/1471263); [PDF copy](https://web.eecs.umich.edu/~weimerw/2018-481/readings/testoracles.pdf)
- **Fraser et al.** (SECONDARY): "Does Automated Unit Test Generation Really Help Software Testers?", TOSEM 24(4), 2015, DOI 10.1145/2699688, extending ISSTA 2013. 97 subjects worked with or without EvoSuite. The tool raised coverage (up to 300%) with "no measurable improvement in the number of bugs actually found". Generated assertions capture current behaviour, so they can encode faults, and the study had a research question on tests that mismatch the specified behaviour. — [White Rose eprint](https://eprints.whiterose.ac.uk/96274). I could not extract the exact counts from the PDF.
- **CrowdOracles** (SECONDARY): Pastore, Mariani & Fraser, ICST 2013. Crowd workers judged generated assertions. The conclusion was that this is "viable … yet taming the crowd to get useful results is a difficult task". — [EvoSuite page](https://www.evosuite.org/icst-2013-crowdoracles-can-the-crowd-solve-the-oracle-problem/); [PDF](https://boa.unimib.it/retrieve/e39773b1-c8da-35a3-e053-3a05fe0aac26/cameraReady.pdf)
- **TiCoder human errors**: see Q3 (VERIFIED). Edge-case outputs were error-prone, and in one case 50% of participants gave a wrong output.
- **Anchoring in developer judgment** (SECONDARY):
  - Displaying a comprehensibility metric value had a "significant and large anchoring effect" on developers' code ratings — [arXiv 2012.09590](https://arxiv.org/pdf/2012.09590v1)
  - In 410 professional developers, the anchoring effect on estimates was substantial and was mitigated, but not removed, by de-biasing — [arXiv 1804.03919](https://arxiv.org/abs/1804.03919v1)

### Inferences
- The card's framing labels A as "the agent's fix" and B as "the variant". That invites anchoring and status-quo bias toward A, because the fix is the thing the user is already inclined to accept. Kind-C scenarios (wrong fix) are exactly where that bias hurts. Mitigations:
  - Randomize which side is shown first.
  - Hide which side is which until after the answer.
  - Let the user state the expected output before seeing either value (TiCoder-Output style). Note this mode was less accurate in TiCoder (0.64 vs 0.84), so test both.
- The witnesses most likely to surface (boundaries, empty inputs, exception cases) are the edge cases where TiCoder users erred most.

### Gaps
- I found no study measuring how often developers approve wrong assertions or outputs in LLM-generated tests, and no study of automation bias in agent-acceptance workflows.
- I found no study of question framing ("which is intended?" vs "is A correct?") for test oracles.

## Q5. When is a behavioural difference meaningful?

### Takeaway
Existing tools treat "difference" as configurable: exception equivalence, NaN equality and iterator equality. Input-validity problems are handled with preconditions (Hypothesis `assume`/`filter`, TiCoder's "Undefined", CrossHair contracts). Without these, Falsifier will raise many differences that are out of domain or about unspecified behaviour.

### Cited Findings
- CrossHair: `--exception_equivalence {ALL, SAME_TYPE, TYPE_AND_MESSAGE}`, NaN treated as equal, equal-yielding iterators treated as equal, deterministic code only — [CrossHair docs](https://crosshair.readthedocs.io/en/latest/diff_behavior.html) (VERIFIED)
- Hypothesis `equivalent(allow_same_errors=…, except_=…)`, and `filter()`/`assume()` for restricting the input domain, at the risk of `Unsatisfiable` — [ghostwriter docs](https://hypothesis.readthedocs.io/en/latest/reference/integrations.html); [strategies docs](https://hypothesis.readthedocs.io/en/latest/reference/strategies.html) (VERIFIED)
- TiCoder's "Undefined" response exists because LLM-generated inputs violate preconditions — [arXiv 2404.10100v2](https://arxiv.org/html/2404.10100v2) (VERIFIED)
- Vikram et al. traced some unsound PBTs to assertions "only failing due to very specific edge cases" — [arXiv 2307.04346](https://arxiv.org/abs/2307.04346v2) (SECONDARY)
- DiffTGen counts *any* difference from the reference as overfitting, which is a strict policy — [Xin & Reiss](https://qixin5.github.io/files/pdf/research/issta17identify.pdf) (SECONDARY)

### Inferences
- Falsifier needs an explicit difference policy: exception type vs message, float tolerance, order-insensitive collections, identity vs equality, mutation of arguments, and timeouts or performance (out of scope). It also needs a domain model (type hints, docstring preconditions, existing test inputs). Without them, the "possibly equivalent / irrelevant" noise rate will dominate kind-B false alarms.

### Gaps
- I did not find a dedicated paper on "relevant vs irrelevant differences" in differential testing. Equivalent-mutant literature (see Q1) is the closest. Input-grammar work (e.g. grammar-based fuzzing) was not researched here.

## Implications for Falsifier

- **Deterministic instead of LLM:**
  - Input generation should use Hypothesis `from_type`/`builds`, plus seeds from existing tests.
  - Differential search should run CrossHair `diffbehavior` first, then a Hypothesis `equivalent` test.
  - Difference policy should reuse CrossHair's exception-equivalence knobs.
  - Mutants should come from mutmut as a baseline and possibly as cheap variants.
  - Keep the LLM only for semantically plausible variants and for fallback inputs where types are missing.
- **Human questions:**
  - Add "Undefined/doesn't matter" and "skip" options, as TiCoder found necessary.
  - Hide or randomize which side is the agent's fix, to reduce anchoring.
  - Rank witnesses by how discriminating they are and minimize them, preferring the simplest input (CrossHair orders results by coverage).
  - Show the input before showing outputs, and consider asking for the expected output first.
  - Report that the eval's oracle is simulated, so its numbers are an upper bound.
- **Baselines:**
  1. "Tests pass" alone.
  2. mutmut.
  3. CrossHair `diffbehavior` fix-vs-pre-change, with no LLM.
  4. Hypothesis ghostwriter plus Pynguin-generated tests on the fix.
  5. An LLM-written property/PBT generator (Maaz et al. style).
  6. The same-vs-different model family ablation.
- **Prior art to cite and differentiate:** TiCoder, ClarifyGPT, Meta ACH and DiffTGen.
