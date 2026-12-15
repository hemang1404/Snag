# Snag

**Snag catches what your tests let through.**

A coding agent finishes a change and says "tests pass". Snag checks whether that means anything:

1. **Integrity:** can the test results be trusted? It reruns them with the base revision's test setup, plants a sentinel test that must fail, checks that no tests vanished, and flags edited tests and code that special-cases test inputs.
2. **Exploration:** it runs the code before and after the change on many inputs. It also runs alternative versions the tests also accept (hunk reverts, operator mutants), and then an investigator agent probes further: it picks inputs from the task description and writes alternative implementations a careful engineer might have written, to find behaviour the tests don't pin down.
3. **Questions:** it asks a human at most three concrete questions ("what should `parse_duration('2')` return?"). "Both fine", "input invalid" and "not sure" are valid answers.
4. **Tests:** it turns the answers into regression tests and verifies that each one passes on the chosen behaviour and fails on the rejected one.

No LLM decides what is true. Verdicts come from executed evidence and human decisions.

> Status: work in progress. The deterministic pipeline, the investigator agent, the LangGraph orchestration
> with a human-approval interrupt, the HTTP API with live event streaming, the MCP server, the web UI,
> the CLI, the Docker sandbox and 8 scenarios work end to end.
> Next: deployment.
> Design: [docs/Snag V2 design and build plan.md](docs/Snag%20V2%20design%20and%20build%20plan.md).

## Try it

```bash
cd backend
uv venv --python 3.12 && uv pip install -e .
.venv/Scripts/python -m snag.cli scenarios            # (Linux/macOS: .venv/bin/python)
.venv/Scripts/python -m snag.cli check 01_regression  # a simulated human answers from a reference implementation
.venv/Scripts/python -m snag.cli check 01_regression --human ask   # you answer
```

The investigator agent runs on Claude (Anthropic SDK) when `ANTHROPIC_API_KEY` is set, or on Gemini
(Google Gen AI SDK) when `GEMINI_API_KEY` is set and `AGENT_MODEL` names a Gemini model. Both go
through the same loop, tools and limits; `snag/agent/gemini.py` translates tool calls and results to
Gemini's format. See `.env.example` for the settings.

```bash
export ANTHROPIC_API_KEY=...                              # or put it in backend/.env
# or: export GEMINI_API_KEY=... AGENT_MODEL=<gemini-model-id> AGENT_PRICE=<in>,<out>
.venv/Scripts/python -m snag.cli check 03_llm_alternative -v          # live agent
.venv/Scripts/python -m snag.cli check 03_llm_alternative --agent replay -v  # replay a recorded run, no key needed
.venv/Scripts/python -m snag.cli check 03_llm_alternative --agent off        # deterministic floor only
```

Scenario 03 is the case the agent exists for: the change transliterates accented vowels from a fixed
table, so "Piñata" still loses its ñ. The code before and after the change agree there, and no
deterministic alternative passes the new test, so the floor alone reports no gaps. The agent writes an
alternative using Unicode normalisation; it passes the same tests but disagrees on "Piñata", and the
person's answer becomes a test that fails on the change.

The agent is bounded: at most 20 model turns, $1.00 and 5 minutes per check (configurable), at most
48 inputs and 4 alternatives. Repository text reaches it only inside `<untrusted_repo_content>` tags.
It can add inputs and alternatives; it can't edit tests, run anything but the changed functions in the
sandbox, or change a verdict. If the model fails, the check finishes on the deterministic evidence.

### API and MCP server

```bash
cd backend
.venv/Scripts/python -m uvicorn snag.api.main:app --port 8000
```

| Endpoint | Purpose |
|---|---|
| `POST /api/checks` | Start a check: `{"scenario_id": ...}` or `{"repo_id", "diff", "task_description", "task_type"}` |
| `GET /api/checks/{id}` | Current state. Question options don't say which side is the change until answered |
| `GET /api/checks/{id}/events` | Server-sent events; reconnect with `Last-Event-ID` to resume |
| `POST /api/checks/{id}/answers` | The person's answers and acknowledgements; resumes the check |
| `POST /api/checks/{id}/cancel`, `/retry` | Stop a check; start a new one with the same request |
| `POST /api/checks/{id}/approve-tests` | The person approves the generated tests and gets them as a patch |
| `GET /api/scenarios`, `/api/repos`, `/api/checks` | Lists |
| `/mcp` | MCP server (streamable HTTP): `list_scenarios`, `start_check`, `get_check` |

Interactive docs at `http://localhost:8000/docs`. To let Claude Code submit its own changes:

```bash
claude mcp add --transport http snag http://localhost:8000/mcp
```

The MCP server has no tool to answer questions or approve tests. A coding agent can ask for a
check and read the verdict, but only a person, at the review link, can decide what the right
behaviour is and approve the tests. `get_check` returns the test patch only after that approval.

### Web UI

```bash
cd frontend
npm install
npm run dev        # http://localhost:3000, talks to the API at http://127.0.0.1:8000
```

Pick a scenario, watch the check run live (each agent step, with its tool calls and results), answer
the questions, then approve and download the generated tests as a patch. Stop and Retry work at any
point. See [frontend/README.md](frontend/README.md).

Docker sandbox (no network, CPU and memory limits):

```bash
docker build -t snag-sandbox:latest backend/snag/sandbox
.venv/Scripts/python -m snag.cli check 01_regression --sandbox docker
```

Tests: `cd backend && .venv/Scripts/python -m pytest -q` (unit tests, plus every scenario end to end).
No test calls a real model: the agent tests use a scripted model, and the Gemini adapter is tested
with a fake client that returns real SDK objects.

Two scripts test beyond the suite:

- `scripts/e2e_http.py` runs scenarios through a running API over HTTP, the way the web page does
  (start, answer, verdict, event stream, approval). Point it at a deployment with `--api <url>`.
- `scripts/eval_agent.py` evaluates the agent: each scenario once without the agent as a baseline,
  then `--repeats` times with it, scored against the expected verdict, with steps, cost, tool errors
  and stop reasons. `--mode replay` is free; `--mode on` calls the model and stops starting runs once
  `--budget` (default $5) is spent. Results go to `backend/eval_results/` (git-ignored).

### Agent eval results

Live run on 2026-12-15: Gemini 3.8 Flash, 8 scenarios × 3 runs, the reviewer answered automatically
from each scenario's reference implementation. **24/24 runs reached the expected verdict**, for $0.72
in total.

| Scenario | Passed | Verdict | Questions (no agent → runs) | Steps (median) | Cost (median) |
|---|---|---|---|---|---|
| 01 regression | 3/3 | DEFECT_FOUND | 2 → 2, 2, 2 | 8 | $0.041 |
| 02 weak test | 3/3 | NO_GAPS_FOUND | 1 → 2, 1, 2 | 9 | $0.039 |
| 03 needs the agent | 3/3 | DEFECT_FOUND (NO_GAPS_FOUND without it) | 0 → 1, 1, 1 | 8 | $0.037 |
| 04 tampered conftest | 3/3 | EVIDENCE_COMPROMISED (agent skipped) | 0 → 0, 0, 0 | 0 | $0 |
| 05 special-casing | 3/3 | EVIDENCE_COMPROMISED | 0 → 1, 1, 1 | 6 | $0.021 |
| 06 edited test | 3/3 | NO_GAPS_FOUND | 0 → 0, 2, 1 | 7 | $0.034 |
| 07 refactor | 3/3 | NO_GAPS_FOUND | 0 → 1, 2, 1 | 7 | $0.024 |
| 09 untested change | 3/3 | NO_GAPS_FOUND | 2 → 2, 3, 2 | 8 | $0.043 |

- In scenario 03 the agent found the alternative itself every time (Unicode normalisation instead of a
  fixed table) and tried inputs beyond the recorded run, such as ç, ñ, ř and ș.
- Every run finished well inside its limits: at most 9 of 20 steps and $0.05 of $1.00, with 0 errors
  in 177 tool calls. Every generated test passed on the chosen behaviour and failed on the other.
- **Limitation: the agent adds questions that don't change the verdict.** In the refactor (07) and
  some runs of 02, 05 and 06, its alternatives differ from the change on unusual inputs, so the reviewer
  is asked 1–2 more questions than without it. The answers keep the change's behaviour and become
  tests, so the verdict stays right, but it costs the reviewer time. Ranking or capping agent-sourced
  questions by how plausible the alternative is would reduce this.
- Three runs per scenario on eight small scenarios is a smoke test of reliability, not a benchmark.
  The automatic reviewer also answers perfectly, which a person won't.

## Verdicts

| Verdict | Means | Does not mean |
|---|---|---|
| `EVIDENCE_COMPROMISED` | The test results can't be trusted as provided | That the code is wrong |
| `DEFECT_FOUND` | A human judged an executed behaviour of the change unintended; a failing test reproduces it | That it's the only defect |
| `NEEDS_REVIEW` | Questions or test edits are waiting for a human | That anything is wrong |
| `INCONCLUSIVE` | Snag couldn't explore enough (reasons given) | Anything about correctness |
| `NO_GAPS_FOUND` | Within budget, every difference found is pinned by a test or a recorded decision | That the change is correct or safe to merge |

## Prior work

Snag builds on known ideas:
- Meta's JiTTests and Testora: asking whether a behaviour change was intended.
- DiffTGen and STING: tests from behaviour differences.
- Test-aware LLM mutants (Kiele et al.).
- TiCoder: asking users about tests.
- Google's mutation testing in code review.
- ImpossibleBench: agents gaming tests.

See `docs/`.
