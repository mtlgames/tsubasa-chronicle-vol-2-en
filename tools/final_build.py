"""Build build/tsubasa2_en.nds from original ROM + script/*.json English.

English text is packed two printable-ASCII chars per 12-px glyph cell using tools/engfont.py.
Dialogue and UI overlays are rebuilt with all pointers updated; the two Shift-JIS wireless prompts are
replaced by Shift-JIS fullwidth characters whose background gids map to the English pair glyph cells.
"""
import json
import re
import struct
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import ndspy.rom  # noqa: E402
from ndspy import _common as ndspy_common  # noqa: E402
import ndsrom  # noqa: E402
import extract  # noqa: E402
import engfont  # noqa: E402
import gfx  # noqa: E402

ROM_PATH = extract.ROM_PATH
OUT_DEFAULT = ROOT / "build" / "tsubasa2_en.nds"
START_PAD = 0x20
TOKEN_RE = re.compile(r"\[[^\]\n]*\]")
JP_RE = re.compile(r"[぀-ヿ一-鿿]")
SJIS_RANGES = [
    (0x0000, 0x003E, 0x8140), (0x003F, 0x006B, 0x8141), (0x006C, 0x0073, 0x814C),
    (0x0074, 0x007A, 0x8154), (0x007B, 0x0089, 0x815F), (0x008A, 0x0091, 0x8166),
    (0x0092, 0x009B, 0x81BD), (0x009C, 0x00B5, 0x81C4), (0x00B6, 0x00CF, 0x81CB),
    (0x00D0, 0x0122, 0x81CF), (0x0123, 0x0161, 0x821D), (0x0162, 0x0178, 0x821E),
]


def gid_to_sjis_bytes(gid):
    for a, b, base in SJIS_RANGES:
        if a <= gid <= b:
            sj = gid + base
            return bytes([sj >> 8, sj & 0xFF])
    raise ValueError("gid %#x has no Shift-JIS fullwidth carrier" % gid)


def _plain_to_ascii(s):
    out = []
    for ch in s:
        if 0x20 <= ord(ch) <= 0x7E:
            out.append(ch)
        elif ch == "\u3000":
            out.append("  ")
        elif ch == "…":
            out.append("...")
        else:
            nf = unicodedata.normalize("NFKC", ch)
            if all(0x20 <= ord(c) <= 0x7E for c in nf):
                out.append(nf)
            else:
                raise ValueError("non-ASCII text in an entry with no Japanese: %r" % ch)
    return "".join(out)


def ascii_fallback(jp):
    """For entries containing no kana/kanji (punctuation/space/padding only): ASCII equivalent."""
    if JP_RE.search(TOKEN_RE.sub("", jp)):
        raise ValueError("entry contains untranslated Japanese: %r" % jp[:40])
    pos = 0
    out = []
    for m in TOKEN_RE.finditer(jp):
        if m.start() > pos:
            out.append(_plain_to_ascii(jp[pos:m.start()]))
        out.append(m.group(0))
        pos = m.end()
    if pos < len(jp):
        out.append(_plain_to_ascii(jp[pos:]))
    return "".join(out)


def effective_text(entry):
    en = entry.get("en") or ""
    if en:
        return en
    return ascii_fallback(entry.get("jp") or "")


def load_entries():
    entries = {}
    docs = {}
    for path in sorted((ROOT / "script").glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        docs[path.name] = doc
        for e in doc.get("entries", []):
            entries[e["id"]] = e
    return entries, docs


RESERVED_GLYPHS = {0x00, 0x08, 0x35, 0x36} | set(range(0x92, 0x9C))


def make_codec(texts, wireless_texts):
    wireless_pairs = set()
    for t in wireless_texts:
        wireless_pairs.update(engfont.plain_pairs(t))
    all_pairs = engfont.collect_pairs(texts)
    all_pairs.update(wireless_pairs)
    all_pairs.update(engfont.plain_pairs("?"))
    # Preserve hardcoded glyphs: 0x00 space, 0x08 fallback, 0x35/0x36 quotes, 0x92..0x9B digits (0x02065108 / 0x02054CC0).
    # Assign all trailing-space pairs (ch, ' ') first (< odd_cutoff) so 0x020475CC can subtract 6 px for odd-length
    # centered strings in a single `cmp r2, #odd_cutoff` instruction; keep all wireless pairs <= 0x178.
    free_ids = [i for i in range(engfont.GLYPH_COUNT) if i not in RESERVED_GLYPHS]
    odd_pairs = sorted(p for p in all_pairs if p[1] == " ")
    wl_non_odd = sorted(p for p in wireless_pairs if p[1] != " ")
    rest = sorted(all_pairs - set(odd_pairs) - set(wl_non_odd))
    ordered = odd_pairs + wl_non_odd + rest
    if len(ordered) > len(free_ids):
        raise ValueError("English script needs %d distinct pair cells; only %d glyph ids available"
                         % (len(ordered), len(free_ids)))
    codes = {p: free_ids[i] for i, p in enumerate(ordered)}
    odd_cutoff = free_ids[len(odd_pairs)]
    if odd_cutoff > 0xFF:
        raise ValueError(f"odd_cutoff {odd_cutoff:#x} exceeds ARM 8-bit immediate")
    if wireless_pairs and max(codes[p] for p in wireless_pairs) > 0x178:
        raise ValueError("wireless prompt pair cells need glyph ids <=0x178")
    codec = engfont.Codec(texts=[])
    codec.pairs = ordered
    codec.codes = codes
    codec.odd_cutoff = odd_cutoff
    return codec


def pack_overlay(orig_data, items):
    """items: [(old_off, id, raw)] sorted; returns (new_bytes, old_off -> new_off)."""
    buf = bytearray(START_PAD)
    mapping = {}
    for old_off, eid, raw in items:
        if old_off in mapping:
            raise ValueError("duplicate old offset %#x (%s)" % (old_off, eid))
        if len(buf) % 2:
            buf.append(0)
        mapping[old_off] = len(buf)
        buf += raw
    orig_size = len(orig_data)
    if len(buf) <= orig_size:
        buf += b"\x00" * (orig_size - len(buf))
        new_size = orig_size
    else:
        new_size = (len(buf) + 0x1F) & ~0x1F
        buf += b"\x00" * (new_size - len(buf))
    return bytes(buf), mapping, new_size


def ui_single_line_cells(raw):
    """Number of 12-px glyph cells before the first control/terminator halfword (<0 or >=0xFFFE)."""
    n = 0
    for i in range(0, len(raw), 2):
        h = struct.unpack_from("<H", raw, i)[0]
        if h >= 0x8000:
            break
        n += 1
    return n


def _pack_item_desc_grid(text):
    """Pack a [u0]-separated item description (<=3 lines x <=24 chars) into flat 12-cell rows for 0x020227D0.

    0x020227D0 stops on any halfword >= 0x8000 (including [u0] = 0xFFFE) and blits 12 cells per OAM row strip.
    """
    lines = text.split("[u0]")
    if len(lines) > 3:
        raise ValueError(f"item description has {len(lines)} lines > 3: {text!r}")
    out = []
    for i, line in enumerate(lines):
        if len(line) > 24:
            raise ValueError(f"item description line exceeds 24 chars ({len(line)}): {line!r}")
        if i < len(lines) - 1:
            out.append(line.ljust(24))
        else:
            out.append(line)
    return "".join(out)


def build_final(out_path=OUT_DEFAULT, verbose=True, write_log=None, strings_tsv=None):
    orig = ROM_PATH.read_bytes()
    rom = ndspy.rom.NintendoDSRom(orig)
    orig_arm9 = bytes(rom.arm9)
    arm9 = bytearray(orig_arm9)
    ov = {fid: bytes(rom.files[fid]) for fid in range(11)}
    orig_sizes = {fid: len(ov[fid]) for fid in range(11)}

    # Identify the 26 item description UI entries (0x020901A4) rendered by 0x020227D0 in 3x12-cell strips.
    item_desc_eids = {
        f"U{struct.unpack_from('<I', orig_arm9, 0x901A4 + i * 4)[0] - extract.OVA:04X}"
        for i in range(26)
    }

    entries, docs = load_entries()
    eff = {}
    for eid, e in entries.items():
        t = effective_text(e)
        if eid in item_desc_eids:
            t = _pack_item_desc_grid(t)
        eff[eid] = t
    # Collect pair cells from dialogue/UI texts and wireless prompts.
    dlg_ui_texts = [eff[eid] for eid in entries if eid.startswith(("D", "U"))]
    wireless_texts = [eff[eid] for eid in entries if eid.startswith("W")]
    codec = make_codec(dlg_ui_texts, wireless_texts)
    if verbose:
        print("final font pair cells:", len(codec.pairs))

    writes = []

    def put(off, data, by, expect=None):
        """Route every arm9 write through one logger; fails on wrong original bytes or overlapping edits."""
        cur = bytes(orig_arm9[off:off + len(data)])
        if expect is not None and cur != expect:
            raise ValueError(f"{by}: arm9+{off:#x} expected {expect.hex()}, found {cur.hex()}")
        if bytes(arm9[off:off + len(data)]) != cur:
            raise ValueError(f"{by}: arm9+{off:#x}..{off + len(data):#x} overlaps an earlier write")
        writes.append(f"{off:X} {cur.hex()} {bytes(data).hex()} {by}")
        arm9[off:off + len(data)] = data

    # Dialogue overlays.
    ptrs = struct.unpack_from(f"<{extract.DLG_COUNT}I", orig_arm9, extract.DLG_PTR_OFF)
    dlg_groups = {fid: [] for fid in range(1, 11)}
    dlg_old = {}
    for mid, p in enumerate(ptrs):
        slot = mid // 1100 + 2
        fid = extract.SLOT_FID[slot]
        old_off = p - extract.OVA
        eid = f"D{mid:04d}"
        raw = codec.encode(eff[eid], "dialogue")
        dlg_groups[fid].append((old_off, eid, raw))
        dlg_old[mid] = (fid, old_off)
    assert sum(len(v) for v in dlg_groups.values()) == extract.DLG_COUNT
    dlg_new = {}
    new_sizes = {}
    for fid in range(1, 11):
        items = sorted(dlg_groups[fid], key=lambda x: x[0])
        newbuf, offmap, new_size = pack_overlay(ov[fid], items)
        ov[fid] = newbuf
        dlg_new[fid] = offmap
        new_sizes[fid] = new_size
        if verbose:
            print(f"  ov fid {fid:2d}: {len(items)} dialogue strings, bytes {new_size:#x} (orig {orig_sizes[fid]:#x})")
    dlg_ptr_block = bytearray()
    string_rows = []
    for mid in range(extract.DLG_COUNT):
        fid, old_off = dlg_old[mid]
        assert ptrs[mid] == extract.OVA + old_off
        new_va = extract.OVA + dlg_new[fid][old_off]
        dlg_ptr_block += struct.pack("<I", new_va)
        string_rows.append(f"D{mid:04d}\t{mid:04X}")
    put(extract.DLG_PTR_OFF, bytes(dlg_ptr_block), "dlg_ptrs")

    # UI overlay.
    starts, refs, base_refs = extract.scan_ui_starts(orig_arm9, orig_sizes[0])
    ui_items = []
    ui_cells = {}
    ui_raw = {}
    ui_raw_by_va = {}
    for old_off in starts:
        eid = f"U{old_off:04X}"
        raw = codec.encode(eff[eid], "ui")
        ui_items.append((old_off, eid, raw))
        ui_cells[eid] = ui_single_line_cells(raw)
        ui_raw[eid] = raw
        ui_raw_by_va[extract.OVA + old_off] = (eid, raw)
    assert len(ui_items) == len([k for k in entries if k.startswith("U")])
    new0, uimap, new_size0 = pack_overlay(ov[0], ui_items)
    ov[0] = new0
    new_sizes[0] = new_size0
    if verbose:
        print(f"  ov fid  0: {len(ui_items)} UI strings, bytes {new_size0:#x} (orig {orig_sizes[0]:#x})")
    for old_off in starts:
        string_rows.append(f"U{old_off:04X}\t{extract.OVA + uimap[old_off]:08X}")
    for old_off, slots in sorted(refs.items()):
        old_va = extract.OVA + old_off
        new_va = extract.OVA + uimap[old_off]
        expect = struct.pack("<I", old_va)
        new_b = struct.pack("<I", new_va)
        for slot in slots:
            put(slot, new_b, f"ui_ptr_U{old_off:04X}", expect=expect)

    # Patch card ability table (0x020B43DC..0x020B49A8, 53 records x 28 B) cell counts so English lines aren't clipped.
    # Slots in 0x02036F40: trigger = 0..11 (max 12), effect line 1 = 0x0C..0x19 (max 14), line 2 = 0x1A.. (max 12).
    ABILITY_CAPS = (12, 14, 12)
    for pos in range(0xB43DC, 0xB49A8, 28):
        aid, p1, c1, p2, c2, p3, c3 = struct.unpack_from("<7I", orig_arm9, pos)
        for idx_k, (p_off, p_va, orig_c) in enumerate(((pos + 8, p1, c1), (pos + 16, p2, c2), (pos + 24, p3, c3))):
            if p_va == 0:
                continue
            eid, _ = ui_raw_by_va[p_va]
            nc = ui_cells[eid]
            if nc > ABILITY_CAPS[idx_k]:
                raise ValueError(f"ability {aid:#x} field {idx_k} ({eid}) needs {nc} cells > slot cap {ABILITY_CAPS[idx_k]}")
            if nc != orig_c:
                put(p_off, struct.pack("<I", nc), f"ability_cap_{aid:#x}_{eid}", expect=struct.pack("<I", orig_c))

    # Patch the 14 clipped literal 0x020477D8/0x02047778 draw calls (mov r0, #imm / slot literal pool words).
    def mov_reg(reg, imm):
        assert 0 <= reg <= 15 and 0 <= imm <= 0xFF
        return struct.pack("<I", 0xE3A00000 | (reg << 12) | imm)

    def add_reg(rd, rn, imm):
        assert 0 <= rd <= 15 and 0 <= rn <= 15 and 0 <= imm <= 0xFF
        return struct.pack("<I", 0xE2800000 | (rn << 16) | (rd << 12) | imm)

    def patch_mov_reg(va, reg, orig_imm, new_imm, label):
        if new_imm != orig_imm:
            put(va - 0x02000000, mov_reg(reg, new_imm), label, expect=mov_reg(reg, orig_imm))

    def patch_add_reg(va, rd, rn, orig_imm, new_imm, label):
        if new_imm != orig_imm:
            put(va - 0x02000000, add_reg(rd, rn, new_imm), label, expect=add_reg(rd, rn, orig_imm))

    def patch_mov(va, orig_imm, new_imm, label):
        patch_mov_reg(va, 0, orig_imm, new_imm, label)

    def patch_mov_r2(va, orig_imm, new_imm, label):
        patch_mov_reg(va, 2, orig_imm, new_imm, label)

    def patch_u16(va, orig_val, new_val, label):
        if new_val != orig_val:
            put(va - 0x02000000, struct.pack("<H", new_val), label, expect=struct.pack("<H", orig_val))

    def patch_u32(va, orig_val, new_val, label):
        if new_val != orig_val:
            put(va - 0x02000000, struct.pack("<I", new_val), label, expect=struct.pack("<I", orig_val))

    # Group 1: Save & quit prompt (0x0203356C: U3004, then U301C)
    c_u3004 = max(11, ui_cells["U3004"])
    patch_mov(0x0203354C, 11, c_u3004, "cap_U3004")
    patch_mov(0x02033578, 11, c_u3004, "slot_U301C")
    # Group 2: Save load / corrupt / touch notices (0x0203EF60, 0x0203EFDC, 0x0203F410)
    patch_mov(0x0203EF38, 11, max(11, ui_cells["U2FEC"]), "cap_U2FEC")
    patch_mov(0x0203EFB4, 15, max(15, ui_cells["U3C64"]), "cap_U3C64")
    patch_mov(0x0203F3F0, 10, max(10, ui_cells["U2CD4"]), "cap_U2CD4")
    # Group 3: Unreadable save 3-line notice (0x0203F028: U34B8, U1DA8, U3988)
    c_u34b8 = max(12, ui_cells["U34B8"])
    c_u1da8 = max(7, ui_cells["U1DA8"])
    patch_mov(0x0203F000, 12, c_u34b8, "cap_U34B8")
    patch_mov(0x0203F034, 12, c_u34b8, "slot_U1DA8")
    patch_mov(0x0203F03C, 7, c_u1da8, "cap_U1DA8")
    patch_mov(0x0203F070, 19, c_u34b8 + c_u1da8, "slot_U3988")
    # Group 4: Bottom-left status box labels (0x02046000: redirect U2890 "Saving." -> U0A64 "Save" via 0x02047654,
    # 0x02046404: U050C Settings).
    patch_u32(0x02046000, 0xE59F0978, 0xEB000593, "save_box_label_U0A64")
    patch_mov(0x020463E4, 2, max(2, ui_cells["U050C"]), "cap_U050C")
    # Group 5: Card-change dialog (0x0204F0EC & duplicate 0x0204F694: U232C at slot 0x1C2, U0D1C at pool 0x0204F45C)
    c_u232c = max(8, ui_cells["U232C"])
    patch_mov(0x0204F0CC, 8, c_u232c, "cap_U232C")
    patch_mov(0x0204F674, 8, c_u232c, "cap_U232C_dup")
    patch_u32(0x0204F45C, 0x1CA, 0x1C2 + c_u232c, "slot_U0D1C")
    # Group 6: Battle rule banner (0x02067854: U2A34 at slot 0x1C2, U33DC at pool 0x02068444)
    c_u2a34 = max(9, ui_cells["U2A34"])
    patch_mov(0x02067834, 9, c_u2a34, "cap_U2A34")
    patch_u32(0x02068444, 0x1CB, 0x1C2 + c_u2a34, "slot_U33DC")
    patch_mov(0x02067868, 11, max(11, ui_cells["U33DC"]), "cap_U33DC")
    # Group 7: Wireless battle rule settings (0x0207088C: U33F4, U21A8, U15D4)
    c_u33f4 = max(11, ui_cells["U33F4"])
    c_u21a8 = max(7, ui_cells["U21A8"])
    patch_mov(0x0207086C, 11, c_u33f4, "cap_U33F4")
    patch_mov(0x02070898, 11, c_u33f4, "slot_U21A8")
    patch_mov(0x020708CC, 18, c_u33f4 + c_u21a8, "slot_U15D4")
    patch_mov(0x020708D4, 5, max(5, ui_cells["U15D4"]), "cap_U15D4")
    # Group 8: Cafe ingredients header (0x02074D6C: U07F4)
    patch_mov(0x02074D44, 3, max(3, ui_cells["U07F4"]), "cap_U07F4")
    # Group 9: Clover Cafe menu buttons (0x0207777C: U1D78 slot 7, 0x02077844: U170C slot 7+c_u1d78; slots 21..49 free)
    c_u1d78 = max(6, ui_cells["U1D78"])
    c_u170c = max(5, ui_cells["U170C"])
    patch_mov(0x02077750, 6, c_u1d78, "cap_U1D78")
    patch_mov(0x02077810, 0x0D, 7 + c_u1d78, "slot_U170C")
    patch_mov(0x02077818, 5, c_u170c, "cap_U170C")
    # Group 10: Gallery Shop / Gallery Menu card/event/BGM names (table 0x0209101C, 359 entries).
    # HUD OBJ tiles begin at slot 85, so keep all Gallery Shop / Gallery Menu text slots strictly inside 0..84:
    #   Gallery Menu: list base=0 (slots 0..59), header "Choose an item." moved 0x32 -> 0x3C (slots 60..71).
    #   Gallery Shop: header moved 0x1B -> 0 (cap 8, slots 0..7), preview slot 9..20, list base 0x28 -> 0x15 (21..80).
    card_cells = [ui_cells[ui_raw_by_va[struct.unpack_from("<I", orig_arm9, 0x9101C + i * 4)[0]][0]] for i in range(359)]
    c_cards = max(9, max(card_cells))
    if c_cards > 12:
        raise ValueError(f"table 0x0209101C card name needs {c_cards} cells > 12 slot/bar cap")
    c_u3528 = max(8, ui_cells["U3528"])
    if c_u3528 > 9:
        raise ValueError(f"U3528 needs {c_u3528} cells > 9 slots before preview slot 9")
    patch_mov(0x02041CF8, 9, c_cards, "cap_card_preview")        # 0x02041D28 slot 9..20 (next slot 0x1B=27)
    patch_mov(0x02040934, 9, c_cards, "stride_card_list")        # 0x020409A4 5-row list stride
    patch_mov(0x0204094C, 9, c_cards, "cap_card_list")           # 0x020409A4 5-row list cap
    patch_mov(0x02044040, 0x32, 0x3C, "slot_gallery_hdr1")       # Gallery Menu header slot 50 -> 60 (60..71 < 85)
    patch_mov(0x0204517C, 0x32, 0x3C, "slot_gallery_hdr2")
    patch_mov(0x02041448, 0x1B, 0x00, "slot_gshop_hdr")          # Gallery Shop header slot 27 -> 0 (0..7)
    patch_mov(0x02041450, 0x0D, c_u3528, "cap_gshop_hdr")        # Gallery Shop header cap 13 -> 8
    patch_mov(0x020412C8, 0x28, 0x15, "base_slot_gshop_list1")   # Gallery Shop list base 40 -> 21 (21..80 < 85)
    patch_mov(0x02041A28, 0x28, 0x15, "base_slot_gshop_list2")
    # Group 11: Save/Continue world & area names (0x0203E038, 0x0203E09C, 0x0203E15C; table 0x0216CFD0[0..63])
    # Box is x=16..240 (inner 24..232 = 208 px): world x=24 (8 cells -> 120), area x=124 (9 cells -> 232), status x=24 slot 17.
    loc_cells = [ui_cells[ui_raw_by_va[struct.unpack_from("<I", orig_arm9, 0x16CFD0 + i * 4)[0]][0]] for i in range(64)]
    if max(loc_cells) > 9:
        raise ValueError(f"table 0x0216CFD0[0..63] location name needs {max(loc_cells)} cells > 9 cap")
    patch_mov(0x0203E008, 6, 8, "cap_save_world")
    patch_mov_r2(0x0203E030, 0x20, 0x18, "x_save_world")
    patch_mov(0x0203E064, 6, 8, "slot_save_area")
    patch_mov(0x0203E06C, 6, 9, "cap_save_area")
    patch_mov_r2(0x0203E094, 0x68, 0x7C, "x_save_area")
    patch_mov(0x0203E12C, 0x0C, 0x11, "slot_save_status")
    patch_mov_r2(0x0203E154, 0x20, 0x18, "x_save_status")

    # Group 12: World Map location banners (195 0x7F0A script commands in 0x0216D88C..0x02170F80),
    # area tile slot 0x38 -> 0x3A (world uses 0x32..0x39 for 8-cell names), and bottom-left box widened 11 -> 15 tiles
    # (120 px, inner 108 px = 9 cells) with center x 0x2C -> 0x3C so full 7-9 cell names fit inside the frame.
    loc_eids = [ui_raw_by_va[struct.unpack_from("<I", orig_arm9, 0x16CFD0 + i * 4)[0]][0] for i in range(64)]
    n_7f0a = 0
    for off in range(0x16D88C, 0x170F80, 2):
        cmd, loc_id, orig_cap = struct.unpack_from("<hhh", orig_arm9, off)
        if cmd == 0x7F0A and 0 <= loc_id < 64 and 1 <= orig_cap <= 20:
            n_7f0a += 1
            nc = ui_cells[loc_eids[loc_id]]
            if nc != orig_cap:
                put(off + 4, struct.pack("<h", nc), f"wmap_7f0a_{off + 0x02000000:#x}_{loc_eids[loc_id]}",
                    expect=struct.pack("<h", orig_cap))
    assert n_7f0a == 195, f"expected 195 0x7F0A world-map commands, found {n_7f0a}"
    # Dialogue text tiles start near slot 0x3F and overwrote the tail of a 9-cell area name drawn at 0x3A, so
    # world names (8 cells) move 0x32 -> 0x2A and area names 0x38 -> 0x32 (0x32..0x3A).
    for va in (0x02078158, 0x0207860C, 0x02079314, 0x02079C08, 0x0207B558):
        patch_mov(va, 0x38, 0x32, f"wmap_area_slot_{va:#x}")
    for va in (0x02078108, 0x020785BC, 0x020792C4, 0x02079BA0, 0x0207B508):
        patch_mov(va, 0x32, 0x2A, f"wmap_world_slot_{va:#x}")
    patch_u16(0x0216CC04, 11, 15, "wmap_box_width")
    # Pause Menu init (0x02046BA4) drew its 11x8 boxes via 0x020499EC without clearing SUB BG1 first, leaving
    # the right 4 tiles of the widened 15-tile World Map box visible behind Pause Menu; call 0x02049604 (clear+draw).
    patch_u32(0x02046BA4, 0xEB000B90, 0xEB000A96, "pause_clear_wmap_box")
    for va in (0x02078144, 0x02078194, 0x020785F8, 0x02078648, 0x02079300,
               0x02079350, 0x02079BCC, 0x02079C34, 0x0207B544, 0x0207B594):
        patch_mov_r2(va, 0x2C, 0x3C, f"wmap_box_x_{va:#x}")

    # Group 13: Item struct table (0x02090C0C..0x0209101C, 26 records x 0x28 B, byte +2 = cell count)
    # and Item Shop bottom-screen OBJ tile slots (keep all slots strictly < 85 below HUD OBJ tiles:
    # 5-row list 0x3C -> 0x00 [slots 0..49], header 0x29 -> 0x34 [52..60], buy/sell detail 0x3C -> 0x3E [62..71]).
    item_ptrs = [struct.unpack_from("<I", orig_arm9, 0x9013C + i * 4)[0] for i in range(26)]
    for i in range(26):
        rec_off = 0x90C0C + i * 0x28
        idx = orig_arm9[rec_off + 1]
        orig_c = orig_arm9[rec_off + 2]
        eid, _ = ui_raw_by_va[item_ptrs[idx]]
        nc = ui_cells[eid]
        if nc > 10:
            raise ValueError(f"item[{i}] ({eid}) needs {nc} cells > 10-cell shop row width")
        if nc != orig_c:
            put(rec_off + 2, bytes([nc]), f"item_cap_{i}_{eid}", expect=bytes([orig_c]))
    patch_mov_reg(0x0204B194, 0, 0x3C, 0x00, "ishop_list_base1")
    patch_mov_reg(0x0204B840, 1, 0x3C, 0x00, "ishop_list_base2")
    patch_mov(0x0204C5D0, 0, 1, "ishop_label_center")
    patch_mov(0x0204C5D8, 0x24, 0x31, "ishop_label_slot")
    patch_mov_r2(0x0204C600, 0x14, 0x2C, "ishop_label_x")
    patch_mov(0x0204B0F0, 0x29, 0x35, "ishop_hdr_slot1")
    patch_mov(0x0204B1B8, 0x29, 0x35, "ishop_hdr_slot2")
    patch_mov(0x0204BBCC, 0x29, 0x35, "ishop_hdr_slot3")
    patch_mov(0x0204BB84, 0x3C, 0x3F, "ishop_detail_slot")
    # Tighten Item Shop string-table caps (0x020D6868, 6 records x 8 B) to exact English cell counts so
    # bottom-screen OAM sprites never exceed 128 and wrap into top-screen OAM[0..].
    for i in range(6):
        off_rec = 0xD6868 + i * 8
        p_va, orig_cap = struct.unpack_from("<IH", orig_arm9, off_rec)
        eid, _ = ui_raw_by_va[p_va]
        nc = ui_cells[eid]
        if nc != orig_cap:
            put(off_rec + 4, struct.pack("<H", nc), f"ishop_tbl_cap_{i}_{eid}", expect=struct.pack("<H", orig_cap))

    # Group 14: Cafe rank-up memcpy (0x02006730) routines at 0x02072B90..0x02072D00 and 0x02075FA4..0x02076110.
    c_u16f4 = ui_cells["U16F4"]
    c_u1d68 = ui_cells["U1D68"]
    len_u1d68 = len(ui_raw["U1D68"])
    len_u3b64 = len(ui_raw["U3B64"])
    patch_mov_reg(0x02072B98, 2, 0x0A, c_u16f4 * 2, "cafe_rank1_copy_U16F4")
    patch_mov_reg(0x02072BA4, 4, 5, c_u16f4, "cafe_rank1_idx_U16F4")
    patch_mov_reg(0x02072C2C, 2, 0x0E, len_u1d68, "cafe_rank1_copy_U1D68")
    patch_add_reg(0x02072C34, 0, 4, 7, c_u1d68, "cafe_rank1_adv_U1D68")
    patch_mov_reg(0x02072CF4, 2, 0x1E, len_u3b64, "cafe_rank1_copy_U3B64")
    patch_mov_reg(0x02075FAC, 2, 0x0A, c_u16f4 * 2, "cafe_rank2_copy_U16F4")
    patch_mov_reg(0x02075FB8, 6, 5, c_u16f4, "cafe_rank2_idx_U16F4")
    patch_mov_reg(0x02076040, 2, 0x0E, len_u1d68, "cafe_rank2_copy_U1D68")
    patch_add_reg(0x02076048, 0, 6, 7, c_u1d68, "cafe_rank2_adv_U1D68")
    patch_mov_reg(0x02076108, 2, 0x1E, len_u3b64, "cafe_rank2_copy_U3B64")

    # Group 15: Wireless direct 0x020227D0 callers (paired 0x02023404 cell cap, 0x020233B4 tile count, buffer offsets).
    for wh_va, vram_va, eid, orig_wh, orig_vram, label in (
        (0x020275B4, 0x020275C4, "U3304", 0x0B, 0x2C, "wl_U3304"),
        (0x02027D4C, 0x02027D5C, "U2D34", 0x0A, 0x28, "wl_U2D34_a"),
        (0x0202871C, 0x0202872C, "U328C", 0x0B, 0x2C, "wl_U328C_a"),
        (0x020288F0, 0x02028900, "U328C", 0x0B, 0x2C, "wl_U328C_b"),
        (0x020289A0, 0x020289B0, "U2D34", 0x0A, 0x28, "wl_U2D34_b"),
        (0x0202A030, 0x0202A024, "U38FC", 0x10, 0x40, "wl_U38FC"),
        (0x0202F27C, 0x0202F28C, "U3D14", 0x10, 0x40, "wl_U3D14"),
    ):
        nc = max(orig_wh, ui_cells[eid])
        patch_mov_reg(wh_va, 1, orig_wh, nc, f"{label}_wh")
        patch_mov_reg(vram_va, 1, orig_vram, nc * 4, f"{label}_vram")
    # Wireless Group 2: U3AA4 at tile 0x28 followed by player number at tile 0x60 -> shift number to 0x28 + nc*4
    c_u3aa4 = max(0x0E, ui_cells["U3AA4"])
    t_num = 0x28 + c_u3aa4 * 4
    patch_mov_reg(0x02027E28, 1, 0x0E, c_u3aa4, "wl_U3AA4_wh")
    patch_mov_reg(0x02027E34, 0, 0x60, t_num, "wl_U3AA4_clr")
    patch_mov_reg(0x02027E50, 0, 0x60, t_num, "wl_U3AA4_num")
    patch_mov_reg(0x02027E64, 1, 0x88, t_num + 0x28, "wl_U3AA4_vram")
    patch_mov_reg(0x02027E6C, 0, 0x62, t_num + 2, "wl_U3AA4_oam")
    # Wireless Group 5: U2D7C at tile 0 followed by U2D94 at tile 0x28 -> shift U2D94 to c_u2d7c*4
    c_u2d7c = max(0x0A, ui_cells["U2D7C"])
    c_u2d94 = max(0x0A, ui_cells["U2D94"])
    patch_mov_reg(0x0202865C, 1, 0x0A, c_u2d7c, "wl_U2D7C_wh")
    patch_mov_reg(0x02028668, 0, 0x2A, c_u2d7c * 4 + 2, "wl_U2D94_oam")
    patch_mov_reg(0x0202869C, 0, 0x28, c_u2d7c * 4, "wl_U2D94_blit")
    patch_mov_reg(0x020286B0, 1, 0x0A, c_u2d94, "wl_U2D94_wh")
    patch_mov_reg(0x020286C0, 1, 0x50, (c_u2d7c + c_u2d94) * 4, "wl_U2D7C_U2D94_vram")
    # Wireless Group 10: U039C ("Opponent") at tile 0x40 followed by U047C ("You") at 0x48 -> shift U047C to 0x40 + nc*4
    c_u039c = max(2, ui_cells["U039C"])
    t_you = 0x40 + c_u039c * 4
    patch_mov_reg(0x0202A94C, 1, 2, c_u039c, "wl_U039C_wh")
    patch_mov_reg(0x0202A958, 0, 0x48, t_you, "wl_U047C_blit")
    patch_mov_reg(0x0202A968, 0, 0x4A, t_you + 2, "wl_U047C_oam")
    # Wireless Groups 15/16/18: dynamic r4 fragment chains (SET_WH + add r4, r4, #cells)
    for wh_va, add_va, eid, orig_c, label in (
        (0x0202CE14, 0x0202CE20, "U1AE8", 6, "wl_U1AE8"),
        (0x0202D678, 0x0202D684, "U2088", 7, "wl_U2088"),
        (0x0202DD78, 0x0202DD84, "U1AD8", 6, "wl_U1AD8"),
    ):
        nc = max(orig_c, ui_cells[eid])
        patch_mov_reg(wh_va, 1, orig_c, nc, f"{label}_wh")
        patch_add_reg(add_va, 4, 4, orig_c, nc, f"{label}_r4")

    # Group 16: Deck preset/type labels (0x020DD5D8[0..3]) caps and loop tile-slot strides at both draw loops.
    preset_cells = [ui_cells[ui_raw_by_va[struct.unpack_from("<I", orig_arm9, 0xDD5D8 + i * 4)[0]][0]] for i in range(4)]
    c_preset = max(2, max(preset_cells[1:]))
    patch_mov_reg(0x0204EEDC, 1, 2, c_preset, "deck_preset1_cap")
    patch_mov_reg(0x0204EF74, 0, 2, c_preset, "deck_preset1_stride")
    patch_mov_reg(0x020509D8, 0, 2, c_preset, "deck_preset2_cap")
    patch_mov_reg(0x02050A70, 0, 2, c_preset, "deck_preset2_stride")

    # Group 17: Clover Cafe "Cat's Eye" label (U0A7C, 5 cells) at 3 stack-selected draw sites + "Recipe" slot shift,
    # and center the bottom-left Cafe/Cat's Eye label on the 11x8 box center (x=0x2A -> 0x2C).
    c_u0a7c = max(3, ui_cells["U0A7C"])
    patch_mov(0x020763D8, 3, c_u0a7c, "cafe_catseye_cap1")
    patch_mov_r2(0x020763F8, 0x2A, 0x2C, "cafe_label_x1")
    patch_mov(0x0207688C, 3, c_u0a7c, "cafe_catseye_cap2")
    patch_mov_r2(0x020768AC, 0x2A, 0x2C, "cafe_label_x2")
    patch_mov(0x020768C0, 0x6C, 0x6F, "cafe_recipe_slot")
    patch_mov(0x02077684, 3, c_u0a7c, "cafe_catseye_cap3")
    patch_mov_r2(0x020776A4, 0x2A, 0x2C, "cafe_label_x3")
    # Center wireless_menu bottom prompt ("Choose a menu item.", 19 chars = 113 px -> x=0x48 = 72)
    patch_mov_reg(0x020276D8, 1, 0x34, 0x48, "wl_menu_prompt_x")

    # Group 18: Universal exact-length UI centering & OAM sprite count in 0x020475CC (in-place 0x020475F8..0x0204765C
    # + 0x020476D8 mov r1, r7).  Measures actual visible cell count r7 = min(r4, len(sl)), subtracts 6 px when the
    # final cell ends with a trailing space (gid < codec.odd_cutoff), centers x on the exact English width instead of
    # the caller's max_cells cap, and sets OAM count = r7 (eliminating wasted trailing OAM sprites in Gallery/Shop).
    # Trailing 3 words at 0x02047654..0x0204765C also serve the `bl #0x02047654` helper loading U0A64 ("Save").
    u0a64_va = extract.OVA + uimap[0x0A64]
    center_hook = struct.pack(
        "<26I",
        0xE1A0000A,  # 020475F8: mov    r0, sl
        0xE3A07000,  # 020475FC: mov    r7, #0
        0xE1570004,  # 02047600: cmp    r7, r4
        0xAA000005,  # 02047604: bge    0x02047620
        0xE0D010F2,  # 02047608: ldrsh  r1, [r0], #2
        0xE3510000,  # 0204760C: cmp    r1, #0
        0xBA000002,  # 02047610: blt    0x02047620
        0xE1A02001,  # 02047614: mov    r2, r1
        0xE2877001,  # 02047618: add    r7, r7, #1
        0xEAFFFFF7,  # 0204761C: b      0x02047600
        0xE1DD14F0,  # 02047620: ldrsh  r1, [sp, #0x40]
        0xE3110001,  # 02047624: tst    r1, #1
        0x0A00000C,  # 02047628: beq    0x02047660
        0xE3570000,  # 0204762C: cmp    r7, #0
        0x0A00000A,  # 02047630: beq    0x02047660
        0xE3A0000C,  # 02047634: mov    r0, #0xc
        0xE1600087,  # 02047638: smulbb r0, r7, r0
        0xE3520000 | codec.odd_cutoff,  # 0204763C: cmp r2, #odd_cutoff
        0xB2400006,  # 02047640: sublt  r0, r0, #6
        0xE04660C0,  # 02047644: sub    r6, r6, r0, asr #1
        0xE1A06806,  # 02047648: lsl    r6, r6, #0x10
        0xE1A06846,  # 0204764C: asr    r6, r6, #0x10
        0xEA000002,  # 02047650: b      0x02047660
        0xE59F0000,  # 02047654: ldr    r0, [pc, #0]  ; =u0a64_va ("Save")
        0xE12FFF1E,  # 02047658: bx     lr
        u0a64_va,    # 0204765C: .word  new_va(U0A64)
    )
    put(0x0475F8, center_hook, "ui_exact_center_hook")
    patch_u32(0x020476D8, 0xE1A01004, 0xE1A01007, "ui_exact_oam_count")

    # Overlay table sizes (ramSize = word 2 at entry offset 8).
    ovt = bytearray(rom.arm9OverlayTable)
    for i in range(0, len(ovt), 32):
        file_id, = struct.unpack_from("<I", ovt, i + 0x18)
        if file_id in new_sizes:
            struct.pack_into("<I", ovt, i + 8, new_sizes[file_id])
    # If an overlay grew past the original max (0x104A0), raise the main arena lo literal at arm9 offset 0x5814.
    max_ov = max(new_sizes.values())
    original_max = max(orig_sizes.values())
    if max_ov > original_max:
        new_arena = (extract.OVA + max_ov + 0xFF) & ~0xFF
        if new_arena >= 0x02400000:
            raise ValueError("expanded overlays exceed main RAM: arena lo %#x" % new_arena)
        put(0x5814, struct.pack("<I", new_arena), "arena_lo", expect=struct.pack("<I", 0x02329C80))
        if verbose:
            print(f"  raised arena lo to {new_arena:#x}")

    # Wireless Shift-JIS prompts: encode pairs as fullwidth SJIS chars whose background gids are our pair cells.
    def encode_wireless(text):
        out = bytearray()
        for a, b in engfont.plain_pairs(text):
            gid = codec.codes[(a, b)]
            out += gid_to_sjis_bytes(gid)
        return bytes(out) + b"\x00"
    for va, eid in extract.WIRELESS:
        off = va - 0x02000000
        raw = encode_wireless(eff[eid])
        if len(raw) > 0x20:
            raise ValueError("wireless prompt too long for 32-byte slot (%d bytes): %s" % (len(raw), eid))
        put(off, raw + b"\x00" * (0x20 - len(raw)), f"wireless_{eid}")
        string_rows.append(f"{eid}\t{va:08X}")
        if verbose:
            print(f"  wireless {eid}: {eff[eid]!r} -> {len(raw)-1} bytes")

    # Replace font table; keep reserved hardcoded glyphs verbatim from original ROM.
    font = bytearray(codec.font_table())
    orig_font = orig_arm9[engfont.FONT_OFFSET:engfont.FONT_OFFSET + engfont.FONT_BYTES]
    for g in RESERVED_GLYPHS:
        font[g * 18:(g + 1) * 18] = orig_font[g * 18:(g + 1) * 18]
    put(engfont.FONT_OFFSET, bytes(font), "eng_font_table")

    # Redrawn graphics text: gfx/<group>.tsv rows `kind key file tiles_w note` (docs/graphics-brief.md).
    n_gfx = 0
    swf = {}  # SWF_DATA.R00 chunk index -> new decompressed chunk (`swf` rows)
    for tsv in sorted((ROOT / "gfx").glob("*.tsv")):
        for line in tsv.read_text(encoding="utf-8").splitlines():
            cols = line.split("\t")
            if len(cols) < 3 or cols[0] not in ("ancg", "arm9", "swf"):
                continue  # header / comment rows
            kind, key, path = cols[0], cols[1].strip(), ROOT / cols[2].strip()
            data = path.read_bytes()
            if kind == "swf":
                swf[int(key)] = data
            elif kind == "arm9":
                off = int(key, 16) - 0x02000000
                put(off, data, f"gfx_{tsv.stem}_{key}")
            else:
                rom.files[rom.filenames.idOf(key)] = data
            n_gfx += 1
    if swf:  # repack: chunks 4-byte aligned (0x00 pad), (offset, size) table at arm9 0x02093B7C (docs/re/compression.md)
        fid = rom.filenames.idOf("SWF_DATA/SWF_DATA.R00")
        old, out = rom.files[fid], bytearray()
        swf_tbl = bytearray()
        for i in range(1241):
            o, s = struct.unpack_from("<II", orig_arm9, 0x93B7C + 8 * i)
            out += b"\0" * (-len(out) % 4)
            comp = gfx.compress_arika(swf[i]) if i in swf else old[o:o + s]
            swf_tbl += struct.pack("<II", len(out), len(comp))
            out += comp
        put(0x93B7C, bytes(swf_tbl), "swf_offset_table")
        rom.files[fid] = bytes(out)
    if verbose:
        print(f"  graphics: {n_gfx} rows applied, arm9 writes: {len(writes)}")

    # Translate the NDS home-menu banner's English slot (offset 0x340..0x440) and update CRC16 (offset 0x02).
    banner = bytearray(rom.iconBanner)
    en_title = "Tsubasa Chronicle Vol. 2\nARIKA".encode("utf-16le")
    banner[0x340:0x440] = en_title.ljust(0x100, b"\x00")
    struct.pack_into("<H", banner, 0x02, ndspy_common.crc16(bytes(banner[0x20:0x840])))
    rom.iconBanner = bytes(banner)

    rom.arm9 = bytes(arm9)
    rom.arm9OverlayTable = bytes(ovt)
    for fid in range(11):
        rom.files[fid] = bytes(ov[fid])
    data = ndsrom.save(rom, orig)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)
    if write_log is None and out_path.resolve() == OUT_DEFAULT.resolve():
        write_log = ROOT / "build" / "arm9_writes.txt"
    if write_log is not None:
        Path(write_log).parent.mkdir(parents=True, exist_ok=True)
        Path(write_log).write_text("\n".join(writes) + "\n", encoding="utf-8", newline="\n")
    if strings_tsv is None and out_path.resolve() == OUT_DEFAULT.resolve():
        strings_tsv = ROOT / "build" / "strings.tsv"
    if strings_tsv is not None:
        Path(strings_tsv).parent.mkdir(parents=True, exist_ok=True)
        Path(strings_tsv).write_text("\n".join(string_rows) + "\n", encoding="utf-8", newline="\n")
    if verbose:
        print("wrote", out_path, len(data), "bytes")
    return out_path


if __name__ == "__main__":
    build_final()
