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
