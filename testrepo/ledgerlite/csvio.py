"""CSV import and export.

CSV columns: date, amount (rupees, e.g. "250.00"), category, description, tags (";"-separated).
"""
import csv
import io
from collections.abc import Iterable

from .ledger import Ledger
from .models import Expense
from .money import plain

HEADER = ["date", "amount", "category", "description", "tags"]


def to_csv(expenses: Iterable[Expense]) -> str:
    """Export expenses as CSV text."""
    lines = [",".join(HEADER)]
    for e in expenses:
        row = [e.date.isoformat(), plain(e.amount), e.category, e.description, ";".join(e.tags)]
        lines.append(",".join(row))
    return "\n".join(lines) + "\n"


def from_csv(text: str, ledger: Ledger | None = None) -> Ledger:
    """Import CSV text into `ledger` (a new Ledger if not given) and return it."""
    ledger = ledger if ledger is not None else Ledger()
    reader = csv.DictReader(io.StringIO(text))
    for row in reader:
        tags = [t for t in (row.get("tags") or "").split(";") if t]
        ledger.add_expense(row["date"], row["amount"], row["category"],
                           row.get("description") or "", tags)
    return ledger
