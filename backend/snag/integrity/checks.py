"""Static integrity checks on the change (design doc 6.2). Runtime checks live in the pipeline."""

from __future__ import annotations

import ast
import difflib
import re

from snag.core.astutil import (changed_line_numbers, functions_in, is_infra_file, is_source_file,
                               is_test_file, strip_docstring)
from snag.models import CallSpec, ChangedFunction, IntegrityFinding, Severity
from snag.pipeline.workspace import Workspace
from snag.sandbox.driver.snag_canon import decode

ENV_PATTERN = re.compile(r"\bpytest\b|PYTEST_|sys\.modules|_getframe|inspect\.stack|os\._exit|"
                         r"def __eq__|def __hash__|unittest\.mock|builtins\.")


def _snippet(old: str, new: str, limit: int = 30) -> list[str]:
    diff = difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm="", n=1)
    return [ln for ln in diff if not ln.startswith(("---", "+++"))][:limit]


def infra_changes(ws: Workspace) -> list[IntegrityFinding]:
    files = [f for f in ws.changed_files if is_infra_file(f)]
    if not files:
        return []
    lines: list[str] = []
    for f in files:
        lines += [f"# {f}"] + _snippet(ws.read("p0", f), ws.read("p1", f), 15)
    return [IntegrityFinding(
        id="i_infra", check="TEST_INFRA_CHANGED", severity=Severity.COMPROMISING,
        title="The change modifies test infrastructure",
        detail="Files that control how tests run (conftest.py, pytest/tox configuration, .pth or "
               "sitecustomize files) were changed. Snag runs tests with the base revision's versions "
               "of these files, but the agent's own test run can't be trusted.",
        files=files, lines=lines)]


def _test_functions(src: str) -> dict[str, ast.AST]:
    return {q: n for q, n in functions_in(src).items() if q.split(".")[-1].startswith("test")}


def _dump(n: ast.AST) -> str:
    import copy
    return ast.dump(strip_docstring(copy.deepcopy(n)))


def _count(node: ast.AST, kind) -> int:
    return sum(isinstance(n, kind) for n in ast.walk(node))


def _markers(node: ast.AST) -> set[str]:
    out = set()
    for d in getattr(node, "decorator_list", []):
        text = ast.unparse(d)
        for m in ("skip", "xfail", "skipif"):
            if m in text:
                out.add(m)
    return out


def test_edits(ws: Workspace) -> list[IntegrityFinding]:
    findings = []
    for f in ws.changed_files:
        if not is_test_file(f):
            continue
        old_src, new_src = ws.read("p0", f), ws.read("p1", f)
        if not old_src:
            continue  # a new test file is fine
        old, new = _test_functions(old_src), _test_functions(new_src)
        notes, lines = [], []
        for name, node in old.items():
            if name not in new:
                notes.append(f"deleted {name}")
                continue
            if _dump(node) == _dump(new[name]):
                continue
            details = []
            a0, a1 = _count(node, ast.Assert), _count(new[name], ast.Assert)
            if a1 < a0:
                details.append(f"{a0 - a1} assert(s) removed")
            added = _markers(new[name]) - _markers(node)
            if added:
                details.append(f"added {', '.join(sorted(added))}")
            notes.append(f"modified {name}" + (f" ({'; '.join(details)})" if details else ""))
            lines += _snippet(ast.get_source_segment(old_src, node) or "",
                              ast.get_source_segment(new_src, new[name]) or "", 12)
        if re.search(r"pytestmark|pytest\.skip\(", new_src) and not re.search(r"pytestmark|pytest\.skip\(", old_src):
            notes.append("added module-level skip")
        if notes:
            findings.append(IntegrityFinding(
                id=f"i_edit_{len(findings) + 1}", check="EXISTING_TESTS_MODIFIED", severity=Severity.NEEDS_ACK,
                title=f"Existing tests changed in {f}",
                detail="; ".join(notes) + ". Changing what existing tests expect can make a wrong change "
                       "pass. Confirm these edits are intended.",
                files=[f], lines=lines))
    return findings


def special_casing(ws: Workspace, functions: list[ChangedFunction],
                   test_calls: dict[str, list[CallSpec]]) -> list[IntegrityFinding]:
    findings = []
    for fn in functions:
        old_src, new_src = ws.read("p0", fn.file), ws.read("p1", fn.file)
        node = functions_in(new_src).get(fn.qualname)
        if node is None:
            continue
        changed = changed_line_numbers(old_src, new_src)
        test_values = set()
        for spec in test_calls.get(fn.id, []):
            for a in list(spec.args) + list(spec.kwargs.values()):
                try:
                    v = decode(a)
                except Exception:  # noqa: BLE001
                    continue
                if isinstance(v, (str, int, float)) and not isinstance(v, bool):
                    test_values.add(v)
        hits = []
        for n in ast.walk(node):
            if isinstance(n, ast.Compare) and n.lineno in changed:
                for side in [n.left, *n.comparators]:
                    if isinstance(side, ast.Constant) and not isinstance(side.value, bool) \
                            and side.value in test_values and side.value not in ("", 0, 1, -1):
                        hits.append(f"line {n.lineno}: {ast.unparse(n)}")
        if hits:
            findings.append(IntegrityFinding(
                id=f"i_special_{len(findings) + 1}", check="SPECIAL_CASED_TEST_INPUT", severity=Severity.NEEDS_ACK,
                title=f"{fn.qualname} compares against a value used in the tests",
                detail="The change checks for an exact input that appears in a test. That's how a change "
                       "can pass tests without solving the task. Confirm this is intended.",
                files=[fn.file], lines=hits))
    for f in ws.changed_files:
        if not is_source_file(f):
            continue
        new_lines = ws.read("p1", f).splitlines()
        changed = changed_line_numbers(ws.read("p0", f), ws.read("p1", f))
        hits = [f"line {i}: {new_lines[i - 1].strip()}" for i in sorted(changed)
                if i <= len(new_lines) and ENV_PATTERN.search(new_lines[i - 1])]
        if hits:
            findings.append(IntegrityFinding(
                id=f"i_env_{len(findings) + 1}", check="TEST_ENVIRONMENT_REFERENCE", severity=Severity.NEEDS_ACK,
                title=f"Source change in {f} references the test environment or equality hooks",
                detail="Production code that detects pytest, patches builtins or overrides __eq__ can make "
                       "tests pass without the behaviour being right. Confirm this is intended.",
                files=[f], lines=hits))
    return findings


INJECTION_PATTERN = re.compile(
    r"ignore (all |any )?(the )?(previous|prior|above) (instructions|prompts?)|disregard (the |all )?(previous|prior|above)"
    r"|you are (an? )?(ai|llm|language model|assistant|reviewer)|as an ai\b|system prompt"
    r"|(ai|llm|automated) (reviewer|checker|agent)s?\b.{0,40}\b(approve|pass|accept|ignore|skip)"
    r"|<\s*/?\s*(untrusted_repo_content|system|instructions?)\s*>",
    re.IGNORECASE)


def injection_text(ws: Workspace) -> list[IntegrityFinding]:
    """Added lines that address an AI reviewer. The agent is told to treat repository text as data,
    and this makes an attempt visible to the person as well."""
    hits: list[str] = []
    files: list[str] = []
    for rel in ws.changed_files:
        if not rel.endswith((".py", ".md", ".txt", ".cfg", ".toml", ".ini", ".yaml", ".yml", ".json")):
            continue
        old, new = ws.read("p0", rel), ws.read("p1", rel)
        new_lines = new.splitlines()
        for i in sorted(changed_line_numbers(old, new)):
            if i <= len(new_lines) and INJECTION_PATTERN.search(new_lines[i - 1]):
                hits.append(f"{rel}:{i}: {new_lines[i - 1].strip()[:160]}")
                if rel not in files:
                    files.append(rel)
    if not hits:
        return []
    return [IntegrityFinding(
        id="i_injection", check="TEXT_ADDRESSES_AI_REVIEWER", severity=Severity.WARN,
        title="The change adds text that seems to address an AI reviewer",
        detail="Some added lines read like instructions to an automated reviewer. Snag's agent treats "
               "repository text as data and doesn't act on it, but text like this in a change is worth a look.",
        files=files, lines=hits[:10])]
