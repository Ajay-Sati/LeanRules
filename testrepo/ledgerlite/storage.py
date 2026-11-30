"""Save and load a Ledger as a JSON file."""
import json
from pathlib import Path

from .errors import StorageError
from .ledger import Ledger
from .models import Expense
from .money import to_cents

SCHEMA_VERSION = 2


def _migrate_1_to_2(data: dict) -> dict:
    """Version 1 stored amounts as rupee strings ("12.50"); version 2 stores integer cents."""
    for item in data["expenses"]:
        item["amount"] = to_cents(item["amount"])
    data["schema_version"] = 2
    return data


# MIGRATIONS[n] upgrades a version-n file to version n + 1.
MIGRATIONS = {
    1: _migrate_1_to_2,
}


def save(ledger: Ledger, path: str | Path) -> None:
    data = {
        "schema_version": SCHEMA_VERSION,
        "expenses": [e.to_dict() for e in ledger.all()],
    }
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def load(path: str | Path) -> Ledger:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise StorageError(f"cannot read ledger file {path}: {exc}") from exc
    version = data.get("schema_version", 1)
    if version > SCHEMA_VERSION:
        raise StorageError(f"file version {version} is newer than supported {SCHEMA_VERSION}")
    while version < SCHEMA_VERSION:
        data = MIGRATIONS[version](data)
        version += 1
    return Ledger(Expense.from_dict(item) for item in data["expenses"])
