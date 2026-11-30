"""Dates of recurring expenses (rent, subscriptions, ...)."""
from datetime import date, timedelta

from .errors import LedgerError


def next_occurrence(start: date, n: int, freq: str = "monthly") -> date:
    """Date of the n-th occurrence (n=0 is `start`) of a recurring expense."""
    if n < 0:
        raise LedgerError(f"n must be >= 0, got {n}")
    if freq == "weekly":
        return start + timedelta(weeks=n)
    if freq == "monthly":
        month_index = start.month - 1 + n
        year = start.year + month_index // 12
        month = month_index % 12 + 1
        return start.replace(year=year, month=month)
    raise LedgerError(f"unknown frequency: {freq!r}")


def occurrences(start: date, count: int, freq: str = "monthly") -> list[date]:
    """The first `count` occurrence dates."""
    return [next_occurrence(start, i, freq) for i in range(count)]
