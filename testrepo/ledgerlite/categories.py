"""Expense categories and their aliases."""
from .errors import UnknownCategory

CATEGORIES = (
    "food", "transport", "housing", "utilities", "health",
    "entertainment", "shopping", "travel", "education", "other",
)

ALIASES = {
    "food & dining": "food",
    "groceries": "food",
    "restaurants": "food",
    "cab": "transport",
    "fuel": "transport",
    "metro": "transport",
    "rent": "housing",
    "electricity": "utilities",
    "internet": "utilities",
    "medical": "health",
    "movies": "entertainment",
    "flights": "travel",
    "hotel": "travel",
    "courses": "education",
    "misc": "other",
}


def normalize(name: str) -> str:
    """Return the canonical category for a user-supplied name."""
    key = " ".join(name.strip().lower().split())
    key = ALIASES.get(key, key)
    if key not in CATEGORIES:
        raise UnknownCategory(f"unknown category: {name!r}")
    return key
