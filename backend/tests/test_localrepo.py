"""snag check --repo: checking a change in a local git repository."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from snag import localrepo, scenarios
from snag.cli import main
from snag.core.astutil import find_callers


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout


def make_repo(root: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8", newline="\n")
    git(root, "init", "-q")
    git(root, "config", "core.autocrlf", "false")
    git(root, "add", "-A")
    git(root, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "base")
    return root


@pytest.fixture
def tinyutils_repo(tmp_path: Path) -> Path:
    """Scenario 01's library committed, with the agent's change left uncommitted."""
    sc = scenarios.load("01_regression")
    root = tmp_path / "repo"
    shutil.copytree(sc.repo_dir, root)
    git(root, "init", "-q")
    git(root, "config", "core.autocrlf", "false")
    git(root, "add", "-A")
    git(root, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "base")
    patch = tmp_path / "change.diff"
    patch.write_text(sc.diff(), encoding="utf-8", newline="\n")
    git(root, "apply", str(patch))
    return root


def test_prepare_exports_the_base_and_diffs_the_working_tree(tinyutils_repo: Path, tmp_path: Path):
    change = localrepo.prepare(tinyutils_repo, "HEAD", tmp_path / "work")
    assert change.changed_files == ["tests/test_durations.py", "tinyutils/durations.py"]
    assert not change.flattened_src
    base_src = (change.base_dir / "tinyutils/durations.py").read_text(encoding="utf-8")
    assert base_src == git(tinyutils_repo, "show", "HEAD:tinyutils/durations.py")  # the base, not the edit
    assert "diff --git a/tinyutils/durations.py" in change.diff
    assert (change.base_dir / "pytest.ini").read_text(encoding="utf-8") == "[pytest]\ntestpaths = tests\n"
    # The user's own index is untouched: nothing got staged.
    assert git(tinyutils_repo, "diff", "--cached", "--name-only") == ""


def test_untracked_files_are_part_of_the_change(tinyutils_repo: Path, tmp_path: Path):
    (tinyutils_repo / "tinyutils/extra.py").write_text("def f(x):\n    return x\n", encoding="utf-8")
    change = localrepo.prepare(tinyutils_repo, "HEAD", tmp_path / "work")
    assert "tinyutils/extra.py" in change.changed_files


def test_no_python_changes_is_an_error(tmp_path: Path):
    root = make_repo(tmp_path / "r", {"pkg/__init__.py": "", "README.md": "hi\n"})
    (root / "README.md").write_text("changed\n", encoding="utf-8")
    with pytest.raises(localrepo.LocalRepoError, match="no changes"):
        localrepo.prepare(root, "HEAD", tmp_path / "work")


def test_not_a_git_repository(tmp_path: Path):
    with pytest.raises(localrepo.LocalRepoError, match="not inside a git repository"):
        localrepo.prepare(tmp_path, "HEAD", tmp_path / "work")


def test_src_layout_is_flattened_and_tests_land_in_the_repo(tmp_path: Path):
    root = make_repo(tmp_path / "r", {
        "src/money/__init__.py": "",
        "src/money/fmt.py": "def cents(x: int) -> str:\n    return f'{x / 100:.2f}'\n",
        "src/money/report.py": "from money.fmt import cents\n\n\ndef line(x: int) -> str:\n    return 'total ' + cents(x)\n",
        "tests/test_fmt.py": "from money.fmt import cents\n\n\ndef test_cents():\n    assert cents(150) == '1.50'\n",
        "pyproject.toml": "[tool.pytest.ini_options]\ntestpaths = ['tests']\naddopts = '--cov'\n",
    })
    (root / "src/money/fmt.py").write_text(
        "def cents(x: int) -> str:\n    return f'{abs(x) / 100:.2f}'\n", encoding="utf-8")
    change = localrepo.prepare(root, "HEAD", tmp_path / "work")
    assert change.flattened_src
    assert (change.base_dir / "money/fmt.py").exists() and not (change.base_dir / "src").exists()
    assert "diff --git a/money/fmt.py b/money/fmt.py" in change.diff and "src/" not in change.diff
    assert not (change.base_dir / "pyproject.toml").exists()  # its addopts need a plugin Snag lacks
    assert find_callers(change.base_dir, "cents", "money/fmt.py") == ["money/report.py:5 in line"]

    patch = ("diff --git a/tests/snag_generated/test_snag_x.py b/tests/snag_generated/test_snag_x.py\n"
             "new file mode 100644\n--- /dev/null\n+++ b/tests/snag_generated/test_snag_x.py\n"
             "@@ -0,0 +1 @@\n+def test_x():\n")
    patch = patch.replace("+def test_x():\n", "+def test_x(): pass\n")
    assert localrepo.write_tests(change, patch) == ["tests/snag_generated/test_snag_x.py"]
    assert (root / "tests/snag_generated/test_snag_x.py").exists()
    with pytest.raises(localrepo.LocalRepoError, match="already exists"):
        localrepo.write_tests(change, patch)


def test_find_callers_skips_tests_and_the_function_itself(tmp_path: Path):
    make_repo(tmp_path / "r", {
        "pkg/__init__.py": "",
        "pkg/a.py": "def f(n):\n    return f(n - 1) if n else 0\n\n\ndef g():\n    return f(3)\n",
        "tests/test_a.py": "from pkg.a import f\n\n\ndef test_f():\n    assert f(1) == 0\n",
    })
    assert find_callers(tmp_path / "r", "f", "pkg/a.py") == ["pkg/a.py:6 in g"]


def test_snag_check_repo_end_to_end(tinyutils_repo: Path, capsys, monkeypatch):
    monkeypatch.setenv("SNAG_AGENT", "off")
    rc = main(["check", "--repo", str(tinyutils_repo), "--human", "accept", "--no-write-tests",
               "--task", "accept compound durations like 1h30m"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "VERDICT: NO_GAPS_FOUND" in out  # the accepting reviewer sides with the change
    assert "Not written" in out
    assert not (tinyutils_repo / "tests/snag_generated").exists()


def test_questions_carry_neutral_context(monkeypatch):
    from snag.human import AcceptChangeHuman
    from snag.models import CheckRequest
    from snag.pipeline.runner import run_check

    monkeypatch.setenv("SNAG_AGENT", "replay")
    state, _ = run_check(CheckRequest(scenario_id="03_llm_alternative"), AcceptChangeHuman())
    q = state.questions[0]
    assert q.context is not None and q.context.function == "slugify"
    assert "slugify('Café Crème')" in q.context.tested_with
    assert q.call not in q.context.tested_with
    # Nothing in the context hints at which option is the change.
    text = q.context.model_dump_json()
    assert "p1" not in text and "change" not in text.lower()
