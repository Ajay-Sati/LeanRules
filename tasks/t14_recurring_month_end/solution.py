EDITS = [
    ("ledgerlite/recurring.py",
     "from .errors import LedgerError\n",
     "from .dates import days_in_month\nfrom .errors import LedgerError\n"),
    ("ledgerlite/recurring.py",
     "        return start.replace(year=year, month=month)\n",
     "        day = min(start.day, days_in_month(year, month))\n"
     "        return date(year, month, day)\n"),
]
