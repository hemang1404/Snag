"""Working copies of the repository inside the sandbox root.

    p0/    the code before the change
    p1/    the code after the change, exactly as submitted
    p1h/   p1 with the base revision's test infrastructure (used for all P1 evidence)
    p0t/   p0's code with p1's test files (finds tests that exercise the change)
    alt_*/ p1h with one alternative applied
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from pathlib import Path

from snag.core.astutil import IGNORED_DIRS, is_infra_file, is_test_file, iter_files, tests_dir
from snag.sandbox.base import Sandbox


class WorkspaceError(Exception):
    def __init__(self, code: str, detail: str):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


def _ignore(_dir, names):
    return [n for n in names if n in IGNORED_DIRS]


class Workspace:
    def __init__(self, sb: Sandbox):
        self.sb = sb
        self.tests_dir = "tests"
        self.changed_files: list[str] = []

    def h(self, rel: str = "") -> Path:
        return self.sb.hpath(rel)

    # ------------------------------------------------------------ setup
    def prepare(self, repo_dir: Path, diff: str) -> None:
        shutil.copytree(repo_dir, self.h("p0"), ignore=_ignore, symlinks=True)
        if any(p.is_symlink() for p in self.h("p0").rglob("*")):
            raise WorkspaceError("SYMLINKS_NOT_ALLOWED", "the base repository contains symbolic links")
        shutil.copytree(self.h("p0"), self.h("p1"), symlinks=True)
        self._apply(diff)
        self.tests_dir = tests_dir(self.h("p0"))
        p0_files, p1_files = set(iter_files(self.h("p0"))), set(iter_files(self.h("p1")))
        self.changed_files = sorted(
            f for f in p0_files | p1_files
            if f not in p0_files or f not in p1_files or
            self.h(f"p0/{f}").read_bytes() != self.h(f"p1/{f}").read_bytes())
        self._make_p1h(p0_files, p1_files)
        self._make_p0t(p1_files)

    def _apply(self, diff: str) -> None:
        patch = self.h("runs/change.diff")
        patch.parent.mkdir(parents=True, exist_ok=True)
        patch.write_text(diff if diff.endswith("\n") else diff + "\n", encoding="utf-8", newline="\n")
        for args in (["--check"], []):
            p = subprocess.run(["git", "apply", *args, "--whitespace=nowarn", str(patch)],
                               cwd=self.h("p1"), capture_output=True, text=True)
            if p.returncode != 0:
                raise WorkspaceError("PATCH_DOES_NOT_APPLY", (p.stderr or p.stdout).strip()[:500])
        # A patch can create symlinks (mode 120000). Snag reads files on the host,
        # so a link pointing outside the workspace could leak host files. Refuse them.
        links = [p for p in self.h("p1").rglob("*") if p.is_symlink()]
        if links:
            raise WorkspaceError("SYMLINKS_NOT_ALLOWED", f"the change creates symbolic links: {links[0].name}")

    def _make_p1h(self, p0_files: set[str], p1_files: set[str]) -> None:
        shutil.copytree(self.h("p1"), self.h("p1h"), symlinks=True)
        for f in p1_files:
            if is_infra_file(f) and f not in p0_files:
                self.h(f"p1h/{f}").unlink()
        for f in p0_files:
            if is_infra_file(f):
                self.h(f"p1h/{f}").parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(self.h(f"p0/{f}"), self.h(f"p1h/{f}"))

    def _make_p0t(self, p1_files: set[str]) -> None:
        shutil.copytree(self.h("p0"), self.h("p0t"), symlinks=True)
        for f in p1_files:
            if is_test_file(f):
                self.h(f"p0t/{f}").parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(self.h(f"p1/{f}"), self.h(f"p0t/{f}"))

    # ------------------------------------------------------------ helpers
    def read(self, version: str, rel: str) -> str:
        p = self.h(f"{version}/{rel}")
        return p.read_text(encoding="utf-8") if p.exists() else ""

    def make_alt(self, alt_id: str, rel: str, text: str, base: str = "p1h") -> str:
        dst = f"alt_{alt_id}"
        shutil.copytree(self.h(base), self.h(dst), symlinks=True)
        self.h(f"{dst}/{rel}").write_text(text, encoding="utf-8", newline="\n")
        return dst

    def overlay(self, name: str, overlay_dir: Path, base: str = "p1h") -> str:
        """A copy of `base` with files from `overlay_dir` laid over it (used for reference versions)."""
        shutil.copytree(self.h(base), self.h(name), symlinks=True)
        for f in iter_files(overlay_dir):
            self.h(f"{name}/{f}").parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(overlay_dir / f, self.h(f"{name}/{f}"))
        return name

    def version_hash(self, version: str) -> str:
        h = hashlib.sha256()
        for f in iter_files(self.h(version)):
            h.update(f.encode())
            h.update(self.h(f"{version}/{f}").read_bytes())
        return h.hexdigest()

    def add_generated_test(self, version: str, source: str, name: str) -> str:
        rel = f"{self.tests_dir}/snag_generated/{name}".replace("./", "")
        self.h(f"{version}/{rel}").parent.mkdir(parents=True, exist_ok=True)
        self.h(f"{version}/{rel}").write_text(source, encoding="utf-8", newline="\n")
        return rel
