"""Phase 5 check: marker ROM builds + build/text.tsv passes the skill box gate against docs/boxes.tsv.

    python -X utf8 tools/phase5_check.py
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import marker_build  # noqa: E402
import make_text_tsv  # noqa: E402
from skill import SKILL  # noqa: E402


def main():
    # Marker ROM must be buildable from committed script/ + tools.
    out = marker_build.build_marker()
    if not out.is_file() or out.stat().st_size < 0x1000000:
        print("phase5: FAIL: marker ROM missing/short")
        return 1
    n = make_text_tsv.write_text_tsv()
    if n < 11000:
        print("phase5: FAIL: text.tsv has only", n, "rows")
        return 1
    boxes = Path(SKILL) / "scripts" / "boxes.py"
    r = subprocess.run([sys.executable, "-X", "utf8", str(boxes),
                        "build/text.tsv", "docs/boxes.tsv", "--root", "."],
                       cwd=ROOT)
    if r.returncode:
        print("phase5: FAIL: boxes.py exited", r.returncode)
        return 1
    print("phase5: ok: marker build + box gate green")
    return 0


if __name__ == "__main__":
    sys.exit(main())
