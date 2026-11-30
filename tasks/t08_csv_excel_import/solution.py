EDITS = [
    ("ledgerlite/csvio.py",
     '''    reader = csv.DictReader(io.StringIO(text))
    for row in reader:
''',
     '''    reader = csv.DictReader(io.StringIO(text.removeprefix("\\ufeff")))
    for row in reader:
        if not any((value or "").strip() for value in row.values() if isinstance(value, str)):
            continue
'''),
]
