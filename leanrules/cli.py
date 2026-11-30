"""Command-line interface.

    leanrules analyze <file> [--repo DIR]      split + label rules  -> artifacts/labels.json
    leanrules trim <file>                      trimmed + ablation files -> artifacts/contexts/
    leanrules eval --conditions full,trimmed,none [--tasks t01,...] [--repeats N] [--workers N]
    leanrules report                           -> reports/report.md and reports/results.csv
    leanrules budget                           show what the ledger has spent so far
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import ROOT, load_config

ARTIFACTS = ROOT / "artifacts"
LABELS_FILE = ARTIFACTS / "labels.json"
CONTEXTS_DIR = ARTIFACTS / "contexts"


def _utf8_console() -> None:
    # Windows consoles default to cp1252, which cannot print characters such as "—" or "₹".
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def cmd_analyze(args) -> int:
    from .gemini import GeminiClient
    from .labeller import label_rules
    from .repo_view import build_repo_view
    from .splitter import parse

    cfg = load_config()
    source = Path(args.file)
    doc = parse(source.read_text(encoding="utf-8"))
    repo = Path(args.repo) if args.repo else source.parent
    gemini = GeminiClient(cfg)
    labels, usages = label_rules(doc.rules, build_repo_view(repo), gemini,
                                 thinking_level=cfg["model"]["labeller_thinking_level"])
    rows = []
    for r in doc.rules:
        lab = labels[r.id]
        rows.append({**r.to_dict(), "label": lab.label.value, "reason": lab.reason,
                     "duplicate_of": lab.duplicate_of})
    ARTIFACTS.mkdir(exist_ok=True)
    out = Path(args.out) if args.out else LABELS_FILE
    out.write_text(json.dumps({"source": str(source.name), "model": gemini.model,
                               "usage": [u.to_dict() for u in usages], "rules": rows},
                              indent=2, ensure_ascii=False), encoding="utf-8")
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["label"]] = counts.get(row["label"], 0) + 1
        dup = f" (dup of {row['duplicate_of']})" if row["duplicate_of"] else ""
        print(f"{row['id']} {row['label']:22s}{dup} | {row['text'][:70]}")
    print("\nlabel counts:", counts)
    print("labeller calls:", len(usages), "| tokens:", sum(u.total_tokens for u in usages))
    print(f"saved {out}")
    return 0


def cmd_trim(args) -> int:
    from .labeller import Label, RuleLabel
    from .splitter import parse
    from .trimmer import build_contexts

    source = Path(args.file)
    doc = parse(source.read_text(encoding="utf-8"))
    data = json.loads(Path(args.labels).read_text(encoding="utf-8"))
    by_id = {row["id"]: row for row in data["rules"]}
    if set(by_id) != {r.id for r in doc.rules}:
        print("labels.json does not match this file (rule ids differ). Run `leanrules analyze` again.")
        return 1
    labels = {rid: RuleLabel(rule_id=rid, label=Label(row["label"]), reason=row["reason"],
                             duplicate_of=row["duplicate_of"]) for rid, row in by_id.items()}
    contexts = build_contexts(doc, labels)
    CONTEXTS_DIR.mkdir(parents=True, exist_ok=True)
    for name, text in contexts.items():
        # newline="\n": on Windows write_text would otherwise turn every \n into \r\n.
        (CONTEXTS_DIR / f"{name}.md").write_text(text, encoding="utf-8", newline="\n")
        print(f"{name:18s} {len(text.splitlines()):4d} lines {len(text):6d} chars")
    trimmed_out = Path(args.out) if args.out else ARTIFACTS / "CLAUDE.trimmed.md"
    trimmed_out.write_text(contexts["trimmed"], encoding="utf-8", newline="\n")
    print(f"trimmed file: {trimmed_out}")
    return 0


def cmd_eval(args) -> int:
    from .harness import run_eval
    conditions = [c.strip() for c in args.conditions.split(",") if c.strip()]
    tasks = [t.strip() for t in args.tasks.split(",")] if args.tasks else None
    return run_eval(conditions, task_ids=tasks, repeats=args.repeats, workers=args.workers,
                    results_file=args.results)


def cmd_verify(args) -> int:
    from .harness import verify_references_in_docker
    tasks = [t.strip() for t in args.tasks.split(",")] if args.tasks else None
    return verify_references_in_docker(tasks)


def cmd_report(args) -> int:
    from .report import write_report
    return write_report(results_file=args.results)


def cmd_budget(args) -> int:
    from .gemini import GeminiClient
    gc = GeminiClient()
    print(json.dumps(gc.guard.summary(), indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    _utf8_console()
    p = argparse.ArgumentParser(prog="leanrules", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("analyze", help="split and label the rules of an instruction file")
    a.add_argument("file")
    a.add_argument("--repo", help="repository folder (default: the file's folder)")
    a.add_argument("--out", help=f"output JSON (default {LABELS_FILE.relative_to(ROOT)})")
    a.set_defaults(func=cmd_analyze)

    t = sub.add_parser("trim", help="write the trimmed file and the ablation files")
    t.add_argument("file")
    t.add_argument("--labels", default=str(LABELS_FILE))
    t.add_argument("--out", help="where to write the trimmed file")
    t.set_defaults(func=cmd_trim)

    e = sub.add_parser("eval", help="run the coding agent on the tasks")
    e.add_argument("--conditions", default="full,trimmed,none")
    e.add_argument("--tasks", help="comma-separated task ids (default: all)")
    e.add_argument("--repeats", type=int, default=None)
    e.add_argument("--workers", type=int, default=1)
    e.add_argument("--results", default=None, help="results JSONL (default from config.yaml)")
    e.set_defaults(func=cmd_eval)

    v = sub.add_parser("verify", help="no-LLM check: hidden tests fail on original, pass on reference (Docker)")
    v.add_argument("--tasks", help="comma-separated task ids (default: all)")
    v.set_defaults(func=cmd_verify)

    r = sub.add_parser("report", help="build reports/report.md and reports/results.csv")
    r.add_argument("--results", default=None)
    r.set_defaults(func=cmd_report)

    b = sub.add_parser("budget", help="show calls/tokens/cost recorded in the ledger")
    b.set_defaults(func=cmd_budget)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
