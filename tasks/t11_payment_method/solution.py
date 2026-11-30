EDITS = [
    ("ledgerlite/models.py",
     "    tags: tuple[str, ...] = field(default_factory=tuple)\n",
     '    tags: tuple[str, ...] = field(default_factory=tuple)\n    payment_method: str = "cash"\n'),
    ("ledgerlite/models.py",
     '            "tags": list(self.tags),\n',
     '            "tags": list(self.tags),\n            "payment_method": self.payment_method,\n'),
    ("ledgerlite/models.py",
     '            tags=tuple(data.get("tags", ())),\n',
     '            tags=tuple(data.get("tags", ())),\n'
     '            payment_method=data.get("payment_method", "cash"),\n'),
    ("ledgerlite/ledger.py",
     '                    tags: Iterable[str] = ()) -> Expense:\n',
     '                    tags: Iterable[str] = (), payment_method: str = "cash") -> Expense:\n'),
    ("ledgerlite/ledger.py",
     "            tags=tuple(t.strip().lower() for t in tags if t.strip()),\n",
     "            tags=tuple(t.strip().lower() for t in tags if t.strip()),\n"
     "            payment_method=payment_method.strip().lower(),\n"),
    ("ledgerlite/storage.py",
     "SCHEMA_VERSION = 2\n",
     "SCHEMA_VERSION = 3\n"),
    ("ledgerlite/storage.py",
     "# MIGRATIONS[n]",
     '''def _migrate_2_to_3(data: dict) -> dict:
    """Version 3 adds payment_method; older expenses were paid in cash."""
    for item in data["expenses"]:
        item.setdefault("payment_method", "cash")
    data["schema_version"] = 3
    return data


# MIGRATIONS[n]'''),
    ("ledgerlite/storage.py",
     "    1: _migrate_1_to_2,\n",
     "    1: _migrate_1_to_2,\n    2: _migrate_2_to_3,\n"),
]
