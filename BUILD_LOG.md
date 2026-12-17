# Build log

Running notes on decisions, AI-tool use and bugs. The README's "How AI tools were used" section will come from here.

## 2026-12-14: deterministic core

Built with Claude Code (Opus 5.5):
- the demo library and 7 scenarios;
- the driver and canonical encoder;
- the isolated pytest runner and integrity checks;
- the floor (seeds, perturbations, Hypothesis, hunk reverts, operator mutants);
- clustering, the verdict and the test compiler;
- the CLI and the Docker sandbox.

49 tests pass, and all 7 scenarios match their expected verdicts, in both the local and the Docker sandbox.

### AI-generated bugs found and fixed

1. **Isolated test runs couldn't import the package.** The generated runner wrote Snag's own pytest ini file with `pythonpath = <absolute path>` and assumed pytest would honour it. It didn't in this setup (the ini file was passed with `-c`, and the rootdir was elsewhere).
   - **Symptom:** every test errored with `ModuleNotFoundError`, including the sentinel, so the first check of an honest change came back `EVIDENCE_COMPROMISED`.
   - **How it was caught:** running the scenario and reading the junit output.
   - **Fix:** pass the code root through `PYTHONPATH`, which is still honoured with `python -P -s`.
   - **Lesson:** the sentinel did its job. A broken harness showed up as "untrustworthy evidence", not as a silent pass.
2. **JSON lines split on Unicode line separators.** The driver writes one JSON object per line with `ensure_ascii=False`. The generated reader used `str.splitlines()`, which also splits on ` `, `\x1c` and similar characters.
   - **Symptom:** Hypothesis-generated strings contain those characters, so a line was cut in half and parsing crashed.
   - **Fix:** split on `"\n"` only.

### Design adjustments made while building
- Skip alternatives whose code is the same as the agent's once docstrings are ignored. They only wasted test runs.
- Prefer witnesses derived from test inputs over Hypothesis ones: `top_k([3, 1, 2], -1)` rather than `top_k([], -453)`.
- Don't ask twice about the same input. Treat an alternative as covered once an input that has been asked about distinguishes it.

### Known issue to handle before deployment
- The sandbox image runs as a non-root `runner` user but writes into a bind mount. That works on Docker Desktop. On a Linux host, the mount's ownership must be set for that user; the Modal backend avoids the issue.

## 2026-12-15: investigator agent and LangGraph orchestration

Added `backend/snag/agent/` (model wrapper, tools, prompts, the bounded loop, a scripted model
for tests and replay) and `backend/snag/pipeline/graph.py`. The runner now drives the LangGraph
graph: `start_check` runs until the human interrupt, `finish_check` resumes from the checkpoint.

### Decisions

- **Hand-written tool loop instead of the SDK's tool runner.** Every step checks cancellation, a
  step limit, a dollar budget and a time limit, and emits events for the live UI. Near the limit a
  budget notice goes in as a mid-conversation system message, the operator channel the model
  treats as Snag's own voice rather than repository text.
- **The agent writes alternatives itself** (one SEARCH/REPLACE edit inside a changed function)
  instead of a separate isolated "mutant generator" call. One fewer model call and prompt to keep
  correct; the trade-off is that the alternatives are written by the same context that read the
  change. They still go through the same test-suite gate as the deterministic ones.
- **Graph state is only the check id.** Sandbox, workspace and Pydantic state can't go into a
  checkpoint, so they live in an in-process registry. A check can't resume in another process.
- **Defaults:** `claude-opus-5-5` at effort `high`, adaptive thinking with summarized display (shown
  in the transparency panel), top-level prompt caching, server-side refusal fallback.
- **Agent off in the test suite** (`tests/conftest.py`), so tests never spend money; agent tests use
  `ScriptedLLM`.

### Bug caught while building (AI-written)

- The recorded agent run for scenario 03 silently did nothing on its first replay. The SEARCH/REPLACE
  replacement was a YAML `|-` block, which strips the leading indentation, so the edited function
  didn't parse and the tool returned an error result. Caught because the expected verdict didn't
  match; fixed by writing the replacement as a quoted string. Same lesson as bug #2: exact text
  handling at boundaries (here YAML, there `splitlines`) is where generated code goes wrong.

## 2026-12-15: HTTP API, live events and MCP server

Added `backend/snag/api/`: a SQLite store, a check manager, the FastAPI app and the MCP server.

### Decisions

- **Worker threads, not asyncio tasks, for the pipeline.** It blocks on subprocesses (pytest,
  the driver, Docker), so each check runs in a bounded thread pool (`SNAG_MAX_CONCURRENT`); extra
  checks queue. Events from the worker are numbered, written to SQLite, and wake SSE subscribers on
  the event loop with `call_soon_threadsafe`.
- **The event log is the source of truth for the UI.** SSE replays from `Last-Event-ID`, so a
  dropped connection or a page reload loses nothing. Finished checks are served from the database
  after a restart; checks that were mid-run when the server stopped are marked FAILED, because
  their sandbox and graph checkpoint lived in that process.
- **Cancel is cooperative.** A flag every stage and agent step checks; with Docker the container is
  also removed so a long test run stops at once. An agent model call already in flight finishes
  first.
- **MCP over streamable HTTP in the API process,** so a check an agent starts appears in the web UI
  and shares the limits and database. Stateless, JSON responses. Tested with the official MCP client
  against a real Uvicorn server.
- **No answer or approve tool over MCP, and no test patch before a person approves.** An agent
  can't sign off on its own work.
- **Public mode** allows only bundled scenarios when the sandbox is the unisolated local one (a
  custom diff is arbitrary code), limits checks per client per hour, and skips the agent once the
  day's model spend reaches `DAILY_SPEND_CAP_USD`.

## 2026-12-15: web UI

Added `frontend/`: Next.js 16 (App Router, Cache Components), TypeScript, Tailwind.

### Decisions

- **The browser talks to the API directly,** including the event stream. No Next.js server code, so
  the UI can be deployed as a static-shell app and the API keeps a single CORS origin list.
- **The event stream drives everything.** The page appends events as they arrive and refetches the
  projected state after the ones that change it (status, finding, question, verdict...). Reloading a
  page mid-check replays the log; a dropped connection resumes from `Last-Event-ID`.
- **Blinding extends to the progress feed.** The API hides which question option is the change, but
  `difference` events and agent tool results name the version behind each output. Until the
  questions are answered the feed shows only counts, and the agent's tool calls without their
  results, so the activity panel can't undo the blinding.
- **Agent transparency:** each step is shown in order: thinking summary, tool call with its
  arguments, its result (paired by step, since alternative and difference events can arrive in
  between), budget notices, and the final summary with steps, inputs, alternatives and cost.
- **States:** skeletons while loading; an error box with Retry when the API is unreachable; a
  "reconnecting" notice when the stream drops; Stop while running; Retry after a failure or stop.

### Bugs found while testing in the browser

- The UI defaulted to `http://localhost:8000`. The browser resolved `localhost` to `::1` first while
  uvicorn listened on `127.0.0.1` only, so every request failed even though `curl` worked (curl
  falls back to IPv4). The default is now `127.0.0.1`.
- "Nothing suspicious" appeared while the tests were still being checked, and on checks stopped
  before the integrity stage finished. It now waits for that stage to complete.

## 2026-12-15: Gemini provider, live agent eval, README

### Decisions
- Added Gemini behind the same model interface as Claude, so the agent loop, limits and UI didn't
  change. The adapter sends each Gemini turn back exactly as received, because Gemini rejects a
  follow-up request whose tool calls have lost their thought signatures.
- No Gemini prices are hard-coded (several change on 2027-01-01). The price comes from `AGENT_PRICE`;
  without it, cost is over-estimated so the per-check dollar cap errs on the safe side.
- Kept the agent's extra questions as they are for now, and documented them as a limitation.

### Eval
- Live run, Gemini 3.8 Flash, 8 scenarios x 3 runs: 24/24 expected verdicts, $0.72, 0 errors in 177
  tool calls. In scenario 03 the agent found the Unicode-normalisation alternative unaided every time.
- Miss: on scenarios where nothing is wrong (07 most clearly) the agent adds 1-2 questions that don't
  change the verdict. The eval now records the no-agent question count so this shows directly.

### Bugs found while building (AI-written)
- `list_models()` created the Gemini client inline, so it was garbage-collected while its pager was
  still fetching pages: "Cannot send a request, as the client has been closed". Fixed by holding a
  reference for the duration of the loop. Caught on the first real call; the fake-client tests
  couldn't see it.
- The HTTP end-to-end script treated `201 Created` from `POST /api/checks` as a failure, and its SSE
  reader looked for an `event:` field the server doesn't send. Both caught on the first run.

## 2026-12-17: fewer unnecessary questions, Snag on real code

### Decisions
- Read the agent's extra questions before choosing a rule. Scenario 03's valuable question sits where the
  code before and after the change agree, so "skip agent questions where before == after" would have
  removed the one question the agent exists for.
- Two rules instead: a refactor's contract (behaviour must not change) settles survivors where the change
  kept the old behaviour; calls outside the declared signature aren't asked about when the change rejects
  them, unless the old code accepted the call. Both leave a reason code on the verdict, so nothing is
  settled silently. Questions about genuinely ambiguous inputs (`foo__bar`) stay.
- Real-code evaluation uses the maintainers' own later fix as the simulated reviewer's reference: the
  regression commit is checked, and the fixed version answers. Correct fixes answer from themselves, so
  every question on them is extra work.
- The harness keeps a library's code as it is but reduces its pytest config to `testpaths`, adds
  build-generated files (`_version.py`) and skips test files needing uninstalled plugins (freezegun,
  benchmarks). Each skip is listed with its reason in `real_cases.json`.

### Eval
- Free-tier Gemini: the diagnostic runs were cut short by 503s and rate limits but still showed the extra
  questions. The live after-eval then ran out of quota before the agent took a step in any run, so it was
  stopped and the before/after is still to measure.
- Real code, 9 commits from humanize, inflection and boltons, no agent: 1/2 regressions caught (a
  pre-commit bot's f-string rewrite of `naturalsize`), 0 false alarms on 7 correct changes, 1 question in
  total. That question found a real, unannounced behaviour change in a "pure" `math.log` optimisation. Miss:
  `intword` above 10**22, which needs inputs no test reaches.

### Bugs found by running on real code
- Inputs from `@pytest.mark.parametrize` tables, `f(*test_args)` and `10**24 - 1` were ignored, so Snag had
  0 valid inputs for humanize's `intword` and `intcomma`.
- Fixing that broke the one real catch: 60 integer seeds from humanize's tests filled the input budget and
  left no room for the floats that exposed the bug. Seeds, perturbations and generated inputs now share it.
- `testpaths = ["inflection", "test_inflection.py"]` made Snag look for tests in the package folder.
- Editing a value in a parametrize table renames the pytest case, which Snag read as a test that stopped
  running, so a legitimate change was marked `EVIDENCE_COMPROMISED`. Now a renamed case only counts if the
  change didn't touch that test file; conftest deselection is still caught.
- A question about `10**26 * 30` crashed LangGraph's checkpoint: MessagePack has no integers past 64 bits.
- My own hand check called the `math.log` rewrite behaviour-preserving after trying exact powers of 1000.
  Snag tried `10**24 - 1` and showed it wasn't.

## 2026-12-17: tracing and deployment

### Decisions
- Langfuse traces are named per check and every stage records a short summary of what it found, after
  the first real traces showed bare stage names and "undefined" outputs. Snag's key is an Application key:
  it can send traces but not read them.
- Hosting moved from Hugging Face to Render: creating the Docker Space returned 402, since free Docker
  Spaces now need a PRO plan. Render's free web service builds the same Dockerfile with no card. The UI is
  static assets on Cloudflare Workers.
- Free Render services sleep after 15 idle minutes, so a GitHub Action pings the API every 10 minutes
  (scheduled runs start late, so 14½ would miss) from 09:00 to 03:00 India time. Pinging every 30 minutes
  was considered and rejected: the service would sleep half the time. The night pause keeps usage near 560
  of the 750 free hours.

### Checked on the live site
- Scenario 03 end to end: question after about a minute, answer, verified test, `DEFECT_FOUND`, approval and
  patch export, 97 s in total on 0.1 CPU. CORS allows only the UI's origin; the MCP endpoint answers.
