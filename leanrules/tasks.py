"""Load coding tasks and apply reference solutions."""
from __future__ import annotations

import importlib.util
from dataclasses import dataclass
from pathlib import Path

import yaml

from .config import ROOT

TASKS_DIR = ROOT / "tasks"


@dataclass
class Task:
    id: str
    kind: str
    rules: list[str]
    statement: str

    @property
    def dir(self) -> Path:
        return TASKS_DIR / self.id

    @property
    def hidden_test(self) -> Path:
        return self.dir / "test_hidden.py"

    @property
    def needs_rules(self) -> bool:
        return bool(self.rules)


def load_tasks(path: Path | None = None) -> list[Task]:
    with open(path or TASKS_DIR / "tasks.yaml", encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    return [Task(id=t["id"], kind=t["kind"], rules=list(t["rules"]), statement=t["statement"].strip())
            for t in raw]


def load_edits(task: Task) -> list[tuple[str, str, str]]:
    spec = importlib.util.spec_from_file_location(f"solution_{task.id}", task.dir / "solution.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.EDITS


def apply_edits(repo_dir: Path, edits: list[tuple[str, str, str]]) -> None:
    """Apply (path, old, new) string replacements. Each `old` must occur exactly once."""
    for rel, old, new in edits:
        path = Path(repo_dir) / rel
        text = path.read_text(encoding="utf-8")
        count = text.count(old)
        if count != 1:
            raise ValueError(f"{rel}: expected exactly one match for edit, found {count}: {old[:60]!r}")
        path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")
