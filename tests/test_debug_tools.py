"""Unit tests for Phase 2 debug tools (save.py, scenes.tsv, warp.lua, msgview.lua)."""
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "debug"))
import save  # noqa: E402


class TestDebugTools(unittest.TestCase):
    def test_save_editor_checksum_and_fields(self):
        # Use game-written work/saves/base.dsv when present, else synthesize a valid 8,314 B .dsv buffer
        base = ROOT / "work" / "saves" / "base.dsv"
        with tempfile.TemporaryDirectory() as td:
            if base.is_file():
                src = base
            else:
                buf = bytearray(b"\xFF" * save.EEPROM_SIZE)
                buf[save.SAVE_OFF : save.SAVE_OFF + 4] = b"1100"
                buf[save.SAVE_OFF + 0x320] = 1
                save.fix_checksum(buf)
                buf += b"|<--Snip" + b"\x00" * 114
                src = Path(td) / "synthetic.dsv"
                src.write_bytes(buf)
            ok, info = save.verify_save(src.read_bytes())
            self.assertTrue(ok, f"base save invalid: {info}")

            out = Path(td) / "edited.dsv"
            rc = save.main([str(src), "-o", str(out), "--world", "4", "--stage", "2", "--stress"])
            self.assertEqual(rc, 0)
            ok2, info2 = save.verify_save(out.read_bytes())
            self.assertTrue(ok2, f"edited.dsv invalid: {info2}")
            self.assertEqual(info2["world"], 4)
            self.assertEqual(info2["stage"], 2)
            self.assertEqual(info2["money"], 999999)
            self.assertEqual(info2["level"], 99)
            self.assertEqual(info2["hp"], "999/999")
            self.assertTrue(info2["non_empty"])

    def test_scenes_tsv_matches_warp_lua(self):
        warp_src = (ROOT / "tools" / "debug" / "warp.lua").read_text(encoding="utf-8")
        scenes_path = ROOT / "tools" / "debug" / "scenes.tsv"
        seen = set()
        for lineno, line in enumerate(scenes_path.read_text(encoding="utf-8").splitlines(), 1):
            stripped = line.split("#", 1)[0].strip()
            if not stripped:
                continue
            cols = stripped.split("\t")
            self.assertIn(len(cols), (2, 3), f"scenes.tsv:{lineno} bad column count: {cols!r}")
            name, flag = cols[0], cols[1]
            self.assertNotIn(name, seen, f"duplicate scene {name}")
            seen.add(name)
            self.assertRegex(flag, r"^0x[0-9A-Fa-f]+=0x[0-9A-Fa-f]+$")
            self.assertRegex(warp_src, rf"\b{re.escape(name)}\s*=", f"scene {name} missing from warp.lua")
        self.assertGreaterEqual(len(seen), 40)

    def test_msgview_exists(self):
        self.assertTrue((ROOT / "tools" / "debug" / "msgview.lua").is_file())


if __name__ == "__main__":
    unittest.main()
