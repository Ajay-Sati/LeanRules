"""Money helpers. Amounts are integer cents (paise)."""
import re

from .errors import InvalidAmount

_AMOUNT_RE = re.compile(r"^(-)?(\d+)(?:\.(\d{1,2}))?$")


def to_cents(value: str | int) -> int:
    """Parse an amount given in rupees into integer cents.

    Accepts strings such as "12.50", "1,250", "₹99.99" and whole-rupee ints.
    """
    if isinstance(value, bool):
        raise InvalidAmount(f"not a valid amount: {value!r}")
    if isinstance(value, int):
        return value * 100
    if not isinstance(value, str):
        raise InvalidAmount(f"unsupported amount type: {type(value).__name__}")
    text = value.strip().replace(",", "").replace("₹", "").strip()
    match = _AMOUNT_RE.match(text)
    if not match:
        raise InvalidAmount(f"not a valid amount: {value!r}")
    sign, whole, frac = match.groups()
    cents = int(whole) * 100 + int((frac or "0").ljust(2, "0"))
    return -cents if sign else cents


def require_positive(cents: int) -> int:
    """Return cents unchanged, or raise InvalidAmount if it is zero or negative."""
    if cents <= 0:
        raise InvalidAmount(f"amount must be positive, got {cents} cents")
    return cents


def format_cents(cents: int) -> str:
    """Format integer cents for display, e.g. 123450 -> "1,234.50"."""
    rupees, paise = divmod(cents, 100)
    return f"{rupees:,}.{paise:02d}"


def plain(cents: int) -> str:
    """Format integer cents without thousands separators, e.g. 123450 -> "1234.50"."""
    sign = "-" if cents < 0 else ""
    rupees, paise = divmod(abs(cents), 100)
    return f"{sign}{rupees}.{paise:02d}"


def allocate(total: int, parts: int | list[int]) -> list[int]:
    """Split `total` cents into parts that always add up to `total`.

    `parts` is either a number of equal shares or a list of integer weights.
    Leftover cents are given one by one to the earliest parts.
    """
    weights = [1] * parts if isinstance(parts, int) else list(parts)
    if not weights or any(w < 0 for w in weights) or sum(weights) == 0:
        raise InvalidAmount(f"cannot allocate into {parts!r}")
    weight_sum = sum(weights)
    shares = [total * w // weight_sum for w in weights]
    leftover = total - sum(shares)
    for i in range(leftover):
        shares[i % len(shares)] += 1
    return shares


def ratio_bp(part: int, whole: int) -> int:
    """Return part/whole in integer basis points (1% = 100), rounded half up."""
    if whole <= 0:
        raise InvalidAmount(f"whole must be positive, got {whole}")
    return (part * 10000 + whole // 2) // whole
