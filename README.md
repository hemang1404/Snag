# Snag

**Snag catches what your tests let through.**

A coding agent finishes a change and says "tests pass". Snag checks whether that means anything:

1. **Integrity:** can the test results be trusted? It reruns them with the base revision's test setup, plants a sentinel test that must fail, checks that no tests vanished, and flags edited tests and code that special-cases test inputs.
2. **Exploration:** it runs the code before and after the change on many inputs. It also runs alternative versions the tests also accept (hunk reverts, operator mutants; LLM-written alternatives are coming), to find behaviour the tests don't pin down.
3. **Questions:** it asks a human at most three concrete questions ("what should `parse_duration('2')` return?"). "Both fine", "input invalid" and "not sure" are valid answers.
4. **Tests:** it turns the answers into regression tests and verifies that each one passes on the chosen behaviour and fails on the rejected one.

No LLM decides what is true. Verdicts come from executed evidence and human decisions.

> Status: work in progress. The deterministic pipeline, the CLI, the Docker sandbox and 7 scenarios work end to end.
> Next: the investigator agent (LangGraph), FastAPI + SSE, the MCP server, the Next.js UI, and deployment.
> Design: [docs/Snag V2 design and build plan.md](docs/Snag%20V2%20design%20and%20build%20plan.md).

## Try it

```bash
cd backend
uv venv --python 3.12 && uv pip install -e .
.venv/Scripts/python -m snag.cli scenarios            # (Linux/macOS: .venv/bin/python)
.venv/Scripts/python -m snag.cli check 01_regression  # a simulated human answers from a reference implementation
.venv/Scripts/python -m snag.cli check 01_regression --human ask   # you answer
```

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
