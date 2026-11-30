"""Date helpers."""
import calendar
import re
from datetime import date

from .errors import InvalidDate

_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DMY_RE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")


def parse_date(value: str | date) -> date:
    """Parse a date given as a date object, "YYYY-MM-DD" or "DD/MM/YYYY"."""
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise InvalidDate(f"not a date: {value!r}")
    text = value.strip()
    try:
        if _ISO_RE.match(text):
            return date.fromisoformat(text)
        match = _DMY_RE.match(text)
        if match:
            day, month, year = (int(g) for g in match.groups())
            return date(year, month, day)
    except ValueError as exc:
        raise InvalidDate(f"not a valid date: {value!r}") from exc
    raise InvalidDate(f"not a valid date: {value!r}")


def month_key(d: date) -> str:
    """Return the "YYYY-MM" key for a date."""
    return f"{d.year:04d}-{d.month:02d}"


def days_in_month(year: int, month: int) -> int:
    """Number of days in the given month."""
    return calendar.monthrange(year, month)[1]
