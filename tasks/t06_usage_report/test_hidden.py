from ledgerlite import budgets
from ledgerlite.ledger import Ledger


def make():
    ledger = Ledger()
    ledger.add_expense("2026-03-01", "50", "food")
    ledger.add_expense("2026-03-02", "25", "Groceries")
    ledger.add_expense("2026-03-03", "1", "cab")
    return ledger


def test_usage_report_values():
    limits = {"Food & Dining": 10000, "transport": 300, "health": 5000}
    report = budgets.usage_report(make().all(), limits)
    assert report == [
        {"category": "food", "spent": 7500, "limit": 10000, "used": 7500},
        {"category": "health", "spent": 0, "limit": 5000, "used": 0},
        {"category": "transport", "spent": 100, "limit": 300, "used": 3333},
    ]


def test_usage_report_over_budget_and_rounding():
    ledger = make()
    report = budgets.usage_report(ledger.all(), {"food": 5000, "transport": 150})
    assert [r["used"] for r in report] == [15000, 6667]
    assert all(type(r["used"]) is int for r in report)
