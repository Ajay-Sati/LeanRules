EDITS = [
    ("ledgerlite/csvio.py",
     '''    lines = [",".join(HEADER)]
    for e in expenses:
        row = [e.date.isoformat(), plain(e.amount), e.category, e.description, ";".join(e.tags)]
        lines.append(",".join(row))
    return "\\n".join(lines) + "\\n"
''',
     '''    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\\n")
    writer.writerow(HEADER)
    for e in expenses:
        writer.writerow([e.date.isoformat(), plain(e.amount), e.category, e.description,
                         ";".join(e.tags)])
    return out.getvalue()
'''),
]
