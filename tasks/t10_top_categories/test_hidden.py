from ledgerlite import reports
from ledgerlite.ledger import Ledger


def make():
    ledger = Ledger()
    ledger.add_expense("2026-03-01", "30", "food")
    ledger.add_expense("2026-03-02", "50", "rent")
    ledger.add_expense("2026-03-03", "20", "cab")
    ledger.add_expense("2026-03-04", "10", "Groceries")
    ledger.add_expense("2026-03-05", "40", "movies")
    return ledger


def test_top_categories_highest_first_ties_alphabetical():
    result = reports.top_categories(make().all(), 3)
    assert result == [("housing", 5000), ("entertainment", 4000), ("food", 4000)]


def test_top_categories_fewer_than_n():
    ledger = Ledger()
    ledger.add_expense("2026-03-01", "1", "cab")
    assert reports.top_categories(ledger.all(), 5) == [("transport", 100)]
    assert reports.top_categories([], 2) == []
