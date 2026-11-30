# LeanRules

Trim bloated `CLAUDE.md` / `AGENTS.md` files and measure whether the trim helped.

Background: a February 2026 ETH Zurich study ([arXiv 2602.11988](https://arxiv.org/abs/2602.11988)) found
that context files for coding agents usually do not raise task success but raise inference cost by
more than 20%. LeanRules splits an instruction file into single rules, labels every rule with Gemini
(structured output validated by Pydantic), writes a trimmed file, and then runs a coding agent on real
tasks with the FULL file, the TRIMMED file and NO file, each task in a fresh Docker container, graded by
hidden tests.

Results of the run in this repo: [`reports/report.md`](reports/report.md). Full build diary: [`BUILD_LOG.md`](BUILD_LOG.md).

## Folder layout

| Path | What it is |
|---|---|
| `leanrules/` | the tool: splitter, labeller, trimmer, agent, Docker wrapper, harness, report, CLI |
| `tests/` | unit tests for LeanRules (mocks are used only here) |
| `testrepo/` | the practice repo "ledgerlite" + its deliberately bloated `CLAUDE.md` |
| `tasks/` | 14 tasks: `tasks.yaml` (statements), `<id>/test_hidden.py`, `<id>/solution.py` (reference) |
| `docker/` | Dockerfile for the practice repo (CLAUDE.md is excluded from the image) |
| `artifacts/` | `labels.json`, `CLAUDE.trimmed.md`, `contexts/<condition>.md` |
| `runs/` | `results.jsonl`, `usage_ledger.jsonl` (every model call), diffs, transcripts |
| `reports/` | `report.md`, `results.csv` |
| `config.yaml` | model, prices (with source and date), budget caps, agent settings |

## Requirements

Windows / macOS / Linux with Python 3.12, Docker Desktop (Linux containers) and a Gemini API key.

## Run everything from a clean state (PowerShell on Windows)

1. Put your key in a file called `.env` in this folder (it is git-ignored):
   `GEMINI_API_KEY=your-key-here`
2. Create the virtual environment and install pinned packages and the CLI:
   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe -m pip install -e . --no-deps
   ```
3. Run the unit tests:
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -q tests
   ```
4. Check the tasks without any API calls (hidden tests fail on the original repo, pass on the reference):
   ```powershell
   .\.venv\Scripts\python.exe scripts\verify_tasks_local.py
   .\.venv\Scripts\python.exe scripts\verify_naive.py
   ```
5. Build the Docker image and verify grading inside Docker:
   ```powershell
   docker build -f docker/Dockerfile -t leanrules-testrepo:latest testrepo
   .\.venv\Scripts\leanrules.exe verify
   ```
6. Label and trim the bloated file (1 Gemini call):
   ```powershell
   .\.venv\Scripts\leanrules.exe analyze testrepo/CLAUDE.md --repo testrepo
   .\.venv\Scripts\leanrules.exe trim testrepo/CLAUDE.md
   ```
7. Run the evaluation (42 runs, about $1 with gemini-3.5-flash-lite). It can be stopped and restarted;
   finished runs are skipped:
   ```powershell
   .\.venv\Scripts\leanrules.exe eval --conditions full,trimmed,none --workers 4
   ```
   Optional ablations: add `minus_overview,minus_nonstandard,minus_commands` to `--conditions`.
8. Build the report:
   ```powershell
   .\.venv\Scripts\leanrules.exe report
   ```
9. See what has been spent so far: `.\.venv\Scripts\leanrules.exe budget`

To start completely fresh, delete `runs/` (results and the usage ledger) and `artifacts/` first.
Note that the budget caps in `config.yaml` count everything in `runs/usage_ledger.jsonl`.

## Safety features

- The API key is read from `.env` with python-dotenv and never printed or written anywhere.
- Hard caps on calls, tokens and dollars (`config.yaml` → `budget`), checked before every call.
- HTTP 429/5xx are retried with exponential backoff; 401/402/403 (bad key, no credit) stop the run cleanly.
- Every result is written to JSONL as soon as it finishes, so a crashed run resumes without repeating work.
- Agent containers have no network access, 1 GB memory and 1 CPU.
