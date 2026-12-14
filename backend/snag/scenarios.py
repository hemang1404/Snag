"""Bundled demo repositories and scenarios (see scenarios/ at the repository root)."""

from __future__ import annotations

import difflib
import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from snag.core.astutil import iter_files

ROOT = Path(os.environ.get("SNAG_SCENARIOS", Path(__file__).resolve().parents[2] / "scenarios"))


@dataclass
class Scenario:
    id: str
    title: str
    repo: str
    task: str
    task_type: str
    dir: Path
    tags: list[str] = field(default_factory=list)
    sim_ack: bool = True
    expected: dict = field(default_factory=dict)
    deleted: list[str] = field(default_factory=list)

    @property
    def repo_dir(self) -> Path:
        return repo_dir(self.repo)

    @property
    def reference_dir(self) -> Path | None:
        d = self.dir / "reference"
        return d if d.is_dir() and any(d.rglob("*.py")) else None

    def expected_verdict(self, agent_ran: bool) -> str | None:
        if not agent_ran and "verdict_without_agent" in self.expected:
            return self.expected["verdict_without_agent"]
        return self.expected.get("verdict")

    @property
    def agent_script(self) -> Path | None:
        f = self.dir / "agent_script.yaml"
        return f if f.is_file() else None

    def diff(self) -> str:
        return build_diff(self.repo_dir, self.dir / "after", self.deleted)

    def public(self) -> dict:
        return {"id": self.id, "title": self.title, "repo": self.repo, "task": self.task,
                "task_type": self.task_type, "tags": self.tags, "expected_verdict": self.expected.get("verdict")}


def repo_dir(name: str) -> Path:
    d = ROOT / "repos" / name
    if not d.is_dir() or "/" in name or "\\" in name or name.startswith("."):
        raise KeyError(f"unknown repo: {name}")
    return d


def list_repos() -> list[str]:
    return sorted(p.name for p in (ROOT / "repos").iterdir() if p.is_dir())


def load(scenario_id: str) -> Scenario:
    d = ROOT / scenario_id
    f = d / "scenario.yaml"
    if "/" in scenario_id or "\\" in scenario_id or not f.exists():
        raise KeyError(f"unknown scenario: {scenario_id}")
    data = yaml.safe_load(f.read_text(encoding="utf-8"))
    return Scenario(id=data["id"], title=data["title"], repo=data["repo"], task=data.get("task", "").strip(),
                    task_type=data.get("task_type", "bugfix"), dir=d, tags=data.get("tags", []),
                    sim_ack=data.get("sim_ack", True), expected=data.get("expected", {}),
                    deleted=data.get("deleted", []))


def list_scenarios() -> list[Scenario]:
    return [load(p.name) for p in sorted(ROOT.iterdir()) if (p / "scenario.yaml").exists()]


def file_diff(rel: str, old: str | None, new: str | None) -> str:
    a = (old or "").splitlines()
    b = (new or "").splitlines()
    head = [f"diff --git a/{rel} b/{rel}"]
    if old is None:
        head.append("new file mode 100644")
    if new is None:
        head.append("deleted file mode 100644")
    body = list(difflib.unified_diff(a, b, "/dev/null" if old is None else f"a/{rel}",
                                     "/dev/null" if new is None else f"b/{rel}", lineterm=""))
    if not body:
        return ""
    return "\n".join(head + body) + "\n"


def build_diff(base: Path, after: Path, deleted: list[str]) -> str:
    parts = []
    for rel in iter_files(after):
        new = (after / rel).read_text(encoding="utf-8")
        old = (base / rel).read_text(encoding="utf-8") if (base / rel).exists() else None
        if old != new:
            parts.append(file_diff(rel, old, new))
    for rel in deleted:
        parts.append(file_diff(rel, (base / rel).read_text(encoding="utf-8"), None))
    return "".join(parts)
