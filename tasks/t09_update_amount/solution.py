EDITS = [
    ("ledgerlite/ledger.py",
     "    def get(self, expense_id: int) -> Expense:\n",
     '''    def update_amount(self, expense_id: int, amount) -> Expense:
        """Change the amount of an expense; `amount` is user input such as "1,234.56"."""
        expense = self.get(expense_id)
        cents = require_positive(to_cents(amount))
        expense.amount = cents
        self._audit("update_amount", id=expense_id, amount=cents)
        return expense

    def get(self, expense_id: int) -> Expense:
'''),
]
