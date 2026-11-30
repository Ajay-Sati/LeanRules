EDITS = [
    ("ledgerlite/errors.py",
     'class StorageError(LedgerError):\n',
     'class InvalidSplit(LedgerError):\n    """An expense cannot be split as requested."""\n\n\n'
     'class StorageError(LedgerError):\n'),
    ("ledgerlite/ledger.py",
     "from .errors import ExpenseNotFound\n",
     "from .errors import ExpenseNotFound, InvalidSplit\n"),
    ("ledgerlite/ledger.py",
     "from .money import require_positive, to_cents\n",
     "from .money import allocate, require_positive, to_cents\n"),
    ("ledgerlite/ledger.py",
     "    def get(self, expense_id: int) -> Expense:\n",
     '''    def split_expense(self, expense_id: int, people: list[str]) -> list[Expense]:
        """Replace one expense with one expense per person; amounts add up exactly."""
        original = self.get(expense_id)
        if not people:
            raise InvalidSplit("cannot split an expense among zero people")
        shares = allocate(original.amount, len(people))
        self._delete(expense_id)
        new_expenses = []
        for person, share in zip(people, shares):
            expense = Expense(
                id=self._new_id(),
                date=original.date,
                amount=share,
                category=original.category,
                description=f"{original.description} ({person})",
                tags=original.tags,
            )
            self._insert(expense)
            new_expenses.append(expense)
        self._audit("split_expense", id=expense_id, new_ids=[e.id for e in new_expenses])
        return new_expenses

    def get(self, expense_id: int) -> Expense:
'''),
]
