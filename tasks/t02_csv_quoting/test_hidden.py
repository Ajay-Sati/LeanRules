from ledgerlite import csvio
from ledgerlite.ledger import Ledger


def round_trip(description):
    ledger = Ledger()
    ledger.add_expense("2026-03-02", "1,250.50", "food", description, ["party", "friends"])
    again = csvio.from_csv(csvio.to_csv(ledger.all()))
    assert len(again) == 1
    return again.get(1)


def test_description_with_comma_round_trips():
    e = round_trip("Dinner, drinks and dessert")
    assert e.description == "Dinner, drinks and dessert"
    assert e.amount == 125050
    assert e.tags == ("party", "friends")


def test_description_with_quotes_round_trips():
    e = round_trip('"Quoted" lunch, with a comma')
    assert e.description == '"Quoted" lunch, with a comma'
    assert e.amount == 125050
