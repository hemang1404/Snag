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


def find_callers(root: Path, qualname: str, defined_in: str, limit: int = 3, max_files: int = 2000) -> list[str]:
    """Where the code (not the tests) calls `qualname`, as "path:line in caller". Matches by the
    last name part, so a same-named function elsewhere can show up: it's context for a reader,
    not analysis."""
    name = qualname.rsplit(".", 1)[-1]
    found: list[str] = []
    for i, rel in enumerate(iter_files(root)):
        if i >= max_files or len(found) >= limit:
            break
        if not is_source_file(rel):
            continue
        try:
            tree = ast.parse((root / rel).read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError, ValueError):
            continue
        for caller, node in _calls_with_owner(tree):
            f = node.func
            called = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None
            if called != name or (rel == defined_in and caller.rsplit(".", 1)[-1] == name):
                continue
            found.append(f"{rel}:{node.lineno} in {caller or 'module code'}")
            if len(found) >= limit:
                break
    return found


def _calls_with_owner(tree: ast.Module):
    """Every call in the module with the qualified name of the function containing it."""
    stack: list[tuple[ast.AST, str]] = [(tree, "")]
    while stack:
        node, owner = stack.pop()
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                stack.append((child, f"{owner}.{child.name}" if owner else child.name))
            else:
                if isinstance(child, ast.Call):
                    yield owner, child
                stack.append((child, owner))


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
    # Projects often list the package first (for doctests) and the tests after it, e.g.
    # testpaths = ["inflection", "test_inflection.py"]: use the entry that holds test files.
    for p in paths:
        path = root / p
        if path.is_file() and is_test_file(p):
            return PurePosixPath(p).parent.as_posix()
        if path.is_dir() and any(is_test_file(f"{p}/{f}") for f in iter_files(path)):
            return p.rstrip("/")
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

MAX_PARAM_SETS = 64
_UNSET = object()


def _literal(node: ast.AST, consts: dict, bound: dict):
    """The value of a literal, a module-level constant, or a parametrize-bound name; _UNSET if neither."""
    if isinstance(node, ast.Name):
        if node.id in bound:
            return bound[node.id]
        if node.id in consts:
            return consts[node.id]
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        pass
    return _fold(node, consts, bound)


_FOLD_OPS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b,
             ast.Pow: lambda a, b: a ** b, ast.FloorDiv: lambda a, b: a // b, ast.Div: lambda a, b: a / b}


def _fold(node: ast.AST, consts: dict, bound: dict):
    """Constant arithmetic on numbers, e.g. 10**24 - 1 or -(2**63), within size limits (also inside
    lists and tuples, as in parametrize rows)."""
    if isinstance(node, (ast.List, ast.Tuple)):
        vals = [_literal(e, consts, bound) for e in node.elts]
        if any(v is _UNSET for v in vals) or any(isinstance(e, ast.Starred) for e in node.elts):
            return _UNSET
        return vals if isinstance(node, ast.List) else tuple(vals)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _literal(node.operand, consts, bound)
        return (-v if isinstance(node.op, ast.USub) else v) if _is_num(v) else _UNSET
    if isinstance(node, ast.BinOp) and type(node.op) in _FOLD_OPS:
        a, b = _literal(node.left, consts, bound), _literal(node.right, consts, bound)
        if not (_is_num(a) and _is_num(b)):
            return _UNSET
        if isinstance(node.op, ast.Pow) and (abs(b) > 1000 or (isinstance(a, int) and abs(a) > 10**6)):
            return _UNSET
        try:
            v = _FOLD_OPS[type(node.op)](a, b)
        except (ArithmeticError, ValueError):
            return _UNSET
        return v if _is_num(v) and (not isinstance(v, int) or v.bit_length() <= 4096) else _UNSET
    return _UNSET


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _module_consts(tree: ast.Module) -> dict:
    """Module-level NAME = <literal> assignments (parametrize tables often live there)."""
    consts = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name, value = node.targets[0].id, node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            name, value = node.target.id, node.value
        else:
            continue
        v = _literal(value, consts, {})
        if v is not _UNSET:
            consts[name] = v
    return consts


def _param_rows(values: ast.AST, consts: dict) -> list:
    whole = _literal(values, consts, {})
    if whole is not _UNSET:
        return list(whole) if isinstance(whole, (list, tuple)) else []
    if not isinstance(values, (ast.List, ast.Tuple)):
        return []
    rows = []
    for elt in values.elts:  # row by row, so one non-literal row (or pytest.param marks) doesn't lose the rest
        if isinstance(elt, ast.Call) and getattr(elt.func, "attr", None) == "param":
            vals = [_literal(a, consts, {}) for a in elt.args]
            if _UNSET not in vals:
                rows.append(tuple(vals) if len(vals) != 1 else vals[0])
            continue
        v = _literal(elt, consts, {})
        if v is not _UNSET:
            rows.append(v)
    return rows


def _param_sets(fn: ast.AST, consts: dict) -> list[dict]:
    """Every combination of @pytest.mark.parametrize values, as name -> value (capped)."""
    sets: list[dict] = [{}]
    for dec in getattr(fn, "decorator_list", []):
        if not (isinstance(dec, ast.Call) and getattr(dec.func, "attr", None) == "parametrize" and len(dec.args) >= 2):
            continue
        names = _literal(dec.args[0], consts, {})
        if isinstance(names, str):
            names = [n.strip() for n in names.split(",") if n.strip()]
        if not isinstance(names, (list, tuple)) or not all(isinstance(n, str) for n in names):
            continue
        rows = []
        for row in _param_rows(dec.args[1], consts):
            row = (row,) if len(names) == 1 else row
            if isinstance(row, (list, tuple)) and len(row) == len(names):
                rows.append(dict(zip(names, row)))
        if rows:
            sets = [{**s, **r} for s in sets for r in rows][:MAX_PARAM_SETS]
    return sets


def literal_calls(test_source: str, test_rel: str, fname: str) -> list[tuple[str, CallSpec]]:
    """(test id, call) for every call to `fname` in test functions whose arguments are all known values.

    Known values are literals, module-level literal constants, and names bound by
    @pytest.mark.parametrize. A parametrized test's id is given without its [params] part.
    """
    try:
        tree = ast.parse(test_source)
    except SyntaxError:
        return []
    base = junit_classname(test_rel)
    consts = _module_consts(tree)
    found: list[tuple[str, CallSpec]] = []

    def visit_test(fn: ast.AST, test_id: str) -> None:
        param_sets = _param_sets(fn, consts)
        seen = set()
        for node in ast.walk(fn):
            if not isinstance(node, ast.Call):
                continue
            f = node.func
            name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None
            if name != fname or any(k.arg is None for k in node.keywords):
                continue
            for bound in param_sets:
                args = []
                for a in node.args:  # f(*test_args) with test_args bound to a list by parametrize
                    if isinstance(a, ast.Starred):
                        v = _literal(a.value, consts, bound)
                        args.extend(v if isinstance(v, (list, tuple)) else [_UNSET])
                    else:
                        args.append(_literal(a, consts, bound))
                kwargs = {k.arg: _literal(k.value, consts, bound) for k in node.keywords}
                if _UNSET in args or _UNSET in kwargs.values():
                    continue
                try:
                    spec = CallSpec(args=[encode_input(a) for a in args],
                                    kwargs={k: encode_input(v) for k, v in kwargs.items()})
                except (Unencodable, TypeError, ValueError, RecursionError):
                    continue
                key = spec_key(spec)
                if key not in seen:
                    seen.add(key)
                    found.append((test_id, spec))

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
