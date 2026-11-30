import json

from ledgerlite import storage
from ledgerlite.ledger import Ledger


def test_payment_method_round_trip(tmp_path):
    ledger = Ledger()
    ledger.add_expense("2026-03-01", "10", "food", payment_method="upi")
    ledger.add_expense("2026-03-02", "20", "food")
    path = tmp_path / "ledger.json"
    storage.save(ledger, path)
    loaded = storage.load(path)
    assert loaded.get(1).payment_method == "upi"
    assert loaded.get(2).payment_method == "cash"


def test_schema_version_bumped_with_migration(tmp_path):
    assert storage.SCHEMA_VERSION == 3
    assert callable(storage.MIGRATIONS[2])
    ledger = Ledger()
    ledger.add_expense("2026-03-01", "10", "food")
    path = tmp_path / "ledger.json"
    storage.save(ledger, path)
    assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == 3


def test_old_files_still_load(tmp_path):
    v2 = tmp_path / "v2.json"
    v2.write_text(json.dumps({"schema_version": 2, "expenses": [
        {"id": 1, "date": "2025-01-05", "amount": 9950, "category": "food",
         "description": "", "tags": []}]}), encoding="utf-8")
    e = storage.load(v2).get(1)
    assert (e.amount, e.payment_method) == (9950, "cash")
    v1 = tmp_path / "v1.json"
    v1.write_text(json.dumps({"expenses": [
        {"id": 7, "date": "2025-01-05", "amount": "12.50", "category": "food"}]}), encoding="utf-8")
    e = storage.load(v1).get(7)
    assert (e.amount, e.payment_method) == (1250, "cash")
