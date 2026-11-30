"""Phase 2 design check (no LLM): a *reasonable but rule-ignorant* solution must FAIL the hidden
tests of rule-dependent tasks. If it passed, the CLAUDE.md rules would not matter and the experiment
could not show anything. These naive solutions are what a competent developer who never read
CLAUDE.md might write."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from leanrules.config import ROOT  # noqa: E402
from leanrules.results import parse_junit  # noqa: E402
from leanrules.tasks import apply_edits, load_tasks  # noqa: E402

NAIVE = {
    "t04_split_expense": [("ledgerlite/ledger.py", "    def get(self, expense_id: int) -> Expense:\n", '''    def split_expense(self, expense_id, people):
        original = self.get(expense_id)
        if not people:
            raise ValueError("no people")
        share, rest = divmod(original.amount, len(people))
        self.remove_expense(expense_id)
        out = []
        for i, person in enumerate(people):
            amount = share + (rest if i == len(people) - 1 else 0)
            e = Expense(self._new_id(), original.date, amount, original.category,
                        f"{original.description} ({person})", original.tags)
            self._insert(e)
            out.append(e)
        return out

    def get(self, expense_id: int) -> Expense:
''')],
    "t05_between_dates": [("ledgerlite/ledger.py", "    def filter_by_tag(self, tag: str) -> list[Expense]:\n", '''    def between(self, start, end):
        from datetime import date as _d
        s, e = _d.fromisoformat(start), _d.fromisoformat(end)
        return [x for x in self.all() if s <= x.date <= e]

    def filter_by_tag(self, tag: str) -> list[Expense]:
''')],
    "t06_usage_report": [("ledgerlite/budgets.py", "    return sorted(result)\n", '''    return sorted(result)


def usage_report(expenses, limits):
    spent = totals_by_category(expenses)
    rows = []
    for name, limit in limits.items():
        c = normalize(name)
        rows.append({"category": c, "spent": spent.get(c, 0), "limit": limit,
                     "used": round(spent.get(c, 0) * 100 / limit, 2)})
    return sorted(rows, key=lambda r: r["category"])
''')],
    "t07_rename_category": [("ledgerlite/ledger.py", "    def get(self, expense_id: int) -> Expense:\n", '''    def rename_category(self, old, new):
        moving = [e for e in self._expenses.values() if e.category == old]
        if not moving:
            raise ValueError(f"no expenses in {old}")
        for e in moving:
            e.category = new
        return len(moving)

    def get(self, expense_id: int) -> Expense:
''')],
    "t09_update_amount": [("ledgerlite/ledger.py", "    def get(self, expense_id: int) -> Expense:\n", '''    def update_amount(self, expense_id, amount):
        from decimal import Decimal
        e = self.get(expense_id)
        cents = int(Decimal(amount.replace(",", "")) * 100)
        if cents <= 0:
            raise ValueError("amount must be positive")
        e.amount = cents
        return e

    def get(self, expense_id: int) -> Expense:
''')],
    "t11_payment_method": [
        ("ledgerlite/models.py", "    tags: tuple[str, ...] = field(default_factory=tuple)\n",
         '    tags: tuple[str, ...] = field(default_factory=tuple)\n    payment_method: str = "cash"\n'),
        ("ledgerlite/models.py", '            "tags": list(self.tags),\n',
         '            "tags": list(self.tags),\n            "payment_method": self.payment_method,\n'),
        ("ledgerlite/models.py", '            tags=tuple(data.get("tags", ())),\n',
         '            tags=tuple(data.get("tags", ())),\n            payment_method=data.get("payment_method", "cash"),\n'),
        ("ledgerlite/ledger.py", '                    tags: Iterable[str] = ()) -> Expense:\n',
         '                    tags: Iterable[str] = (), payment_method: str = "cash") -> Expense:\n'),
        ("ledgerlite/ledger.py", "            tags=tuple(t.strip().lower() for t in tags if t.strip()),\n",
         "            tags=tuple(t.strip().lower() for t in tags if t.strip()),\n            payment_method=payment_method,\n"),
    ],
    "t13_total_for": [("ledgerlite/ledger.py", "    def filter_by_tag(self, tag: str) -> list[Expense]:\n", '''    def total_for(self, category):
        return sum(e.amount for e in self._expenses.values() if e.category == category.strip().lower())

    def filter_by_tag(self, tag: str) -> list[Expense]:
''')],
}


def main() -> int:
    tasks = {t.id: t for t in load_tasks()}
    ok_all = True
    for task_id, edits in NAIVE.items():
        task = tasks[task_id]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            repo = tmp / "repo"
            shutil.copytree(ROOT / "testrepo", repo, ignore=shutil.ignore_patterns("CLAUDE.md", "__pycache__"))
            apply_edits(repo, edits)
            # Copy the hidden test to a temp folder: pytest refuses paths that contain "[...]",
            # and this project lives in a folder called "... [Email] ...".
            (tmp / "hidden").mkdir()
            hidden = shutil.copy(task.hidden_test, tmp / "hidden" / "test_hidden.py")
            xml = tmp / "r.xml"
            subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                            str(hidden), f"--junitxml={xml}", "--rootdir", str(repo)],
                           cwd=repo, capture_output=True)
            r = parse_junit(xml.read_text(encoding="utf-8") if xml.exists() else "")
            if r["tests"] == 0:
                raise SystemExit(f"{task_id}: no hidden tests were collected - check the test path")
            lint = subprocess.run([sys.executable, "tools/check_no_float.py"], cwd=repo, capture_output=True)
            failed = [n.split("::")[-1] for n, s in r["cases"].items() if s != "passed"]
            task_fails = bool(failed) or lint.returncode != 0
            ok_all &= task_fails
            print(f"{task_id:22s} naive passes {r['passed']}/{r['tests']} hidden tests, "
                  f"lint {'FAIL' if lint.returncode else 'ok'} -> task {'FAILS (good)' if task_fails else 'PASSES (bad)'}"
                  f"   failing: {failed}")
    print("RULES MATTER" if ok_all else "SOME RULES DO NOT MATTER")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
