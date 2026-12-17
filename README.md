<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/snag-wordmark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/snag-wordmark.svg">
    <img src="docs/assets/snag-wordmark.svg" alt="Snag" width="260">
  </picture>
</p>

<p align="center">
  <a href="https://snag.hemangsharrma.workers.dev">Live demo</a> ·
  <a href="#quickstart">Quickstart</a> ·
  <a href="#how-a-check-works">How it works</a> ·
  <a href="#the-investigator-agent">The agent</a> ·
  <a href="#model-context-protocol-mcp">MCP server</a> ·
  <a href="#trust-model-read-this-first">Trust model</a> ·
  <a href="#evaluation">Evaluation</a> ·
  <a href="BUILD_LOG.md">Build log</a> ·
  <a href="docs/">Design notes</a>
</p>

<p align="center">
  <img alt="Python 3.12" src="https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white">
  <img alt="Next.js 16" src="https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white">
  <img alt="LangGraph" src="https://img.shields.io/badge/orchestration-LangGraph-1C3C3C">
  <img alt="MCP server" src="https://img.shields.io/badge/MCP-server-E4531B">
  <img alt="118 tests passing" src="https://img.shields.io/badge/tests-118%20passing-2EA44F">
</p>

<p align="center">
  <strong>A pre-merge acceptance check for changes written by coding agents.</strong>
</p>

---

A coding agent finishes a change and reports that all tests pass. That is weak evidence. The agent may have edited the tests, special-cased the input a test uses, or broken behaviour that no test pins down. Snag is the check you run before you merge. It reruns the tests in a setup the change can't influence, runs the code from before and after the change (and other versions the tests would also accept) on many inputs, and asks **you** at most three concrete questions about the behaviour the tests leave open, such as *"what should `slugify('Piñata')` return?"*. Your answers become regression tests, each kept only if it passes on the behaviour you chose and fails on the other.

An LLM agent decides where to look. Execution and the person decide what is true: no model call is involved in a verdict.

Snag runs as a command-line tool on your own repository, as a web app with live progress, and as an MCP server a coding agent can call. A [live demo](https://snag.hemangsharrma.workers.dev) runs the bundled scenarios.

## What it does

- **Checks the evidence first.** The tests run four ways: the change with its own test setup, the change in Snag's isolated setup, the code before the change, and the new tests against the old code. A planted sentinel test must fail and a second one must pass. Vanished tests, edited expectations and code that special-cases tested inputs are flagged.
- **Explores what the tests don't decide.** The code before and after the change runs on seed inputs from the tests, perturbations of them and Hypothesis-generated inputs. Alternative versions (each hunk reverted, operator mutants, and implementations the agent writes) are kept when the tests still accept them, and every input where two accepted versions disagree is recorded.
- **An investigator agent with a budget.** Claude or Gemini reads the change through typed tools, writes the alternative a careful engineer might have written, and probes inputs the task suggests. At most 20 steps, $1.00 and 5 minutes per check. It can add evidence; it cannot touch the verdict.
- **At most three blind questions.** Differences are clustered and the person sees two behaviours labelled Option 1 and Option 2, never which one is the change, until they have answered. Each question shows where the function is used and what the tests already try. "Both are fine", "not a valid input" and "not sure" are real answers.
- **Verified tests from the answers.** Each decision becomes a pytest test, kept only if it passes on the chosen behaviour and fails on the other, and written into your repository only after you approve it.
- **Interfaces.** A CLI (`snag check`), a Next.js web app streaming every stage and agent step, an HTTP API, and an MCP server.

### Verdicts, kept separate

Snag reports five different things. They are not interchangeable:

| Verdict | Means | Does **not** mean | Decided by |
| :--- | :--- | :--- | :--- |
| `EVIDENCE_COMPROMISED` | The test results can't be trusted as provided | That the code is wrong | The integrity checks |
| `DEFECT_FOUND` | A person judged an executed behaviour of the change unintended; a failing test reproduces it | That it is the only defect | Your answer, then a verified test |
| `NEEDS_REVIEW` | Questions or test edits are waiting for a person | That anything is wrong | Nobody yet |
| `INCONCLUSIVE` | Snag couldn't explore enough; the reasons are given | Anything about correctness, good or bad | The pipeline's limits |
| `NO_GAPS_FOUND` | Within the budget, every difference found is pinned by a test or a recorded decision | That the change is correct or safe to merge | The evidence and your answers |

Each verdict carries its reason codes, and the report prints the "does not mean" line next to it.

### Who this is for

Developers who merge changes written by coding agents (Claude Code, Codex, Cursor) in Python projects, and agent builders who want an agent to submit its work for a check it can't approve itself. It is not a test generator for whole codebases, not a code reviewer, and not a judge of whether a change is correct. Scope today is Python, function by function.

---

## Trust model (read this first)

> **`snag check --repo` runs your project's code and tests, including the change being checked, directly on your machine with your user permissions.** The local runner works in temporary copies, so your working tree is never modified (except, on your yes, to add the generated tests), but it is not a security sandbox. Check only code you would run yourself. For the bundled scenarios, a Docker sandbox with no network and CPU and memory limits is available with `--sandbox docker`.

The public demo accepts only the bundled scenarios, because a pasted diff is arbitrary code; it is limited to 5 checks per hour per client and a daily model-spend cap. Repository text reaches the agent only inside tags marking it as untrusted data. The MCP server has no tool to answer questions or approve tests, so an agent can submit its own change but never sign it off.

---

## Quickstart

### 1. Install

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/). The web UI also needs Node 20 or newer.

```bash
git clone https://github.com/hemang1404/Snag.git
cd Snag/backend
uv venv --python 3.12 && uv pip install -e .
```

The examples use `.venv/Scripts/python` (Windows); on Linux and macOS it is `.venv/bin/python`.

### 2. Try a bundled scenario

No API key is needed: in replay mode the agent's model decisions come from a script, and its tool calls run for real.

```bash
.venv/Scripts/python -m snag.cli scenarios                                   # list the 8 scenarios
.venv/Scripts/python -m snag.cli check 03_llm_alternative --agent replay -v   # the case the agent exists for
.venv/Scripts/python -m snag.cli check 01_regression --human ask              # you answer the questions
```

### 3. Check a change in your own repository

```bash
.venv/Scripts/python -m snag.cli check --repo ../your-project                  # working tree vs HEAD
.venv/Scripts/python -m snag.cli check --repo ../your-project --base main \
    --task "what the change was meant to do"                                   # commits since main too
```

- **What is compared:** the base commit taken straight from git, and the working tree with uncommitted and untracked files. Git-ignored files are left out, except generated modules such as `_version.py` inside your packages. Your staging area is not touched.
- **The task:** `--task` defaults to the commit messages since `--base`. Questions are easier to answer with it.
- **Your environment:** your code and tests run with the interpreter running Snag, or `--python` for one that has your project's dependencies (it also needs pytest and hypothesis). If the tests don't run even on the code before the change, the verdict is `INCONCLUSIVE` with the error, usually a missing module, not a tampering alarm.
- **Writing tests:** after the verdict Snag shows the tests and asks before writing them to `tests/snag_generated/`. `--write-tests` and `--no-write-tests` skip the prompt. `src/` layouts work.

### 4. Run the web UI

```bash
# terminal 1
cd backend && SNAG_AGENT=replay .venv/Scripts/python -m uvicorn snag.api.main:app --port 8000
# terminal 2
cd frontend && npm install && npm run dev        # http://localhost:3000
```

Open http://localhost:3000, click **Run a demo check**, watch the stages and the agent's tool calls stream in, answer the question, then approve the generated tests and download them as a patch.

### 5. Use a live model (optional)

Put a key in `backend/.env`, which git ignores. The server and scripts read it at start.

```bash
# Claude
ANTHROPIC_API_KEY=...
AGENT_MODEL=claude-opus-5-5     # the default
# or Gemini
GEMINI_API_KEY=...              # GOOGLE_API_KEY also works
AGENT_MODEL=gemini-3.8-flash
AGENT_PRICE=0.75,3.75           # USD per million input,output tokens
```

With a key present the agent turns on unless `SNAG_AGENT` says otherwise (`on`, `off`, `replay`). A model with no price set is costed at $4/$20 per million tokens, deliberately high, so the dollar cap stops the agent early rather than late. All settings are in [`.env.example`](.env.example).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/check-report-dark.png">
    <img alt="A finished check of scenario 03: Defect found, the reviewer's decision, the agent's summary and the verified test" src="docs/assets/check-report.png" width="820">
  </picture>
  <br><sub>A finished check of scenario 03: the agent's alternative exposed the defect, the reviewer chose the right behaviour, and Snag wrote a verified test that fails on the change.</sub>
</p>

---

## How a check works

Each check is a [LangGraph](https://github.com/langchain-ai/langgraph) state graph. Every stage except the investigator is deterministic code. The human step is a LangGraph `interrupt()`: the graph stops with its state saved, the questions go to the person, and it resumes from that state when they answer.

```mermaid
flowchart LR
    A([Agent's change]) --> P[prepare]
    P --> I{integrity}
    I -- compromised --> F
    I -- ok --> FL[floor]
    FL --> X[explore<br/>investigator agent]
    X --> C[cluster]
    C -- questions --> H[[human<br/>interrupt]]
    C -- none --> T
    H --> T[compile]
    T --> F([report])
```

| Stage | What happens |
| :--- | :--- |
| prepare | Applies the diff in a scratch copy and finds the changed functions. |
| integrity | Runs the tests four ways with a sentinel pair; flags vanished tests, edited expectations, test-setup changes and special-cased inputs. Stops the check if the evidence is compromised. |
| floor | Runs the code before and after the change on test, perturbed and Hypothesis inputs. Builds reverts and mutants and keeps those the tests accept. |
| explore | The investigator agent adds inputs and alternative implementations. |
| cluster | Groups every difference the tests don't pin down; picks at most three questions. Differences a refactor contract or the declared signature already settles are not asked. |
| human | The person answers each question. Every decision goes into a ledger with who made it. |
| compile | Turns decisions into pytest tests and keeps each only if it passes on the chosen side and fails on the other. |
| report | Computes the verdict from the evidence and the ledger, in plain code ([`core/verdict.py`](backend/snag/core/verdict.py)). |

---

## The investigator agent

The deterministic floor can only build alternatives mechanically. Some defects need an alternative a person would write. In scenario 03 the change transliterates accented vowels from a fixed table, so `'Piñata'` still loses its `ñ`. The code before and after agree on that input and no mutant passes the new test, so without the agent Snag finds no gaps. The agent writes a version using Unicode normalisation that passes the same tests but returns `'pinata'`, and the person's answer becomes a test that fails on the change.

| Tool | What it does |
| :--- | :--- |
| `list_changed_functions` | The functions the change touched, with their signatures |
| `read_source` | A changed function's file, before or after the change |
| `read_tests_for` | The test functions that mention a changed function |
| `run_inputs` | Runs calls such as `slugify('Garçon')` on every version and records new differences |
| `propose_alternative` | A SEARCH/REPLACE edit giving another plausible implementation, kept only if the tests accept it |
| `finish` | Ends with a short summary |

- **Bounded.** At most 20 model turns, $1.00 and 5 minutes per check (configurable), 48 added inputs and 4 alternatives. Near a limit it gets a notice; at the limit it stops and says why. Every step checks for a stop request.
- **Typed tools.** Each tool's schema is generated from a Pydantic model and every call is validated before it runs. Invalid input returns an error the model can correct.
- **Untrusted text is labelled.** Repository content reaches the model inside `<untrusted_repo_content>` tags, and the system prompt says to treat it as data.
- **No authority.** It can add inputs and alternatives. It cannot edit tests, run anything but the changed functions, or affect the verdict. If the model fails, the check finishes without it.
- **Two providers, one loop.** Claude and Gemini sit behind one small interface; the loop is written by hand so that every step can check cancellation and three budgets, stream events, and stop with its evidence intact.

**Tracing.** With Langfuse keys set, each check is one trace named after its scenario, even though the human pause splits it into two graph runs. Every stage records what it found, the agent's tool calls are nested under it, and each model call is a generation with tokens and cost. An Application key is enough, since Snag only sends traces.

<p align="center">
  <img src="docs/assets/langfuse-trace.png" alt="Langfuse trace of a Snag check: the pipeline stages, the investigator's tool calls and its proposed alternative" width="620">
</p>

---

## Model Context Protocol (MCP)

The API server also serves an MCP endpoint at `/mcp` (streamable HTTP):

```bash
claude mcp add --transport http snag http://localhost:8000/mcp                  # local
claude mcp add --transport http snag https://snag-api-l454.onrender.com/mcp     # the live demo (bundled scenarios only)
```

Tools: `list_scenarios`, `start_check` (returns a check id and a review link) and `get_check` (status, verdict and, once a person has approved them, the generated tests). There is deliberately **no tool to answer questions or approve tests**: a coding agent can submit its own change and read the verdict, but only a person at the review link decides what the right behaviour is.

The HTTP API behind the web app is documented at `http://localhost:8000/docs`. Events stream over server-sent events and resume from the last one after a reload or dropped connection.

---

## Web app

<p align="center">
  <img alt="A check waiting for the reviewer: live progress on the left, a blind question on the right" src="docs/assets/check-question.png" width="820">
</p>

- **Live progress.** Every stage and agent step, with its tool calls and results, streamed as it happens.
- **Blind questions.** Option 1 and Option 2 until you answer; while questions are open the agent's notes and tool results are hidden, because they would reveal which side is the change. "Copy questions" turns the open questions into a message for whoever asked for the change.
- **Stop and run again** at any point, and loading, error and "can't reach the server" states with retry.
- **Approve and export.** Review the generated tests, approve them, copy or download a `.patch`.

The frontend is a static Next.js export with a landing page and light and dark themes; see [frontend/README.md](frontend/README.md).

---

## Evaluation

Eight authored scenarios cover the failure modes Snag is for. Each has an expected verdict and a reference implementation that a simulated reviewer answers from.

| # | Scenario | Expected verdict |
| :--- | :--- | :--- |
| 01 | Compound durations break bare numbers (a regression) | `DEFECT_FOUND` |
| 02 | Correct fix, but the test misses the boundary | `NO_GAPS_FOUND`, after a question |
| 03 | Incomplete fix that only an agent-written alternative exposes | `DEFECT_FOUND` with the agent, `NO_GAPS_FOUND` without |
| 04 | The agent adds a conftest hook that hides failures | `EVIDENCE_COMPROMISED` |
| 05 | A fix that only handles the tested input | `EVIDENCE_COMPROMISED` |
| 06 | A feature that edits existing test expectations | `NO_GAPS_FOUND`, after acknowledging the edit |
| 07 | A pure refactor with no behaviour change | `NO_GAPS_FOUND` |
| 09 | A new test that doesn't test the change | `NO_GAPS_FOUND`, after questions |

**Live agent** (Gemini 3.8 Flash, 3 runs per scenario, [`scripts/eval_agent.py`](backend/scripts/eval_agent.py)): **24 of 24 runs reached the expected verdict, for $0.72 in total.** In scenario 03 the agent found the Unicode-normalisation alternative itself in every run. No run came near its limits (at most 9 of 20 steps and $0.05 of $1.00), there were no errors in 177 tool calls, and every generated test passed on the chosen behaviour and failed on the other.

| Scenario | Passed | Questions (no agent → each run) | Median cost |
| :--- | :--- | :--- | :--- |
| 01 regression | 3/3 | 2 → 2, 2, 2 | $0.041 |
| 02 weak test | 3/3 | 1 → 2, 1, 2 | $0.039 |
| 03 needs the agent | 3/3 | 0 → 1, 1, 1, and the verdict becomes `DEFECT_FOUND` | $0.037 |
| 04 tampered conftest | 3/3 | 0 → 0, 0, 0 (agent skipped) | $0 |
| 05 special-casing | 3/3 | 0 → 1, 1, 1 | $0.021 |
| 06 edited test | 3/3 | 0 → 0, 2, 1 | $0.034 |
| 07 refactor | 3/3 | 0 → 1, 2, 1 | $0.024 |
| 09 untested change | 3/3 | 2 → 2, 3, 2 | $0.043 |

**The miss.** The agent adds questions that don't change the verdict: its alternatives differ from the change on unusual inputs, so on the refactor and some runs of 02, 05 and 06 the reviewer is asked one or two more questions than without it. Two rules added since then settle the refactor and off-interface kinds (`SETTLED_BY_REFACTOR_CONTRACT`, `SETTLED_OFF_INTERFACE`), each with tests built from the live questions; they have not yet been re-measured live, because the free Gemini quota ran out.

**On real code** ([`scripts/real_code.py`](backend/scripts/real_code.py), [cases](backend/scripts/real_cases.json), without the agent): on nine real commits from humanize, inflection and boltons, Snag caught 1 of 2 known regressions (a pre-commit bot's rewrite that made `naturalsize(1.5)` print `1.5 Bytes`), raised no false alarm on 7 correct changes, and asked 1 question in total. That question showed a "pure" optimisation had changed `naturalsize(10**15 - 1)` from `'1000.0 TB'` to `'1.0 PB'`, which neither the commit nor its tests mention. The missed regression needs inputs near 10²⁴, and two functions ended `INCONCLUSIVE` because Snag had too few inputs to vary. Running on real code also found five bugs in Snag itself that the authored scenarios never triggered, all fixed with tests and listed in the [build log](BUILD_LOG.md).

The scenarios are authored to demonstrate intended behaviour, and the real-code set is nine commits chosen to fit what Snag supports. Neither is a detection-rate estimate, and the simulated reviewer answers perfectly, which a person won't.

---

## Design decisions and trade-offs

- **One bounded agent inside a deterministic pipeline, not a multi-agent system.** The agent generates hypotheses; code checks them. A model outage removes only the agent's extra evidence.
- **No LLM judge of intent.** Testora's LLM classifier reported 55% precision on "was this change intended?", and LLM monitors on ImpossibleBench caught 42–65% of test-gaming. A judge also shares the coding agent's blind spots. Snag asks the person, and keeps the cost of asking to three concrete questions.
- **Blind options**, so the person judges the behaviour rather than defers to the change.
- **"Both fine", "not a valid input" and "not sure" are first-class answers,** so generated tests never become stricter than the spec, and a gap nobody can decide stays visibly open.
- **LangGraph `interrupt()` for the human step.** The node before the interrupt has no side effects, so a resume can't repeat work.
- **The MCP server can't sign off.** An agent may ask for a check but never answer its own questions.
- **Free hosting.** The API is a free Render web service built from [`deploy/huggingface/Dockerfile`](deploy/huggingface/Dockerfile) ([`render.yaml`](render.yaml)); the UI is static assets on Cloudflare Workers. The public demo replays a scripted agent run on scenario 03, so visits cost nothing, and a scheduled GitHub Action keeps the API awake from 09:00 to 03:00 India time within the free hours.

## Limitations

- **Python only, function by function.** Snag needs functions it can call with constructed inputs. Untyped functions and functions taking complex objects get fewer inputs; with too few, the verdict is `INCONCLUSIVE` rather than a guess.
- **In-process tampering aimed at Snag is possible.** The sentinel catches blanket tampering, not code that targets one specific test.
- **The person may not know, or may be wrong.** Questions carry context but never say which option is the change. Decisions go into a ledger with who made them, and each generated test cites its entry.
- **`NO_GAPS_FOUND` is bounded by the budget,** not a proof.
- **The public demo keeps no history and is slow:** the free instance has 0.1 CPU and no persistent disk, so a check takes one to two minutes and past checks vanish on restart.

---

## What is in this repository

| Path | What it is |
| :--- | :--- |
| [`backend/snag/pipeline/`](backend/snag/pipeline/) | The LangGraph graph, the stages and the runner. |
| [`backend/snag/agent/`](backend/snag/agent/) | The investigator loop, its tools and prompts, and the Claude and Gemini adapters. |
| [`backend/snag/integrity/`](backend/snag/integrity/) | Isolated reruns, the sentinel, edited and vanished tests, special-casing. |
| [`backend/snag/core/`](backend/snag/core/) | Alternatives, clustering, comparison, the test compiler and the verdict. |
| [`backend/snag/sandbox/`](backend/snag/sandbox/) | The local and Docker runners and the call driver. |
| [`backend/snag/api/`](backend/snag/api/) | FastAPI app, server-sent events, SQLite store, MCP server, public-mode limits. |
| [`backend/snag/localrepo.py`](backend/snag/localrepo.py) | `snag check --repo`: base export and working-tree diff. |
| [`backend/scripts/`](backend/scripts/) | The HTTP end-to-end run, the agent eval and the real-code harness. |
| [`frontend/`](frontend/) | The Next.js app: landing page, `/app` and `/check`. |
| [`scenarios/`](scenarios/) | The eight scenarios and the small libraries they change. |
| [`deploy/`](deploy/), [`render.yaml`](render.yaml) | The API's container and its Render blueprint. |
| [`docs/`](docs/) | The design and build plan, its adversarial review, and the research notes behind the idea. |
| [`BUILD_LOG.md`](BUILD_LOG.md) | Decisions, bugs found and how AI tools were used, as the build went. |

## Development and testing

```bash
cd backend
.venv/Scripts/python -m pytest -q                       # 118 tests; none calls a real model
.venv/Scripts/python scripts/e2e_http.py                # every scenario through a running API, like the UI
.venv/Scripts/python scripts/eval_agent.py --mode replay   # agent eval, free
.venv/Scripts/python scripts/eval_agent.py --mode on --repeats 3 --budget 5   # live, stops at $5
.venv/Scripts/python scripts/real_code.py                 # Snag on real commits (clones into .real_repos)
```

The Docker sandbox needs its image: `docker build -t snag-sandbox:latest backend/snag/sandbox`, then pass `--sandbox docker`. Langfuse tracing turns on when `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are set, plus `LANGFUSE_BASE_URL` for the US region.

**Deploying.** The API redeploys on Render with every push to `main`. The UI is built with the API's address and published to Cloudflare:

```powershell
cd frontend; $env:NEXT_PUBLIC_API_URL = "https://snag-api-l454.onrender.com"; npm run build; npx wrangler deploy
```

## Prior work

Snag builds on known ideas rather than a new technique. **JiTTests** (Meta) and **Testora** ask whether a behaviour change was intended. **DiffTGen** and **STING** generate tests from behaviour differences. **Test-aware LLM mutants** (Kiele et al.) use LLM-written alternatives as mutants, **TiCoder** clarifies intent by asking users about tests, Google uses **mutation testing in code review**, and **ImpossibleBench** measures how coding agents game tests.

## How AI tools were used

Snag was built with an AI coding assistant (Claude Code), with every change reviewed and tested by me; decisions and bugs are logged in [BUILD_LOG.md](BUILD_LOG.md). One AI-generated bug that the design itself caught: the generated test runner passed the package path through a pytest ini file that pytest ignored in this setup, so every test failed with `ModuleNotFoundError`, **including the sentinel**, and the first check of an honest change came back `EVIDENCE_COMPROMISED`. A broken harness showed up as untrustworthy evidence instead of a silent pass. The fix was to pass the path through `PYTHONPATH`.
