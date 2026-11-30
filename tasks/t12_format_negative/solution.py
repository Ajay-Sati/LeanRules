EDITS = [
    ("ledgerlite/money.py",
     '''    rupees, paise = divmod(cents, 100)
    return f"{rupees:,}.{paise:02d}"
''',
     '''    sign = "-" if cents < 0 else ""
    rupees, paise = divmod(abs(cents), 100)
    return f"{sign}{rupees:,}.{paise:02d}"
'''),
]
