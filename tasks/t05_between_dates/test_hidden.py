import pytest

from ledgerlite.errors import LedgerError
from ledgerlite.ledger import Ledger


def make():
    ledger = Ledger()
    for d in ["2026-02-28", "2026-03-01", "2026-03-15", "2026-03-31", "2026-04-01"]:
        ledger.add_expense(d, "10", "food")
    return ledger


def test_between_iso_dates_inclusive():
    ledger = make()
    before = len(ledger.audit)
    assert [e.id for e in ledger.between("2026-03-01", "2026-03-31")] == [2, 3, 4]
    assert len(ledger.audit) == before


def test_between_accepts_indian_date_format():
    ledger = make()
    assert [e.id for e in ledger.between("01/03/2026", "31/03/2026")] == [2, 3, 4]
    assert [e.id for e in ledger.between("1/3/2026", "2026-03-15")] == [2, 3]


def test_between_invalid_date_raises_ledger_error():
    ledger = make()
    with pytest.raises(LedgerError):
        ledger.between("2026-13-01", "2026-03-31")
    with pytest.raises(LedgerError):
        ledger.between("yesterday", "2026-03-31")
