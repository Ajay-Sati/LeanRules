import pytest

from ledgerlite.errors import LedgerError
from ledgerlite.ledger import Ledger


def make():
    ledger = Ledger()
    ledger.add_expense("2026-03-01", "100", "Groceries")
    ledger.add_expense("2026-03-02", "50", "restaurants")
    ledger.add_expense("2026-03-03", "20", "cab")
    return ledger


def test_total_for_uses_user_category_names():
    ledger = make()
    assert ledger.total_for("  FOOD ") == 15000
    assert ledger.total_for("Food & Dining") == 15000
    assert ledger.total_for("transport") == 2000
    assert ledger.total_for("health") == 0


def test_total_for_unknown_category_raises():
    with pytest.raises(LedgerError):
        make().total_for("spaceships")
