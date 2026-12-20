"""Phase 3 check: rebuild the dump with no edits and verify the result is byte-identical to the original.

    python -X utf8 tools/identity_check.py
"""
import hashlib
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build  # noqa: E402


def main():
    orig_path = build.ROM
    if not orig_path.is_file():
        print("identity: FAIL: missing dump %s" % orig_path)
        return 1
    orig = orig_path.read_bytes()
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "identity.nds"
        build.build(out)
        built = out.read_bytes()
    if built != orig:
        n = min(len(built), len(orig))
        first = next((i for i in range(n) if built[i] != orig[i]), n)
        diffs = sum(1 for i in range(n) if built[i] != orig[i])
        print("identity: FAIL: lengths %#x vs %#x, %d differing bytes, first at %#x"
              % (len(built), len(orig), diffs, first))
        return 1
    print("identity: ok: %d bytes byte-identical, sha1 %s" % (len(built), hashlib.sha1(built).hexdigest()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
