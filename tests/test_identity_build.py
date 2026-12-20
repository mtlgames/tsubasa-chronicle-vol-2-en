"""Phase 3 identity build test: unpack and repack the dump with no edits; every byte must match."""
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build  # noqa: E402


class TestIdentityBuild(unittest.TestCase):
    def test_rebuild_is_byte_identical_to_dump(self):
        if not build.ROM.is_file():
            self.skipTest("original dump not in rom/")
        orig = build.ROM.read_bytes()
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "identity.nds"
            build.build(out)
            built = out.read_bytes()
        self.assertEqual(len(built), len(orig))
        self.assertEqual(hashlib.sha1(built).hexdigest(), hashlib.sha1(orig).hexdigest())
        self.assertEqual(built, orig)


if __name__ == "__main__":
    unittest.main()
