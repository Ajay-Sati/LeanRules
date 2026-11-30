# LeanRules — Build Log

An honest, step-by-step record of how LeanRules was built on a Windows 11 PC with Docker Desktop.
Dates are 2026-11-30 unless stated. Commands were run from the project folder
`E:\CampusX\CampusX  Weekly [Email] Content and data\LeanRules` using **Git Bash** (the agent's shell);
PowerShell equivalents are given where they differ.

---

## Phase 1 — Setup

### 1.1 Check the machine
**What and why:** before writing code, confirm Python, Docker and git exist, and that Docker runs Linux containers.

```bash
python --version          # Python 3.12.5
py --version              # Python 3.13.0  (two Pythons installed; we use 3.12)
docker --version          # Docker version 29.9.3
docker info --format '{{.OSType}} {{.ServerVersion}}'   # linux 29.9.3
git --version             # git version 2.55.0.windows.3
```
The folder only contained `.env` (70 bytes, holding `GEMINI_API_KEY`). The key was never printed.

### 1.2 Protect the key first
**What and why:** the brief says add `.env` to `.gitignore` before anything else, so a later `git add .` can never leak it.

Created `.gitignore` (first line `.env`), then:
```bash
git init -q
git status --short --ignored
```
Output — `.env` is shown as ignored (`!!`):
```
?? .gitignore
!! .env
```

### 1.3 Virtual environment and packages
```bash
py -3.12 -m venv .venv
./.venv/Scripts/python.exe -m pip install --upgrade pip
./.venv/Scripts/python.exe -m pip install google-genai python-dotenv pydantic pytest pyyaml
./.venv/Scripts/python.exe -m pip freeze > requirements.txt
```
PowerShell: `.\.venv\Scripts\python.exe ...` (or `.\.venv\Scripts\Activate.ps1` then `python ...`).
Key versions pinned: google-genai 3.6.1, pydantic 2.14.4, python-dotenv 1.2.4, pytest 9.2.0, PyYAML 6.0.4.

**Note:** we call `.venv/Scripts/python.exe` directly instead of "activating" the venv.
On Windows, PowerShell often blocks `Activate.ps1` with an execution-policy error; calling the venv's
python.exe directly avoids that problem completely.

### 1.4 List the models the key can use
Created `scripts/list_models.py` (prints names and capabilities only, never the key).
```bash
./.venv/Scripts/python.exe scripts/list_models.py
```
Output (Flash family only):
```
models/gemini-2.5-flash          thinking=True actions=generateContent,countTokens,createCachedContent,batchGenerateContent
models/gemini-2.5-flash-lite     ...
models/gemini-3.1-flash-lite     ...
models/gemini-3.5-flash          ...
models/gemini-3.5-flash-lite     ...
models/gemini-3.6-flash          ...
models/gemini-3.7-flash          ...
models/gemini-3.8-flash          in=1048576 out=65536 thinking=True actions=generateContent,countTokens,createCachedContent,batchGenerateContent
(+ image / omni variants that are not text models)
```
**Problem:** the model list does NOT say whether a model supports function calling (`supported_actions`
only shows `generateContent` etc.). **Fix:** checked the official model page
(https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash), which lists "Function calling: Supported",
"Structured outputs: Supported", "Thinking: Supported (minimal is not supported and returns an error)",
and then proved it with a real function-calling call (1.6).

### 1.5 Choose the model and record the price
**Choice: `gemini-3.8-flash`.** Reasons:
- It is a Flash model (allowed by the rules), stable (not preview), and Google describes it as "engineered
  for long-horizon software engineering, autonomous agents" — exactly what a coding agent needs.
- It supports function calling and structured output (both required).
- `gemini-2.5-flash` was rejected: the pricing page says it is deprecated and from 2026-12-01 (tomorrow)
  requests are re-routed to another model, which would silently change the experiment mid-run.
- Flash-Lite models are cheaper, but a weaker agent might fail every task in every condition, and then the
  experiment would show nothing. Cost at 3.8 Flash prices is still small (see estimate at the checkpoint).

Pricing from https://ai.google.dev/gemini-api/docs/pricing, read on 2026-11-30 (Standard, paid tier, per 1M tokens):
input $0.75, output incl. thinking $3.75, cached input $0.075 — valid through 2026-12-31 (they double on
2027-01-01). The free tier is "free of charge" for this model; we still report paid-tier cost.
These are recorded in `config.yaml` (`pricing.source_url`, `pricing.checked_on`).

### 1.6 Core plumbing + one tiny real call
Files created:
- `config.yaml` — model, pricing (with source + date), budget caps, retry, agent and eval settings.
- `leanrules/config.py` — loads `config.yaml` and the key from `.env` with python-dotenv.
- `leanrules/pricing.py` — `Usage` (token counts read from `usage_metadata`) and `cost_usd()`.
- `leanrules/budget.py` — `BudgetGuard`: hard caps on calls / tokens / cost, every call appended to
  `runs/usage_ledger.jsonl`, the ledger is re-read at start-up so caps hold across crashes and resumes.
- `leanrules/gemini.py` — `GeminiClient.generate()`: budget check → call → retry 429/5xx with exponential
  backoff + jitter → record usage.
- `scripts/smoke_gemini.py` — asks the model to use an `add` tool.

```bash
./.venv/Scripts/python.exe scripts/smoke_gemini.py
```
Output:
```
model: gemini-3.8-flash
function calls: [('add', {'b': 40, 'a': 2})]
usage: {'calls': 1, 'input_tokens': 65, 'cached_tokens': 0, 'output_tokens': 17, 'thinking_tokens': 0, 'total_tokens': 82}
budget so far: {... 'cost_usd': 0.000112}
```
The key works, function calling works, and token counts come from the API response.

### 1.7 Docker check
```bash
docker pull -q python:3.12-slim
docker run --rm python:3.12-slim python -c "import sys,platform;print(sys.version, platform.system())"
```
Output: `3.12.16 (main, Nov 24 2026, 05:00:06) [GCC 14.2.0] Linux` — Linux containers work.

---

## Phase 2 — Test repository, bloated CLAUDE.md, tasks and hidden tests

### 2.1 The test repo: `testrepo/` ("ledgerlite", an expense tracker)
**What and why:** the experiment needs a small but realistic codebase whose own conventions really
matter. ledgerlite has 12 modules in `testrepo/ledgerlite/`: `errors, money, dates, categories, models,
audit, ledger, storage, reports, budgets, csvio, recurring` (+ `__init__`), a `pyproject.toml`, a short
README, 32 visible tests in `testrepo/tests/`, and a project check `tools/check.py` (= the "CI").

The repo has **project-specific conventions** that a normal Python developer would not guess:

| Convention | Where it lives in code |
|---|---|
| Money is integer cents; parse user amounts with `money.to_cents()` (handles "1,234.56", "₹99") | `money.py` |
| No floats: no `float()`, no float literals, no `/` anywhere in `ledgerlite/` | lint `tools/check_no_float.py`, run by `tools/check.py` |
| Percentages are integer basis points via `money.ratio_bp()` | `money.py` (not used elsewhere) |
| Split money with `money.allocate()` (leftover cents go to the EARLIEST parts) | `money.py` (not used elsewhere) |
| User dates go through `dates.parse_date()` (accepts DD/MM/YYYY too) | `dates.py` |
| User categories go through `categories.normalize()` (aliases like "Food & Dining" -> "food") | `categories.py` |
| Every public state-changing `Ledger` method writes EXACTLY ONE audit entry named after the method, and never calls other public mutating methods | `ledger.py` |
| Only raise `LedgerError` subclasses | `errors.py` |
| Changing the saved format = bump `storage.SCHEMA_VERSION` + add a migration | `storage.py` |

Planted bugs (each one is the subject of a bug-fix task): unpadded month keys in `reports.monthly_totals`,
manual CSV joining in `csvio.to_csv`, no BOM / empty-row handling in `csvio.from_csv`, negative
`budgets.remaining`, wrong negative formatting in `money.format_cents`, crash on the 31st in
`recurring.next_occurrence`. The visible tests are written so that they still pass with these bugs.

Verification:
```bash
cd testrepo && ../.venv/Scripts/python.exe tools/check.py
```
```
no-float check: 0 problem(s)
................................                                         [100%]
32 passed in 0.11s
CHECK PASSED
```

### 2.2 The bloated `testrepo/CLAUDE.md` (113 lines)
It mixes, on purpose: a long project history and vision paragraph, an architecture overview listing
every module, a roadmap, "coding style" rules that are obvious from the code (Python 3.12, type hints,
dataclass, pytest in `tests/`), duplicated reminders (money is cents, audit, run the tests, pytest,
type hints, normalize categories), git workflow and contributors text. Mixed in with all that are the
genuinely needed non-standard rules from the table above, plus the custom test command `python tools/check.py`.

**Important design decision:** `CLAUDE.md` is NOT copied into the Docker image (a `.dockerignore`
excludes it). The agent only sees the context file through its system prompt. Otherwise, in the NONE
condition the agent could still open the file and read the rules.

### 2.3 Tasks (`tasks/tasks.yaml`): 14 tasks
- 7 tasks need **no** rule (bug fixes / a self-contained feature): t01 monthly keys, t02 CSV quoting,
  t03 budget remaining, t08 Excel CSV import, t10 top categories, t12 negative formatting,
  t14 recurring month end.
- 7 tasks depend on **non-standard rules**: t04 split_expense (allocate, audit-once, errors),
  t05 between (user dates), t06 usage_report (basis points, no float), t07 rename_category
  (normalize, audit-once, errors), t09 update_amount (to_cents, audit-once, errors),
  t11 payment_method (schema migration), t13 total_for (normalize, errors).

Each task folder `tasks/<id>/` has `test_hidden.py` (the hidden tests) and `solution.py` (the reference
solution, written as a list of exact `(file, old_text, new_text)` edits). Both live outside
`testrepo/`, so they are never inside the agent's container. `leanrules/tasks.py` loads the tasks and
applies the edits (each `old_text` must match exactly once, otherwise it raises an error).

**Success definition for a run:** all hidden tests pass **and** the project check
(`tools/check.py`: the no-float lint plus the ORIGINAL visible tests, which are restored before checking
so an agent cannot "pass" by deleting tests) passes.

### 2.4 Verify every hidden test fails on the original and passes on the reference
Created `leanrules/results.py` (JUnit-XML parser and JSONL helpers) and `scripts/verify_tasks_local.py`.
```bash
./.venv/Scripts/python.exe scripts/verify_tasks_local.py
```
```
t01_monthly_keys           original: 0/2 pass   reference: 2/2 pass   project check on reference: PASS   OK
t02_csv_quoting            original: 0/2 pass   reference: 2/2 pass   project check on reference: PASS   OK
t03_budget_remaining       original: 0/1 pass   reference: 1/1 pass   project check on reference: PASS   OK
t04_split_expense          original: 0/3 pass   reference: 3/3 pass   project check on reference: PASS   OK
t05_between_dates          original: 0/3 pass   reference: 3/3 pass   project check on reference: PASS   OK
t06_usage_report           original: 0/2 pass   reference: 2/2 pass   project check on reference: PASS   OK
t07_rename_category        original: 0/3 pass   reference: 3/3 pass   project check on reference: PASS   OK
t08_csv_excel_import       original: 0/2 pass   reference: 2/2 pass   project check on reference: PASS   OK
t09_update_amount          original: 0/3 pass   reference: 3/3 pass   project check on reference: PASS   OK
t10_top_categories         original: 0/2 pass   reference: 2/2 pass   project check on reference: PASS   OK
t11_payment_method         original: 0/3 pass   reference: 3/3 pass   project check on reference: PASS   OK
t12_format_negative        original: 0/2 pass   reference: 2/2 pass   project check on reference: PASS   OK
t13_total_for              original: 0/2 pass   reference: 2/2 pass   project check on reference: PASS   OK
t14_recurring_month_end    original: 0/2 pass   reference: 2/2 pass   project check on reference: PASS   OK
ALL TASKS VERIFIED
```
Every single hidden test function (34 in total) fails on the original repo and passes on the reference.

### 2.5 Extra design check: do the rules really matter?
**Why:** if a sensible developer who never read CLAUDE.md would pass anyway, the experiment cannot show
anything. `scripts/verify_naive.py` applies "reasonable but rule-ignorant" solutions (for example
`ValueError` instead of `LedgerError`, `date.fromisoformat`, a percentage of `75.0`, no schema bump, a raw
category comparison, calling `remove_expense` inside `split_expense`).
```bash
./.venv/Scripts/python.exe scripts/verify_naive.py
```
```
t04_split_expense      naive passes 0/3 hidden tests, lint ok -> task FAILS (good)
t05_between_dates      naive passes 1/3 hidden tests, lint ok -> task FAILS (good)
t06_usage_report       naive passes 0/2 hidden tests, lint FAIL -> task FAILS (good)
t07_rename_category    naive passes 0/3 hidden tests, lint ok -> task FAILS (good)
t09_update_amount      naive passes 0/3 hidden tests, lint ok -> task FAILS (good)
t11_payment_method     naive passes 2/3 hidden tests, lint ok -> task FAILS (good)
t13_total_for          naive passes 0/2 hidden tests, lint ok -> task FAILS (good)
RULES MATTER
```

### Problems hit in Phase 2
1. **A long Bash heredoc command failed.** One Git-Bash command with about 12 heredocs (one per file)
   died with `unexpected EOF while looking for matching '''` and created nothing. It happened again
   later when appending to this log. Both commands contained the non-ASCII "₹" character, which seems
   to break the shell quoting in this tool chain. **Fix:** write files with an editor (here, the
   agent's Write/Edit tools) instead of giant shell heredocs.
2. **pytest silently ran 0 tests.** The first run of `verify_naive.py` printed `naive passes 0/0` and
   wrongly reported tasks as passing. Reproduced by hand:
   `ERROR: path cannot contain [] parametrization: E:/CampusX/CampusX  Weekly [Email] Content ...`.
   pytest treats `[...]` in a path as a test parameter id, and this project's folder name contains
   `[Email]`. **Fix:** copy each hidden test file into a temp folder (no brackets) before running it,
   and treat "0 tests collected" as an error, never as a pass. Lesson for students: always check that
   the number of collected tests is greater than 0.

---

## Phase 3 — Splitter, labeller (structured output) and trimmer

### 3.1 Splitter (`leanrules/splitter.py`)
**What and why:** to label "one instruction or one fact" we need single rules. A deterministic splitter
(no LLM) is cheap, repeatable and unit-testable. Rules: every bullet/numbered item = 1 rule (continuation
lines are joined); every sentence of a normal paragraph = 1 rule; every fenced code block = 1 rule;
headings are not rules, they give each rule its `section`. The parsed document keeps its block structure,
so `render(doc, keep_ids)` can rebuild the Markdown from any subset of rules. A heading is kept only if at
least one rule under it survives; bullets of one list stay together without blank lines.

Verification: rendering ALL rules gives back the original file exactly:
```
rules: 79 blocks: 80
diff lines vs original: 0
```

### 3.2 Repo view (`leanrules/repo_view.py`)
To judge `obvious_from_code` the model gets a compact view of the repo: the file tree, the text of key
config files (`pyproject.toml`, `README.md`, ...), and a one-line-per-definition outline of each Python file
(class/def signatures, decorators, first docstring line). The instruction file itself is excluded.

### 3.3 Labeller (`leanrules/labeller.py`)
- Pydantic models: `Label` (enum with the 6 labels), `RuleLabel` (rule_id, label, one-line reason,
  optional duplicate_of), `LabelResponse` (list of RuleLabel). A validator squashes the reason to one line.
- One Gemini call with `response_mime_type="application/json"` and
  `response_json_schema=LabelResponse.model_json_schema()`; the answer is validated with
  `LabelResponse.model_validate_json(...)`.
- Rules the model skips are asked again (max 3 rounds). A `duplicate` must point to an EARLIER rule,
  otherwise its `duplicate_of` is cleared and the reason is marked.

### 3.4 Trimmer (`leanrules/trimmer.py`)
- **Trimmed** = keep `non_standard_practice` + `command_or_tooling`; drop `overview`, `duplicate`,
  `obvious_from_code`. The brief did not say what to do with `other`; we drop it too ("keep only what is
  needed") and say so here.
- **Ablation "full minus X"** = remove every rule labelled X **and every duplicate that repeats a removed
  rule**. Without the second part, short reminders like "Remember: money is always integer cents" would
  leak the removed group back into the file.

### 3.5 CLI
`leanrules/cli.py` + `pyproject.toml` (console script) installed with
```bash
./.venv/Scripts/python.exe -m pip install -e . --no-deps
```
This creates `.venv/Scripts/leanrules.exe`. `python -m leanrules ...` also works.

### 3.6 Run it on the bloated file (real Gemini call)
```bash
./.venv/Scripts/leanrules.exe analyze testrepo/CLAUDE.md --repo testrepo
```
Output (shortened; full list in `artifacts/labels.json`, with a reason for every rule):
```
R001 other                  | This file gives guidance to AI coding agents working in this repositor
R003 overview               | LedgerLite is a small, dependency-free personal expense tracker librar
...  (R003-R030 overview: history, vision, module list, roadmap)
R031 obvious_from_code      | The project uses Python 3.12.
...  (R031-R040 obvious_from_code: type hints, snake_case, dataclass, pytest ...)
R041 non_standard_practice  | All money amounts are stored as integer cents (paise) in `Expense.amou
R043 non_standard_practice  | Never use `float()`, float literals or the `/` operator anywhere in `l
R045 non_standard_practice  | When an amount has to be split into parts, always use `money.allocate(
R047 obvious_from_code      | Inside the library, dates are always `datetime.date` objects.
R048 non_standard_practice  | Any date that comes from a user or a file must be parsed with `dates.p
R052 non_standard_practice  | Every public `Ledger` method that changes state must write exactly one
R055 non_standard_practice  | Only raise exceptions that subclass `LedgerError` from `ledgerlite/err
R056 obvious_from_code      | If you need a new kind of error, add a new subclass of `LedgerError` t
R058 non_standard_practice  | The JSON file has a `schema_version` field. Whenever you change what i
R060 command_or_tooling     | Run the full project check with `python tools/check.py`. It runs the n
R063 non_standard_practice  | The library has no third-party runtime dependencies; do not add any.
R068 other                  | Write commit messages in the imperative mood, for example "Add budget
R071 duplicate              (dup of R041) | Remember: money is always integer cents, never floats.
R072 duplicate              (dup of R052) | Every state-changing ledger method must be audited.
R073 duplicate              (dup of R060) | Always run the tests before you finish.
R074 duplicate              (dup of R040) | Write your tests with pytest.
R075 duplicate              (dup of R032) | Use type hints everywhere.
R076 duplicate              (dup of R050) | Category names must be normalized before you use them.
R077 other                  | Thanks to everyone who has helped build LedgerLite over the years.

label counts: {'other': 8, 'overview': 30, 'obvious_from_code': 18, 'non_standard_practice': 14, 'command_or_tooling': 3, 'duplicate': 6}
labeller calls: 1 | tokens: 9582
```
All 6 duplicates point to the correct earlier rule, and every rule the tasks depend on was labelled
`non_standard_practice`. The model labelled 2 rules in a way that is debatable but harmless:
R056 ("add new errors to errors.py") and R057 ("unknown id raises ExpenseNotFound") as obvious_from_code.

```bash
./.venv/Scripts/leanrules.exe trim testrepo/CLAUDE.md
```
```
full                113 lines   6788 chars
trimmed              39 lines   2802 chars
none                  0 lines      0 chars
minus_overview       83 lines   4558 chars
minus_nonstandard    90 lines   4259 chars
minus_commands      109 lines   6412 chars
trimmed file: ...\artifacts\CLAUDE.trimmed.md
```
The trimmed file is 59% smaller and keeps exactly the Money, Dates, Categories, Audit log, Errors, Storage
and Running tests rules (see `artifacts/CLAUDE.trimmed.md`). `artifacts/contexts/` holds every condition's file.

### 3.7 Unit tests (`tests/`)
`test_splitter.py`, `test_labeller.py` (schema + labeller with a fake Gemini client), `test_trimmer.py`,
`test_budget_pricing.py` (usage parsing, cost, all 3 caps, restart, backoff, 429 retry with a fake SDK),
`test_results.py` (JUnit parsing, collection errors, empty XML, JSONL resume with a half-written line).
```bash
./.venv/Scripts/python.exe -m pytest -q tests
```
```
................................                                         [100%]
32 passed in 1.64s
```

### Problems hit in Phase 3
1. **Windows line endings.** `cmp artifacts/contexts/full.md testrepo/CLAUDE.md` said `differ: char 27,
   line 1`. On Windows `Path.write_text()` silently turns every `\n` into `\r\n`. **Fix:**
   `write_text(text, encoding="utf-8", newline="\n")`. The splitter also accepts CRLF input (unit-tested),
   because git on Windows may check files out with CRLF.
2. **Windows console encoding.** Printing "—" showed `�`, and characters such as "₹" can crash `print()` on a
   cp1252 console. **Fix:** the CLI calls `sys.stdout.reconfigure(encoding="utf-8")` at start-up.
3. **A `sed` one-liner broke the code.** Using `sed` to insert `newline="\n"` wrote a real line break into the
   Python string (`SyntaxError: unterminated string literal`). **Fix:** make code edits with an editor, not sed.
4. **Small splitter bug found by checking the render.** The first version decided "same list" from the
   previous bullet only, which would put blank lines inside a list when a middle bullet is dropped.
   **Fix:** give every bullet a `list_id` and render bullets with the same `list_id` tightly.

---

## Phase 4 — Docker image, coding agent, harness, smoke test

### 4.1 Docker image (`docker/Dockerfile`, `docker/Dockerfile.dockerignore`)
`python:3.12-slim` + git + `pytest==9.2.0`, the repo copied to `/repo`, and a git commit of the original
state (so the harness can diff the agent's changes and restore the original tests before grading).
`Dockerfile.dockerignore` (a per-Dockerfile ignore file, read by BuildKit) excludes `CLAUDE.md`, `AGENTS.md`
and `__pycache__`, so no `.dockerignore` file has to sit inside the repo where the agent could see it.
```bash
docker build -q -f docker/Dockerfile -t leanrules-testrepo:latest testrepo
docker run --rm leanrules-testrepo:latest sh -c "ls -A /repo; echo ---; python tools/check.py | tail -3; git log --oneline"
```
```
.git  README.md  ledgerlite  pyproject.toml  tests  tools      <- no CLAUDE.md
---
32 passed in 0.04s
CHECK PASSED
7ff1037 original
```

### 4.2 Container wrapper (`leanrules/docker_env.py`)
One fresh container per run: `docker run -d --rm --network none --memory 1g --cpus 1 --label leanrules=1`.
Commands go through `docker exec ... timeout <n> sh -c "<cmd>"`; files are written by piping UTF-8 bytes into
`cat > path`. Output is decoded as UTF-8 explicitly. Containers left by a crashed run are removed at the
start of every eval (only ours, found by the `leanrules=1` label).

### 4.3 The coding agent (`leanrules/agent.py`)
- Tools (Gemini function declarations): `list_files`, `read_file`, `write_file`, `edit_file` (exact single
  replacement), `run_command`, `finish`. All paths are forced to stay inside `/repo`.
- **Design change from the brief:** instead of a fixed `run_tests` tool the agent gets `run_command` (a shell).
  A fixed `run_tests` tool would already "know" the right test command, which would make the CLAUDE.md
  command rules (`python tools/check.py`) meaningless. Real coding agents have a shell.
- System prompt = the same short generic prompt for every condition + (if not NONE) the context file inside
  `<instructions file="CLAUDE.md"> ... </instructions>`. Thinking level `low`, max 25 model calls per run.
- Loop: call Gemini → run every function call → send results back → stop on `finish`, on the step limit,
  or after a text-only answer (one nudge is given first). Every call's `usage_metadata` is recorded.
- **Gemini 3 gotcha:** the model's own `Content` object is appended to the history unchanged, because it
  carries "thought signatures" that Gemini 3 needs back on the next turn of a function-calling loop.

### 4.4 The harness (`leanrules/harness.py`)
For each task x condition x repeat: fresh container → agent → grading:
1. save the agent's diff to `runs/diffs/<run_id>.patch` and the transcript to `runs/transcripts/`,
2. `git checkout HEAD -- tests tools pyproject.toml` + `git clean` (the agent cannot pass by editing tests or the lint),
3. write the hidden test to `/hidden/test_hidden.py` (first time it exists anywhere the agent could see),
4. run it with `--junitxml`, parse the XML, then run `python tools/check.py`,
5. append one JSON line to the results file immediately. On restart, runs with `status: ok` are skipped.
Infrastructure errors are saved as `status: error` and retried on the next resume. The budget guard stops the
run cleanly. `--workers N` runs N containers in parallel (the guard and the JSONL writer are thread-safe).

### 4.5 Verify the grading path in Docker (no LLM)
```bash
./.venv/Scripts/leanrules.exe verify
```
```
t01_monthly_keys           original: hidden 0/2 success=False   reference: hidden 2/2 check=True success=True   OK
...  (all 14 tasks OK)
t14_recurring_month_end    original: hidden 0/2 success=False   reference: hidden 2/2 check=True success=True   OK
DOCKER GRADING VERIFIED
```

### 4.6 Unit tests for the agent
`tests/test_agent.py`: path safety, truncation, system prompt with/without context, tool names, `edit_file`
needing exactly one match, tool errors returned (not raised), and the loop with a fake model (finish,
nudge-then-stop, step limit). `./.venv/Scripts/python.exe -m pytest -q tests` → `42 passed`.

### 4.7 Smoke test: 2 tasks x 3 conditions (real Gemini calls)
Tasks: `t04_split_expense` (needs rules) and `t08_csv_excel_import` (needs no rules).
```bash
./.venv/Scripts/leanrules.exe eval --conditions full,trimmed,none --tasks t04_split_expense,t08_csv_excel_import --workers 3 --results runs/smoke_results.jsonl
```
```
runs planned: 6 (skipping 0 already completed) -> runs\smoke_results.jsonl
[1/6] t04_split_expense__full__r1         PASS hidden 3/3 check ok steps 25 tok  171956 $0.0590  71s (step_limit)
[2/6] t08_csv_excel_import__trimmed__r1   PASS hidden 2/2 check ok steps 10 tok   26832 $0.0192  33s (finish)
[3/6] t08_csv_excel_import__full__r1      PASS hidden 2/2 check ok steps 20 tok  171926 $0.0792 130s (finish)
[4/6] t08_csv_excel_import__none__r1      PASS hidden 2/2 check ok steps 17 tok  110187 $0.0567  98s (finish)
[5/6] t04_split_expense__none__r1         ERROR ClientError: 402 RESOURCE_EXHAUSTED. {'error': {'code': 402, 'message': 'Your prepayment credits are depleted. Please go to AI Studio ...
[6/6] t04_split_expense__trimmed__r1      ERROR ClientError: 402 RESOURCE_EXHAUSTED. ...
budget after: {'calls': 111, 'input_tokens': 727798, 'cached_tokens': 463215, 'output_tokens': 10240, 'thinking_tokens': 64172, 'total_tokens': 802210, 'cost_usd': 0.512223}
```
Checked by hand: in `t04_split_expense__full__r1` the agent followed the CLAUDE.md rules. It used
`money.allocate`, the private `_new_id/_insert/_delete` helpers and exactly one `_audit("split_expense")`
(see `runs/diffs/t04_split_expense__full__r1.patch`). It ran out of its 25 steps while adding extra tests,
but the code was already correct, so grading passed.

### Problems hit in Phase 4
1. **HTTP 402 "Your prepayment credits are depleted" (BLOCKER).** The Google AI Studio project uses prepaid
   billing and its credit ran out after 111 calls (about $0.51 at list price). Two smoke runs failed part-way:
   37 of their calls were spent but produced no result. Nothing in the code can fix this; the account owner
   has to add credit in AI Studio. **What we changed:** 402 was not retried (correct), but the harness kept
   starting new runs that failed at once. Now HTTP 401/402/403 count as *fatal*: the harness stops all
   workers cleanly, does not save the broken run, and the same command resumes later
   (`gemini.is_fatal()`, unit-tested).

### CHECKPOINT — waiting for the user (2026-11-30)
- Model: `gemini-3.8-flash` (thinking level low).
- Smoke test: 4 of 6 runs finished, all 4 PASS. The other 2 were stopped by the 402 credit error.
- Measured per run (4 runs): mean 18 model calls, 120k tokens (65% of input tokens were implicit-cache hits),
  mean $0.054 (range $0.019–$0.079), 33–130 s.
- Proposed full run: 14 tasks x 5 conditions (full, trimmed, none, minus_overview, minus_nonstandard).

| Plan | Runs | Calls (est.) | Tokens (est.) | Cost (est.) | Worst case |
|---|---|---|---|---|---|
| 1 repeat | 70 | ~1,260 | ~8.4 M | ~$3.75 | ~$5.50 |
| 2 repeats | 140 | ~2,520 | ~16.8 M | ~$7.50 | ~$11 |
| + `minus_commands` condition | +14 per repeat | +250 | +1.7 M | +$0.75 | +$1.10 |

### 4.8 After the user added credit: smoke test finished, protocol adjusted
The user topped up the prepaid credit. Re-running the same smoke command resumed correctly: it skipped the
4 finished runs and ran only the 2 missing ones.
```
runs planned: 2 (skipping 4 already completed) -> runs\smoke_results.jsonl
[1/2] t04_split_expense__trimmed__r1   PASS hidden 3/3 check ok steps 25 tok  144473 $0.0558  76s (step_limit)
[2/2] t04_split_expense__none__r1      fail hidden 0/3 check ok steps 25 tok  282710 $0.1555 265s (step_limit)
budget after: {'calls': 161, ..., 'total_tokens': 1229393, 'cost_usd': 0.723509}
```
Final smoke result: FULL 2/2, TRIMMED 2/2, NONE 1/2.

**Looking at the failed transcript changed the protocol.** In `t04__none` the agent read files one per step
for 23 steps, added an error class at step 24 and ran out of steps before writing `split_expense`. FULL
and TRIMMED on t04 also used all 25 steps (they finished the code just in time). With a cap that tight,
many results would measure "ran out of steps" rather than "did the context file help". Changes, applied
identically to every condition, before the full run:
- `agent.max_steps` 25 → 40;
- one sentence added to the generic system prompt: "You can call several tools in one turn (for example
  to read several files at once)" (the model always made exactly one call per turn);
- budget caps set to 6,000 calls / 30 M tokens / **$15** total (the cost cap binds first);
- every run record now stores its `max_steps` and `thinking_level`.
The smoke results above were produced with the OLD settings and are kept separately in
`runs/smoke_results.jsonl`; they are not mixed into the full-run results.

### 4.9 Report generator (`leanrules/report.py`, `leanrules report`)
Reads the results JSONL (only `status: ok` records; the latest one per run id), and writes
`reports/results.csv` (one row per run) and `reports/report.md`: per-condition table (success overall, on
rule tasks and on no-rule tasks, mean input/cached/output/thinking tokens, cost, time, steps, step-limit
hits), change relative to FULL, per-task pass/fail grid, missing runs with the reason, whole-project usage
from the ledger, an automatic numeric summary, and an optional hand-written `reports/discussion.md`.
Tested on the smoke results:
```bash
./.venv/Scripts/leanrules.exe report --results runs/smoke_results.jsonl
```
**Problem:** `ValueError: 'runs\\smoke_results.jsonl' is not in the subpath of 'E:\\...\\LeanRules'`. A
relative path cannot be made relative to an absolute one. **Fix:** `.resolve()` the path first.

**Problem: the safety check blocked the big run.** The first attempt to start 70 runs in the background was
refused by the coding assistant's auto-mode safety check, because the settings had changed after the
checkpoint and the user had not approved the new spend yet. That was the right call. **Fix:** stop and ask.

---

## Phase 5 — The full run (reduced scope chosen by the user)

### 5.1 Decision at the checkpoint
The user said 70 runs on `gemini-3.8-flash` (about $5–8) was too much for their budget, and chose
**fewer versions + a cheaper model**:
- Conditions: **FULL, TRIMMED, NONE** only (14 tasks x 3 = 42 runs, 1 repeat). The ablation conditions
  (`minus_overview`, `minus_nonstandard`) are built and ready (`artifacts/contexts/`) but were **not run**.
  This is a deliberate gap against item (e) of the brief.
- Agent model: **`gemini-3.5-flash-lite`**. It is a stable model that supports function calling (checked at
  https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite) and Google describes it as made
  for "high-volume agentic workflows". Price on 2026-11-30: input $0.30, output incl. thinking $2.50,
  cached input $0.03 per 1M tokens. `gemini-3.1-flash-lite` is a bit cheaper, but the newer 3.5 model was
  preferred so the agent is less likely to fail everything (the difference is only cents for 42 runs).
- The labels and trimmed file from Phase 3 (made with `gemini-3.8-flash`) were kept; they were not
  re-labelled with Flash-Lite. Both are allowed Flash-family models.
- Budget cap lowered to **$3 total** (about $0.72 already spent). Step limit 40 and the "several tools per
  turn" sentence from 4.8 are used.

### 5.2 Code changes for two models
Prices now live per model in `config.yaml` (`pricing.models.<name>`); `pricing.prices_for()` picks the
right one, and the budget guard prices every ledger line with the model that made it. Without this, the
old 3.8-Flash calls would have been re-priced at Flash-Lite prices and the budget would have been wrong.
The report shows the agent model and step limit taken from the run records themselves.
Unit tests: `42 passed`.

### 5.3 The run
```powershell
.\.venv\Scripts\leanrules.exe eval --conditions full,trimmed,none --repeats 1 --workers 4
```
The first lines of `runs/full_run.log`:
```
runs planned: 42 (skipping 0 already completed) -> ...\runs\results.jsonl
[1/42] t03_budget_remaining__full__r1     PASS hidden 1/1 check ok steps  8 tok   26225 $0.0100 12s (finish)
[2/42] t01_monthly_keys__full__r1         PASS hidden 2/2 check ok steps  9 tok   38624 $0.0145 16s (finish)
...
[33/42] t04_split_expense__none__r1       fail hidden 2/3 check ok steps 28 tok  327801 $0.0634 64s (finish)
[34/42] t06_usage_report__none__r1        fail hidden 0/2 check ok steps 23 tok  167952 $0.0498 52s (finish)
[41/42] t11_payment_method__none__r1      fail hidden 2/3 check ok steps 22 tok  160252 $0.0371 40s (finish)
...
budget after: {'calls': 842, ..., 'total_tokens': 6129138, 'cost_usd': 1.913734}
```
All 42 runs completed (0 errors, 0 missing, no run hit the 40-step limit), in about 10 minutes with 4 workers.
No 429 rate-limit errors happened. The other 39 runs passed.

---

## Phase 6 — Report and final verification

### 6.1 Report
```powershell
.\.venv\Scripts\leanrules.exe report
```
`wrote ...\reports\report.md and ...\reports\results.csv (42 runs, 0 missing)`

| Condition | Success | Rule tasks | No-rule tasks | Input tok/run | Output tok/run | Thinking tok/run | Cost/run | Time/run | Steps/run |
|---|---|---|---|---|---|---|---|---|---|
| FULL | 14/14 (100%) | 7/7 | 7/7 | 117,750 | 1,210 | 3,582 | $0.0286 | 28 s | 15.4 |
| TRIMMED | 14/14 (100%) | 7/7 | 7/7 | 117,407 | 1,117 | 4,074 | $0.0292 | 30 s | 16.4 |
| NONE | 11/14 (79%) | 4/7 | 7/7 | 99,902 | 1,190 | 3,749 | $0.0273 | 31 s | 16.9 |

**Checking the surprise before writing the conclusion.** TRIMMED was not cheaper per run. A small script over
the transcripts showed the trim does work per call (first call 2,246 → 1,302 input tokens; mean input per
step 6,530 → 5,963), but step counts vary by several steps between runs, and implicit caching bills the
repeated system prompt at a tenth of the price. So the saving is hidden in the noise. The three NONE
failures were read in `runs/diffs/`; each one is exactly a missing rule (audit-once, basis points, schema
bump). The interpretation is in `reports/discussion.md`, which `leanrules report` includes in `report.md`.

### 6.2 Final checks
- Unit tests: `.\.venv\Scripts\python.exe -m pytest -q tests` → `42 passed`.
- Clean state: the project was copied to an empty folder without `.venv`, `.env`, `runs`, `artifacts`,
  `reports` and `.git`. There, `py -3.12 -m venv .venv`, `pip install -r requirements.txt`,
  `pip install -e . --no-deps`, the unit tests (`42 passed`) and `scripts/verify_tasks_local.py`
  (`ALL TASKS VERIFIED`) all worked. The paid steps (analyze / eval) were not repeated in the copy, to save money.
- No leftover containers: `docker ps -q --filter label=leanrules=1` → nothing.

### 6.3 Definition of done: status
1. All unit tests pass: **yes** (42).
2. Every hidden test fails on the original and passes on the reference: **yes** (34 tests, host and Docker).
3. Full run with real Gemini calls for every task in FULL, TRIMMED, NONE: **yes**, 42/42, nothing missing.
   **Ablation conditions: not run.** The user chose a smaller budget; the ablation files are built and ready.
4. `report.md` + `results.csv` with success, tokens, cost, time, steps, per-task table and an honest conclusion,
   including where results do not match the paper: **yes**.
5. Re-runnable from a clean state with the README commands: **yes** for the free steps (tested); the paid steps
   use the same commands and were run once in this folder.
6. BUILD_LOG.md complete: **yes**.

### 6.4 Total API usage for the whole project (from `runs/usage_ledger.jsonl`)
842 calls (161 on gemini-3.8-flash for the labeller, test call and smoke test; 681 on gemini-3.5-flash-lite for
the evaluation), 6,129,138 total tokens (5,819,550 input, of which 3,479,739 cached; 62,138 output; 247,450
thinking), **$1.91** at paid list prices.

### All real problems in one list
1. PowerShell blocks `Activate.ps1` → call `.venv\Scripts\python.exe` directly.
2. The model list does not show function-calling support → check the model page and make a real tool call.
3. Long Bash heredocs containing "₹" failed → write files with an editor.
4. pytest refuses paths containing `[...]` (folder "...[Email]...") and silently ran 0 tests → copy the tests to a temp folder; treat 0 tests as a failure.
5. Windows `write_text` writes CRLF → pass `newline="\n"`.
6. Windows console cp1252 cannot print "—"/"₹" → `sys.stdout.reconfigure(encoding="utf-8")`.
7. A `sed` edit inserted a real newline into Python code → edit code with an editor.
8. Splitter list rendering bug → per-list `list_id`.
9. Gemini 3 needs its thought signatures back → append the model's own `Content` unchanged.
10. HTTP 402 "prepayment credits are depleted" mid-run → user added credit; 401/402/403 now stop the run cleanly and it resumes.
11. A 25-step limit cut runs off while exploring → raised to 40, plus "you may call several tools per turn".
12. `Path.relative_to` failed on a relative path → `.resolve()` first.
13. Budget too small for the planned 70 runs → reduced to 3 conditions on a Flash-Lite model; prices stored per model so old calls stay correctly priced.
