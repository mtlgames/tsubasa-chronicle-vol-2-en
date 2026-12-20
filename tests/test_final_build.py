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
from ndspy import _common as ndspy_common  # noqa: E402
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
        # Every expected redrawn ANCG and SWF archive must have changed, and ANCG sizes stay below largest orig (49063 B)
        self.assertIn(swf_fid, changed_fids)
        for fid, name in ancg_fids.items():
            self.assertIn(fid, changed_fids, f"redrawn ANCG unchanged: {name}")
            comp_n = bytes(self.new_rom.files[fid])
            self.assertLessEqual(len(comp_n), 49063, f"compressed {name} bloated to {len(comp_n)} B > 49063 B")
            dec_o = gfx.decomp_arika(bytes(self.orig_rom.files[fid]))
            dec_n = gfx.decomp_arika(comp_n)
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
        # ARM7 and FNT must be byte-identical; iconBanner only updates EN title slot (0x340..0x440) + CRC16 (0x02..0x04)
        self.assertEqual(bytes(self.orig_rom.arm7), bytes(self.new_rom.arm7))
        ob, nb = bytes(self.orig_rom.iconBanner), bytes(self.new_rom.iconBanner)
        self.assertEqual(len(ob), len(nb))
        self.assertEqual(ob[0:2], nb[0:2])
        self.assertEqual(ob[4:0x340], nb[4:0x340])
        self.assertEqual(ob[0x440:], nb[0x440:])
        self.assertEqual(nb[0x340:0x440].decode("utf-16le").rstrip("\x00"), "Tsubasa Chronicle Vol. 2\nARIKA")
        self.assertEqual(struct.unpack_from("<H", nb, 2)[0], ndspy_common.crc16(nb[0x20:0x840]))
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

    def test_ui_draw_caps_no_clipping(self):
        """Every 0x020477D8/0x02047778/0x02047718/0x020475CC literal call site, ability table entry, and patched
        table-indexed call site in the built arm9.bin must have cap >= the encoded single-line cell count."""
        new_arm9 = bytes(self.new_rom.arm9)
        orig_arm9 = bytes(self.orig_rom.arm9)
        buf0 = bytes(self.new_rom.files[0])
        orig_ov0_len = len(self.orig_rom.files[0])
        starts, refs, _ = extract.scan_ui_starts(orig_arm9, orig_ov0_len)

        # Map new_va -> (eid, single-line encoded cells)
        va_cells = {}
        eid_cells = {}
        for old_off in starts:
            eid = f"U{old_off:04X}"
            new_va = struct.unpack_from("<I", new_arm9, refs[old_off][0])[0]
            cells = final_build.ui_single_line_cells(buf0[new_va - extract.OVA:])
            va_cells[new_va] = (eid, cells)
            eid_cells[eid] = cells

        def read_mov_r0_imm(va):
            w = struct.unpack_from("<I", new_arm9, va - 0x02000000)[0]
            self.assertEqual(w & 0xFFFFFF00, 0xE3A00000, f"expected mov r0, #imm at {va:#x}, got {w:#010x}")
            return w & 0xFF

        # 1. All 159 BL calls to draw helpers: decode every literal-string call site's [sp, #8] cap
        targets = {0x020477D8, 0x02047778, 0x02047718, 0x020475CC}
        bl_count = 0
        literal_checked = 0
        for off in range(0, len(new_arm9) - 3, 4):
            w = struct.unpack_from("<I", new_arm9, off)[0]
            if (w >> 24) & 0x0F != 0x0B:
                continue
            imm = w & 0xFFFFFF
            if imm & 0x800000:
                imm -= 0x1000000
            dest = 0x02000000 + off + 8 + imm * 4
            if dest not in targets:
                continue
            bl_count += 1
            # Walk back up to 22 ARM instructions to track simple mov/ldr -> str [sp, #8] and ldr r0, [pc, ...]
            regs = {}
            sp8 = None
            start_off = max(0, off - 22 * 4)
            for cur in range(start_off, off, 4):
                ins = struct.unpack_from("<I", new_arm9, cur)[0]
                op27_25 = (ins >> 25) & 7
                if op27_25 == 5:  # branch resets tracking
                    regs.clear()
                    sp8 = None
                    continue
                # mov rd, #imm8 (rotated)
                if (ins & 0x0FEF0000) == 0x03A00000:
                    rd = (ins >> 12) & 0xF
                    rot = ((ins >> 8) & 0xF) * 2
                    val = ins & 0xFF
                    if rot:
                        val = ((val >> rot) | (val << (32 - rot))) & 0xFFFFFFFF
                    regs[rd] = ("imm", val)
                # ldr rd, [pc, #+/-imm12]
                elif (ins & 0x0F7F0000) == 0x051F0000:
                    rd = (ins >> 12) & 0xF
                    imm12 = ins & 0xFFF
                    lit_off = cur + 8 + (imm12 if (ins & 0x00800000) else -imm12)
                    if 0 <= lit_off <= len(new_arm9) - 4:
                        regs[rd] = ("lit", struct.unpack_from("<I", new_arm9, lit_off)[0])
                # other ldr clobbers rd
                elif (ins & 0x0C100000) == 0x04100000:
                    regs.pop((ins >> 12) & 0xF, None)
                # str rd, [sp, #8]
                elif (ins & 0x0FFF0FFF) == 0x058D0008:
                    rd = (ins >> 12) & 0xF
                    sp8 = regs.get(rd)
            r0 = regs.get(0)
            if r0 and r0[0] == "lit" and r0[1] in va_cells and sp8 and sp8[0] in ("imm", "lit"):
                eid, cells = va_cells[r0[1]]
                literal_checked += 1
                self.assertLessEqual(
                    cells, sp8[1],
                    f"literal draw call at {0x02000000 + off:#x} ({eid}): {cells} cells > cap {sp8[1]}",
                )
        self.assertEqual(bl_count, 159)
        self.assertGreaterEqual(literal_checked, 40)

        # 2. All 53 card ability table entries (0x020B43DC..0x020B49A8)
        for pos in range(0xB43DC, 0xB49A8, 28):
            aid, p1, c1, p2, c2, p3, c3 = struct.unpack_from("<7I", new_arm9, pos)
            for k, (p_va, cap) in enumerate(((p1, c1), (p2, c2), (p3, c3))):
                if p_va == 0:
                    continue
                eid, cells = va_cells[p_va]
                self.assertLessEqual(cells, cap, f"ability {aid:#x} field {k} ({eid}): {cells} > {cap}")
                self.assertLessEqual(cap, (12, 14, 12)[k], f"ability {aid:#x} field {k} cap {cap} exceeds slot cap")

        # 3. Clover Cafe menu buttons (0x02160EEC: +0x10/+0x14/+0x18 and +0x34/+0x38/+0x3C)
        for cap_va, tbl_off in (
            (0x02077070, 0x10), (0x020770B0, 0x14), (0x020770F0, 0x18),
            (0x020777D8, 0x34), (0x02077750, 0x38), (0x02077818, 0x3C),
        ):
            p_va = struct.unpack_from("<I", new_arm9, 0x160EEC + tbl_off)[0]
            eid, cells = va_cells[p_va]
            cap = read_mov_r0_imm(cap_va)
            self.assertLessEqual(cells, cap, f"Cafe menu +{tbl_off:#x} ({eid}): {cells} > cap {cap}")

        # 4. Card / Gallery names table (0x0209101C, 359 entries) at preview 0x02041CF8 and list 0x0204094C
        cap_preview = read_mov_r0_imm(0x02041CF8)
        cap_list = read_mov_r0_imm(0x0204094C)
        self.assertEqual(read_mov_r0_imm(0x02040934), cap_list)
        for i in range(359):
            p_va = struct.unpack_from("<I", new_arm9, 0x9101C + i * 4)[0]
            eid, cells = va_cells[p_va]
            self.assertLessEqual(cells, cap_preview, f"card[{i}] ({eid}) {cells} > preview cap {cap_preview}")
            self.assertLessEqual(cells, cap_list, f"card[{i}] ({eid}) {cells} > list cap {cap_list}")

        # 5. Save/Continue world & area names (0x0216CFD0[0..63]) and status (0x020CDB18[0..4])
        cap_world = read_mov_r0_imm(0x0203E008)
        cap_area = read_mov_r0_imm(0x0203E06C)
        cap_status = read_mov_r0_imm(0x0203E134)
        world_indices = {2, 10, 14, 19, 22, 27, 30, 33, 44, 55, 62, 63}
        for i in range(64):
            p_va = struct.unpack_from("<I", new_arm9, 0x16CFD0 + i * 4)[0]
            eid, cells = va_cells[p_va]
            self.assertLessEqual(cells, cap_area, f"location[{i}] ({eid}) {cells} > area cap {cap_area}")
            if i in world_indices:
                self.assertLessEqual(cells, cap_world, f"world[{i}] ({eid}) {cells} > world cap {cap_world}")
        for i in range(5):
            p_va = struct.unpack_from("<I", new_arm9, 0xCDB18 + i * 4)[0]
            eid, cells = va_cells[p_va]
            self.assertLessEqual(cells, cap_status, f"status[{i}] ({eid}) {cells} > status cap {cap_status}")


if __name__ == "__main__":
    unittest.main()
