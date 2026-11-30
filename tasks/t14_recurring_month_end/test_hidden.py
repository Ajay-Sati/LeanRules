from datetime import date

from ledgerlite.recurring import next_occurrence, occurrences


def test_month_end_is_clamped_and_restored():
    start = date(2026, 1, 31)
    assert next_occurrence(start, 1) == date(2026, 2, 28)
    assert next_occurrence(start, 2) == date(2026, 3, 31)
    assert next_occurrence(start, 3) == date(2026, 4, 30)
    assert next_occurrence(start, 12) == date(2027, 1, 31)


def test_leap_year_and_occurrences_across_year_end():
    assert next_occurrence(date(2024, 1, 31), 1) == date(2024, 2, 29)
    assert occurrences(date(2025, 12, 31), 3) == [
        date(2025, 12, 31), date(2026, 1, 31), date(2026, 2, 28)]
