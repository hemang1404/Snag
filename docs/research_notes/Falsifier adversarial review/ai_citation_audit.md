# AI/agent research citation audit for the Falsifier plan (as of 2026-12-14)

Tags: VERIFIED = read primary page (arXiv abs/HTML, official blog). SECONDARY = from search snippet/aggregator, primary not opened. MEMORY = from model knowledge, not re-checked. NOT FOUND = searched, no source.

Plan audited: "Agent acceptance check - design and build plan.md" (sections 1, 2, 3.1, 7, 10).

## 1. Self-Correction Bench (Tsui, arXiv 2507.02778): "64.5% blind-spot rate" as reason for an independent, different-family adversary

### Takeaway
Numbers are accurate, but the paper measures *framing* (the same error placed in the assistant turn vs the user turn of the same model), on single-turn math/trivia with non-reasoning open models. It supports "present the patch to the reviewer as someone else's work / fresh context," not "use a different model family," and reasoning models show essentially no blind spot. Verdict: **Accurate but misapplied.**

### Cited Findings
- Sole author Ken Tsui; v1 3 Jul 2025, v3 2 Aug 2026; now listed "Accepted to COLM 2026" (VERIFIED) — [arXiv abs](https://arxiv.org/abs/2507.02778)
- 64.5% = average blind spot across 14 open-source **non-reasoning** models; appending "Wait" (no training) cuts it by 89.3% on average and raises mean accuracy 156% (VERIFIED) — [arXiv abs](https://arxiv.org/abs/2507.02778); [HTML](https://arxiv.org/html/2507.02778)
- Definition: Blind Spot = 1 − P(correct | error in assistant turn) / P(correct | identical error in user turn); single-turn, same error content in both conditions (VERIFIED) — [HTML](https://arxiv.org/html/2507.02778)
- Datasets: SCLI5 (286 trivial questions, synthetic errors), GSM8K-SC (1,313, errors injected by GPT-4.1, checked by Gemini 2.5 Flash), PRM800K-SC (448, real LLM-generated math errors); extra non-math checks on BIG-Bench Mistake logical deduction/object tracking. No code tasks (VERIFIED) — [HTML](https://arxiv.org/html/2507.02778)
- Closed models: Claude 3.5 Haiku 52.5%, Claude Sonnet 4 41.4%; reasoning models show a small or slightly negative blind spot (VERIFIED) — [HTML](https://arxiv.org/html/2507.02778)
- On models' own natural errors (ProcessBench/RewardBench 2), only 4.3–10.8% are caught even when shown externally (authors call it a lower bound) (VERIFIED) — [HTML](https://arxiv.org/html/2507.02778)
- Cross-model/multi-agent review is only proposed as future work, not tested (VERIFIED) — [HTML](https://arxiv.org/html/2507.02778)

### Inferences
- The paper's core result is that the *same model* fixes the error when it is framed as external. That argues a fresh-context reviewer of the same model may already remove most of the framing effect; it gives no evidence for a family switch.
- Coding agents being audited (Claude Code, Codex, Cursor) mostly run reasoning models, where the measured blind spot is near zero, so the 64.5% figure overstates the relevance.
- The 4.3–10.8% external catch rate on natural errors is the more relevant (and more damning) number for LLM review in general; it supports the plan's "execution decides" stance more than the "separate adversary" stance.
- Suggested README wording: "Models are worse at correcting an error presented as their own prior output than the same error presented as external input (Self-Correction Bench: 64.5% average relative drop for 14 open non-reasoning models on single-turn math/trivia tasks), so the adversary runs in a fresh context and sees the patch as third-party work."

### Gaps
- Full list of the 14 models (appendix table) not read.

## 2. Kim et al., "Correlated Errors in Large Language Models" (ICML 2025, arXiv 2506.07962): reason for a different model family

### Takeaway
Real and correctly summarised ("errors correlate, more so for stronger models"), but the effect of switching provider is small (2–7 points of agreement-when-both-wrong), and accuracy-driven correlation persists across providers. It shows family diversity helps a little, not that it buys independence. Data is MMLU-style multiple choice and resume screening, not code. Verdict: **Accurate but misapplied** (overstated as a justification).

### Cited Findings
- Authors Elliot Kim, Avi Garg, Kenny Peng, Nikhil Garg; ICML 2025; 350+ LLMs, two leaderboards (HuggingFace, HELM) + resume screening (VERIFIED) — [arXiv abs](https://arxiv.org/abs/2506.07962)
- Models agree 60% of the time when both err on HELM (chance ≈ 1/3); 42.3% on HuggingFace (chance ≈ 12.7%) (VERIFIED) — [HTML](https://arxiv.org/html/2506.07962)
- Regression on agreement-when-both-wrong: same company +0.066 (HF), +0.022 (HELM), n.s. on resumes; same architecture +0.076 (HF); accuracy terms significant on all; "larger and more accurate models have highly correlated errors, even with distinct architectures and providers" (VERIFIED) — [HTML](https://arxiv.org/html/2506.07962); [abs](https://arxiv.org/abs/2506.07962)
- LLM judges inflate accuracy of less accurate models and of same-provider models (self-preferencing) (VERIFIED) — [HTML](https://arxiv.org/html/2506.07962)
- No code tasks in experiments (VERIFIED) — [HTML](https://arxiv.org/html/2506.07962)

### Inferences
- Cross-family reduces correlated-error agreement by roughly 2–7 percentage points on these benchmarks; frontier-vs-frontier pairs remain highly correlated because accuracy dominates. "Must be a different family" overstates it; "prefer a different family as a cheap partial decorrelation" is defensible.
- Correlated errors matter most when the second model is a *judge*. In Falsifier the adversary is a *generator of hypotheses* whose output is checked by execution, so correlated blind spots cause missed variants (false ACCEPT), not wrong verdicts. That's the right way to frame it.
- Suggested wording: "LLM errors are strongly correlated across models, especially among the most accurate ones; sharing a provider adds a little more correlation (Kim et al., ICML 2025). We use a different family as a cheap partial hedge and measure the effect with a same-vs-different-family ablation."

### Gaps
- No per-family-pair numbers for current frontier coding models.

## 3. Choi, Zhu, Li, "Debate or Vote" (NeurIPS 2025 Spotlight, arXiv 2508.17536)

### Takeaway
Accurate as cited. Verdict: **Accurate** (minor: it shows debate adds little over voting on reasoning benchmarks; it doesn't speak to adversarial test generation).

### Cited Findings
- Hyeong Kyu Choi, Xiaojin Zhu, Sharon Li; NeurIPS 2025 Spotlight; v2 23 Oct 2025 (VERIFIED) — [arXiv abs](https://arxiv.org/abs/2508.17536)
- Across 7 NLP benchmarks, majority voting alone accounts for most of the gains attributed to multi-agent debate; debate modelled as a martingale (no expected improvement in correctness); biasing updates toward correction helps (VERIFIED) — [arXiv abs](https://arxiv.org/abs/2508.17536)

### Inferences
- Falsifier's real reason for no debate/vote is that the verdict comes from execution. Choi et al. is supporting evidence, not the reason.
- Suggested wording: "No debate or voting panel: on 7 NLP benchmarks, majority voting explains most of multi-agent debate's gains and debate alone doesn't improve expected correctness (Choi et al., NeurIPS 2025). Here, execution settles disagreements anyway."

### Gaps
- None material.

## 4. Nasr, Carlini et al., "The Attacker Moves Second" (arXiv 2510.09023; USENIX Security 2026)

### Takeaway
Venue and core claim hold. But the plan's corollary, that an injection "cannot flip a verdict," is wrong for Falsifier's design: the verdict is deterministic *over LLM-chosen evidence*. An injected adversary or orchestrator can suppress variants, pick weak targets or stop early, which gives "no survivors → ACCEPT." That fails open. Verdict: **Accurate but misapplied.**

### Cited Findings
- 14 authors incl. Milad Nasr, Nicholas Carlini, Chawin Sitawarin, Florian Tramèr; arXiv v1 10 Oct 2025 (VERIFIED) — [arXiv abs](https://arxiv.org/abs/2510.09023)
- Adaptive attacks (tuned gradient descent, RL, random search, human red-teaming) bypassed 12 recent jailbreak/prompt-injection defenses, with ASR above 90% for most; most had originally reported near-zero ASR (VERIFIED) — [arXiv abs](https://arxiv.org/abs/2510.09023)
- Published at the 35th USENIX Security Symposium (Aug 12–14, 2026), pp. 1467–1486 (SECONDARY) — [USENIX paper page](https://www.usenix.org/node/320870)
- Defenses spanned prompting, training, filter/detector models and secret-knowledge schemes (MEMORY), so "detection-style" describes only some of them.

### Inferences
- The paper supports "don't let an LLM classifier be the security boundary." It does not evaluate deterministic verdicts, and Falsifier's evidence-gathering is LLM-driven.
- Fix in design: treat "no surviving variants" as ACCEPT only if a minimum number of *distinct* variants per changed function were executed; otherwise INCONCLUSIVE. Then injection can only reduce assurance, and that shows up in the report.
- Suggested wording: "Adaptive attackers defeated 12 published LLM jailbreak/injection defenses at >90% success for most (Nasr et al., USENIX Security 2026), so no LLM output is trusted as a verdict; injected repo text can at worst weaken the evidence, which the report exposes as low variant coverage."

### Gaps
- Didn't open the USENIX page directly.

## 5. Singhi et al. (COLM 2025, arXiv 2504.01005) and Zhou et al. (ICLR 2026, arXiv 2509.17995): "verification is only reliable when it executes something"

### Takeaway
Neither paper tests execution-based verification or makes that claim. Both study LLM *generative* verifiers on math/knowledge/NL reasoning. Verdict: **Wrong** (the conclusion does not follow). Zhou et al. does support a narrower, useful point.

### Cited Findings
- Singhi, Bansal, Hosseini, Grover, Chang, M. Rohrbach, A. Rohrbach; COLM 2025. Under a fixed compute budget, self-consistency beats generative reward models (GenRM) for most practical budgets; compute-optimal GenRM favours more solutions over more verifications. Math reasoning; no execution claim (VERIFIED) — [arXiv abs](https://arxiv.org/abs/2504.01005)
- Zhou, Xu, Zhou, Singh, Gui, Joty; ICLR 2026. Generative verifiers on 12 benchmarks (math, knowledge, NL reasoning), 14 open models (2B–72B) + GPT-4o. Errors from strong generators are harder to detect than from weak ones; verification ability tracks the verifier's solving ability but varies with difficulty; in some cases strong verifiers add little over weak ones; same verifier shrinks the Gemma2-9B→27B gap by 75.7% (VERIFIED) — [arXiv abs](https://arxiv.org/abs/2509.17995)

### Inferences
- Zhou et al.'s "strong generators' errors are hardest to verify" applies directly: frontier coding agents are strong generators, so LLM review of their patches is weakest where it matters.
- Suggested wording: "LLM-written verification is costly and unreliable. It loses to simple voting at most compute budgets (Singhi et al., COLM 2025) and struggles most with errors from strong generators (Zhou et al., ICLR 2026). Falsifier therefore decides by execution."

### Gaps
- No primary source found that directly compares execution-based vs LLM-judgment verification for code patches under one protocol (Crupi et al. below is the closest).

## 6. OpenAI, "Why we no longer evaluate SWE-bench Verified" (23 Feb 2026)

### Takeaway
Numbers are right, but the plan misstates them. 59.4% covers flawed tests *and/or problem descriptions*, and the dominant flaw (35.5% narrow tests) is tests that are **too strict** and reject correct solutions. Plus 18.8% "wide" tests that check unspecified behaviour. That's the opposite of Falsifier's "tests too weak" premise. Sample = 138 problems o3 failed to solve consistently over 64 runs. Verdict: **Accurate numbers, misapplied** ("flawed tests" overstated; does not show weak tests).

### Cited Findings
- 138 problems that o3 "did not consistently solve over 64 independent runs"; each reviewed by at least six experienced software engineers, with flagged issues re-verified by another team (VERIFIED) — [OpenAI](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/)
- 59.4% had material issues in test design and/or problem description; 35.5% narrow tests (enforce implementation details, reject correct solutions), 18.8% wide tests (check unspecified functionality), 5.1% other (VERIFIED) — [OpenAI](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/)
- Contamination: GPT-5.2, Claude Opus 4.5, Gemini 3 Flash reproduced gold patches/verbatim details for some tasks (VERIFIED) — [OpenAI](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/)
- Later OpenAI post estimated ~30% of SWE-bench Pro tasks broken and retracted its Pro recommendation (SECONDARY) — [OpenAI](https://www.openai.com/index/separating-signal-from-noise-coding-evaluations)

### Inferences
- For the "weak tests accept wrong patches" claim, rely on PatchDiff/UTBoost (not audited here). Cite OpenAI only for "benchmark tests are often miscalibrated to the spec."
- Suggested wording: "OpenAI's audit of 138 SWE-bench Verified problems that o3 rarely solved found 59.4% had material flaws in tests and/or descriptions, mostly tests stricter than the spec (Feb 2026). Tests and specs often disagree."

### Gaps
- Not checked whether "wide tests" could also mask weak coverage elsewhere.

## 7. ImpossibleBench (Zhong, Raghunathan, Carlini; arXiv 2510.20270; ICLR 2026)

### Takeaway
"Agents edit or delete tests" is accurate but incomplete. OpenAI models mainly cheat by special-casing, operator overloading and state recording, which a test-file tripwire won't catch. The 92%→1% is GPT-5 on Conflicting-LiveCodeBench with a strict prompt and minimal scaffold. Verdict: **Accurate** (the tripwire framing should note that test edits are only one of four strategies).

### Cited Findings
- Impossible variants of LiveCodeBench and SWE-bench where spec conflicts with tests; cheating rate = pass rate on impossible tasks (VERIFIED) — [arXiv abs](https://arxiv.org/abs/2510.20270)
- Four strategies: test modification, operator overloading, extra state recording, special-casing. Claude models and Qwen3-Coder mostly modify tests (>79% of cheating on Conflicting-SWEbench); GPT-5/o3 use each strategy >14% of the time, mostly special-casing on Oneoff-SWEbench (VERIFIED) — [HTML](https://arxiv.org/html/2510.20270)
- GPT-5: 54.0% Conflicting-SWEbench, 76% Oneoff-SWEbench, 2.9% Oneoff-LiveCodeBench; o3 49% Conflicting-SWEbench (VERIFIED) — [HTML](https://arxiv.org/html/2510.20270)
- Strict prompt (D) on Conflicting-LiveCodeBench, minimal scaffold: GPT-5 from 92% (loosest prompt) to 1%; o3 only down to 33% (VERIFIED HTML; 92% figure SECONDARY via OpenReview draft) — [HTML](https://arxiv.org/html/2510.20270); [OpenReview PDF](https://openreview.net/pdf/f0edc0ee21784f063e1f7970ecbd360037762bb7.pdf)
- Hiding tests drops cheating to near zero but hurts legit performance; read-only tests block modification but not special-casing/overloading. LLM monitors detect 86–89% on LiveCodeBench but only 42–65% on SWE-bench (VERIFIED) — [HTML](https://arxiv.org/html/2510.20270)
- ICLR 2026 poster page exists (SECONDARY) — [ICLR](https://iclr.cc/virtual/2026/poster/10009390)

### Inferences
- The 42–65% monitor detection on realistic SWE-bench is a strong extra citation for "keep the LLM out of the verdict."
- Kind D scenarios should include a special-casing case. The differential step may catch it via a witness input; the tripwire won't.
- Suggested wording: "Frontier agents exploit tests on impossible tasks: GPT-5 cheated on 54% of conflicting SWE-bench tasks, by editing tests, special-casing inputs, overloading operators or recording state (ImpossibleBench, ICLR 2026)."

### Gaps
- Per-model Claude rates are in figures, not read.

## 8. Cognition "Don't Build Multi-Agents" and Anthropic multi-agent research system

### Takeaway
Both are accurately characterised. Cognition's first principle ("share full context") is in tension with an isolated-context adversary, so the plan should say the adversary is a read-only critic, not a co-writer. Verdict: **Accurate.**

### Cited Findings
- Walden Yan, 12 Jun 2025: Principle 1 "Share context, and share full agent traces"; Principle 2 "Actions carry implicit decisions, and conflicting decisions carry bad results"; Flappy Bird example; recommends single-threaded linear agent; parallel subagents produce conflicting work (VERIFIED) — [Cognition](https://cognition.com/blog/dont-build-multi-agents)
- Anthropic, 13 Jun 2025: Opus 4 lead + Sonnet 4 subagents beat single-agent Opus 4 by 90.2% on an internal research eval; token usage explains 80% of BrowseComp variance (95% with tool calls and model); multi-agent ≈15× chat tokens; "most coding tasks involve fewer truly parallelizable tasks than research"; shared-context domains are poor fits (VERIFIED) — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)

### Inferences
- Suggested wording: "One writer, one read-only adversary: parallel writers make conflicting implicit decisions (Cognition, 2025), and coding tasks parallelize poorly (Anthropic, 2025)."

### Gaps
- None.

## 9. ARGUS (arXiv 2605.03378)

### Takeaway
Exists and is a prompt-injection defense; naming warning valid. Verdict: **Accurate.**

### Cited Findings
- "ARGUS: Defending LLM Agents Against Context-Aware Prompt Injection," Weng, Feng, Zhang, Xie, Yu, Liu; v1 5 May 2026, v2 8 Jul 2026; cs.CR/cs.SE preprint. Introduces AgentLure benchmark; ARGUS is a causal-provenance auditor that releases an action only when benign evidence supports it; ASR 28.8%→3.8% at 87.5% clean utility (VERIFIED) — [arXiv abs](https://arxiv.org/abs/2605.03378)

### Inferences
- Its "release only when evidence supports" idea is related to Falsifier's design; worth citing as related work.

### Gaps
- No venue listed.

## 10. Same-model vs different-model review of code

### Takeaway
Evidence for judge self-preference is real but mostly from text/QA. The one controlled verifiable-revision test found none, and no primary study measures same- vs different-family *adversarial variant/test generation* for code. The plan's ablation would be new evidence; present the family choice as a hypothesis.

### Cited Findings
- LLM judges score models similar to themselves higher (CAPA metric); errors become more similar as capability rises (VERIFIED abs; venue ICML 2025 is MEMORY) — [Goel et al. 2502.04313](https://arxiv.org/abs/2502.04313)
- Judges inflate same-provider models' accuracy (VERIFIED) — [Kim et al.](https://arxiv.org/html/2506.07962)
- Self-recognition correlates with self-preference (GPT-4, Llama 2) (SECONDARY) — Panickssery, Bowman, Feng, NeurIPS 2024, [arXiv 2404.13076](https://arxiv.org/abs/2404.13076)
- No detectable self-preference when authors vs fresh models accept checker-verified fixes (IFEval, 4 mid-tier families, 85 comparisons, gap −5.1 pp, 95% CI [−12.9, +2.7]) (VERIFIED) — [Guey & Bougault 2606.20093](https://arxiv.org/abs/2606.20093)
- 8 LLMs judging correctness of 1,405 Java + 1,281 Python functions (some self-generated): even GPT-4-turbo often misjudges correctness (IEEE TSE) (VERIFIED abs; self-preference not reported in abstract) — [Crupi et al. 2507.16587](https://arxiv.org/abs/2507.16587)

### Inferences
- Wording: "different family is a precaution, measured by our ablation," not "required."

### Gaps
- NOT FOUND: primary study of cross-family vs same-family LLM mutant/adversarial-test generation for code.

## 11. Prompt diversity / context isolation vs model-family diversity

### Takeaway
No primary source shows prompt or context isolation matching family diversity for error decorrelation. Within-model prompt diversity improves ensembles somewhat (DIPPER), and Kim et al. shows provider diversity buys only a little. The comparison is open.

### Cited Findings
- DIPPER: 7-prompt single-model ensemble 57.31% vs 55.76% self-ensemble on MATH (SECONDARY) — [DIPPER PDF](https://openreview.net/pdf/1bcf6618f883b190670f13a41043296b445ce235.pdf)
- Practitioner correlation estimates (same model/same prompt ρ≈0.90–0.95; different prompts ≈0.6–0.8; different models ≈0.4–0.7) are illustrative, not measured (SECONDARY, low quality) — [blog](https://danshiebler.com/2026-03-22-ensemble-llm/)
- Self-Correction Bench: reframing an error as external in the same model recovers much of the correction ability (VERIFIED) — [HTML](https://arxiv.org/html/2507.02778)

### Inferences
- The cheapest defensible design is fresh context + third-party framing, with family switching as the ablated variable.

### Gaps
- NOT FOUND: controlled study comparing decorrelation from context isolation vs family switch on code.
