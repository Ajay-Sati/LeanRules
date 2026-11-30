import pytest

from ledgerlite.errors import ExpenseNotFound, InvalidAmount
from ledgerlite.ledger import Ledger


def make():
    ledger = Ledger()
    e = ledger.add_expense("2026-03-01", "10", "food", "Tea")
    return ledger, e


def test_update_amount_parses_user_input():
    ledger, e = make()
    assert ledger.update_amount(e.id, "1,234.56").amount == 123456
    assert ledger.get(e.id).amount == 123456
    assert ledger.update_amount(e.id, "₹99.99").amount == 9999
    assert ledger.get(e.id).description == "Tea"


def test_update_amount_writes_exactly_one_audit_entry():
    ledger, e = make()
    before = len(ledger.audit)
    ledger.update_amount(e.id, "20")
    assert len(ledger.audit) == before + 1
    assert ledger.audit.last().action == "update_amount"


def test_update_amount_errors():
    ledger, e = make()
    with pytest.raises(InvalidAmount):
        ledger.update_amount(e.id, "0")
    with pytest.raises(InvalidAmount):
        ledger.update_amount(e.id, "-5")
    with pytest.raises(ExpenseNotFound):
        ledger.update_amount(999, "5")
    assert ledger.get(e.id).amount == 1000
