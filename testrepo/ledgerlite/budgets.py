"""Compare spending against per-category limits (all values in cents)."""
from collections.abc import Iterable

from .categories import normalize
from .models import Expense
from .reports import totals_by_category


def remaining(limit: int, spent: int) -> int:
    """How much of `limit` is left after spending `spent` (cents)."""
    return limit - spent


def over_budget(expenses: Iterable[Expense], limits: dict[str, int]) -> list[str]:
    """Categories whose spending is above their limit, sorted by name."""
    spent = totals_by_category(expenses)
    result = []
    for name, limit in limits.items():
        category = normalize(name)
        if spent.get(category, 0) > limit:
            result.append(category)
    return sorted(result)
