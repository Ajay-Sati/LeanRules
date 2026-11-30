EDITS = [
    ("ledgerlite/budgets.py",
     "from .models import Expense\n",
     "from .models import Expense\nfrom .money import ratio_bp\n"),
    ("ledgerlite/budgets.py",
     "    return sorted(result)\n",
     '''    return sorted(result)


def usage_report(expenses: Iterable[Expense], limits: dict[str, int]) -> list[dict]:
    """Spent, limit and used (integer basis points) for each category in `limits`."""
    spent = totals_by_category(expenses)
    rows = []
    for name, limit in limits.items():
        category = normalize(name)
        amount = spent.get(category, 0)
        rows.append({"category": category, "spent": amount, "limit": limit,
                     "used": ratio_bp(amount, limit)})
    return sorted(rows, key=lambda r: r["category"])
'''),
]
