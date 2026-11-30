from ledgerlite import reports
from ledgerlite.ledger import Ledger


def test_monthly_keys_zero_padded_and_chronological():
    ledger = Ledger()
    ledger.add_expense("2026-03-05", "100", "food")
    ledger.add_expense("2026-10-01", "200", "food")
    ledger.add_expense("2026-03-20", "50", "food")
    ledger.add_expense("2025-12-31", "10", "food")
    result = reports.monthly_totals(ledger.all())
    assert list(result.items()) == [("2025-12", 1000), ("2026-03", 15000), ("2026-10", 20000)]


def test_monthly_key_for_january():
    ledger = Ledger()
    ledger.add_expense("2026-01-09", "1", "food")
    assert reports.monthly_totals(ledger.all()) == {"2026-01": 100}
