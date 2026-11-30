from ledgerlite import budgets


def test_remaining_is_zero_when_over_budget():
    assert budgets.remaining(10000, 12500) == 0
    assert budgets.remaining(1, 2) == 0
    assert budgets.remaining(500, 500) == 0
    assert budgets.remaining(500, 200) == 300
