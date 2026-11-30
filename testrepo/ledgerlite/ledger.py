"""The Ledger: the main entry point of ledgerlite."""
from collections.abc import Iterable

from .audit import AuditLog
from .categories import normalize
from .dates import parse_date
from .errors import ExpenseNotFound
from .models import Expense
from .money import require_positive, to_cents


class Ledger:
    def __init__(self, expenses: Iterable[Expense] = ()) -> None:
        self._expenses: dict[int, Expense] = {}
        self._next_id = 1
        self.audit = AuditLog()
        for expense in expenses:
            self._insert(expense)

    # ----- private helpers (never write audit entries) -----
    def _new_id(self) -> int:
        new_id = self._next_id
        self._next_id += 1
        return new_id

    def _insert(self, expense: Expense) -> None:
        self._expenses[expense.id] = expense
        self._next_id = max(self._next_id, expense.id + 1)

    def _delete(self, expense_id: int) -> Expense:
        return self._expenses.pop(expense_id)

    def _audit(self, action: str, **details) -> None:
        self.audit.record(action, **details)

    # ----- public API -----
    def add_expense(self, date, amount, category: str, description: str = "",
                    tags: Iterable[str] = ()) -> Expense:
        """Add an expense from user input and return it."""
        expense = Expense(
            id=self._new_id(),
            date=parse_date(date),
            amount=require_positive(to_cents(amount)),
            category=normalize(category),
            description=description.strip(),
            tags=tuple(t.strip().lower() for t in tags if t.strip()),
        )
        self._insert(expense)
        self._audit("add_expense", id=expense.id)
        return expense

    def remove_expense(self, expense_id: int) -> Expense:
        """Remove an expense and return it."""
        expense = self.get(expense_id)
        self._delete(expense_id)
        self._audit("remove_expense", id=expense_id)
        return expense

    def get(self, expense_id: int) -> Expense:
        try:
            return self._expenses[expense_id]
        except KeyError:
            raise ExpenseNotFound(f"no expense with id {expense_id}") from None

    def all(self) -> list[Expense]:
        """All expenses sorted by date, then id."""
        return sorted(self._expenses.values(), key=lambda e: (e.date, e.id))

    def filter_by_tag(self, tag: str) -> list[Expense]:
        tag = tag.strip().lower()
        return [e for e in self.all() if tag in e.tags]

    def __len__(self) -> int:
        return len(self._expenses)
