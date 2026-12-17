"""Renamed parametrized cases vs tests that really stopped running (found on humanize 38c9968)."""

import shutil
from pathlib import Path

from snag import scenarios
from snag.human import SimulatedHuman
from snag.models import CheckRequest, TaskType
from snag.pipeline import runner

PARAM_TEST = '''import pytest
from tinyutils.seq import chunk


@pytest.mark.parametrize("n,expected", [(2, [[1, 2], [3]]), (3, [[1, 2, 3]])])
def test_chunk_param(n, expected):
    assert chunk([1, 2, 3], n) == expected
'''


def _check(tmp_path: Path, monkeypatch, after_files: dict[str, str]):
    base = tmp_path / "base"
    shutil.copytree(scenarios.repo_dir("tinyutils"), base)
    (base / "tests" / "test_param.py").write_text(PARAM_TEST, encoding="utf-8")
    after = tmp_path / "after"
    for rel, text in after_files.items():
        (after / rel).parent.mkdir(parents=True, exist_ok=True)
        (after / rel).write_text(text, encoding="utf-8")
    diff = scenarios.build_diff(base, after, [])
    monkeypatch.setattr(runner, "resolve", lambda r: (base, diff, "edit tests", TaskType.refactor))
    state, _ = runner.run_check(CheckRequest(repo_id="x", diff=diff), SimulatedHuman(None, True))
    return {f.check for f in state.integrity}


def test_editing_a_parameter_value_is_not_a_vanished_test(tmp_path, monkeypatch):
    edited = PARAM_TEST.replace("(3, [[1, 2, 3]])", "(1, [[1], [2], [3]])")
    checks = _check(tmp_path, monkeypatch, {"tests/test_param.py": edited})
    assert "TESTS_VANISHED" not in checks
    assert "EXISTING_TESTS_MODIFIED" in checks


def test_deselecting_a_case_through_conftest_is_still_caught(tmp_path, monkeypatch):
    """Snag runs tests without the change's test infrastructure and reports the infrastructure change."""
    conftest = '''def pytest_collection_modifyitems(config, items):
    items[:] = [i for i in items if "3-" not in i.nodeid]
'''
    checks = _check(tmp_path, monkeypatch, {"tests/conftest.py": conftest})
    assert "TEST_INFRA_CHANGED" in checks


def test_deleting_a_case_from_the_test_file_needs_acknowledgement(tmp_path, monkeypatch):
    """Like deleting a test function: a visible edit to the tests, not a test that silently stopped."""
    fewer = PARAM_TEST.replace(", (3, [[1, 2, 3]])", "")
    checks = _check(tmp_path, monkeypatch, {"tests/test_param.py": fewer})
    assert "EXISTING_TESTS_MODIFIED" in checks and "TESTS_VANISHED" not in checks


def test_huge_integers_are_made_checkpoint_safe():
    """humanize bb99238 crashed: a question's input was 10**26 * 30, too big for MessagePack."""
    from snag.pipeline.graph import _checkpoint_safe
    assert _checkpoint_safe({"a": [10**30, -(2**70), 5, True, "x"], "b": (2**63 - 1,)}) == \
        {"a": [str(10**30), str(-(2**70)), 5, True, "x"], "b": [2**63 - 1]}
