import pytest

from ledgerlite.errors import InvalidAmount
from ledgerlite.money import allocate, format_cents, plain, ratio_bp, require_positive, to_cents


@pytest.mark.parametrize("text,cents", [
    ("12.50", 1250), ("12.5", 1250), ("1,250", 125000), ("₹99.99", 9999), (" 7 ", 700), (3, 300),
])
def test_to_cents(text, cents):
    assert to_cents(text) == cents


@pytest.mark.parametrize("bad", ["abc", "1.234", "", True])
def test_to_cents_rejects_bad_input(bad):
    with pytest.raises(InvalidAmount):
        to_cents(bad)


def test_require_positive():
    assert require_positive(5) == 5
    with pytest.raises(InvalidAmount):
        require_positive(0)


def test_format_cents_positive():
    assert format_cents(123450) == "1,234.50"
    assert format_cents(5) == "0.05"


def test_plain():
    assert plain(123450) == "1234.50"
    assert plain(-5) == "-0.05"


def test_allocate_equal_and_weighted():
    assert allocate(1000, 3) == [334, 333, 333]
    assert allocate(100, [1, 1, 2]) == [25, 25, 50]
    assert sum(allocate(1001, [3, 7])) == 1001


def test_ratio_bp():
    assert ratio_bp(1, 4) == 2500
    assert ratio_bp(2, 3) == 6667
