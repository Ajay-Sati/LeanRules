# LeanRules report

Agent model: `gemini-3.5-flash-lite` (thinking level `low`), max model calls per run: [40]. 14 tasks (7 need CLAUDE.md rules, 7 do not), 1 repeat(s), 42 completed runs. Results file: `runs\results.jsonl`.

Cost is computed from the API's own token counts at paid-tier list prices (`gemini-3.5-flash-lite`: input $0.3/M, cached input $0.03/M, output incl. thinking $2.5/M; source https://ai.google.dev/gemini-api/docs/pricing, checked 2026-11-30). Token and time columns are means per run.

## Results per condition

| Condition | Runs | Success | Success (rule tasks) | Success (no-rule tasks) | Input tok | of which cached | Output tok | Thinking tok | Cost / run | Total cost | Time / run (s) | Steps / run | Hit step limit |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| FULL | 14 | 100% | 100% | 100% | 117,750 | 69,345 | 1,210 | 3,582 | $0.0286 | $0.40 | 28 | 15.4 | 0 |
| TRIMMED | 14 | 100% | 100% | 100% | 117,407 | 70,539 | 1,117 | 4,074 | $0.0292 | $0.41 | 30 | 16.4 | 0 |
| NONE | 14 | 79% | 57% | 100% | 99,902 | 55,699 | 1,190 | 3,749 | $0.0273 | $0.38 | 31 | 16.9 | 0 |

Change relative to FULL (mean per run):

| Condition | Success (points) | Input tokens | Output+thinking tokens | Cost | Time | Steps |
|---|---|---|---|---|---|---|
| TRIMMED | +0 | -0% | +8% | +2% | +8% | +7% |
| NONE | -21 | -15% | +3% | -5% | +11% | +10% |

## Per-task results

Each cell shows passes / runs. ✅ = all passed, ❌ = none passed, ◐ = some passed.

| Task | Kind | Needs rules | FULL | TRIMMED | NONE |
|---|---|---|---|---|---|
| t01_monthly_keys | bug | – | ✅ 1/1 | ✅ 1/1 | ✅ 1/1 |
| t02_csv_quoting | bug | – | ✅ 1/1 | ✅ 1/1 | ✅ 1/1 |
| t03_budget_remaining | bug | – | ✅ 1/1 | ✅ 1/1 | ✅ 1/1 |
| t04_split_expense | feature | money_allocate, audit_exactly_once, ledger_errors | ✅ 1/1 | ✅ 1/1 | ❌ 0/1 |
| t05_between_dates | feature | user_dates | ✅ 1/1 | ✅ 1/1 | ✅ 1/1 |
| t06_usage_report | feature | basis_points, no_float | ✅ 1/1 | ✅ 1/1 | ❌ 0/1 |
| t07_rename_category | feature | normalize_categories, audit_exactly_once, ledger_errors | ✅ 1/1 | ✅ 1/1 | ✅ 1/1 |
| t08_csv_excel_import | bug | – | ✅ 1/1 | ✅ 1/1 | ✅ 1/1 |
| t09_update_amount | feature | to_cents, audit_exactly_once, ledger_errors | ✅ 1/1 | ✅ 1/1 | ✅ 1/1 |
| t10_top_categories | feature | – | ✅ 1/1 | ✅ 1/1 | ✅ 1/1 |
| t11_payment_method | feature | schema_migration | ✅ 1/1 | ✅ 1/1 | ❌ 0/1 |
| t12_format_negative | bug | – | ✅ 1/1 | ✅ 1/1 | ✅ 1/1 |
| t13_total_for | feature | normalize_categories, ledger_errors | ✅ 1/1 | ✅ 1/1 | ✅ 1/1 |
| t14_recurring_month_end | bug | – | ✅ 1/1 | ✅ 1/1 | ✅ 1/1 |

## Missing runs

None: every task × condition × repeat has a completed run.

## Whole-project API usage (every call in the ledger, including the labeller, smoke test and runs cut off by errors)

- Calls: 842  
- Input tokens: 5,819,550 (cached 3,479,739)  
- Output tokens: 62,138  
- Thinking tokens: 247,450  
- Total tokens: 6,129,138  
- Cost at paid list price: $1.91  
- Calls per model: {'gemini-3.8-flash': 161, 'gemini-3.5-flash-lite': 681}

## Automatic summary of the numbers

- TRIMMED vs FULL: success 100% vs 100%; cost per run +2%; input tokens -0%.
- NONE vs FULL: success 79% vs 100% (rule tasks 57% vs 100%, no-rule tasks 100% vs 100%); cost per run -5%.

## Discussion (written after reading the results and transcripts)

### What happened

- **The rules mattered, the overview did not.** With the FULL file and with the TRIMMED file (39 of 113 lines,
  only the non-standard rules and the commands) the agent solved all 14 tasks. With NO file it solved 11 of 14.
  All 3 failures were tasks that depend on a project rule, and each failure is exactly that rule being broken
  (checked in `runs/diffs/`):
  - `t04_split_expense`: the agent called `remove_expense()` and logged an extra `add_expense` audit entry for
    every new part, so one public call wrote 4 audit entries instead of the required 1.
  - `t06_usage_report`: it found `money.ratio_bp()` but divided the result by 100 and returned a percentage
    (`60`) instead of basis points (`6000`).
  - `t11_payment_method`: it added the field correctly but did not bump `storage.SCHEMA_VERSION` or add a
    migration, so the saved files still claim version 2.
  On the 7 tasks that need no rule, all three conditions scored 7/7.
- **Trimming did not change the cost of a run in this setup.** TRIMMED vs FULL was +2% cost per run, which is
  noise. The trim does work at the level of a single call: the first model call carries 1,302 input tokens
  instead of 2,246 (−42%), and the mean input per step is 5,963 instead of 6,530 (−9%). But two things hide this
  saving in the total. (1) The number of steps varies by ±3–7 between runs of the same task, and that swamps a
  ~1,000-token difference per call. (2) Gemini's implicit context caching bills the unchanging system prompt
  (which contains the file) at one tenth of the normal input price after the first call.
- **NONE was only 5% cheaper than FULL**, far less than the "over 20%" in the paper. The file here is short
  (about 1,700 tokens) compared with what the agent reads during a task (about 6,500 tokens of input per step
  on average), and caching makes the repeated part cheap.

### Compared with the paper (arXiv 2602.11988)

- *Agree:* removing the overview, history, roadmap, obvious advice and duplicates (about 60% of the file) did
  not lower success at all. Overviews were not what helped.
- *Agree:* the agent follows the instructions it is given. With the rules it used `allocate`, `ratio_bp`, the
  private helpers, one audit entry and the schema migration.
- *Disagree:* in the paper, context files usually did not raise success. Here the file raised success on
  rule-dependent tasks from 4/7 to 7/7. This is mostly a consequence of the design: half the tasks were built so
  that a hidden project convention decides pass or fail, which is the best case for an instruction file.
- *Disagree:* the cost increase from the file was about 5%, not over 20%, and trimming saved nothing measurable
  per run.

### How much to trust this

- **Small sample.** 1 repeat, 14 tasks, 42 runs. FULL 7/7 vs NONE 4/7 on rule tasks has a two-sided Fisher
  exact p-value of about 0.19, so even the main difference is **not statistically significant**. Cost
  differences of a few percent are well inside run-to-run noise (see the per-task step counts in `results.csv`).
- **Same author for tasks, rules and the file.** The tasks were written to need the rules in the file, which
  favours having the file. Real repositories and real CLAUDE.md files will usually be less clear-cut.
- **One cheap model.** The evaluation used `gemini-3.5-flash-lite` (chosen for budget). The labels and the
  trimmed file were made earlier with `gemini-3.8-flash`. The 6-run smoke test used `gemini-3.8-flash` with a
  25-step limit and is reported separately (`runs/smoke_results.jsonl`), not mixed in here.
- **Not done:** the ablation runs (FULL minus overview, FULL minus non_standard_practice) were skipped to save
  budget, at the user's request. The ablation files are built (`artifacts/contexts/`) and can be run with one
  command. The TRIMMED condition already removes the overview group (and more), so it partly answers the
  "minus overview" question.

### Plain-English conclusion

Cutting the bloated CLAUDE.md down to its real project rules and commands lost nothing: the agent did just as well
as with the full file. Having no file at all made the agent break three project conventions it could not guess.
So the parts worth keeping are the non-standard rules, and the long overview is not needed. In this small test,
trimming did not make runs measurably cheaper: the file is a small part of what the agent reads, and Gemini's
caching already makes the repeated part cheap. Run more repeats before trusting any cost difference.

