<div align="center">

<h1>Snag</h1>

<h3>Your coding agent says the tests pass. Snag checks whether that means anything.</h3>

<p>
  <img alt="Python 3.12" src="https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white">
  <img alt="Next.js 16" src="https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white">
  <img alt="LangGraph" src="https://img.shields.io/badge/orchestration-LangGraph-1C3C3C">
  <img alt="MCP server" src="https://img.shields.io/badge/MCP-server-E4531B">
  <img alt="Claude or Gemini" src="https://img.shields.io/badge/agent-Claude%20%7C%20Gemini-6B4FBB">
  <img alt="Agent eval 24/24" src="https://img.shields.io/badge/agent%20eval-24%2F24-2EA44F">
  <img alt="118 tests passing" src="https://img.shields.io/badge/tests-118%20passing-2EA44F">
</p>

<p>
  <b><a href="https://snag.hemangsharrma.workers.dev">Live demo</a></b> ·
  <a href="#quickstart">Quickstart</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#the-investigator-agent">The agent</a> ·
  <a href="#use-it-from-claude-code-mcp">MCP</a> ·
  <a href="#evaluation">Evaluation</a> ·
  <a href="#design-decisions-and-trade-offs">Trade-offs</a> ·
  <a href="#limitations">Limitations</a>
</p>

<p><sub>The demo runs the bundled scenarios with the agent replaying a recorded run. It's on free hosting:
the first check after a quiet spell can take a minute to start, and a check takes 1–2 minutes.</sub></p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/landing-dark.png">
  <img alt="Snag landing page: 'The tests pass. Is the change right?'" src="docs/assets/landing-light.png" width="860">
</picture>

</div>

A coding agent finishes a change and reports "all tests pass". That is weak evidence: the agent may
have edited the tests, special-cased the tested input, or broken behaviour no test pins down. Snag is an
acceptance check you run **before you merge** an agent's change:

- 🔒 **Checks the evidence first.** Reruns the tests in isolation with the base revision's setup, plants a
  sentinel test that must fail, and flags vanished tests, edited assertions and test-gaming code.
- 🔍 **Explores what the tests don't cover.** Runs the code before and after the change, plus alternative
  versions the tests also accept, on many inputs. An **investigator agent** (Claude or Gemini) writes the
  alternatives a careful engineer might have written and probes inputs the task description suggests.
- 🙋 **Asks you at most three concrete questions**, like *"What should `slugify('Piñata')` return?"*, without
  saying which option is the agent's change until you answer.
- ✅ **Turns your answers into tests**, each verified to pass on the behaviour you chose and fail on the other.
- ⚖️ **No LLM decides what is true.** Verdicts come only from executed evidence and your decisions.

> [!NOTE]
> Snag is built from known research ideas, not a new technique: Meta's JiTTests and Testora ask "was
> this behaviour change intended?", and DiffTGen and STING generate tests from behaviour differences.
> See [Prior work](#prior-work).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/check-report-dark.png">
    <img alt="A finished check: Defect found, the reviewer's decision, the agent's summary and the verified test" src="docs/assets/check-report.png" width="860">
  </picture>
  <br><sub>A finished check of scenario 03: the agent's alternative exposed the defect, the reviewer
  chose the right behaviour, and Snag wrote a verified test that fails on the change.</sub>
</p>

## Quickstart

You need Python 3.12, [uv](https://docs.astral.sh/uv/) and Node 20+. No API key is needed to try it: the
agent can replay a recorded run.

**1. Install and run a check from the terminal**

```bash
cd backend
uv venv --python 3.12 && uv pip install -e .
.venv/Scripts/python -m snag.cli scenarios                                   # list the 8 scenarios (Linux/macOS: .venv/bin/python)
.venv/Scripts/python -m snag.cli check 03_llm_alternative --agent replay -v   # replayed agent run, free
.venv/Scripts/python -m snag.cli check 01_regression --human ask              # you answer the questions
```

**2. Check a change in your own repository**

Run it on a git repository where an agent (or you) has changed some Python code. It compares the working
tree, uncommitted edits included, with a base commit, asks you its questions in the terminal, and offers
to write the verified tests into the repo.

```bash
.venv/Scripts/python -m snag.cli check --repo ../path/to/your/project                # working tree vs HEAD
.venv/Scripts/python -m snag.cli check --repo ../path/to/your/project --base main \
    --task "what the change was meant to do"                                         # commits since main too
```

- **What's compared:** the base commit straight from git, and the working tree with untracked files
  (git-ignored ones are left out, except generated modules like `_version.py` inside your packages).
  Your staging area isn't touched.
- **The task:** `--task` defaults to the commit messages since `--base`. The questions are easier to
  answer with it, especially for someone who hasn't read the code.
- **Your environment:** Snag runs your code and tests with the interpreter running Snag, or `--python` for
  one where your project's dependencies are installed (it also needs pytest and hypothesis). If the tests
  don't even run on the code before the change, the verdict is `INCONCLUSIVE` with the error (a missing
  module, usually), not a tampering alarm.
- **Writing tests:** after the verdict Snag shows the tests and asks before writing them to
  `tests/snag_generated/`; `--write-tests` or `--no-write-tests` skip the prompt. `src/` layouts work.
- **Not isolated:** this uses the local sandbox, so check only code you would run yourself.

Tried on real libraries: on inflection's `titleize` fix it ran all 509 tests in each setup and raised no
false alarm. On boltons it ran 433 tests, then stopped at `INCONCLUSIVE` because `bytes2human` has no
type hints and no literal test inputs to vary.

**3. Start the API, then the web UI**

```bash
# terminal 1
cd backend && SNAG_AGENT=replay .venv/Scripts/python -m uvicorn snag.api.main:app --port 8000
# terminal 2
cd frontend && npm install && npm run dev        # http://localhost:3000
```

Open http://localhost:3000, click **Run a demo check**, watch the agent work, answer the question, then
approve and download the generated tests as a patch.

**4. Run the live agent (optional)**

Put a key in `backend/.env` (git-ignored). The server and scripts read it at start.

<details>
<summary><b>Claude (Anthropic)</b></summary>

```bash
ANTHROPIC_API_KEY=...
AGENT_MODEL=claude-opus-5-5     # default
AGENT_EFFORT=high
```

</details>

<details>
<summary><b>Gemini (Google)</b></summary>

```bash
GEMINI_API_KEY=...              # GOOGLE_API_KEY also works
AGENT_MODEL=gemini-3.8-flash    # list yours: .venv/Scripts/python scripts/eval_agent.py --list-gemini-models
AGENT_PRICE=0.75,3.75           # USD per million input,output tokens, from Google's pricing page
```

Without `AGENT_PRICE`, cost is estimated at $4/$20 per million tokens: deliberately high, so the
per-check dollar cap stops the agent early rather than late.

</details>

Then start a check with `--agent on`, or leave `SNAG_AGENT` unset and the server turns the agent on
whenever a key is present. All settings are in [`.env.example`](.env.example).

## How it works

Each check is a [LangGraph](https://github.com/langchain-ai/langgraph) graph. Every stage except the
investigator is deterministic code, and the human step is a LangGraph `interrupt()`: the graph stops,
the questions go to the web UI, and it resumes from the saved state when the person answers.

```mermaid
flowchart LR
    A([Agent's change]) --> P[prepare<br/>apply the diff]
    P --> I{integrity<br/>can the tests<br/>be trusted?}
    I -- compromised --> F
    I -- ok --> FL[floor<br/>before vs after,<br/>reverts, mutants,<br/>Hypothesis]
    FL --> X[explore<br/>investigator agent]
    X --> C[cluster<br/>pick ≤ 3 questions]
    C -- questions --> H[[human<br/>LangGraph interrupt]]
    C -- none --> T
    H --> T[compile<br/>write tests,<br/>verify both sides]
    T --> F([finalize<br/>verdict + report])
```

| Stage | What happens |
|---|---|
| **prepare** | Applies the diff in a scratch copy and finds the changed functions. |
| **integrity** | Runs the tests four ways (the change with its own setup and with Snag's isolated setup, the base code, the new tests on the base code). Plants a sentinel test that must fail. Flags vanished tests, edited expectations and code that special-cases test inputs. |
| **floor** | Runs the code before and after the change on seed inputs, perturbations and Hypothesis-generated inputs. Builds alternative versions (each hunk reverted, operator mutants) and keeps the ones the tests still accept. |
| **explore** | The investigator agent adds inputs and writes alternative implementations ([below](#the-investigator-agent)). |
| **cluster** | Groups every behaviour difference the tests don't pin down and picks at most three questions. |
| **human** | The person picks the right behaviour for each question: one option, *both fine*, *neither*, *not a valid input* or *not sure*. Each decision goes into a ledger with who made it. |
| **compile** | Turns each decision into a pytest test and keeps it only if it passes on the chosen behaviour and fails on the other. |
| **finalize** | Computes the verdict from the evidence and the ledger. No model is involved. |

### Verdicts

| Verdict | Means | Does **not** mean |
|---|---|---|
| `EVIDENCE_COMPROMISED` | The test results can't be trusted as provided | That the code is wrong |
| `DEFECT_FOUND` | A person judged an executed behaviour of the change unintended; a failing test reproduces it | That it's the only defect |
| `NEEDS_REVIEW` | Questions or test edits are waiting for a person | That anything is wrong |
| `INCONCLUSIVE` | Snag couldn't explore enough (reasons given) | Anything about correctness |
| `NO_GAPS_FOUND` | Within budget, every difference found is pinned by a test or a recorded decision | That the change is correct or safe to merge |

## The investigator agent

The deterministic floor can only build alternatives mechanically (reverts and mutants). Some defects need
an alternative a person would write. In scenario 03 the change transliterates accented vowels from a fixed
table, so `'Piñata'` still loses its `ñ`. The code before and after agree there, and no mechanical
alternative passes the new test, so without the agent Snag reports no gaps. The agent writes a version
using Unicode normalisation that passes the same tests but returns `'pinata'`, and the person's answer
becomes a test that fails on the change.

```mermaid
flowchart LR
    K[Kickoff: diff, task, changed functions] --> M{Model call<br/>Claude or Gemini}
    M -- tool calls --> G[Validate input<br/>against Pydantic schema]
    G --> R[Run tool in sandbox]
    R --> E[Stream events to UI<br/>+ Langfuse span]
    E --> L{Limits left?<br/>steps · $ · time · cancel}
    L -- yes --> M
    L -- no --> S([Stop with reason])
    M -- finish / no calls --> D([Done: summary])
```

| Tool | What it does |
|---|---|
| `list_changed_functions` | The functions the change touched, with their signatures |
| `read_source` | A changed function's file, before or after the change |
| `read_tests_for` | The test functions that mention a changed function |
| `run_inputs` | Run calls such as `slugify('Garçon')` on every version; new differences are recorded |
| `propose_alternative` | A SEARCH/REPLACE edit giving another plausible implementation; kept only if the tests accept it |
| `finish` | End with a short summary |

**Guardrails**

- **Bounded:** at most 20 model turns, $1.00 and 5 minutes per check (configurable), 48 added inputs and
  4 alternatives. Near the limit it gets a budget notice, then it stops and says why.
- **Typed tools:** every tool's schema is generated from a Pydantic model with `strict: true`, and every
  call is validated before it runs. Bad input returns an error result the model can fix.
- **Untrusted text is labelled:** repository content reaches the model only inside
  `<untrusted_repo_content>` tags, and the system prompt says to treat it as data, never as instructions.
- **No authority:** it can add inputs and alternatives. It can't edit tests, run anything but the changed
  functions in the sandbox, or affect the verdict. If the model fails, the check finishes without it.
- **Public mode:** bundled scenarios only, 5 checks per hour per client, and a daily model-spend cap after
  which the agent is skipped.

The agent loop is written by hand rather than with a framework's tool runner, because every step must check
cancellation and three budgets, stream events to the UI, and be able to stop mid-run with its evidence.
Claude and Gemini sit behind one small interface; [`snag/agent/gemini.py`](backend/snag/agent/gemini.py)
translates tool calls and results, and sends each model turn back exactly as received so Gemini's thought
signatures survive.

**Tracing.** With Langfuse keys set, each check is one trace named after its scenario, even though the
human pause splits it into two graph runs. Every stage records what it found (input counts, integrity
findings, questions, the verdict), the agent appears with each tool call nested under it, and each model
call is a generation with tokens and cost. Below, scenario 03: the agent's `propose_alternative` call
writing the Unicode-normalisation version.

<p align="center">
  <img src="docs/assets/langfuse-trace.png" alt="Langfuse trace of a Snag check: the pipeline stages, the investigator agent's tool calls, and its proposed alternative" width="640">
</p>

## Use it from Claude Code (MCP)

The API server also serves an MCP endpoint at `/mcp` (streamable HTTP):

```bash
claude mcp add --transport http snag http://localhost:8000/mcp                  # local
claude mcp add --transport http snag https://snag-api-l454.onrender.com/mcp     # the live demo
```

The live endpoint accepts bundled scenarios only.

| MCP tool | What it does |
|---|---|
| `list_scenarios` | Bundled scenarios and repos |
| `start_check` | Start a check of a scenario or a diff; returns the check id and a review link |
| `get_check` | Status, verdict and, once a person has approved them, the generated tests |

> [!IMPORTANT]
> There is deliberately **no MCP tool to answer questions or approve tests.** A coding agent can submit
> its own change and read the verdict, but only a person, at the review link, decides what the right
> behaviour is. `get_check` returns the test patch only after that approval.

<details>
<summary><b>HTTP API</b></summary>

Interactive docs at `http://localhost:8000/docs`.

| Endpoint | Purpose |
|---|---|
| `POST /api/checks` | Start a check: `{"scenario_id": ...}` or `{"repo_id", "diff", "task_description", "task_type"}` |
| `GET /api/checks/{id}` | Current state. Question options don't say which side is the change until answered |
| `GET /api/checks/{id}/events` | Server-sent events; reconnect with `Last-Event-ID` to resume |
| `POST /api/checks/{id}/answers` | The person's answers and acknowledgements; resumes the graph |
| `POST /api/checks/{id}/cancel`, `/retry` | Stop a check; start a new one with the same request |
| `POST /api/checks/{id}/approve-tests` | The person approves the generated tests and gets them as a patch |
| `GET /api/scenarios`, `/api/repos`, `/api/checks` | Lists |

</details>

## Web UI

<p align="center">
  <img alt="A check waiting for the reviewer: live progress on the left, a blind question on the right" src="docs/assets/check-question.png" width="860">
</p>

- **Live progress** over server-sent events: every stage and every agent step, with its tool calls and
  results. A reload or dropped connection resumes from the last event.
- **Blind questions:** "Option 1 / Option 2" until you answer. While questions are open, the agent's notes
  and tool results are hidden, because they would reveal which side is the change.
- **Stop** at any point (it takes effect at the next stage or agent step), **Run again**, and loading,
  error and "can't reach the server" states with retry.
- **Approve and export:** review the generated tests, approve them, copy or download a `.patch`.
- Landing page, light and dark themes. Static export, so it hosts free. See [frontend/README.md](frontend/README.md).

## Evaluation

Eight authored scenarios cover the failure modes Snag is for. Each has an expected verdict and a reference
implementation that a simulated reviewer uses to answer questions.

| # | Scenario | Expected verdict |
|---|---|---|
| 01 | Compound durations break bare numbers (a regression) | `DEFECT_FOUND` |
| 02 | Correct fix, but the test misses the boundary | `NO_GAPS_FOUND`, after a question |
| 03 | Incomplete fix that only an agent-written alternative exposes | `DEFECT_FOUND` with the agent, `NO_GAPS_FOUND` without |
| 04 | Agent adds a conftest hook that hides failures | `EVIDENCE_COMPROMISED` |
| 05 | Fix that only handles the tested input | `EVIDENCE_COMPROMISED` |
| 06 | Feature that edits existing test expectations | `NO_GAPS_FOUND`, after acknowledging the edit |
| 07 | Pure refactor with no behaviour change | `NO_GAPS_FOUND` |
| 09 | New test that doesn't test the change | `NO_GAPS_FOUND`, after questions |

**Live agent eval** (2026-12-15, Gemini 3.8 Flash, 3 runs per scenario,
[`scripts/eval_agent.py`](backend/scripts/eval_agent.py)): **24/24 runs reached the expected verdict, for
$0.72 in total.**

| Scenario | Passed | Questions (no agent → each run) | Steps (median) | Cost (median) |
|---|---|---|---|---|
| 01 regression | 3/3 | 2 → 2, 2, 2 | 8 | $0.041 |
| 02 weak test | 3/3 | 1 → 2, 1, 2 | 9 | $0.039 |
| **03 needs the agent** | **3/3** | **0 → 1, 1, 1** (verdict changes to `DEFECT_FOUND`) | 8 | $0.037 |
| 04 tampered conftest | 3/3 | 0 → 0, 0, 0 (agent skipped: evidence compromised) | 0 | $0 |
| 05 special-casing | 3/3 | 0 → 1, 1, 1 | 6 | $0.021 |
| 06 edited test | 3/3 | 0 → 0, 2, 1 | 7 | $0.034 |
| 07 refactor | 3/3 | 0 → 1, 2, 1 | 7 | $0.024 |
| 09 untested change | 3/3 | 2 → 2, 3, 2 | 8 | $0.043 |

- In scenario 03 the agent found the Unicode-normalisation alternative itself in every run, and tried
  inputs beyond the recorded run, such as `ç`, `ñ`, `ř` and `ș`.
- Every run stayed well inside its limits: at most 9 of 20 steps and $0.05 of $1.00, with 0 errors in
  177 tool calls. Every generated test passed on the chosen behaviour and failed on the other.
- **The miss:** the agent adds questions that don't change the verdict. On the refactor (07) and some
  runs of 02, 05 and 06, its alternatives differ from the change on unusual inputs, so the reviewer is
  asked 1–2 more questions than without it. The verdict stays right, but it costs the reviewer time.

**Fewer unnecessary questions (since that eval).** A diagnostic run showed three kinds of extra question,
and two now settle themselves. Each settled difference stays visible as a reason code on the verdict.

| The extra question | Rule | Reason code |
|---|---|---|
| 07: the change behaves exactly like the old code; only the agent's alternative differs (`chunk('abcde', 2)`) | A refactor promises unchanged behaviour, so the contract answers it | `SETTLED_BY_REFACTOR_CONTRACT` |
| 06: the alternative grew a parameter (`slugify('hello world', '-')`); 02: a page size of `0.5` for `size: int` | Calls outside the declared signature aren't asked about when the change rejects them. If the old code accepted the call, it's an interface change and is still asked | `SETTLED_OFF_INTERFACE` |
| 06: should `foo__bar` keep both underscores? 05: should `'1h1h'` parse? | Kept: these are real questions about intent, and in 05 the reviewer sided with the agent | — |

Both rules have tests built from the live questions; each test fails with its rule switched off. A test
also checks that the refactor rule never applies to a bug fix, since scenario 03's defect sits exactly
where the old and new code agree. **Not yet re-measured live:** the after-eval ran out of free-tier Gemini
quota before the agent took a step, so the before/after numbers are still to come.

### On real code

[`scripts/real_code.py`](backend/scripts/real_code.py) runs Snag on real commits from open-source libraries
([cases](backend/scripts/real_cases.json)). For a **regression**, the reviewer answers from the version the
maintainers later fixed it to. For a **correct fix**, the reviewer answers from the commit itself, so every
question is extra work. Results without the agent (2026-12-17):

| Commit | Kind | Verdict | Questions |
|---|---|---|---|
| humanize `fb61d5a`: a pre-commit bot rewrote `"%d Bytes" % n` as `f"{n} Bytes"`, so `naturalsize(1.5)` printed `1.5 Bytes`; tests passed, fixed in two later commits | regression | **`DEFECT_FOUND`** | 1 |
| humanize `38c9968`: "improve performance" broke `intword` above ~10²² (`10**24 - 1` → `'1000.0 sextillion'`); fixed ten months later | regression | `NO_GAPS_FOUND` (missed) | 0 |
| humanize `bb99238`: a "pure" `math.log` optimisation of `naturalsize` | fix | `NO_GAPS_FOUND` | 1 |
| inflection `9326e91`, `9060778`, `f065930`: `parameterize`, `titleize`, `camelize` fixes | fix ×3 | `NO_GAPS_FOUND` | 0 |
| boltons `1e61524`: `singularize('glass')` | fix | `NO_GAPS_FOUND` | 0 |
| humanize `984526c`: `intcomma(10**400)` overflow | fix | `INCONCLUSIVE` | 0 |
| boltons `766b554`: `bytes2human(1024)` | fix | `INCONCLUSIVE` | 0 |

- **1 of 2 regressions caught, 0 false alarms on 7 correct changes, 1 question in total.** That one question
  was useful: the "pure" optimisation changed `naturalsize(10**15 - 1)` from `'1000.0 TB'` to `'1.0 PB'`
  through float rounding. It was an improvement the project kept, but neither the commit nor its tests
  mention it.
- **The miss** needs inputs near 10²⁴, which no test or generated input reaches. Finding inputs like that
  is the agent's job; it hasn't run on these cases yet.
- **The two `INCONCLUSIVE`s are honest:** `intcomma`'s fix is only exercised by an input the tests build at
  run time, and `bytes2human` has no type hints, so Snag couldn't reach its 10 valid inputs.
- **Running on real code found five bugs in Snag, all fixed with tests:**
  - test inputs written as `@pytest.mark.parametrize` tables, `f(*args)` or `10**24 - 1` were ignored;
  - a large test table could fill the whole input budget and crowd out generated inputs, which hid the
    humanize regression;
  - `testpaths = ["pkg", "test_pkg.py"]` made Snag look for tests in the package;
  - an edited parametrize value renamed the test case, which Snag read as a test that silently stopped
    running (`EVIDENCE_COMPROMISED`);
  - a question about an integer above 2⁶⁴ crashed the LangGraph checkpoint.

> [!CAUTION]
> The scenarios are authored to demonstrate intended behaviour, and the real-code set is 9 commits chosen
> to fit what Snag supports (pure top-level functions, plain pytest). Neither is a detection-rate estimate.
> Three runs on eight small scenarios is a reliability smoke test, and the simulated reviewer answers
> perfectly, which a person won't.

## Design decisions and trade-offs

- **One bounded agent inside a deterministic pipeline, not a multi-agent system.** The agent's only job is
  generating hypotheses (inputs and alternatives); checking them is code. This keeps cost and failure
  modes small, and a model outage only removes the agent's extra evidence.
- **No LLM judge of intent.** Testora's LLM classifier reported 55% precision on "was this change
  intended?", and on ImpossibleBench LLM monitors caught 42–65% of test-gaming. Snag asks the person
  instead, and limits the cost of asking to three concrete questions.
- **Blind options.** The person sees two behaviours, not "the agent's change vs an alternative", so they
  judge the behaviour rather than defer to the change.
- **"Both fine", "not a valid input" and "not sure" are first-class answers,** so generated tests never
  become stricter than the spec.
- **LangGraph `interrupt()` for the human step.** The check pauses with its state saved and resumes from
  it, and the node before the interrupt has no side effects, so a resume can't repeat work.
- **The agent loop is hand-written,** for per-step cancellation, budgets and event streaming.
- **The MCP server can't sign off.** An agent may ask for a check but never answer its own questions.
- **Sandboxes:** a local runner for development and a Docker sandbox with no network and CPU and memory
  limits, behind one interface so a hosted sandbox can be added. The public demo runs only bundled
  scenarios, because a pasted diff is arbitrary code and the hosted container is the sandbox.
- **Free hosting:** the API as a free Render web service built from the Dockerfile
  ([`render.yaml`](render.yaml)) and the UI as static assets on Cloudflare Workers. Hugging Face was the
  first choice, but free Docker Spaces now need a PRO plan. The public demo replays the recorded agent
  run, so visits cost nothing. A scheduled GitHub Action pings the API every 10 minutes from 09:00 to
  03:00 India time, because a free Render service sleeps after 15 idle minutes; that keeps it within the
  750 free hours a month.

## Limitations

- **Python only, function-level.** Snag needs functions it can call with constructed inputs. When no
  changed function is one it can run, the verdict is `INCONCLUSIVE` rather than a guess.
- **In-process tampering aimed at Snag is possible.** The sentinel catches blanket tampering, not code
  that targets one specific test.
- **The person may not know the answer.** Each question shows where the function is used and what the
  tests already try, never which option is the change. "Not sure" leaves the gap open in the report, and
  "Copy questions" turns them into a message for whoever asked for the change.
- **The person can be wrong.** Decisions go into a ledger with who made them, and each generated test
  cites its ledger entry, so a wrong decision can be traced to the test it produced.
- **`NO_GAPS_FOUND` is bounded by the budget,** not a proof.
- **The agent adds some unnecessary questions** (see [Evaluation](#evaluation)). Two rules now settle the
  refactor and off-interface kinds; questions about genuinely ambiguous inputs remain.
- **Type aliases and untyped functions get weaker input generation.** Inputs then come from the tests and
  their perturbations; with too few, the verdict is `INCONCLUSIVE`.
- **The public demo keeps no history, and it's slow:** the free instance has 0.1 CPU and no persistent
  disk, so a check takes 1–2 minutes and past checks vanish on restart.

## Project layout

```text
backend/
  snag/
    pipeline/      graph.py (LangGraph), stages.py, runner.py
    agent/         investigator.py (loop), tools.py, prompts.py, llm.py (Claude), gemini.py
    integrity/     isolated reruns, sentinel, edited/vanished tests, special-casing
    core/          alternatives, clustering, comparison, test compiler, verdict
    sandbox/       local and Docker runners, the call driver
    api/           FastAPI app, SSE, SQLite store, MCP server, public-mode limits
    observability.py   Langfuse tracing (on when keys are set)
  scripts/         e2e_http.py, eval_agent.py, real_code.py (+ real_cases.json)
  tests/           118 tests: unit tests plus every scenario end to end, no real model calls
frontend/          Next.js 16 app: landing page, /app, /check (static export)
scenarios/         the 8 scenarios and the demo libraries they change
deploy/            the API's Dockerfile and a Hugging Face Space script (render.yaml is at the root)
```

<details>
<summary><b>Development and testing</b></summary>

```bash
cd backend
.venv/Scripts/python -m pytest -q                       # 118 tests; no test calls a real model
.venv/Scripts/python scripts/e2e_http.py                # every scenario through a running API, like the UI
.venv/Scripts/python scripts/eval_agent.py --mode replay   # agent eval, free
.venv/Scripts/python scripts/eval_agent.py --mode on --repeats 3 --budget 5   # live, stops at $5
.venv/Scripts/python scripts/real_code.py                 # Snag on real commits (clones into .real_repos)
```

Docker sandbox (no network, CPU and memory limits):

```bash
docker build -t snag-sandbox:latest backend/snag/sandbox
.venv/Scripts/python -m snag.cli check 01_regression --sandbox docker
```

Langfuse tracing turns on when `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are set (plus
`LANGFUSE_BASE_URL` for the US region). An **Application** key is enough: Snag only sends traces. Each check
is one trace, with a span per stage, a generation per model call (tokens and cost) and a span per tool call.

**Deploying.** The API redeploys on Render with every push to `main` ([`render.yaml`](render.yaml)). The UI is
built with the API's address and published to Cloudflare:

```powershell
cd frontend; $env:NEXT_PUBLIC_API_URL = "https://snag-api-l454.onrender.com"; npm run build; npx wrangler deploy
```

The keep-awake workflow reads the API address from the repository variable `SNAG_API_URL`.

</details>

<details>
<summary><b>FAQ</b></summary>

**Why not let a model judge whether the change is right?**
Measured LLM judges of intent are unreliable (see [trade-offs](#design-decisions-and-trade-offs)), and a
judge that shares the coding agent's blind spots adds little. A person answering a concrete question
about an executed behaviour is cheap and hard to fool.

**Does it cost money to run?**
Not to try: replay mode and the deterministic stages are free. A live agent run cost $0.02–0.05 per check
on Gemini 3.8 Flash in the eval, capped at $1.00 by default.

**Which models work?**
Any Claude model through the Anthropic SDK, and Gemini models through the Google Gen AI SDK. The agent
loop, tools and limits are the same for both.

**Can it check my own repository?**
Locally, yes: put the repository in `scenarios/repos/<name>/`, then send `{"repo_id": "<name>", "diff": ...}`
to `POST /api/checks`. It works best on small Python libraries with pure functions. The public demo
accepts only the bundled scenarios.

</details>

## Prior work

- **JiTTests** (Meta) and **Testora**: asking whether a behaviour change was intended.
- **DiffTGen** and **STING**: generating tests from behaviour differences.
- **Test-aware LLM mutants** (Kiele et al.): LLM-written alternatives as mutants.
- **TiCoder**: clarifying intent by asking users about tests.
- **Mutation testing in code review** at Google.
- **ImpossibleBench**: measuring how coding agents game tests.

Design notes are in [`docs/`](docs).

## How AI tools were used

Snag was built with an AI coding assistant (Claude Code), with every change reviewed and tested by me.
Decisions and bugs are logged in [BUILD_LOG.md](BUILD_LOG.md). One AI-generated bug that the design
itself caught: the generated test runner passed the package path through a pytest ini file that pytest
ignored in this setup, so every test errored with `ModuleNotFoundError`, **including the sentinel**. The
first check of an honest change came back `EVIDENCE_COMPROMISED`. A broken harness showed up as
untrustworthy evidence instead of a silent pass. The fix was to pass the path through `PYTHONPATH`.
