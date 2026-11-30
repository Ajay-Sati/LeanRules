"""Evaluation harness: task x condition x repeat, each in a fresh container, graded by hidden tests.

Grading (after the agent has finished):
  1. save the agent's diff (git) for later inspection,
  2. restore the ORIGINAL visible tests, tools and pyproject (an agent must not pass by editing them),
  3. copy in the hidden tests (never visible to the agent) and run them,
  4. run the project check `python tools/check.py` (no-float lint + visible tests),
  success = all hidden tests pass AND the project check passes.
Each finished run is appended to the results JSONL immediately; completed runs are skipped on resume.
"""
from __future__ import annotations

import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .agent import RepoTools, run_agent, transcript_json
from .budget import BudgetExceeded
from .config import ROOT, load_config
from .docker_env import Container, cleanup_stale_containers
from .pricing import cost_usd, prices_for
from .results import all_passed, append_jsonl, parse_junit, read_jsonl
from .tasks import Task, apply_edits, load_edits, load_tasks

CONTEXTS_DIR = ROOT / "artifacts" / "contexts"
RUNS_DIR = ROOT / "runs"

GRADE_RESTORE = ("git checkout -q HEAD -- tests tools pyproject.toml && git clean -fdq tests tools "
                 "&& find . -name __pycache__ -type d -prune -exec rm -rf {} +")
HIDDEN_CMD = ("python -m pytest -q -p no:cacheprovider /hidden/test_hidden.py --rootdir /repo "
              "--junitxml=/tmp/hidden.xml > /tmp/hidden.log 2>&1; cat /tmp/hidden.xml")


def run_id_for(task_id: str, condition: str, repeat: int) -> str:
    return f"{task_id}__{condition}__r{repeat}"


def load_context(condition: str) -> str:
    path = CONTEXTS_DIR / f"{condition}.md"
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Run `leanrules analyze` and `leanrules trim` first.")
    return path.read_text(encoding="utf-8")


def grade(container: Container, task: Task) -> dict:
    """Grade the current state of /repo in the container."""
    _, diff = container.exec("git add -A && git diff --cached HEAD -- . ':(exclude)*.pyc'")
    container.exec(GRADE_RESTORE)
    container.exec("mkdir -p /hidden")
    container.write_file("/hidden/test_hidden.py", task.hidden_test.read_text(encoding="utf-8"))
    _, xml = container.exec(HIDDEN_CMD, timeout=180)
    hidden = parse_junit(xml[xml.find("<?xml"):] if "<?xml" in xml else "")
    check_code, check_out = container.exec("python tools/check.py", timeout=180)
    return {
        "hidden": {k: v for k, v in hidden.items()},
        "hidden_pass": all_passed(hidden),
        "check_pass": check_code == 0,
        "check_tail": check_out[-800:],
        "success": all_passed(hidden) and check_code == 0,
        "diff": diff,
    }


def run_one(task: Task, condition: str, repeat: int, cfg: dict, gemini) -> dict:
    run_id = run_id_for(task.id, condition, repeat)
    context = load_context(condition)
    a = cfg["agent"]
    record = {"run_id": run_id, "task": task.id, "task_kind": task.kind, "needs_rules": task.needs_rules,
              "condition": condition, "repeat": repeat, "model": gemini.model,
              "context_chars": len(context), "max_steps": a["max_steps"],
              "thinking_level": cfg["model"]["agent_thinking_level"],
              "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
    t0 = time.time()
    with Container(cfg["eval"]["docker_image"]) as container:
        tools = RepoTools(container, a["tool_output_max_chars"], a["command_timeout_seconds"])
        res = run_agent(task.statement, context, tools, gemini, max_steps=a["max_steps"],
                        thinking_level=cfg["model"]["agent_thinking_level"],
                        temperature=cfg["model"]["temperature"], purpose=f"agent:{run_id}")
        g = grade(container, task)
    (RUNS_DIR / "diffs").mkdir(parents=True, exist_ok=True)
    (RUNS_DIR / "transcripts").mkdir(parents=True, exist_ok=True)
    (RUNS_DIR / "diffs" / f"{run_id}.patch").write_text(g.pop("diff"), encoding="utf-8", newline="\n")
    (RUNS_DIR / "transcripts" / f"{run_id}.jsonl").write_text(transcript_json(res), encoding="utf-8",
                                                               newline="\n")
    record.update({
        "status": "ok",
        "success": g["success"], "hidden_pass": g["hidden_pass"], "check_pass": g["check_pass"],
        "hidden_passed": g["hidden"]["passed"], "hidden_total": g["hidden"]["tests"],
        "hidden_cases": g["hidden"]["cases"], "check_tail": g["check_tail"],
        "steps": res.steps, "tool_calls": res.tool_calls, "stop_reason": res.stop_reason,
        "summary": res.summary, **{f"tok_{k}": v for k, v in res.usage.to_dict().items()},
        "cost_usd": round(cost_usd(res.usage, prices_for(cfg["pricing"], gemini.model)), 6),
        "agent_seconds": round(res.seconds, 2), "total_seconds": round(time.time() - t0, 2),
    })
    return record


def run_eval(conditions: list[str], task_ids: list[str] | None = None, repeats: int | None = None,
             workers: int = 1, results_file: str | None = None) -> int:
    from .gemini import GeminiClient, is_fatal

    cfg = load_config()
    repeats = repeats or cfg["eval"]["repeats"]
    results_path = Path(results_file) if results_file else ROOT / cfg["eval"]["results_file"]
    tasks = load_tasks()
    if task_ids:
        unknown = set(task_ids) - {t.id for t in tasks}
        if unknown:
            print(f"unknown task ids: {sorted(unknown)}")
            return 2
        tasks = [t for t in tasks if t.id in task_ids]
    for c in conditions:
        load_context(c)  # fail early if a context file is missing

    done = {r["run_id"] for r in read_jsonl(results_path) if r.get("status") == "ok"}
    plan = [(t, c, r) for r in range(1, repeats + 1) for c in conditions for t in tasks
            if run_id_for(t.id, c, r) not in done]
    print(f"runs planned: {len(plan)} (skipping {len(done)} already completed) -> {results_path}")
    removed = cleanup_stale_containers()
    if removed:
        print(f"removed {removed} stale container(s) from an earlier interrupted run")
    gemini = GeminiClient(cfg)
    print(f"budget before: {gemini.guard.summary()}")
    stop = threading.Event()
    counter = {"n": 0}
    lock = threading.Lock()

    def work(item):
        task, cond, rep = item
        if stop.is_set():
            return None
        rid = run_id_for(task.id, cond, rep)
        try:
            rec = run_one(task, cond, rep, cfg, gemini)
        except BudgetExceeded as e:
            stop.set()
            print(f"BUDGET CAP REACHED during {rid}: {e}. Stopping cleanly; this run is not saved.")
            return None
        except Exception as e:
            if is_fatal(e):  # e.g. HTTP 402 "prepayment credits are depleted": stop everything
                stop.set()
                print(f"FATAL API ERROR during {rid}: {str(e)[:300]}\nStopping cleanly; this run is "
                      "not saved. Fix the account problem, then run the same command again to resume.")
                return None
            # other infrastructure errors are recorded, and retried on the next resume
            rec = {"run_id": rid, "task": task.id, "condition": cond, "repeat": rep, "status": "error",
                   "error": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc()[-2000:]}
        append_jsonl(results_path, rec)
        with lock:
            counter["n"] += 1
            n = counter["n"]
        if rec["status"] == "ok":
            print(f"[{n}/{len(plan)}] {rid:45s} {'PASS' if rec['success'] else 'fail'} "
                  f"hidden {rec['hidden_passed']}/{rec['hidden_total']} check "
                  f"{'ok' if rec['check_pass'] else 'X'} steps {rec['steps']:2d} "
                  f"tok {rec['tok_total_tokens']:7d} ${rec['cost_usd']:.4f} {rec['agent_seconds']:.0f}s "
                  f"({rec['stop_reason']})", flush=True)
        else:
            print(f"[{n}/{len(plan)}] {rid:45s} ERROR {rec['error'][:200]}", flush=True)
        return rec

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        for fut in as_completed([pool.submit(work, item) for item in plan]):
            fut.result()
    print(f"budget after: {gemini.guard.summary()}")
    return 1 if stop.is_set() else 0


def verify_references_in_docker(task_ids: list[str] | None = None) -> int:
    """No-LLM check of the grading path: original repo must fail, reference solution must succeed."""
    import shutil
    import tempfile

    cfg = load_config()
    ok_all = True
    for task in load_tasks():
        if task_ids and task.id not in task_ids:
            continue
        with Container(cfg["eval"]["docker_image"]) as c:
            before = grade(c, task)
        with Container(cfg["eval"]["docker_image"]) as c, tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            shutil.copytree(ROOT / "testrepo", repo, ignore=shutil.ignore_patterns("__pycache__", "CLAUDE.md"))
            edits = load_edits(task)
            apply_edits(repo, edits)
            for rel in sorted({e[0] for e in edits}):
                c.write_file(f"/repo/{rel}", (repo / rel).read_text(encoding="utf-8"))
            after = grade(c, task)
        ok = (not before["success"]) and before["hidden"]["passed"] == 0 and after["success"]
        ok_all &= ok
        print(f"{task.id:26s} original: hidden {before['hidden']['passed']}/{before['hidden']['tests']} "
              f"success={before['success']}   reference: hidden {after['hidden']['passed']}/"
              f"{after['hidden']['tests']} check={after['check_pass']} success={after['success']}   "
              f"{'OK' if ok else 'PROBLEM'}", flush=True)
    print("DOCKER GRADING VERIFIED" if ok_all else "DOCKER GRADING HAS PROBLEMS")
    return 0 if ok_all else 1
