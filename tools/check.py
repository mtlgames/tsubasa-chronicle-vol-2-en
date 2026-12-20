"""One-command check (pre-commit hook): every test, plus the script lint once script/ exists.

    python -X utf8 tools/check.py
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-X", "utf8"]

steps = []
if (ROOT / "tests").is_dir():
    steps.append(PY + ["-m", "unittest", "discover", "-s", "tests", "-t", "."])
if (ROOT / "script").is_dir():
    steps.append(PY + ["tools/batches.py", "lint"])

for cmd in steps:
    print("$", " ".join(cmd[2:]), flush=True)
    if subprocess.run(cmd, cwd=ROOT).returncode:
        sys.exit(1)
print("check: ok")
