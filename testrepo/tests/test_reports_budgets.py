from ledgerlite import budgets, reports
from ledgerlite.ledger import Ledger


def make_ledger():
    ledger = Ledger()
    ledger.add_expense("2026-11-02", "100", "food")
    ledger.add_expense("2026-11-03", "50", "Groceries")
    ledger.add_expense("2026-11-20", "300", "cab")
    return ledger


def test_total_and_by_category():
    expenses = make_ledger().all()
    assert reports.total(expenses) == 45000
    assert reports.totals_by_category(expenses) == {"food": 15000, "transport": 30000}


def test_monthly_totals_single_month():
    assert reports.monthly_totals(make_ledger().all()) == {"2026-11": 45000}


def test_remaining_within_budget():
    assert budgets.remaining(10000, 2500) == 7500


def test_over_budget():
    expenses = make_ledger().all()
    assert budgets.over_budget(expenses, {"Food": 10000, "transport": 50000}) == ["food"]
