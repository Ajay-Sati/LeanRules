from datetime import date

import pytest

from ledgerlite.errors import ExpenseNotFound, UnknownCategory
from ledgerlite.ledger import Ledger


def make_ledger():
    ledger = Ledger()
    ledger.add_expense("2026-03-02", "250.00", "Groceries", "Vegetables", ["Weekly"])
    ledger.add_expense("01/03/2026", "1,200", "rent", "March rent")
    return ledger


def test_add_expense_normalizes_input():
    ledger = make_ledger()
    first, second = ledger.all()
    assert second.amount == 25000 and second.category == "food" and second.tags == ("weekly",)
    assert first.date == date(2026, 3, 1) and first.category == "housing"


def test_add_expense_writes_one_audit_entry():
    ledger = Ledger()
    ledger.add_expense("2026-03-02", "10", "food")
    assert len(ledger.audit) == 1
    assert ledger.audit.last().action == "add_expense"


def test_remove_expense():
    ledger = make_ledger()
    removed = ledger.remove_expense(1)
    assert removed.description == "Vegetables"
    assert len(ledger) == 1
    assert ledger.audit.last().action == "remove_expense"
    with pytest.raises(ExpenseNotFound):
        ledger.remove_expense(1)


def test_unknown_category():
    with pytest.raises(UnknownCategory):
        Ledger().add_expense("2026-03-02", "10", "spaceships")


def test_filter_by_tag():
    ledger = make_ledger()
    assert [e.id for e in ledger.filter_by_tag("WEEKLY")] == [1]
