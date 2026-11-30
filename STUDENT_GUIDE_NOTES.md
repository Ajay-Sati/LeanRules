# LeanRules — Student Guide Notes

Twelve build steps, in order. Each step says what to build, why, and how you know it works.

## 1. Set up the project safely
Create a project folder, a Python virtual environment and a `.gitignore` that lists `.env` before you do anything else, then put your Gemini API key in `.env`. You do this first because a key that once reaches a git commit is very hard to remove. Install the Google GenAI SDK, python-dotenv, Pydantic, PyYAML and pytest, and save the exact versions in `requirements.txt`. It works when `git status --ignored` shows `.env` as ignored and the venv's Python starts without errors. On Windows, call the venv's `python.exe` directly instead of "activating" the venv; this avoids PowerShell's script-blocking error.

## 2. Pick the model with real evidence
Ask the Gemini API to list the models your key can use, keep only Flash or Flash-Lite models, and read Google's model page to confirm that the one you want supports function calling and structured output. Then read the official pricing page and write the prices, the page address and today's date into a config file. You need the prices because every cost number in your final report is calculated from them. It works when one tiny test call asks the model to use a simple "add two numbers" tool and the answer contains that tool call plus real token counts from the response.

## 3. Build the safety net before spending money
Write one small wrapper that every model call must go through. It checks a budget (maximum calls, tokens and dollars, read from the config), retries rate-limit errors with growing waits, stops the whole run on "no credit" or "bad key" errors, and appends every call's token counts to a ledger file. Because the ledger is re-read at start-up, the limits hold across crashes and restarts. It works when unit tests with a fake client show that the cap stops calls, a 429 is retried, and a 402 is not.

## 4. Create a small practice repository with real conventions
Build a small Python library (here, an expense tracker with twelve modules and its own tests) that has a few unusual project rules a normal developer would not guess. Examples: money is stored as whole paise, user dates must go through a helper that accepts DD/MM/YYYY, and every change must write exactly one audit entry. Add a project check script that CI would run. These rules are what make the experiment meaningful: if nothing unusual exists, an instruction file cannot help. It works when the project check passes on the untouched repository.

## 5. Write a deliberately bloated CLAUDE.md
Write an instruction file of about a hundred lines that looks like real-world files: a long history and vision, a list of every module, a roadmap, advice that is obvious from the code, repeated reminders, and, hidden among all that, the few rules and commands that really matter. Keep this file out of the agent's container, so that the only way the agent sees it is through its instructions. It works when you can point to each important rule and to plenty of text that is clearly just background.

## 6. Write the tasks, hidden tests and reference solutions
Write about fourteen plain-English tasks: half are bug fixes or features that need no special rules, and half can only be solved correctly by following the hidden rules. For each task write hidden tests that decide pass or fail, plus your own correct solution, and keep both outside the practice repository. It works when every hidden test fails on the original code and passes on your solution. As an extra design check, write a "sensible but rule-ignorant" solution for each rule task; the hidden tests must fail it, otherwise the rules don't really matter. Always check that pytest collected more than zero tests: here, a folder name containing square brackets silently made pytest run nothing.

## 7. Split the instruction file into single rules
Write a splitter that turns the Markdown file into a list of rules: each bullet is one rule, each sentence of a paragraph is one rule, and each code block is one rule, with the heading it belongs to. Keep the document structure, so you can rebuild the file from any subset of rules. It works when rebuilding the file from all of its rules gives back exactly the original text. Watch out for Windows line endings: write files with plain newlines on purpose.

## 8. Label each rule with structured output
Define the six labels (overview, non-standard practice, command or tooling, duplicate, obvious from code, other) as a Pydantic schema, and ask Gemini to return JSON that must match it. Give the model a compact view of the repository (file tree, config files and an outline of the code), so it can judge what is obvious from the code. Validate the answer with Pydantic, ask again for any rules the model skipped, and make every duplicate point to an earlier rule. It works when every rule has one label and a one-line reason, and when you read the list and agree with it.

## 9. Produce the trimmed file and the ablation files
Rebuild the instruction file keeping only the non-standard rules and the commands, and remove any heading that ends up empty. Also build "full minus one group" versions for the ablation, and remember to remove repeated reminders of the removed group too, or they leak back in. It works when the trimmed file is much shorter but still contains every rule that a task depends on.

## 10. Build a minimal coding agent and a sandbox
Make a Docker image of the practice repository and start a fresh container for every run, with no network access. Write an agent loop: the instruction file goes into the system prompt, the model gets tools to list, read, write and edit files and to run shell commands inside the container, and the loop stops when the model calls "finish" or reaches a step limit. With Gemini 3 models, send the model's own response back unchanged in the history, because it carries hidden "thought signatures" the model needs. It works when, on one easy task, the transcript shows sensible tool calls and the container ends up with a correct change.

## 11. Build the evaluation harness and run a smoke test
For every task and condition, run the agent in a fresh container, save its diff and transcript, put back the original tests (so nobody can pass by deleting tests), copy in the hidden tests, run them together with the project check, and append the result to a results file straight away. On restart, skip the runs that already finished. Run a small smoke test (two tasks, three conditions) and read the transcripts before the big run. Here, that showed that the step limit was too tight and that the account's credit could run out mid-run. It works when the smoke results are sensible and a stopped run resumes without redoing finished work.

## 12. Run the experiment and write an honest report
Estimate the cost from the smoke test, agree a budget, then run all tasks in all conditions with the budget cap switched on. Turn the results into a table per condition (success rate, input, output and thinking tokens, cost, time and steps), a per-task pass/fail grid, a list of any missing runs with the reason, and a short plain-English conclusion. Compare your result with the paper even when it disagrees, and say how small samples limit what you can claim. It works when every number in the report can be traced back to a real run in the results file and to real calls in the ledger.
