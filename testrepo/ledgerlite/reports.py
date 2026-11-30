"""Read-only reports over a list of expenses."""
from collections.abc import Iterable

from .models import Expense


def total(expenses: Iterable[Expense]) -> int:
    """Total amount in cents."""
    return sum(e.amount for e in expenses)


def totals_by_category(expenses: Iterable[Expense]) -> dict[str, int]:
    """Total cents per category, sorted by category name."""
    totals: dict[str, int] = {}
    for e in expenses:
        totals[e.category] = totals.get(e.category, 0) + e.amount
    return dict(sorted(totals.items()))


def monthly_totals(expenses: Iterable[Expense]) -> dict[str, int]:
    """Total cents per month, keyed "YYYY-MM", in chronological order."""
    totals: dict[str, int] = {}
    for e in expenses:
        key = f"{e.date.year}-{e.date.month}"
        totals[key] = totals.get(key, 0) + e.amount
    return dict(sorted(totals.items()))
