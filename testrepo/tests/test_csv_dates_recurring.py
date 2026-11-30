from datetime import date

import pytest

from ledgerlite import csvio
from ledgerlite.categories import normalize
from ledgerlite.dates import days_in_month, month_key, parse_date
from ledgerlite.errors import InvalidDate, UnknownCategory
from ledgerlite.ledger import Ledger
from ledgerlite.recurring import next_occurrence, occurrences


def test_csv_round_trip_simple():
    ledger = Ledger()
    ledger.add_expense("2026-03-02", "250.50", "food", "Veg", ["weekly", "home"])
    text = csvio.to_csv(ledger.all())
    again = csvio.from_csv(text)
    e = again.get(1)
    assert (e.amount, e.category, e.description, e.tags) == (25050, "food", "Veg", ("weekly", "home"))


def test_parse_date_formats():
    assert parse_date("2026-03-01") == date(2026, 3, 1)
    assert parse_date("1/3/2026") == date(2026, 3, 1)
    with pytest.raises(InvalidDate):
        parse_date("31/02/2026")


def test_month_helpers():
    assert month_key(date(2026, 3, 9)) == "2026-03"
    assert days_in_month(2024, 2) == 29


def test_normalize():
    assert normalize("  Food & Dining ") == "food"
    with pytest.raises(UnknownCategory):
        normalize("yachts")


def test_recurring_simple():
    assert next_occurrence(date(2026, 11, 15), 3) == date(2027, 2, 15)
    assert occurrences(date(2026, 1, 5), 2, "weekly") == [date(2026, 1, 5), date(2026, 1, 12)]
