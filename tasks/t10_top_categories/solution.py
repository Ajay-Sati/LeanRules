EDITS = [
    ("ledgerlite/reports.py",
     "def monthly_totals(",
     '''def top_categories(expenses: Iterable[Expense], n: int) -> list[tuple[str, int]]:
    """The n categories with the highest totals, highest first, ties alphabetical."""
    ranked = sorted(totals_by_category(expenses).items(), key=lambda kv: (-kv[1], kv[0]))
    return ranked[:n]


def monthly_totals('''),
]
