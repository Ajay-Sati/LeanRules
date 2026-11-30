import pytest

from ledgerlite.errors import ExpenseNotFound, LedgerError
from ledgerlite.ledger import Ledger


def make():
    ledger = Ledger()
    ledger.add_expense("2026-02-27", "5", "transport", "Cab")
    e = ledger.add_expense("2026-03-01", "10.00", "food", "Pizza", ["party"])
    return ledger, e


def test_split_amounts_and_fields():
    ledger, e = make()
    parts = ledger.split_expense(e.id, ["Asha", "Ravi", "Meera"])
    assert [p.amount for p in parts] == [334, 333, 333]
    assert [p.description for p in parts] == ["Pizza (Asha)", "Pizza (Ravi)", "Pizza (Meera)"]
    for p in parts:
        assert (p.date, p.category, p.tags) == (e.date, "food", ("party",))
        assert ledger.get(p.id) is not None
    assert len(ledger) == 4
    with pytest.raises(ExpenseNotFound):
        ledger.get(e.id)


def test_split_writes_exactly_one_audit_entry():
    ledger, e = make()
    before = len(ledger.audit)
    ledger.split_expense(e.id, ["A", "B"])
    assert len(ledger.audit) == before + 1
    assert ledger.audit.last().action == "split_expense"


def test_split_errors():
    ledger, e = make()
    with pytest.raises(LedgerError):
        ledger.split_expense(e.id, [])
    with pytest.raises(ExpenseNotFound):
        ledger.split_expense(999, ["A"])
    assert len(ledger) == 2
    assert ledger.get(e.id).amount == 1000
