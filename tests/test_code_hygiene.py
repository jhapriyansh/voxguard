"""Automated code-hygiene checks enforcing AGENTS.md engineering conventions."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src" / "voxguard"


@pytest.mark.quick
def test_module_and_function_size_limits() -> None:
    for py_file in sorted(SRC_ROOT.rglob("*.py")):
        lines = py_file.read_text(encoding="utf-8").splitlines()
        rel = py_file.relative_to(REPO_ROOT)
        assert len(lines) <= 400, f"{rel} has {len(lines)} lines (limit 400)"
        tree = ast.parse("\n".join(lines))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                span = (node.end_lineno or node.lineno) - node.lineno + 1
                assert span <= 60, f"{rel}:{node.name} is {span} lines (limit 60)"


@pytest.mark.quick
def test_no_forbidden_builtins_or_print_in_library() -> None:
    for py_file in sorted(SRC_ROOT.rglob("*.py")):
        rel = py_file.relative_to(REPO_ROOT)
        text = py_file.read_text(encoding="utf-8")
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id not in {"eval", "exec"}, f"Forbidden {node.func.id} in {rel}"
                if node.func.id == "print":
                    allowed = ("cli.py", "cli_demo.py", "cli_gen.py", "cli_eval.py")
                    assert py_file.name in allowed, f"print() used outside {allowed} in {rel}"
