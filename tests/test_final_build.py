"""Phase 7 build integrity tests: builds into a temp path (never trusts stale build/)."""
import hashlib
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import ndspy.fnt  # noqa: E402
import ndspy.rom  # noqa: E402
import engfont  # noqa: E402
import extract  # noqa: E402
import final_build  # noqa: E402
import gfx  # noqa: E402


def _rom_file_ranges(raw_rom):
    """Return (header_end, arm9_range, ovt_range, fat_range, {fid: (lo, hi)}) for an NDS image."""
    arm9_off = struct.unpack_from("<I", raw_rom, 0x20)[0]
    arm9_sz = struct.unpack_from("<I", raw_rom, 0x2C)[0]
    ovt_off = struct.unpack_from("<I", raw_rom, 0x50)[0]
    ovt_sz = struct.unpack_from("<I", raw_rom, 0x54)[0]
    fat_off = struct.unpack_from("<I", raw_rom, 0x48)[0]
    fat_sz = struct.unpack_from("<I", raw_rom, 0x4C)[0]
    files = {}
    for fid in range(fat_sz // 8):
        lo, hi = struct.unpack_from("<II", raw_rom, fat_off + fid * 8)
        files[fid] = (lo, hi)
    return (0, 0x200), (arm9_off, arm9_off + arm9_sz), (ovt_off, ovt_off + ovt_sz), (fat_off, fat_off + fat_sz), files


class FinalBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        td = Path(cls._td.name)
        cls.out_nds = td / "tsubasa2_en.nds"
        cls.writes_txt = td / "arm9_writes.txt"
        cls.strings_tsv = td / "strings.tsv"
        final_build.build_final(cls.out_nds, verbose=False, write_log=cls.writes_txt, strings_tsv=cls.strings_tsv)
        cls.orig_bytes = extract.ROM_PATH.read_bytes()
        cls.new_bytes = cls.out_nds.read_bytes()
        cls.orig_rom = ndspy.rom.NintendoDSRom(cls.orig_bytes)
        cls.new_rom = ndspy.rom.NintendoDSRom(cls.new_bytes)
        cls.p_orig_arm9 = td / "arm9_orig.bin"
        cls.p_new_arm9 = td / "arm9_new.bin"
        cls.p_orig_arm9.write_bytes(bytes(cls.orig_rom.arm9))
        cls.p_new_arm9.write_bytes(bytes(cls.new_rom.arm9))

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def test_arm9_romdiff_writes_exact(self):
        r = subprocess.run(
            [sys.executable, "-X", "utf8", str(ROOT / "tools/romdiff.py"),
             str(self.p_orig_arm9), str(self.p_new_arm9), "--writes", str(self.writes_txt)],
            cwd=ROOT, capture_output=True, text=True,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_nitrofs_and_decoded_leaves(self):
        expected_ancg = set()
        expected_swf = set()
        for tsv in sorted((ROOT / "gfx").glob("*.tsv")):
            for line in tsv.read_text(encoding="utf-8").splitlines():
                cols = line.split("\t")
                if len(cols) < 3 or cols[0] not in ("ancg", "arm9", "swf"):
                    continue
                if cols[0] == "ancg":
                    expected_ancg.add(cols[1].strip())
                elif cols[0] == "swf":
                    expected_swf.add(int(cols[1].strip()))

        swf_fid = self.orig_rom.filenames.idOf("SWF_DATA/SWF_DATA.R00")
        ancg_fids = {self.orig_rom.filenames.idOf(k): k for k in expected_ancg}
        allowed_fids = set(range(11)) | set(ancg_fids) | {swf_fid}

        self.assertEqual(len(self.orig_rom.files), len(self.new_rom.files))
        changed_fids = set()
        for fid, (a, b) in enumerate(zip(self.orig_rom.files, self.new_rom.files)):
            if bytes(a) != bytes(b):
                changed_fids.add(fid)
        unexpected = changed_fids - allowed_fids
        self.assertFalse(unexpected, f"unexpected NitroFS files modified: {sorted(unexpected)}")
        # Every expected redrawn ANCG and SWF archive must have changed
        self.assertIn(swf_fid, changed_fids)
        for fid, name in ancg_fids.items():
            self.assertIn(fid, changed_fids, f"redrawn ANCG unchanged: {name}")
            dec_o = gfx.decomp_arika(bytes(self.orig_rom.files[fid]))
            dec_n = gfx.decomp_arika(bytes(self.new_rom.files[fid]))
            self.assertEqual(dec_n[:4], b"ANCG", f"bad ANCG magic in {name}")
            self.assertEqual(len(dec_n), len(dec_o), f"decompressed size mismatch in {name}")

        # Verify all 1,241 SWF_DATA.R00 chunks decompress cleanly and only expected_swf changed
        orig_arm9 = bytes(self.orig_rom.arm9)
        new_arm9 = bytes(self.new_rom.arm9)
        old_swf = bytes(self.orig_rom.files[swf_fid])
        new_swf = bytes(self.new_rom.files[swf_fid])
        changed_chunks = set()
        for i in range(1241):
            oo, osz = struct.unpack_from("<II", orig_arm9, 0x93B7C + 8 * i)
            no, nsz = struct.unpack_from("<II", new_arm9, 0x93B7C + 8 * i)
            if i in expected_swf:
                do = gfx.decomp_arika(old_swf[oo:oo + osz])
                dn = gfx.decomp_arika(new_swf[no:no + nsz])
                self.assertEqual(len(dn), len(do), f"swf:{i} decompressed length changed")
                if dn != do:
                    changed_chunks.add(i)
            else:
                self.assertEqual(new_swf[no:no + nsz], old_swf[oo:oo + osz], f"unintended swf:{i} changed")
        self.assertEqual(changed_chunks, expected_swf)

    def test_full_rom_allowed_ranges(self):
        # Full-ROM romdiff: header, arm9 (exact writes verified above), overlay table, and the overlay+NitroFS+FAT
        # tail starting at the first overlay (grown overlays shift arm7/fnt/fat/banner/files, all verified byte-exact
        # at the logical NDS container level in test_nitrofs_and_decoded_leaves).
        hdr_o, arm9_o, ovt_o, fat_o, f_o = _rom_file_ranges(self.orig_bytes)
        hdr_n, arm9_n, ovt_n, fat_n, f_n = _rom_file_ranges(self.new_bytes)
        self.assertEqual(arm9_o, arm9_n)
        self.assertEqual(ovt_o, ovt_n)
        self.assertEqual(fat_o[1] - fat_o[0], fat_n[1] - fat_n[0])
        # ARM7, FNT, icon/banner must be byte-identical
        self.assertEqual(bytes(self.orig_rom.arm7), bytes(self.new_rom.arm7))
        self.assertEqual(bytes(self.orig_rom.iconBanner), bytes(self.new_rom.iconBanner))
        self.assertEqual(ndspy.fnt.save(self.orig_rom.filenames), ndspy.fnt.save(self.new_rom.filenames))
        first_data = min(lo for lo, hi in f_o.values() if hi > lo)
        args = [
            f"{hdr_o[0]:X}-{hdr_o[1] - 1:X}",
            f"{arm9_o[0]:X}-{arm9_o[1] - 1:X}",
            f"{ovt_o[0]:X}-{ovt_o[1] - 1:X}",
            f"{first_data:X}-{len(self.new_bytes) - 1:X}",
        ]
        r = subprocess.run(
            [sys.executable, "-X", "utf8", str(ROOT / "tools/romdiff.py"),
             str(extract.ROM_PATH), str(self.out_nds)] + args,
            cwd=ROOT, capture_output=True, text=True,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_pointers_reserved_glyphs_and_no_unallocated_codes(self):
        entries, _ = final_build.load_entries()
        eff = {eid: final_build.effective_text(e) for eid, e in entries.items()}
        codec = final_build.make_codec(
            [eff[eid] for eid in entries if eid.startswith(("D", "U"))],
            [eff[eid] for eid in entries if eid.startswith("W")],
        )
        valid_gids = set(codec.codes.values()) | final_build.RESERVED_GLYPHS

        # Reserved glyphs preserved verbatim from original font table
        orig_arm9 = bytes(self.orig_rom.arm9)
        new_arm9 = bytes(self.new_rom.arm9)
        for g in final_build.RESERVED_GLYPHS:
            base = engfont.FONT_OFFSET + g * 18
            self.assertEqual(new_arm9[base:base + 18], orig_arm9[base:base + 18], f"reserved glyph {g:#x} altered")

        # Every dialogue pointer lands on valid FFFF-terminated string using only valid_gids
        new_ptrs = struct.unpack_from(f"<{extract.DLG_COUNT}I", new_arm9, extract.DLG_PTR_OFF)
        ov_bytes = {fid: bytes(self.new_rom.files[fid]) for fid in range(11)}
        for mid, va in enumerate(new_ptrs):
            slot = mid // 1100 + 2
            fid = extract.SLOT_FID[slot]
            off = va - extract.OVA
            buf = ov_bytes[fid]
            self.assertTrue(0 <= off < len(buf), f"D{mid:04d} ptr out of range: {va:#x}")
            p = off
            while p + 2 <= len(buf):
                h = struct.unpack_from("<H", buf, p)[0]
                p += 2
                if h == 0xFFFF:
                    break
                if h == 0xFFFE:
                    p += 2  # skip control arg halfword
                    continue
                if h in (0x1000, 0x1014, 0x2000):
                    continue
                self.assertIn(h, valid_gids, f"D{mid:04d} unallocated glyph {h:#x}")
            else:
                self.fail(f"D{mid:04d} missing 0xFFFF terminator")

        # Every UI pointer slot lands on valid FFFF-terminated string using only valid_gids
        orig_ov0_len = len(self.orig_rom.files[0])
        starts, refs, _ = extract.scan_ui_starts(orig_arm9, orig_ov0_len)
        buf0 = ov_bytes[0]
        for old_off, slots in refs.items():
            target_va = struct.unpack_from("<I", new_arm9, slots[0])[0]
            for s in slots[1:]:
                self.assertEqual(struct.unpack_from("<I", new_arm9, s)[0], target_va)
            off = target_va - extract.OVA
            self.assertTrue(0 <= off < len(buf0), f"U{old_off:04X} ptr out of range: {target_va:#x}")
            p = off
            while p + 2 <= len(buf0):
                h = struct.unpack_from("<H", buf0, p)[0]
                p += 2
                if h == 0xFFFF:
                    break
                if h == 0xFFFE:
                    p += 2
                    continue
                if h in (0x1000, 0x1014, 0x2000):
                    continue
                self.assertIn(h, valid_gids, f"U{old_off:04X} unallocated glyph {h:#x}")
            else:
                self.fail(f"U{old_off:04X} missing 0xFFFF terminator")


if __name__ == "__main__":
    unittest.main()
