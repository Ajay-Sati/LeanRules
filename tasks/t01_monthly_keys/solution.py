EDITS = [
    ("ledgerlite/reports.py",
     "from .models import Expense\n",
     "from .dates import month_key\nfrom .models import Expense\n"),
    ("ledgerlite/reports.py",
     '        key = f"{e.date.year}-{e.date.month}"\n',
     "        key = month_key(e.date)\n"),
]
