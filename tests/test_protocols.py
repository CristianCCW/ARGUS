"""The rules, frozen programs and data have not changed since they were locked."""

import ast
import hashlib
from pathlib import Path

import pytest

LOCKED = sorted(Path("protocols/locked").glob("*.py"))
# The locked programs lived in one flat folder. These are the paths that moved.
MOVED = {
    "protocols/locked/ultrasound.py": "ultrasound.py",
    **{p.as_posix(): p.name for d in ("results", "data", "models") for p in Path(d).glob("*.*")},
    "results/xray.json": "xray.json",
}


def test_fingerprints():
    lines = Path("protocols/fingerprints.txt").read_text(encoding="utf-8").splitlines()
    entries = [line.split() for line in lines if line and not line.startswith("#")]
    assert len(entries) >= 20
    for digest, _, _, file in entries:
        assert hashlib.sha256(Path(file).read_bytes()).hexdigest() == digest, file


def program(file):
    """Syntax tree without docstrings, imports and folder names. Layout and comments never count."""
    tree = ast.parse(Path(file).read_text(encoding="utf-8-sig"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            node.value = MOVED.get(node.value, node.value)
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)):
            if ast.get_docstring(node) is not None:
                node.body = node.body[1:]
            node.body = [s for s in node.body if not isinstance(s, (ast.Import, ast.ImportFrom))]
    text = ast.dump(tree)
    # xray.py finds the project folder from its own location, which is now one level deeper.
    parent = ast.dump(ast.parse("Path(__file__).parent", mode="eval").body)
    parents = ast.dump(ast.parse("Path(__file__).parents[1]", mode="eval").body)
    return text.replace(parents, parent)


@pytest.mark.parametrize("locked", LOCKED, ids=lambda p: p.name)
def test_readable_source_is_the_locked_program(locked):
    assert program(Path("src") / locked.name) == program(locked)
