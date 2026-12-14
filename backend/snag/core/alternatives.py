"""Deterministic alternatives to the agent's change: hunk reverts and operator mutants.

An alternative that also passes the test suite is a "survivor": the tests can't tell it
apart from the agent's version, so any behaviour difference between them is unpinned.
"""

from __future__ import annotations

import ast
import copy
import difflib

from snag.core.astutil import functions_in, node_span

# (priority, from-op, to-op). Boundary changes first: they are the classic off-by-one.
_COMPARE = [(ast.Lt, ast.LtE), (ast.LtE, ast.Lt), (ast.Gt, ast.GtE), (ast.GtE, ast.Gt),
            (ast.Eq, ast.NotEq), (ast.NotEq, ast.Eq), (ast.In, ast.NotIn), (ast.NotIn, ast.In),
            (ast.Is, ast.IsNot), (ast.IsNot, ast.Is)]
_BINOP = [(ast.Add, ast.Sub), (ast.Sub, ast.Add), (ast.Mult, ast.FloorDiv), (ast.FloorDiv, ast.Mult),
          (ast.Div, ast.Mult), (ast.Mod, ast.FloorDiv)]
_SYMBOL = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Eq: "==", ast.NotEq: "!=",
           ast.In: "in", ast.NotIn: "not in", ast.Is: "is", ast.IsNot: "is not", ast.Add: "+",
           ast.Sub: "-", ast.Mult: "*", ast.FloorDiv: "//", ast.Div: "/", ast.Mod: "%",
           ast.And: "and", ast.Or: "or"}


def hunk_reverts(old: str, new: str) -> list[tuple[str, str]]:
    """One alternative per changed hunk: the agent's file with just that hunk undone."""
    a, b = old.splitlines(keepends=True), new.splitlines(keepends=True)
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    ops = [op for op in sm.get_opcodes() if op[0] != "equal"]
    if len(ops) < 2:
        return []  # a single hunk's revert is the full revert, which integrity already checks
    out = []
    for tag, i1, i2, j1, j2 in ops:
        text = "".join(b[:j1] + a[i1:i2] + b[j2:])
        try:
            ast.parse(text)
        except SyntaxError:
            continue
        where = f"line {j1 + 1}" if j2 - j1 <= 1 else f"lines {j1 + 1}-{j2}"
        out.append((f"undo the change at {where} ({tag})", text))
    return out


def _candidates(fn: ast.AST, lines: set[int]):
    """(priority, line, col, kind, path-to-node, replacement) for each mutation site."""
    cands = []
    for node in ast.walk(fn):
        line = getattr(node, "lineno", None)
        if line not in lines:
            continue
        col = getattr(node, "col_offset", 0)
        if isinstance(node, ast.Compare):
            for k, op in enumerate(node.ops):
                for src, dst in _COMPARE:
                    if type(op) is src:
                        cands.append((0, line, col, "compare", node, (k, dst)))
        elif isinstance(node, ast.Constant) and type(node.value) is int:
            cands.append((1, line, col, "const", node, node.value + 1))
            cands.append((1, line, col, "const", node, node.value - 1))
        elif isinstance(node, ast.BinOp):
            for src, dst in _BINOP:
                if type(node.op) is src:
                    cands.append((2, line, col, "binop", node, dst))
        elif isinstance(node, ast.BoolOp):
            cands.append((3, line, col, "boolop", node, ast.Or if isinstance(node.op, ast.And) else ast.And))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            cands.append((4, line, col, "not", node, None))
    cands.sort(key=lambda c: (c[0], c[1], c[2]))
    return cands


def operator_mutants(source: str, qualname: str, changed_lines: set[int], limit: int = 8) -> list[tuple[str, str]]:
    """Small operator changes on the agent's changed lines inside one function."""
    fns = functions_in(source)
    if qualname not in fns:
        return []
    fn = fns[qualname]
    start, end = node_span(fn)
    lines = source.splitlines(keepends=True)
    indent = lines[start - 1][: len(lines[start - 1]) - len(lines[start - 1].lstrip())]
    out, seen = [], set()
    for prio, line, _col, kind, node, repl in _candidates(fn, changed_lines & set(range(start, end + 1))):
        if len(out) >= limit:
            break
        fn_copy = copy.deepcopy(fn)
        target = _find_same(fn_copy, fn, node)
        if kind == "compare":
            k, dst = repl
            desc = f"line {line}: '{_SYMBOL[type(target.ops[k])]}' -> '{_SYMBOL[dst]}'"
            target.ops[k] = dst()
        elif kind == "const":
            desc = f"line {line}: {target.value} -> {repl}"
            target.value = repl
        elif kind == "binop":
            desc = f"line {line}: '{_SYMBOL[type(target.op)]}' -> '{_SYMBOL[repl]}'"
            target.op = repl()
        elif kind == "boolop":
            desc = f"line {line}: '{_SYMBOL[type(target.op)]}' -> '{_SYMBOL[repl]}'"
            target.op = repl()
        else:  # remove `not`
            desc = f"line {line}: remove 'not'"
            _replace_child(fn_copy, target, target.operand)
        body = ast.unparse(fn_copy)
        body = "".join(indent + ln + "\n" if ln else "\n" for ln in body.splitlines())
        text = "".join(lines[: start - 1]) + body + "".join(lines[end:])
        if text in seen:
            continue
        try:
            ast.parse(text)
        except SyntaxError:
            continue
        seen.add(text)
        out.append((desc, text))
    return out


def _find_same(copy_root: ast.AST, orig_root: ast.AST, orig_node: ast.AST) -> ast.AST:
    for a, b in zip(ast.walk(copy_root), ast.walk(orig_root)):
        if b is orig_node:
            return a
    raise LookupError("node not found")


def _replace_child(root: ast.AST, old: ast.AST, new: ast.AST) -> None:
    for parent in ast.walk(root):
        for field, value in ast.iter_fields(parent):
            if value is old:
                setattr(parent, field, new)
                return
            if isinstance(value, list):
                for i, item in enumerate(value):
                    if item is old:
                        value[i] = new
                        return
