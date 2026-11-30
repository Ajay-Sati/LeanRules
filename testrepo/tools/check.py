"""The project check that CI runs: the no-float lint, then the test suite."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    lint = subprocess.run([sys.executable, str(ROOT / "tools" / "check_no_float.py")], cwd=ROOT)
    tests = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests"], cwd=ROOT)
    ok = lint.returncode == 0 and tests.returncode == 0
    print("CHECK PASSED" if ok else "CHECK FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
