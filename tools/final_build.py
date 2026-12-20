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


def make_codec(texts, wireless_texts):
    wireless_pairs = set()
    for t in wireless_texts:
        wireless_pairs.update(engfont.plain_pairs(t))
    all_pairs = engfont.collect_pairs(texts)
    all_pairs.update(wireless_pairs)
    all_pairs.update(engfont.plain_pairs("?"))
    # preserve Shift-JIS quote background glyph ids 0x35 '「' and 0x36 '」'
    reserved = {0x35, 0x36}
    free_ids = [i for i in range(engfont.GLYPH_COUNT) if i not in reserved]
    priority = sorted(wireless_pairs)
    rest = sorted(all_pairs - set(priority))
    ordered = priority + rest
    if len(ordered) > len(free_ids):
        raise ValueError("English script needs %d distinct pair cells; only %d glyph ids available"
                         % (len(ordered), len(free_ids)))
    codes = {p: free_ids[i] for i, p in enumerate(ordered)}
    if priority and max(codes[p] for p in priority) > 0x178:
        raise ValueError("wireless prompt pair cells need glyph ids <=0x178")
    codec = engfont.Codec(texts=[])
    codec.pairs = ordered
    codec.codes = codes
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


def build_final(out_path=OUT_DEFAULT, verbose=True):
    entries, docs = load_entries()
    eff = {eid: effective_text(e) for eid, e in entries.items()}
    # Collect pair cells from dialogue/UI texts and wireless prompts.
    dlg_ui_texts = [eff[eid] for eid in entries if eid.startswith(("D", "U"))]
    wireless_texts = [eff[eid] for eid in entries if eid.startswith("W")]
    codec = make_codec(dlg_ui_texts, wireless_texts)
    if verbose:
        print("final font pair cells:", len(codec.pairs))

    orig = ROM_PATH.read_bytes()
    rom = ndspy.rom.NintendoDSRom(orig)
    orig_arm9 = bytes(rom.arm9)
    arm9 = bytearray(orig_arm9)
    ov = {fid: bytes(rom.files[fid]) for fid in range(11)}
    orig_sizes = {fid: len(ov[fid]) for fid in range(11)}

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
    for mid in range(extract.DLG_COUNT):
        fid, old_off = dlg_old[mid]
        struct.pack_into("<I", arm9, extract.DLG_PTR_OFF + 4 * mid, extract.OVA + dlg_new[fid][old_off])

    # UI overlay.
    starts, refs, base_refs = extract.scan_ui_starts(orig_arm9, orig_sizes[0])
    ui_items = []
    for old_off in starts:
        eid = f"U{old_off:04X}"
        raw = codec.encode(eff[eid], "ui")
        ui_items.append((old_off, eid, raw))
    new0, uimap, new_size0 = pack_overlay(ov[0], ui_items)
    ov[0] = new0
    new_sizes[0] = new_size0
    if verbose:
        print(f"  ov fid  0: {len(ui_items)} UI strings, bytes {new_size0:#x} (orig {orig_sizes[0]:#x})")
    for old_off, slots in refs.items():
        newval = extract.OVA + uimap[old_off]
        for slot in slots:
            struct.pack_into("<I", arm9, slot, newval)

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
        struct.pack_into("<I", arm9, 0x5814, new_arena)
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
        arm9[off:off + 0x20] = raw + b"\x00" * (0x20 - len(raw))
        if verbose:
            print(f"  wireless {eid}: {eff[eid]!r} -> {len(raw)-1} bytes")

    # Replace font table; keep original quote glyphs 0x35/0x36.
    font = bytearray(codec.font_table())
    orig_font = orig_arm9[engfont.FONT_OFFSET:engfont.FONT_OFFSET + engfont.FONT_BYTES]
    for g in (0x35, 0x36):
        font[g * 18:(g + 1) * 18] = orig_font[g * 18:(g + 1) * 18]
    arm9[engfont.FONT_OFFSET:engfont.FONT_OFFSET + engfont.FONT_BYTES] = font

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
                if arm9[off:off + len(data)] != orig_arm9[off:off + len(data)]:
                    raise ValueError(f"{tsv.name}: arm9 {key} overlaps an earlier edit")
                arm9[off:off + len(data)] = data
            else:
                rom.files[rom.filenames.idOf(key)] = data
            n_gfx += 1
    if swf:  # repack: chunks 4-byte aligned (0x00 pad), (offset, size) table at arm9 0x02093B7C (docs/re/compression.md)
        fid = rom.filenames.idOf("SWF_DATA/SWF_DATA.R00")
        old, out = rom.files[fid], bytearray()
        for i in range(1241):
            o, s = struct.unpack_from("<II", orig_arm9, 0x93B7C + 8 * i)
            out += b"\0" * (-len(out) % 4)
            comp = gfx.compress_arika(swf[i]) if i in swf else old[o:o + s]
            struct.pack_into("<II", arm9, 0x93B7C + 8 * i, len(out), len(comp))
            out += comp
        rom.files[fid] = bytes(out)
    if verbose:
        print(f"  graphics: {n_gfx} rows applied")

    rom.arm9 = bytes(arm9)
    rom.arm9OverlayTable = bytes(ovt)
    for fid in range(11):
        rom.files[fid] = bytes(ov[fid])
    data = ndsrom.save(rom, orig)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)
    if verbose:
        print("wrote", out_path, len(data), "bytes")
    return out_path


if __name__ == "__main__":
    build_final()
