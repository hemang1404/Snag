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

The investigator agent (Claude, via the Anthropic SDK) runs when `ANTHROPIC_API_KEY` is set:

```bash
export ANTHROPIC_API_KEY=...                              # or put it in backend/.env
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
