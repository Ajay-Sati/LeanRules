import json

import pytest

from ledgerlite import storage
from ledgerlite.errors import StorageError
from ledgerlite.ledger import Ledger


def test_round_trip(tmp_path):
    ledger = Ledger()
    ledger.add_expense("2026-03-02", "250.00", "food", "Veg", ["weekly"])
    path = tmp_path / "ledger.json"
    storage.save(ledger, path)
    loaded = storage.load(path)
    assert [e.to_dict() for e in loaded.all()] == [e.to_dict() for e in ledger.all()]
    assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == storage.SCHEMA_VERSION


def test_load_version_1_file(tmp_path):
    path = tmp_path / "old.json"
    path.write_text(json.dumps({"expenses": [
        {"id": 1, "date": "2025-01-05", "amount": "99.50", "category": "food"}]}), encoding="utf-8")
    loaded = storage.load(path)
    assert loaded.get(1).amount == 9950


def test_bad_file(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("not json", encoding="utf-8")
    with pytest.raises(StorageError):
        storage.load(path)
