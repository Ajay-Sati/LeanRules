# CLAUDE.md — LedgerLite

This file gives guidance to AI coding agents working in this repository. Please read it fully before starting any task.

## About the project

LedgerLite is a small, dependency-free personal expense tracker library written in Python. It was started in 2023 by a group of students as a teaching project and slowly grew into the expense backend for several hobby apps. The library lets you record expenses, group them into categories, set budgets, import and export CSV files, and produce simple reports. It has no web interface and no database; everything is kept in memory and saved to a JSON file. Our long-term vision is to become the go-to offline-first expense engine for students who want to understand where their money goes. More than a dozen people have contributed so far. The codebase has been refactored twice: once in 2024 to move from float rupees to integer cents, and once in 2025 to add the audit log.

## Architecture overview

The code lives in the `ledgerlite/` package and is organised into small modules.

- `models.py` defines the `Expense` dataclass.
- `ledger.py` holds the `Ledger` class, which is the main entry point of the library.
- `money.py` contains helpers for parsing and formatting money.
- `dates.py` contains date helpers.
- `categories.py` has the list of categories and their aliases.
- `storage.py` saves and loads ledgers as JSON files.
- `reports.py` builds totals and monthly summaries.
- `budgets.py` compares spending against limits.
- `csvio.py` imports and exports CSV files.
- `recurring.py` computes the dates of recurring expenses.
- `audit.py` stores the audit log.
- `errors.py` defines the exception classes.

Data flows from user input into the `Ledger`, which stores `Expense` objects in a dictionary keyed by id. Reports and budgets read from the ledger but never change it. Storage turns the ledger into JSON and back again. The tests live next to the package in the `tests/` folder and mirror the module structure.

## Roadmap

- Multi-currency support is planned for 2027.
- A small web dashboard may be added later.
- We would like to add reminders for recurring expenses.
- Bank statement import (PDF) is being discussed.

## Coding style

- The project uses Python 3.12.
- Use type hints on all public functions.
- Use snake_case for functions and variables and PascalCase for classes.
- Write a docstring for every public function.
- Keep functions short and readable.
- Put all imports at the top of the file.
- Use f-strings for string formatting.
- The `Expense` model is a dataclass.
- Use relative imports inside the `ledgerlite` package.
- Tests are written with pytest and live in the `tests/` folder.

## Money (very important)

- All money amounts are stored as integer cents (paise) in `Expense.amount`. Never store rupees as floats.
- Convert every amount that comes from a user, a CSV file or a function argument with `money.to_cents()`. It accepts strings like "1,250.50" and "₹99".
- Never use `float()`, float literals or the `/` operator anywhere in `ledgerlite/`. The project check (`tools/check_no_float.py`) rejects them and CI fails.
- Percentages are always integer basis points (1% = 100, 100% = 10000). Compute them with `money.ratio_bp(part, whole)`.
- When an amount has to be split into parts, always use `money.allocate(total, parts)`. It gives leftover cents to the earliest parts, so the parts always add up to the total. Do not write your own rounding.
- Display amounts to users with `money.format_cents()`.

## Dates

- Inside the library, dates are always `datetime.date` objects.
- Any date that comes from a user or a file must be parsed with `dates.parse_date()`. Our users type dates as DD/MM/YYYY as well as YYYY-MM-DD, and `parse_date()` accepts both. Do not call `date.fromisoformat()` or `strptime()` directly on user input.
- Dates are stored in JSON as ISO strings.

## Categories

- Category names that come from users must always go through `categories.normalize()`, which trims, lowercases and resolves aliases such as "Food & Dining" -> "food". Never compare raw category strings.
- The list of valid categories is in `categories.CATEGORIES`.

## Ledger and the audit log

- Every public `Ledger` method that changes state must write exactly one audit entry by calling `self._audit(action, **details)`, where `action` is the method's own name (for example "add_expense").
- Because of the "exactly one entry" rule, a public method must not call other public state-changing methods (such as `add_expense` or `remove_expense`) internally. Use the private helpers `_new_id()`, `_insert()` and `_delete()` instead; they never write audit entries.
- Read-only methods must not write audit entries.

## Errors

- Only raise exceptions that subclass `LedgerError` from `ledgerlite/errors.py`. Never raise `ValueError`, `KeyError` or `TypeError` from library code.
- If you need a new kind of error, add a new subclass of `LedgerError` to `errors.py`.
- An unknown expense id raises `ExpenseNotFound`.

## Storage

- The JSON file has a `schema_version` field. Whenever you change what is saved (for example by adding a field to `Expense`), increase `storage.SCHEMA_VERSION` by one and add a migration function to `storage.MIGRATIONS` that upgrades files from the previous version. Old files must always keep loading.
- Storage uses the standard `json` module.

## Running tests and checks

- Run the full project check with `python tools/check.py`. It runs the no-float check and then the whole test suite. This is exactly what CI runs, so a change is only finished when this command passes.
- To run only the tests quickly, use `python -m pytest -q`.
- To run only the no-float check, use `python tools/check_no_float.py`.
- The library has no third-party runtime dependencies; do not add any.

## Testing philosophy

We believe that good tests are the best documentation. Every module has its own test file, and we try to keep the suite fast so that it can be run after every change. Tests should be small, focused and independent of each other. We prefer plain asserts over complex helper frameworks.

## Git workflow

- Write commit messages in the imperative mood, for example "Add budget report".
- Keep pull requests small and focused on one change.
- The main branch is called `main`.

## Reminders

- Remember: money is always integer cents, never floats.
- Every state-changing ledger method must be audited.
- Always run the tests before you finish.
- Write your tests with pytest.
- Use type hints everywhere.
- Category names must be normalized before you use them.

## Contributors

Thanks to everyone who has helped build LedgerLite over the years. If you are a new contributor, welcome! Please be kind in code reviews and ask questions early.
