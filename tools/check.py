"""One-command check (pre-commit hook): every test, plus the script lint once script/ exists.

    python -X utf8 tools/check.py
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-X", "utf8"]


def any_english():
    """True once translation has started (or keep_jp.txt exists), so lint is strict then."""
    if (ROOT / "script/keep_jp.txt").exists():
        return True
    for p in (ROOT / "script").rglob("*.json"):
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        entries = doc.get("entries", []) if isinstance(doc, dict) else doc
        if any(isinstance(e, dict) and str(e.get("en", "")).strip() for e in entries):
            return True
    return False


steps = []
if (ROOT / "tests").is_dir():
    steps.append(PY + ["-m", "unittest", "discover", "-s", "tests", "-t", "."])
if (ROOT / "script").is_dir():
    # Extraction (phase 4) creates script JSON with empty en before translation starts.
    # Until any English exists, check the shipped entries (none yet) non-strictly;
    # once translation begins lint is strict about every untranslated JP entry.
    steps.append(PY + ["tools/batches.py", "lint" if any_english() else "check"])

for cmd in steps:
    print("$", " ".join(cmd[2:]), flush=True)
    if subprocess.run(cmd, cwd=ROOT).returncode:
        sys.exit(1)
print("check: ok")
