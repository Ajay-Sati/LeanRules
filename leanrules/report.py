"""Build reports/report.md and reports/results.csv from the results JSONL (real runs only)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from .config import ROOT, load_config
from .pricing import Usage, cost_usd, prices_for
from .results import read_jsonl
from .tasks import load_tasks

REPORTS = ROOT / "reports"
ORDER = ["full", "trimmed", "none", "minus_overview", "minus_nonstandard", "minus_commands"]
NAMES = {"full": "FULL", "trimmed": "TRIMMED", "none": "NONE", "minus_overview": "FULL − overview",
         "minus_nonstandard": "FULL − non_standard_practice", "minus_commands": "FULL − command_or_tooling"}
CSV_FIELDS = ["run_id", "task", "task_kind", "needs_rules", "condition", "repeat", "model", "success",
              "hidden_pass", "check_pass", "hidden_passed", "hidden_total", "steps", "tool_calls",
              "stop_reason", "tok_input_tokens", "tok_cached_tokens", "tok_output_tokens",
              "tok_thinking_tokens", "tok_total_tokens", "cost_usd", "agent_seconds", "total_seconds",
              "context_chars", "started"]


def latest_ok_runs(rows: list[dict]) -> dict[str, dict]:
    """One record per run_id: the last successful ('status: ok') record wins."""
    out = {}
    for r in rows:
        if r.get("status") == "ok":
            out[r["run_id"]] = r
    return out


def summarize(runs: list[dict]) -> dict:
    n = len(runs)
    if n == 0:
        return {"n": 0}
    s = lambda k: sum(r[k] for r in runs)  # noqa: E731
    rule = [r for r in runs if r["needs_rules"]]
    plain = [r for r in runs if not r["needs_rules"]]
    return {
        "n": n,
        "success": s("success") / n,
        "success_rule": (sum(r["success"] for r in rule) / len(rule)) if rule else None,
        "success_plain": (sum(r["success"] for r in plain) / len(plain)) if plain else None,
        "input": s("tok_input_tokens") / n, "cached": s("tok_cached_tokens") / n,
        "output": s("tok_output_tokens") / n, "thinking": s("tok_thinking_tokens") / n,
        "cost": s("cost_usd") / n, "cost_total": s("cost_usd"),
        "seconds": s("agent_seconds") / n, "steps": s("steps") / n,
        "step_limit": sum(r["stop_reason"] == "step_limit" for r in runs),
    }


def pct(x) -> str:
    return "–" if x is None else f"{100 * x:.0f}%"


def rel(a: float, b: float) -> str:
    return "–" if not b else f"{100 * (a - b) / b:+.0f}%"


def write_report(results_file: str | None = None) -> int:
    cfg = load_config()
    path = (Path(results_file) if results_file else ROOT / cfg["eval"]["results_file"]).resolve()
    rows = read_jsonl(path)
    runs = latest_ok_runs(rows)
    if not runs:
        print(f"no completed runs in {path}")
        return 1
    tasks = load_tasks()
    conditions = [c for c in ORDER if any(r["condition"] == c for r in runs.values())]
    repeats = max(r["repeat"] for r in runs.values())

    # Missing runs: everything in the task x condition x repeat grid without an ok record.
    errors = {}
    for r in rows:
        if r.get("status") == "error":
            errors[r["run_id"]] = r.get("error", "")
    missing = []
    for t in tasks:
        for c in conditions:
            for rep in range(1, repeats + 1):
                rid = f"{t.id}__{c}__r{rep}"
                if rid not in runs:
                    missing.append((rid, errors.get(rid, "not run (stopped before this run)")))

    REPORTS.mkdir(exist_ok=True)
    with open(REPORTS / "results.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in sorted(runs.values(), key=lambda r: (r["task"], ORDER.index(r["condition"]), r["repeat"])):
            w.writerow(r)

    by_cond = {c: summarize([r for r in runs.values() if r["condition"] == c]) for c in conditions}
    ledger = Usage()
    ledger_calls = 0
    ledger_cost = 0.0
    ledger_by_model: dict[str, int] = {}
    for rec in read_jsonl(ROOT / cfg["eval"]["ledger_file"]):
        u = Usage(**rec["usage"])
        ledger.add(u)
        ledger_calls += 1
        ledger_cost += cost_usd(u, prices_for(cfg["pricing"], rec.get("model")))
        ledger_by_model[rec.get("model")] = ledger_by_model.get(rec.get("model"), 0) + 1

    models = sorted({r["model"] for r in runs.values()})
    steps_used = sorted({r.get("max_steps", 25) for r in runs.values()})
    L = []
    L.append("# LeanRules report\n")
    L.append(f"Agent model: {', '.join(f'`{m}`' for m in models)} (thinking level "
             f"`{cfg['model']['agent_thinking_level']}`), max model calls per run: {steps_used}. "
             f"{len(tasks)} tasks ({sum(t.needs_rules for t in tasks)} need CLAUDE.md rules, "
             f"{sum(not t.needs_rules for t in tasks)} do not), {repeats} repeat(s), "
             f"{len(runs)} completed runs. Results file: `{path.relative_to(ROOT)}`.\n")
    prices = "; ".join(
        f"`{m}`: input ${prices_for(cfg['pricing'], m)['input_per_million']}/M, cached input "
        f"${prices_for(cfg['pricing'], m)['cached_input_per_million']}/M, output incl. thinking "
        f"${prices_for(cfg['pricing'], m)['output_per_million']}/M" for m in models)
    L.append(f"Cost is computed from the API's own token counts at paid-tier list prices ({prices}; "
             f"source {cfg['pricing']['source_url']}, checked {cfg['pricing']['checked_on']}). "
             "Token and time columns are means per run.\n")

    L.append("## Results per condition\n")
    L.append("| Condition | Runs | Success | Success (rule tasks) | Success (no-rule tasks) | Input tok | "
             "of which cached | Output tok | Thinking tok | Cost / run | Total cost | Time / run (s) | "
             "Steps / run | Hit step limit |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for c in conditions:
        s = by_cond[c]
        L.append(f"| {NAMES[c]} | {s['n']} | {pct(s['success'])} | {pct(s['success_rule'])} | "
                 f"{pct(s['success_plain'])} | {s['input']:,.0f} | {s['cached']:,.0f} | {s['output']:,.0f} | "
                 f"{s['thinking']:,.0f} | ${s['cost']:.4f} | ${s['cost_total']:.2f} | {s['seconds']:.0f} | "
                 f"{s['steps']:.1f} | {s['step_limit']} |")
    L.append("")
    if "full" in by_cond:
        f = by_cond["full"]
        L.append("Change relative to FULL (mean per run):\n")
        L.append("| Condition | Success (points) | Input tokens | Output+thinking tokens | Cost | Time | Steps |")
        L.append("|---|---|---|---|---|---|---|")
        for c in conditions:
            if c == "full":
                continue
            s = by_cond[c]
            L.append(f"| {NAMES[c]} | {100 * (s['success'] - f['success']):+.0f} | {rel(s['input'], f['input'])} | "
                     f"{rel(s['output'] + s['thinking'], f['output'] + f['thinking'])} | {rel(s['cost'], f['cost'])} | "
                     f"{rel(s['seconds'], f['seconds'])} | {rel(s['steps'], f['steps'])} |")
        L.append("")

    L.append("## Per-task results\n")
    L.append("Each cell shows passes / runs. ✅ = all passed, ❌ = none passed, ◐ = some passed.\n")
    L.append("| Task | Kind | Needs rules | " + " | ".join(NAMES[c] for c in conditions) + " |")
    L.append("|---|---|---|" + "---|" * len(conditions))
    for t in tasks:
        cells = []
        for c in conditions:
            rs = [r for r in runs.values() if r["task"] == t.id and r["condition"] == c]
            if not rs:
                cells.append("missing")
                continue
            p = sum(r["success"] for r in rs)
            mark = "✅" if p == len(rs) else ("❌" if p == 0 else "◐")
            cells.append(f"{mark} {p}/{len(rs)}")
        L.append(f"| {t.id} | {t.kind} | {', '.join(t.rules) or '–'} | " + " | ".join(cells) + " |")
    L.append("")

    L.append("## Missing runs\n")
    if missing:
        for rid, why in missing:
            L.append(f"- `{rid}`: {why[:200]}")
    else:
        L.append("None: every task × condition × repeat has a completed run.")
    L.append("")

    L.append("## Whole-project API usage (every call in the ledger, including the labeller, smoke test "
             "and runs cut off by errors)\n")
    L.append(f"- Calls: {ledger.calls:,}  \n- Input tokens: {ledger.input_tokens:,} (cached {ledger.cached_tokens:,})  \n"
             f"- Output tokens: {ledger.output_tokens:,}  \n- Thinking tokens: {ledger.thinking_tokens:,}  \n"
             f"- Total tokens: {ledger.total_tokens:,}  \n- Cost at paid list price: ${ledger_cost:.2f}  \n"
             f"- Calls per model: {ledger_by_model}\n")

    L.append("## Automatic summary of the numbers\n")
    L += auto_conclusion(by_cond)
    discussion = REPORTS / "discussion.md"
    if discussion.exists():
        L.append("\n## Discussion (written after reading the results and transcripts)\n")
        L.append(discussion.read_text(encoding="utf-8").strip() + "\n")

    (REPORTS / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {REPORTS / 'report.md'} and {REPORTS / 'results.csv'} ({len(runs)} runs, "
          f"{len(missing)} missing)")
    return 0


def auto_conclusion(by_cond: dict) -> list[str]:
    out = []
    f, t, n = by_cond.get("full"), by_cond.get("trimmed"), by_cond.get("none")
    if f and t:
        out.append(f"- TRIMMED vs FULL: success {pct(t['success'])} vs {pct(f['success'])}; cost per run "
                   f"{rel(t['cost'], f['cost'])}; input tokens {rel(t['input'], f['input'])}.")
    if f and n:
        out.append(f"- NONE vs FULL: success {pct(n['success'])} vs {pct(f['success'])} "
                   f"(rule tasks {pct(n['success_rule'])} vs {pct(f['success_rule'])}, no-rule tasks "
                   f"{pct(n['success_plain'])} vs {pct(f['success_plain'])}); cost per run {rel(n['cost'], f['cost'])}.")
    for c in ("minus_overview", "minus_nonstandard", "minus_commands"):
        s = by_cond.get(c)
        if f and s:
            out.append(f"- {NAMES[c]} vs FULL: success {pct(s['success'])} vs {pct(f['success'])} "
                       f"(rule tasks {pct(s['success_rule'])} vs {pct(f['success_rule'])}); cost per run "
                       f"{rel(s['cost'], f['cost'])}.")
    return out


if __name__ == "__main__":
    print(json.dumps(write_report()))
