"""Phase 2 check (no LLM, runs on the host venv):
for every task, the hidden tests must FAIL on the original repo (every single test function) and
PASS on the reference solution, and the reference solution must also pass the project check
(tools/check.py = no-float lint + visible tests)."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from leanrules.config import ROOT  # noqa: E402
from leanrules.results import parse_junit  # noqa: E402
from leanrules.tasks import apply_edits, load_edits, load_tasks  # noqa: E402

PY = sys.executable


def run_hidden(repo: Path, hidden: Path, xml: Path) -> dict:
    subprocess.run([PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(hidden),
                    f"--junitxml={xml}", "--rootdir", str(repo)],
                   cwd=repo, capture_output=True, text=True, encoding="utf-8")
    return parse_junit(xml.read_text(encoding="utf-8") if xml.exists() else "")


def main() -> int:
    ok_all = True
    for task in load_tasks():
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            repo = tmp / "repo"
            shutil.copytree(ROOT / "testrepo", repo, ignore=shutil.ignore_patterns(
                "CLAUDE.md", "__pycache__", ".pytest_cache"))
            hidden_dir = tmp / "hidden"
            hidden_dir.mkdir()
            shutil.copy(task.hidden_test, hidden_dir / "test_hidden.py")

            before = run_hidden(repo, hidden_dir / "test_hidden.py", tmp / "before.xml")
            apply_edits(repo, load_edits(task))
            after = run_hidden(repo, hidden_dir / "test_hidden.py", tmp / "after.xml")
            check = subprocess.run([PY, "tools/check.py"], cwd=repo, capture_output=True,
                                   text=True, encoding="utf-8")

            fails_before = before["tests"] > 0 and before["passed"] == 0
            passes_after = after["tests"] > 0 and after["passed"] == after["tests"]
            ok = fails_before and passes_after and check.returncode == 0
            ok_all &= ok
            print(f"{task.id:26s} original: {before['passed']}/{before['tests']} pass   "
                  f"reference: {after['passed']}/{after['tests']} pass   "
                  f"project check on reference: {'PASS' if check.returncode == 0 else 'FAIL'}   "
                  f"{'OK' if ok else 'PROBLEM'}")
            if not ok:
                print(check.stdout[-1500:])
                for name, status in after["cases"].items():
                    print("   ", status, name)
    print("ALL TASKS VERIFIED" if ok_all else "SOME TASKS HAVE PROBLEMS")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
