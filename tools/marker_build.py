"""Build the Phase 5 marker ROM: every dialogue/UI string becomes an English
digraph marker `<id> Quick brown`, preserving control tokens in order.
The 1,792-cell 12x12 font is replaced by the digraph English font.

    python -X utf8 tools/marker_build.py [--out build/tsubasa2_marker.nds]
"""
import argparse
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import ndspy.rom  # noqa: E402
import ndsrom  # noqa: E402
import extract  # noqa: E402
import engfont  # noqa: E402

ROM_PATH = extract.ROM_PATH
OUT_DEFAULT = ROOT / "build" / "tsubasa2_marker.nds"
START_PAD = 0x20  # original overlays keep 0x20 bytes of zero padding before strings


def load_entries():
    by_id = {}
    for path in sorted((ROOT / "script").glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        for e in doc.get("entries", []):
            if e["id"] in by_id:
                raise ValueError("duplicate script id %s" % e["id"])
            by_id[e["id"]] = e
    return by_id


def build_marker(out_path=OUT_DEFAULT):
    orig = ROM_PATH.read_bytes()
    rom = ndspy.rom.NintendoDSRom(orig)
    orig_arm9 = bytes(rom.arm9)
    arm9 = bytearray(orig_arm9)
    ov = {fid: bytearray(rom.files[fid]) for fid in range(11)}
    entries = load_entries()

    # Dialogue marker streams and original locations.
    ptrs = struct.unpack_from(f"<{extract.DLG_COUNT}I", orig_arm9, extract.DLG_PTR_OFF)
    dlg = []  # (mid, fid, old_off, stream)
    for mid, p in enumerate(ptrs):
        slot = mid // 1100 + 2
        fid = extract.SLOT_FID[slot]
        old_off = p - extract.OVA
        eid = f"D{mid:04d}"
        e = entries.get(eid)
        if e is None:
            raise ValueError("missing script entry %s" % eid)
        stream = engfont.make_marker_stream(e["jp"], eid)
        dlg.append((mid, fid, old_off, stream))

    # UI marker streams in original offset order.
    starts, refs, base_refs = extract.scan_ui_starts(orig_arm9, len(rom.files[0]))
    ui = []  # (old_off, stream)
    for old_off in starts:
        eid = f"U{old_off:04X}"
        e = entries.get(eid)
        if e is None:
            raise ValueError("missing script entry %s" % eid)
        ui.append((old_off, engfont.make_marker_stream(e["jp"], eid)))

    codec = engfont.Codec(texts=[s for _, _, _, s in dlg] + [s for _, s in ui])
    print("marker pair cells:", len(codec.pairs))

    # Rebuild dialogue overlays, preserving each fid's original size/padding.
    per_fid = {fid: [] for fid in range(1, 11)}
    for mid, fid, old_off, stream in dlg:
        per_fid[fid].append((old_off, mid, codec.encode(stream, "dialogue")))
    dlg_new = {}
    for fid in range(1, 11):
        orig_size = len(ov[fid])
        buf = bytearray(START_PAD)
        offmap = {}
        for old_off, mid, raw in sorted(per_fid[fid], key=lambda x: x[0]):
            if old_off in offmap:
                raise ValueError("duplicate dialogue offset in fid %d: %#x" % (fid, old_off))
            if len(buf) % 2:
                buf.append(0)
            offmap[old_off] = len(buf)
            buf += raw
        if len(buf) > orig_size:
            raise ValueError(
                "marker dialogue overflow in fid %d: need %#x > %#x (short by %d bytes)"
                % (fid, len(buf), orig_size, len(buf) - orig_size))
        buf += b"\x00" * (orig_size - len(buf))
        ov[fid] = buf
        dlg_new[fid] = offmap
        print("  ov9_%02d: %d markers, used %#x/%#x" % (fid, len(per_fid[fid]), len(buf) - (orig_size - len(bytearray(buf))) if False else len(buf), orig_size))

    # Update dialogue pointer table.
    for mid, fid, old_off, stream in dlg:
        new_off = dlg_new[fid][old_off]
        struct.pack_into("<I", arm9, extract.DLG_PTR_OFF + 4 * mid, extract.OVA + new_off)

    # Rebuild UI overlay ov9_00.
    orig_size0 = len(ov[0])
    buf = bytearray(START_PAD)
    uimap = {}
    for old_off, stream in sorted(ui, key=lambda x: x[0]):
        if old_off in uimap:
            raise ValueError("duplicate UI offset %#x" % old_off)
        if len(buf) % 2:
            buf.append(0)
        uimap[old_off] = len(buf)
        buf += codec.encode(stream, "ui")
    if len(buf) > orig_size0:
        raise ValueError(
            "marker UI overflow: need %#x > %#x (short by %d bytes)"
            % (len(buf), orig_size0, len(buf) - orig_size0))
    used_ui = len(buf)
    buf += b"\x00" * (orig_size0 - len(buf))
    ov[0] = buf
    print("  ov9_00: %d UI markers, used %#x/%#x" % (len(ui), used_ui, orig_size0))
    for old_off, slots in refs.items():
        newval = extract.OVA + uimap[old_off]
        for slot in slots:
            struct.pack_into("<I", arm9, slot, newval)

    # Replace font table with the digraph English font.
    font = codec.font_table()
    if len(font) != engfont.FONT_BYTES:
        raise ValueError("bad font table size")
    arm9[engfont.FONT_OFFSET:engfont.FONT_OFFSET + engfont.FONT_BYTES] = font

    rom.arm9 = bytes(arm9)
    for fid in range(11):
        rom.files[fid] = bytes(ov[fid])
    data = ndsrom.save(rom, orig)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)
    print("wrote", out_path, len(data), "bytes")
    return out_path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT_DEFAULT)
    args = ap.parse_args(argv)
    build_marker(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
