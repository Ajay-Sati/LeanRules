"""A compact, text-only view of a repository for the labeller.

Contains: the file tree, the content of key config files (pyproject.toml, setup.cfg, package.json,
README, ...), and a one-line-per-definition outline of every Python module (classes, functions,
decorators, first docstring line). It deliberately does NOT include the instruction file itself.
"""
from __future__ import annotations

import ast
from pathlib import Path

SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules", ".mypy_cache"}
CONFIG_FILES = ["pyproject.toml", "setup.cfg", "setup.py", "requirements.txt", "package.json",
                "Makefile", "tox.ini", "README.md"]
INSTRUCTION_FILES = {"CLAUDE.md", "AGENTS.md"}


def file_tree(root: Path) -> list[str]:
    out = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts) or path.name in INSTRUCTION_FILES:
            continue
        if path.is_file():
            out.append(rel.as_posix())
    return out


def outline_python(source: str) -> list[str]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return ["  (could not parse)"]
    lines = []

    def doc1(node) -> str:
        d = ast.get_docstring(node)
        return f'  # {d.strip().splitlines()[0]}' if d else ""

    def deco(node) -> str:
        names = [ast.unparse(d) for d in node.decorator_list]
        return "".join(f"@{n} " for n in names)

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            bases = ", ".join(ast.unparse(b) for b in node.bases)
            lines.append(f"  {deco(node)}class {node.name}({bases}){doc1(node)}")
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    lines.append(f"      def {sub.name}({ast.unparse(sub.args)}){doc1(sub)}")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            lines.append(f"  {deco(node)}def {node.name}({ast.unparse(node.args)}){doc1(node)}")
        elif isinstance(node, ast.Assign) and all(isinstance(t, ast.Name) for t in node.targets):
            names = ", ".join(t.id for t in node.targets)
            if names.isupper():
                lines.append(f"  {names} = ...")
    return lines


def build_repo_view(root: Path | str, max_chars: int = 20000) -> str:
    root = Path(root)
    parts = ["## File tree", *file_tree(root), ""]
    for name in CONFIG_FILES:
        p = root / name
        if p.exists():
            parts += [f"## {name}", p.read_text(encoding="utf-8").strip(), ""]
    parts.append("## Python outline (definitions and first docstring line)")
    for rel in file_tree(root):
        if rel.endswith(".py"):
            parts.append(f"### {rel}")
            parts += outline_python((root / rel).read_text(encoding="utf-8"))
    text = "\n".join(parts)
    return text[:max_chars]
