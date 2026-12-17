"""Check a change in a local git repository: `snag check --repo PATH [--base REF]`.

Snag compares two versions of the code. Here they are the repository at a base commit (HEAD by
default) and the working tree as it is now, committed or not, untracked files included (anything
.gitignore'd is left out).

Only what Snag runs is exported: Python files, and text files in test folders (fixtures). The
project's pytest settings are replaced by a minimal pytest.ini naming where the tests live, since
those settings often need CI plugins Snag doesn't install. A src/ layout is flattened so packages
import from the root, which is how Snag runs code.

Snag runs the project's code and tests with the local sandbox, which is not isolated: check only
code you would run yourself.
"""

from __future__ import annotations

import io
import os
import re
import subprocess
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from snag.core.astutil import tests_dir

TEST_DIR_NAMES = {"tests", "test", "testing"}
CONFIG_FILES = {"pytest.ini", "tox.ini", "setup.cfg", "pyproject.toml"}


class LocalRepoError(Exception):
    pass


@dataclass
class LocalChange:
    root: Path  # the repository's top folder
    base_ref: str
    base_sha: str
    base_dir: Path  # the exported base version
    diff: str  # working tree vs base, paths as Snag sees them (src/ flattened)
    changed_files: list[str]  # as in the repository
    flattened_src: bool
    tests_dir: str  # where Snag sees the tests (src/ flattened)
    repo_tests_dir: str  # where they are in the repository
    task: str  # commit messages between the base and HEAD, if any


def _git(root: Path, *args: str, env: dict | None = None, text: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=text,
                       env={**os.environ, **(env or {})}, **({"encoding": "utf-8", "errors": "replace"} if text else {}))
    if p.returncode != 0:
        err = p.stderr if text else p.stderr.decode("utf-8", "replace")
        raise LocalRepoError(f"git {' '.join(args[:2])} failed: {err.strip()[:300]}")
    return p


def _in_tests(rel: str) -> bool:
    parts = PurePosixPath(rel).parts
    return any(p in TEST_DIR_NAMES for p in parts[:-1]) or PurePosixPath(rel).name.startswith("test_")


def _wanted(rel: str) -> bool:
    """Files Snag exports: Python code, and test fixtures. Never the project's tool config."""
    if PurePosixPath(rel).name in CONFIG_FILES:
        return False
    return rel.endswith(".py") or _in_tests(rel)


def _has_src_layout(names: list[str]) -> bool:
    return any(re.fullmatch(r"src/[^/]+/__init__\.py", n) for n in names)


def _flat(rel: str, flatten: bool) -> str:
    return rel.removeprefix("src/") if flatten else rel


def find_root(path: Path) -> Path:
    if not path.exists():
        raise LocalRepoError(f"no such folder: {path}")
    try:
        top = _git(path, "rev-parse", "--show-toplevel").stdout.strip()
    except LocalRepoError as e:
        raise LocalRepoError(f"{path} is not inside a git repository") from e
    return Path(top)


def prepare(path: Path, base: str = "HEAD", work_dir: Path | None = None) -> LocalChange:
    root = find_root(path)
    sha = _git(root, "rev-parse", "--verify", f"{base}^{{commit}}").stdout.strip()
    work_dir = Path(work_dir or tempfile.mkdtemp(prefix="snag_local_"))
    base_dir = work_dir / "base"
    base_dir.mkdir(parents=True, exist_ok=True)

    # The base version, straight from git's object store: the working tree can't leak into it.
    data = _git(root, "archive", "--format=zip", sha, text=False).stdout
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = [i.filename for i in z.infolist() if not i.is_dir()]
        flatten = _has_src_layout(names)
        for name in names:
            if not _wanted(name):
                continue
            body = z.read(name)
            if not name.endswith(".py") and (b"\0" in body or not _utf8(body)):
                continue  # binary fixtures aren't needed to run the functions Snag checks
            out = base_dir / _flat(name, flatten)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(body)

    # Build-generated modules (setuptools-scm's _version.py, say) are git-ignored but imported.
    # Take ignored .py files only from folders git tracks Python in, so a virtualenv never comes along.
    package_dirs = {str(PurePosixPath(n).parent) for n in names if n.endswith(".py")}
    ignored = _git(root, "ls-files", "--others", "--ignored", "--exclude-standard", "--", "*.py").stdout.split("\n")
    for rel in filter(None, ignored):
        if str(PurePosixPath(rel).parent) in package_dirs and (root / rel).is_file():
            out = base_dir / _flat(rel, flatten)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes((root / rel).read_bytes())

    # The working tree, through a throwaway index so the user's staging area is untouched.
    index = work_dir / "index"
    env = {"GIT_INDEX_FILE": str(index)}
    _git(root, "read-tree", sha, env=env)
    _git(root, "add", "-A", "--", ".", env=env)
    numstat = _git(root, "diff", "--cached", "--no-renames", "--numstat", sha, env=env).stdout
    changed, binary = [], set()
    for line in numstat.splitlines():
        added, removed, rel = line.split("\t", 2)
        changed.append(rel)
        if added == "-" and removed == "-":
            binary.add(rel)
    keep = [f for f in changed if _wanted(f) and f not in binary]
    if not keep:
        raise LocalRepoError(f"no changes to Python code or tests between {base} and the working tree")
    raw = _git(root, "diff", "--cached", "--no-renames", "--no-color", "--no-ext-diff", "--full-index",
               sha, "--", *keep, env=env).stdout
    diff = _flatten_diff(raw) if flatten else raw

    repo_where = tests_dir(root)
    where = _flat(repo_where, flatten)
    (base_dir / "pytest.ini").write_text(f"[pytest]\ntestpaths = {where}\n", encoding="utf-8")
    task = _git(root, "log", "--reverse", "--format=%s%n%n%b", f"{sha}..HEAD").stdout.strip()
    return LocalChange(root=root, base_ref=base, base_sha=sha, base_dir=base_dir, diff=diff,
                       changed_files=keep, flattened_src=flatten, tests_dir=where,
                       repo_tests_dir=repo_where, task=re.sub(r"\n{3,}", "\n\n", task)[:4000])


def _utf8(body: bytes) -> bool:
    try:
        body.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


_HEADER = re.compile(r"^(diff --git a/|--- a/|\+\+\+ b/)src/")


def _flatten_diff(diff: str) -> str:
    """Strip src/ from file headers (only headers: hunk lines are code and stay as they are)."""
    out, in_header = [], False
    for line in diff.splitlines(keepends=True):
        if line.startswith("diff --git "):
            in_header = True
            line = line.replace(" b/src/", " b/", 1)
        elif line.startswith("@@"):
            in_header = False
        if in_header:
            line = _HEADER.sub(r"\1", line)
        out.append(line)
    return "".join(out)


def write_tests(change: LocalChange, patch: str) -> list[str]:
    """Apply Snag's approved tests patch to the repository. Returns the files it created."""
    if change.repo_tests_dir != change.tests_dir:  # tests under src/, flattened while checking
        patch = re.sub(rf"(^diff --git a/|^\+\+\+ b/| b/){re.escape(change.tests_dir)}/",
                       rf"\g<1>{change.repo_tests_dir}/", patch, flags=re.M)
    files = re.findall(r"^diff --git a/(\S+) b/", patch, flags=re.M)
    existing = [f for f in files if (change.root / f).exists()]
    if existing:
        raise LocalRepoError(f"{existing[0]} already exists; not overwriting it")
    p = subprocess.run(["git", "-C", str(change.root), "apply", "--whitespace=nowarn", "-"],
                       input=patch, capture_output=True, text=True, encoding="utf-8")
    if p.returncode != 0:
        raise LocalRepoError(f"could not write the tests: {(p.stderr or p.stdout).strip()[:300]}")
    return files
