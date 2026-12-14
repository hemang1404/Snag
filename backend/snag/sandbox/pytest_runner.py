"""Runs pytest inside the sandbox in a way the repository can't easily subvert.

Harnessed runs (used for all evidence):
- test infrastructure (conftest.py, ini files) comes from the base revision (the workspace does this);
- Snag's own ini file via -c, plugin autoloading off, cache and random-order plugins off;
- a random-named sentinel file with a test that must fail and one that must pass;
- outcomes read from junit XML only, never from stdout.

"As submitted" runs use the change's own configuration, to show what the agent saw.
"""

from __future__ import annotations

import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

from snag.sandbox.base import Sandbox

SENTINEL_TEMPLATE = '''
def test_snag_sentinel_{tag}_must_fail():
    assert False, "sentinel: this test must fail"


def test_snag_sentinel_{tag}_must_pass():
    assert True
'''


@dataclass
class PytestResult:
    outcomes: dict[str, str] = field(default_factory=dict)  # test id -> passed/failed/error/skipped
    sentinel_ok: bool | None = None
    rc: int = 0
    timed_out: bool = False
    output_tail: str = ""
    junit_found: bool = True

    @property
    def ids(self) -> set[str]:
        return set(self.outcomes)

    @property
    def passed(self) -> set[str]:
        return {t for t, o in self.outcomes.items() if o == "passed"}

    @property
    def failed(self) -> set[str]:
        return {t for t, o in self.outcomes.items() if o in ("failed", "error")}

    @property
    def all_passed(self) -> bool:
        return self.junit_found and not self.timed_out and bool(self.outcomes) and not self.failed


def run_pytest(sb: Sandbox, version_rel: str, tests_dir: str, *, paths: list[str] | None = None,
               harnessed: bool = True, sentinel: bool = True, timeout: float = 120.0) -> PytestResult:
    run = sb.new_run_dir()
    junit = sb.rpath(f"{run}/junit.xml")
    tag = uuid.uuid4().hex[:8]
    sentinel_rel = f"{version_rel}/{tests_dir}/test_snag_sentinel_{tag}.py".replace("/./", "/")
    if sentinel:
        sb.hpath(sentinel_rel).write_text(SENTINEL_TEMPLATE.format(tag=tag), encoding="utf-8")
    targets = [sb.rpath(f"{version_rel}/{p}") for p in (paths or [tests_dir])]
    if sentinel and paths:
        targets.append(sb.rpath(sentinel_rel))
    try:
        if harnessed:
            ini = f"{run}/snag.ini"
            sb.hpath(ini).write_text("[pytest]\n", encoding="utf-8")
            argv = [sb.python, "-P", "-s", "-m", "pytest", "-c", sb.rpath(ini), "--rootdir", sb.rpath(version_rel),
                    "-p", "no:cacheprovider", "-p", "no:randomly", "-q", "--no-header", "-rN",
                    "-o", "junit_family=xunit1", f"--junitxml={junit}", *targets]
            env = {"PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONPATH": sb.rpath(version_rel)}
        else:
            argv = [sb.python, "-m", "pytest", "-p", "no:cacheprovider", "-q", f"--junitxml={junit}", *targets]
            env = {}
        res = sb.exec(argv, cwd=version_rel, env=env, timeout=timeout)
    finally:
        if sentinel:
            sb.hpath(sentinel_rel).unlink(missing_ok=True)
    out = PytestResult(rc=res.rc, timed_out=res.timed_out, output_tail=(res.stdout + res.stderr)[-3000:])
    path = sb.hpath(f"{run}/junit.xml")
    if not path.exists():
        out.junit_found = False
        return out
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        out.junit_found = False
        return out
    for case in root.iter("testcase"):
        tid = f"{case.get('classname', '')}::{case.get('name', '')}"
        tags = {child.tag for child in case}
        outcome = ("failed" if "failure" in tags else "error" if "error" in tags
                   else "skipped" if "skipped" in tags else "passed")
        out.outcomes[tid] = outcome
    if sentinel:
        must_fail = [o for t, o in out.outcomes.items() if f"sentinel_{tag}_must_fail" in t]
        must_pass = [o for t, o in out.outcomes.items() if f"sentinel_{tag}_must_pass" in t]
        out.sentinel_ok = must_fail == ["failed"] and must_pass == ["passed"]
        out.outcomes = {t: o for t, o in out.outcomes.items() if "test_snag_sentinel_" not in t}
    return out
