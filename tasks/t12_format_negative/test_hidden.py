from ledgerlite.money import format_cents


def test_format_negative_amounts():
    assert format_cents(-50) == "-0.50"
    assert format_cents(-123450) == "-1,234.50"
    assert format_cents(-5) == "-0.05"
    assert format_cents(-100000000) == "-1,000,000.00"


def test_format_positive_amounts_unchanged_and_negative_sign():
    assert format_cents(-1) == "-0.01"
    assert format_cents(123450) == "1,234.50"
    assert format_cents(0) == "0.00"
