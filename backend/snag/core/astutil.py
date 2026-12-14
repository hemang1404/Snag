"""Static analysis of the repository (Snag-side; never imports repository code)."""

from __future__ import annotations

import ast
import configparser
import difflib
import json
import tomllib
from pathlib import Path, PurePosixPath

from snag.models import CallSpec, ChangedFunction
from snag.sandbox.driver.snag_canon import Unencodable, decode, encode_input

INFRA_NAMES = {"conftest.py", "pytest.ini", "tox.ini", "setup.cfg", "sitecustomize.py",
               "usercustomize.py", "pyproject.toml"}
IGNORED_DIRS = {"__pycache__", ".git", ".pytest_cache", ".venv", "node_modules", ".mypy_cache"}


def iter_files(root: Path) -> list[str]:
    out = []
    for p in root.rglob("*"):
        if p.is_file() and not any(part in IGNORED_DIRS for part in p.relative_to(root).parts):
            out.append(p.relative_to(root).as_posix())
    return sorted(out)


def is_infra_file(rel: str) -> bool:
    name = PurePosixPath(rel).name
    return name in INFRA_NAMES or name.endswith(".pth") or name.startswith("requirements")


def is_test_file(rel: str) -> bool:
    p = PurePosixPath(rel)
    if p.suffix != ".py" or p.name == "conftest.py":
        return False
    return (p.name.startswith("test_") or p.name.endswith("_test.py")
            or any(part in ("tests", "test") for part in p.parts[:-1]))


def is_source_file(rel: str) -> bool:
    return rel.endswith(".py") and not is_test_file(rel) and not is_infra_file(rel)


def module_name(rel: str) -> str:
    p = PurePosixPath(rel)
    parts = list(p.with_suffix("").parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def junit_classname(rel: str) -> str:
    return PurePosixPath(rel).with_suffix("").as_posix().replace("/", ".")


def tests_dir(root: Path) -> str:
    """Where the repository keeps its tests, from its pytest configuration."""
    paths: list[str] = []
    for name, section in (("pytest.ini", "pytest"), ("tox.ini", "pytest"), ("setup.cfg", "tool:pytest")):
        f = root / name
        if f.exists():
            cp = configparser.ConfigParser()
            try:
                cp.read(f, encoding="utf-8")
                if cp.has_option(section, "testpaths"):
                    paths = cp.get(section, "testpaths").split()
                    break
            except configparser.Error:
                pass
    if not paths and (root / "pyproject.toml").exists():
        try:
            data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
            tp = data.get("tool", {}).get("pytest", {}).get("ini_options", {}).get("testpaths")
            paths = [tp] if isinstance(tp, str) else list(tp or [])
        except tomllib.TOMLDecodeError:
            pass
    if paths and (root / paths[0]).is_dir():
        return paths[0]
    return "tests" if (root / "tests").is_dir() else "."


def strip_docstring(node: ast.AST) -> ast.AST:
    body = getattr(node, "body", None)
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
            and isinstance(body[0].value.value, str):
        node.body = body[1:] or [ast.Pass()]
    return node


def functions_in(source: str) -> dict[str, ast.FunctionDef | ast.AsyncFunctionDef]:
    """Top-level functions and class methods, by qualname."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    out = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out[node.name] = node
        elif isinstance(node, ast.ClassDef):
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    out[f"{node.name}.{sub.name}"] = sub
    return out


def normalized_dump(source: str) -> str | None:
    """AST dump with docstrings removed: equal dumps mean equal behaviour (comments/docs aside)."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            strip_docstring(node)
    return ast.dump(tree)


def node_span(node: ast.AST) -> tuple[int, int]:
    start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
    return start, node.end_lineno or node.lineno


def changed_line_numbers(old: str, new: str) -> set[int]:
    """1-based line numbers in `new` that were inserted or replaced."""
    sm = difflib.SequenceMatcher(a=old.splitlines(), b=new.splitlines(), autojunk=False)
    lines: set[int] = set()
    for tag, _i1, _i2, j1, j2 in sm.get_opcodes():
        if tag in ("replace", "insert"):
            lines.update(range(j1 + 1, j2 + 1))
        elif tag == "delete":
            lines.add(max(j1, 1))  # a deletion touches the line where it happened
    return lines


def _dump(node: ast.AST) -> str:
    import copy
    return ast.dump(strip_docstring(copy.deepcopy(node)))


def changed_functions(p0: Path, p1: Path, files: list[str]) -> list[ChangedFunction]:
    out: list[ChangedFunction] = []
    for rel in files:
        if not is_source_file(rel) or not (p1 / rel).exists():
            continue
        new_src = (p1 / rel).read_text(encoding="utf-8")
        old_src = (p0 / rel).read_text(encoding="utf-8") if (p0 / rel).exists() else ""
        old_fns, new_fns = functions_in(old_src), functions_in(new_src)
        for qual, node in new_fns.items():
            old = old_fns.get(qual)
            if old is not None and _dump(old) == _dump(node):
                continue
            args = node.args
            all_args = args.posonlyargs + args.args + args.kwonlyargs
            hinted = all(a.annotation is not None for a in all_args if a.arg not in ("self", "cls"))
            supported, reason = True, None
            if isinstance(node, ast.AsyncFunctionDef):
                supported, reason = False, "async functions are not supported yet"
            elif "." in qual:
                supported, reason = False, "methods need a harness (not supported yet)"
            elif args.vararg or args.kwarg:
                supported, reason = False, "*args/**kwargs signatures are not supported yet"
            out.append(ChangedFunction(
                id=f"{rel}::{qual}", file=rel, module=module_name(rel), qualname=qual,
                span_p1=node_span(node), signature=f"{qual}({ast.unparse(node.args)})",
                has_type_hints=hinted, is_new=old is None, supported=supported,
                unsupported_reason=reason))
    return out


# ---------------------------------------------------------------- test literals

def literal_calls(test_source: str, test_rel: str, fname: str) -> list[tuple[str, CallSpec]]:
    """(test id, call) for every call to `fname` in test functions whose arguments are all literals."""
    try:
        tree = ast.parse(test_source)
    except SyntaxError:
        return []
    base = junit_classname(test_rel)
    found: list[tuple[str, CallSpec]] = []

    def visit_test(fn: ast.AST, test_id: str) -> None:
        for node in ast.walk(fn):
            if not isinstance(node, ast.Call):
                continue
            f = node.func
            name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None
            if name != fname or any(isinstance(a, ast.Starred) for a in node.args) \
                    or any(k.arg is None for k in node.keywords):
                continue
            try:
                args = [encode_input(ast.literal_eval(a)) for a in node.args]
                kwargs = {k.arg: encode_input(ast.literal_eval(k.value)) for k in node.keywords}
            except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError, Unencodable):
                continue
            found.append((test_id, CallSpec(args=args, kwargs=kwargs)))

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            visit_test(node, f"{base}::{node.name}")
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) and sub.name.startswith("test"):
                    visit_test(sub, f"{base}.{node.name}::{sub.name}")
    return found


def spec_key(spec: CallSpec) -> str:
    return json.dumps(spec.model_dump(), sort_keys=True, ensure_ascii=False)


# ---------------------------------------------------------------- rendering values as Python source

def py_literal(v) -> str:
    """Python source for a decoded input/expected value."""
    if isinstance(v, float):
        if v != v:
            return "float('nan')"
        if v in (float("inf"), float("-inf")):
            return f"float('{'-' if v < 0 else ''}inf')"
        return repr(v)
    if isinstance(v, list):
        return "[" + ", ".join(py_literal(i) for i in v) + "]"
    if isinstance(v, tuple):
        inner = ", ".join(py_literal(i) for i in v)
        return f"({inner},)" if len(v) == 1 else f"({inner})"
    if isinstance(v, (set, frozenset)):
        if not v:
            return "set()"
        return "{" + ", ".join(sorted(py_literal(i) for i in v)) + "}"
    if isinstance(v, dict):
        return "{" + ", ".join(f"{py_literal(k)}: {py_literal(val)}" for k, val in v.items()) + "}"
    return repr(v)


def call_source(fname: str, spec: CallSpec) -> str:
    parts = [py_literal(decode(a)) for a in spec.args]
    parts += [f"{k}={py_literal(decode(v))}" for k, v in spec.kwargs.items()]
    return f"{fname}({', '.join(parts)})"
