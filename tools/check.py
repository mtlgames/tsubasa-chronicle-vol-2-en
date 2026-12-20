"""One-command check (pre-commit hook): unit tests, script lint, box width gate, and graphics rectcover.

    python -X utf8 tools/check.py
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402
import make_text_tsv  # noqa: E402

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
if (ROOT / "gfx").is_dir() and (ROOT / "tools/rectcover_check.py").exists():
    steps.append(PY + ["tools/rectcover_check.py"])

for cmd in steps:
    print("$", " ".join(cmd[2:]), flush=True)
    if subprocess.run(cmd, cwd=ROOT).returncode:
        sys.exit(1)

# Width gate via boxes.py into a temp TSV so pre-commit never churns build/
if (ROOT / "docs/boxes.tsv").exists() and (ROOT / "script").is_dir():
    with tempfile.TemporaryDirectory() as td:
        tmp_tsv = Path(td) / "text.tsv"
        make_text_tsv.write_text_tsv(tmp_tsv)
        cmd = PY + [f"{SKILL}/scripts/boxes.py", str(tmp_tsv), "docs/boxes.tsv"]
        print("$ boxes.py <tmp>/text.tsv docs/boxes.tsv", flush=True)
        if subprocess.run(cmd, cwd=ROOT).returncode:
            sys.exit(1)

print("check: ok")
