from ledgerlite import csvio


def test_import_text_with_byte_order_mark():
    text = "﻿date,amount,category,description,tags\n2026-03-01,10.00,food,Tea,\n"
    ledger = csvio.from_csv(text)
    assert len(ledger) == 1
    assert ledger.get(1).amount == 1000
    assert ledger.get(1).description == "Tea"


def test_import_skips_rows_that_are_only_commas():
    text = ("date,amount,category,description,tags\n"
            "2026-03-01,10.00,food,Tea,\n"
            ",,,,\n"
            "2026-03-02,5,food,Coffee,morning\n"
            ",,,,\n")
    ledger = csvio.from_csv(text)
    assert [e.description for e in ledger.all()] == ["Tea", "Coffee"]
    assert ledger.all()[1].tags == ("morning",)
