EDITS = [
    ("ledgerlite/ledger.py",
     "    def filter_by_tag(self, tag: str) -> list[Expense]:\n",
     '''    def between(self, start, end) -> list[Expense]:
        """Expenses with start <= date <= end (inclusive); dates are user input."""
        first, last = parse_date(start), parse_date(end)
        return [e for e in self.all() if first <= e.date <= last]

    def filter_by_tag(self, tag: str) -> list[Expense]:
'''),
]
