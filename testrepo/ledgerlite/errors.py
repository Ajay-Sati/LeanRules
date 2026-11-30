"""Exception classes. Every error raised by ledgerlite is a LedgerError."""


class LedgerError(Exception):
    """Base class for all ledgerlite errors."""


class ExpenseNotFound(LedgerError):
    """No expense with the given id."""


class InvalidAmount(LedgerError):
    """An amount could not be parsed or is not allowed."""


class InvalidDate(LedgerError):
    """A date could not be parsed."""


class UnknownCategory(LedgerError):
    """A category name is not in categories.CATEGORIES (after alias lookup)."""


class StorageError(LedgerError):
    """A saved ledger file could not be read."""
