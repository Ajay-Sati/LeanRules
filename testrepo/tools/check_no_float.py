"""Project lint: money code must never touch floats.

Fails on any of these inside ledgerlite/: a float literal (1.5), a call to float(...),
or the true-division operator `/` (which always produces a float). Use // and the
helpers in ledgerlite/money.py instead.
"""
import ast
import sys
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent / "ledgerlite"


def check_source(source: str, filename: str = "<string>") -> list[str]:
    problems = []
    tree = ast.parse(source, filename=filename)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            problems.append(f"{filename}:{node.lineno}: float literal {node.value!r}")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "float":
            problems.append(f"{filename}:{node.lineno}: call to float()")
        elif isinstance(node, (ast.BinOp, ast.AugAssign)) and isinstance(node.op, ast.Div):
            problems.append(f"{filename}:{node.lineno}: true division '/' (use // or money helpers)")
    return problems


def check_package(package: Path = PACKAGE) -> list[str]:
    problems = []
    for path in sorted(package.rglob("*.py")):
        problems += check_source(path.read_text(encoding="utf-8"), str(path.relative_to(package.parent)))
    return problems


def main() -> int:
    problems = check_package()
    for p in problems:
        print(p)
    print(f"no-float check: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
