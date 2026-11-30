EDITS = [
    ("ledgerlite/ledger.py",
     "    def filter_by_tag(self, tag: str) -> list[Expense]:\n",
     '''    def total_for(self, category: str) -> int:
        """Total cents spent in a category given by the user."""
        name = normalize(category)
        return sum(e.amount for e in self._expenses.values() if e.category == name)

    def filter_by_tag(self, tag: str) -> list[Expense]:
'''),
]
