EDITS = [
    ("ledgerlite/errors.py",
     'class StorageError(LedgerError):\n',
     'class EmptyCategory(LedgerError):\n    """No expense is in the given category."""\n\n\n'
     'class StorageError(LedgerError):\n'),
    ("ledgerlite/ledger.py",
     "from .errors import ExpenseNotFound\n",
     "from .errors import EmptyCategory, ExpenseNotFound\n"),
    ("ledgerlite/ledger.py",
     "    def get(self, expense_id: int) -> Expense:\n",
     '''    def rename_category(self, old: str, new: str) -> int:
        """Move every expense in category `old` to `new`; return how many moved."""
        old_name, new_name = normalize(old), normalize(new)
        moving = [e for e in self._expenses.values() if e.category == old_name]
        if not moving:
            raise EmptyCategory(f"no expenses in category {old_name!r}")
        for expense in moving:
            expense.category = new_name
        self._audit("rename_category", old=old_name, new=new_name, count=len(moving))
        return len(moving)

    def get(self, expense_id: int) -> Expense:
'''),
]
