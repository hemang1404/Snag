"""Sandboxes run untrusted repository code.

Files live on the host under `root` (so Snag's trusted code manipulates them directly);
commands run inside the sandbox, which sees the same tree at `rpath(...)`.

- LocalSandbox: runs on the host. Development and unit tests only.
- DockerSandbox: one container per check, no network, CPU/memory limits.
- (Modal backend for deployment: same interface; see modal_sb.py when added.)
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

DRIVER_DIR = Path(__file__).parent / "driver"


@dataclass
class ExecResult:
    rc: int
    stdout: str
    stderr: str
    timed_out: bool
    seconds: float


class Sandbox(ABC):
    python: str

    def __init__(self, root: Path | None = None):
        self.root = Path(root or tempfile.mkdtemp(prefix="snag_"))
        self.root.mkdir(parents=True, exist_ok=True)
        self.seconds = 0.0
        tools = self.root / "tools"
        tools.mkdir(exist_ok=True)
        for f in ("snag_driver.py", "snag_canon.py"):
            shutil.copy2(DRIVER_DIR / f, tools / f)

    def hpath(self, rel: str = "") -> Path:
        """Path on the host (for Snag's own file operations)."""
        return self.root / rel

    @abstractmethod
    def rpath(self, rel: str = "") -> str:
        """Path as seen by processes inside the sandbox."""

    @abstractmethod
    def _exec(self, argv: list[str], cwd: str, env: dict[str, str], timeout: float) -> ExecResult: ...

    def exec(self, argv: list[str], cwd: str = "", env: dict[str, str] | None = None,
             timeout: float = 120.0) -> ExecResult:
        base = {"PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
        base.update(env or {})
        res = self._exec(argv, cwd, base, timeout)
        self.seconds += res.seconds
        return res

    def new_run_dir(self) -> str:
        rel = f"runs/{uuid.uuid4().hex[:10]}"
        self.hpath(rel).mkdir(parents=True)
        return rel

    def close(self) -> None:
        pass


class LocalSandbox(Sandbox):
    """Runs commands directly on the host. Not isolated: use only with trusted scenarios."""

    def __init__(self, root: Path | None = None, python: str | None = None):
        super().__init__(root)
        self.python = python or sys.executable

    def rpath(self, rel: str = "") -> str:
        return str(self.root / rel)

    def _exec(self, argv, cwd, env, timeout):
        full_env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME", "USERPROFILE")
                    if k in os.environ}
        full_env.update(env)
        t0 = time.monotonic()
        try:
            p = subprocess.run(argv, cwd=self.root / cwd, env=full_env, capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=timeout)
            return ExecResult(p.returncode, p.stdout, p.stderr, False, time.monotonic() - t0)
        except subprocess.TimeoutExpired as e:
            out = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
            return ExecResult(-1, out, "timeout", True, time.monotonic() - t0)


class DockerSandbox(Sandbox):
    """One long-lived container per check: --network none, limited CPU and memory."""

    IMAGE = os.environ.get("SNAG_SANDBOX_IMAGE", "snag-sandbox:latest")

    def __init__(self, root: Path | None = None, image: str | None = None):
        super().__init__(root)
        self.python = "python"
        self.image = image or self.IMAGE
        p = subprocess.run(
            ["docker", "run", "-d", "--rm", "--network", "none", "--memory", "1g", "--cpus", "1",
             "--pids-limit", "256", "-v", f"{self.root}:/work", "-w", "/work", self.image,
             "sleep", "7200"],
            capture_output=True, text=True, check=True)
        self.container = p.stdout.strip()

    def rpath(self, rel: str = "") -> str:
        return "/work/" + rel.replace("\\", "/") if rel else "/work"

    def _exec(self, argv, cwd, env, timeout):
        cmd = ["docker", "exec", "-w", self.rpath(cwd)]
        for k, v in env.items():
            cmd += ["-e", f"{k}={v}"]
        cmd += [self.container, "timeout", "-s", "KILL", str(int(timeout))] + argv
        t0 = time.monotonic()
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=timeout + 15)
        except subprocess.TimeoutExpired:
            return ExecResult(-1, "", "timeout", True, time.monotonic() - t0)
        timed_out = p.returncode in (124, 137)
        return ExecResult(p.returncode, p.stdout, p.stderr, timed_out, time.monotonic() - t0)

    def close(self) -> None:
        subprocess.run(["docker", "rm", "-f", self.container], capture_output=True)


def make_sandbox(kind: str | None = None, root: Path | None = None, python: str | None = None) -> Sandbox:
    kind = kind or os.environ.get("SNAG_SANDBOX", "local")
    if kind == "docker":
        return DockerSandbox(root)
    if kind == "local":
        return LocalSandbox(root, python=python)
    raise ValueError(f"unknown sandbox kind: {kind}")
