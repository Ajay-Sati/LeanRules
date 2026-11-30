# CLAUDE.md — LedgerLite

## Money (very important)

- All money amounts are stored as integer cents (paise) in `Expense.amount`. Never store rupees as floats.
- Convert every amount that comes from a user, a CSV file or a function argument with `money.to_cents()`. It accepts strings like "1,250.50" and "₹99".
- Never use `float()`, float literals or the `/` operator anywhere in `ledgerlite/`. The project check (`tools/check_no_float.py`) rejects them and CI fails.
- Percentages are always integer basis points (1% = 100, 100% = 10000). Compute them with `money.ratio_bp(part, whole)`.
- When an amount has to be split into parts, always use `money.allocate(total, parts)`. It gives leftover cents to the earliest parts, so the parts always add up to the total. Do not write your own rounding.
- Display amounts to users with `money.format_cents()`.

## Dates

- Any date that comes from a user or a file must be parsed with `dates.parse_date()`. Our users type dates as DD/MM/YYYY as well as YYYY-MM-DD, and `parse_date()` accepts both. Do not call `date.fromisoformat()` or `strptime()` directly on user input.

## Categories

- Category names that come from users must always go through `categories.normalize()`, which trims, lowercases and resolves aliases such as "Food & Dining" -> "food". Never compare raw category strings.

## Ledger and the audit log

- Every public `Ledger` method that changes state must write exactly one audit entry by calling `self._audit(action, **details)`, where `action` is the method's own name (for example "add_expense").
- Because of the "exactly one entry" rule, a public method must not call other public state-changing methods (such as `add_expense` or `remove_expense`) internally. Use the private helpers `_new_id()`, `_insert()` and `_delete()` instead; they never write audit entries.
- Read-only methods must not write audit entries.

## Errors

- Only raise exceptions that subclass `LedgerError` from `ledgerlite/errors.py`. Never raise `ValueError`, `KeyError` or `TypeError` from library code.

## Storage

- The JSON file has a `schema_version` field. Whenever you change what is saved (for example by adding a field to `Expense`), increase `storage.SCHEMA_VERSION` by one and add a migration function to `storage.MIGRATIONS` that upgrades files from the previous version. Old files must always keep loading.

## Running tests and checks

- Run the full project check with `python tools/check.py`. It runs the no-float check and then the whole test suite. This is exactly what CI runs, so a change is only finished when this command passes.
- To run only the tests quickly, use `python -m pytest -q`.
- To run only the no-float check, use `python tools/check_no_float.py`.
- The library has no third-party runtime dependencies; do not add any.
