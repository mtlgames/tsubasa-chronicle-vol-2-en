"""Phase 4 extraction tests: table coverage, token roundtrip, and full script check."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import extract  # noqa: E402
import extract_check  # noqa: E402


class TestExtract(unittest.TestCase):
    def test_table_has_all_glyphs_unique(self):
        table = extract.load_table()
        values = []
        for g in range(0x700):
            key = bytes([g & 0xFF, g >> 8])
            self.assertIn(key, table.dec, f"missing glyph {g:#06x}")
            v = table.dec[key]
            self.assertEqual(len(v), 1)
            values.append(v)
        self.assertEqual(len(set(values)), 1792)
        self.assertEqual(len([g for g in range(0x179, 0x700) if bytes([g & 0xFF, g >> 8]) in table.dec]), 1415)
        self.assertIn(bytes([0xFF, 0xFF]), table.ctrl)

    def test_token_and_table_roundtrip(self):
        table = extract.load_table()
        samples = [
            ("あ[nl]い", "dialogue"),
            ("[color:1]あ[wait:02]い[nl][nl]う", "dialogue"),
            ("[auto:01][speed:04][call:00102][var:00000][ui:000][close:000]", "dialogue"),
            ("[fx4][fx8][fx16][waitinput][flag6][dyn]", "dialogue"),
            ("[u0]あ[u1]い[u2]う[u3]え[u5]お", "ui"),
            ("[ph1000][ph1014][ph2000]", "ui"),
        ]
        for jp, mode in samples:
            raw = extract.encode_jp(table, jp, mode)
            self.assertTrue(raw.endswith(b"\xff\xff"))
            text, used = table.decode(raw)
            self.assertEqual(used, len(raw))
            self.assertEqual(table.encode(text), raw)
            self.assertEqual(extract.table_text_to_jp(text, mode), jp)

    def test_extraction_check_green(self):
        if not extract.ROM_PATH.is_file():
            self.skipTest("original dump not in rom/")
        self.assertEqual(extract_check.run_checks(verbose=False), 0)


if __name__ == "__main__":
    unittest.main()
