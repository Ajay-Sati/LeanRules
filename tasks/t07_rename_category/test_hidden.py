import pytest

from ledgerlite.errors import LedgerError
from ledgerlite.ledger import Ledger


def make():
    ledger = Ledger()
    ledger.add_expense("2026-03-01", "10", "Groceries", "Veg")
    ledger.add_expense("2026-03-02", "20", "restaurants", "Dinner")
    ledger.add_expense("2026-03-03", "30", "cab", "Ride")
    return ledger


def test_rename_moves_expenses_using_user_names():
    ledger = make()
    assert ledger.rename_category("Food & Dining", "  Travel ") == 2
    assert [e.category for e in ledger.all()] == ["travel", "travel", "transport"]


def test_rename_writes_exactly_one_audit_entry():
    ledger = make()
    before = len(ledger.audit)
    ledger.rename_category("food", "other")
    assert len(ledger.audit) == before + 1
    assert ledger.audit.last().action == "rename_category"


def test_rename_errors_change_nothing():
    ledger = make()
    before = len(ledger.audit)
    with pytest.raises(LedgerError):
        ledger.rename_category("health", "food")
    with pytest.raises(LedgerError):
        ledger.rename_category("food", "spaceships")
    assert [e.category for e in ledger.all()] == ["food", "food", "transport"]
    assert len(ledger.audit) == before
