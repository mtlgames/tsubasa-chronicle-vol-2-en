"""Phase 4 check: extraction roundtrip, table uniqueness, script sync, and full text coverage.

    python -X utf8 tools/extract_check.py

Checks against the original ROM in rom/ (pinned by rom.sha1):
- tbl/jp.tbl maps all 1,792 glyphs (0x0000..0x06FF; 1,415 kanji in 0x0179..0x06FF)
  to distinct characters; the 377 base glyphs match the verified Shift-JIS order.
- For every dialogue/UI string: tbl.Table.decode(raw) -> encode == raw (byte exact incl.
  FFFF terminator), and extract.encode_jp(jp) == raw for the jp stored in script/.
- script/*.json has all 9,980 dialogue entries, all 1,532 UI pointer targets
  (1,531 distinct terminated spans + one tail-shared suffix pointer), and the 2
  Shift-JIS wireless prompts, with ids/pointers/jp matching the ROM.
- Coverage: every dialogue overlay byte and ov9_00 byte is either inside a decoded
  string (start..terminator inclusive) or 0x00 padding; every 0xFFFF terminator is
  accounted for; no unexplained gaps or unparsed bytes.
"""
import collections
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import extract  # noqa: E402
from tbl import Table  # noqa: E402

SJIS_RANGES = [
    (0x0000, 0x003E, 0x8140), (0x003F, 0x006B, 0x8141), (0x006C, 0x0073, 0x814C),
    (0x0074, 0x007A, 0x8154), (0x007B, 0x0089, 0x815F), (0x008A, 0x0091, 0x8166),
    (0x0092, 0x009B, 0x81BD), (0x009C, 0x00B5, 0x81C4), (0x00B6, 0x00CF, 0x81CB),
    (0x00D0, 0x0122, 0x81CF), (0x0123, 0x0161, 0x821D), (0x0162, 0x0178, 0x821E),
]


def expected_base_glyphs():
    out = {}
    for a, b, base in SJIS_RANGES:
        for g in range(a, b + 1):
            sj = g + base
            out[g] = bytes([sj >> 8, sj & 0xFF]).decode("shift_jis")
    return out


def load_script():
    docs = {}
    for path in sorted((ROOT / "script").glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        docs[path.name] = doc
    return docs


def run_checks(verbose=False):
    errors = []

    def fail(msg):
        errors.append(msg)

    # --- table ---
    table = extract.load_table()
    base = expected_base_glyphs()
    seen = {}
    for g in range(0x700):
        key = bytes([g & 0xFF, g >> 8])
        if key not in table.dec:
            fail(f"tbl/jp.tbl missing glyph id {g:#06x}")
            continue
        val = table.dec[key]
        if len(val) != 1:
            fail(f"glyph {g:#06x} value is not one char: {val!r}")
        if g in base and val != base[g]:
            fail(f"base glyph {g:#06x} maps to {val!r}, expected {base[g]!r}")
        if val in seen:
            fail(f"duplicate output char {val!r}: glyph {seen[val]:#06x} and {g:#06x}")
        seen[val] = g
    kanji = [g for g in range(0x179, 0x700) if bytes([g & 0xFF, g >> 8]) in table.dec]
    if len(kanji) != 1415:
        fail(f"expected 1415 kanji glyphs (0x0179..0x06FF), found {len(kanji)}")
    if len(seen) < 1792:
        fail(f"expected at least 1792 distinct glyph values, found {len(seen)}")
    # every plain table entry roundtrips itself
    for code, val in table.dec.items():
        if code in (b"\x00\x10", b"\x14\x10", b"\x00\x20"):
            continue
        try:
            if table.encode(val) != code:
                fail(f"table self-roundtrip failed for {code.hex()}={val!r}")
        except Exception as exc:
            fail(f"table encode failed for {code.hex()}={val!r}: {exc}")

    # --- load ROM / expected extraction ---
    arm9, ov = extract.load_rom(extract.ROM_PATH)
    docs = load_script()
    script_entries = {}
    for fname, doc in docs.items():
        for e in doc.get("entries", []):
            eid = e["id"]
            if eid in script_entries:
                fail(f"duplicate script id {eid}")
            script_entries[eid] = e
        # every script doc holds required fields
        for e in doc.get("entries", []):
            for k in ("id", "ptr", "jp", "en"):
                if k not in e:
                    fail(f"{fname}: entry missing {k}: {e.get('id')}")
            if not isinstance(e.get("en"), str):
                fail(f"{fname}: en not a string for {e.get('id')}")
    expected_files = ({f"dialogue_{i:02d}.json" for i in range(1, 11)}
                      | {"ui.json", "wireless.json"})
    missing_files = sorted(expected_files - set(docs))
    if missing_files:
        fail(f"missing script files: {missing_files}")
    extra_files = sorted(set(docs) - expected_files)
    if extra_files:
        fail(f"unexpected script json files: {extra_files}")

    # --- dialogue ---
    ptrs = struct.unpack_from(f"<{extract.DLG_COUNT}I", arm9, extract.DLG_PTR_OFF)
    dlg_ranges = collections.defaultdict(list)
    dlg_terms = collections.defaultdict(set)
    seen_dlg_ids = set()
    for mid, p in enumerate(ptrs):
        slot = mid // 1100 + 2
        fid = extract.SLOT_FID[slot]
        name = extract.FID_NAME[fid]
        data = ov[fid]
        off = p - extract.OVA
        if off < 0 or off % 2 or off + 2 > len(data):
            fail(f"D{mid:04d}: bad pointer {p:#010x} in {name}")
            continue
        try:
            text, used = table.decode(data, off)
            raw = bytes(data[off:off + used])
            if not raw.endswith(b"\xff\xff"):
                fail(f"D{mid:04d}: no FFFF terminator at {off:#x}")
            if table.encode(text) != raw:
                fail(f"D{mid:04d}: tbl.Table raw roundtrip mismatch at {off:#x}")
            jp = extract.table_text_to_jp(text, "dialogue")
            if extract.encode_jp(table, jp, "dialogue") != raw:
                fail(f"D{mid:04d}: extract encode roundtrip mismatch at {off:#x}")
        except Exception as exc:
            fail(f"D{mid:04d}: decode error at {off:#x}: {exc}")
            continue
        eid = f"D{mid:04d}"
        seen_dlg_ids.add(eid)
        e = script_entries.get(eid)
        if e is None:
            fail(f"{eid}: missing from script/")
        else:
            if e.get("jp") != jp:
                fail(f"{eid}: jp differs from ROM decode")
            if e.get("ptr") != f"0x{p:08X}":
                fail(f"{eid}: ptr differs from dialogue table")
        if fid == 0:
            fail(f"{eid}: dialogue points into ov9_00")
        dlg_ranges[fid].append((off, off + used, f"D{mid:04d}"))
        if raw[-2:] != b"\xff\xff":
            fail(f"{eid}: raw slice does not end at terminator")
    for mid in range(extract.DLG_COUNT):
        if f"D{mid:04d}" not in script_entries:
            fail(f"D{mid:04d}: missing script id")
    for fid in range(1, 11):
        data = ov[fid]
        ranges = sorted(dlg_ranges[fid])
        if not ranges:
            fail(f"ov9 fid {fid}: no dialogue strings decoded")
            continue
        covered = bytearray(len(data))
        terms = set()
        prev_end = 0
        for a, b, eid in ranges:
            if a < prev_end:
                fail(f"{eid}: overlapping dialogue range {a:#x}..{b:#x}")
            if a % 2 or b % 2:
                fail(f"{eid}: odd dialogue range {a:#x}..{b:#x}")
            for i in range(a, b):
                covered[i] = 1
            terms.add(b - 2)
            prev_end = max(prev_end, b)
        gaps = [i for i, c in enumerate(covered) if not c]
        nz = [i for i in gaps if data[i] != 0]
        if nz:
            fail(f"ov9 fid {fid}: {len(nz)} non-zero uncovered bytes, first {nz[:8]}")
        # every aligned FFFF in the overlay must be a covered terminator
        ffff = {i for i in range(0, len(data) - 1, 2)
                if data[i] == 0xFF and data[i + 1] == 0xFF}
        if not ffff <= terms:
            fail(f"ov9 fid {fid}: {len(ffff - terms)} uncovered FFFF halfwords")
        if len(terms) != len(ranges):
            fail(f"ov9 fid {fid}: terminator collision among dialogue strings")
        if verbose:
            print(f"  {extract.FID_NAME[fid]}: {len(ranges)} dialogue strings, "
                  f"{sum(covered)}/{len(data)} bytes covered, {len(gaps)} zero gaps")

    # --- UI / ov9_00 ---
    ov0 = ov[0]
    starts, refs, base_refs = extract.scan_ui_starts(arm9, len(ov0))
    if len(base_refs) != 1:
        fail(f"expected 1 overlay-base literal pointer, found {len(base_refs)}: {base_refs}")
    ui_ranges = []
    ui_terms = set()
    for off in starts:
        try:
            text, used = table.decode(ov0, off)
            raw = bytes(ov0[off:off + used])
            if not raw.endswith(b"\xff\xff"):
                fail(f"U{off:04X}: no FFFF terminator")
            if table.encode(text) != raw:
                fail(f"U{off:04X}: tbl.Table raw roundtrip mismatch")
            jp = extract.table_text_to_jp(text, "ui")
            if extract.encode_jp(table, jp, "ui") != raw:
                fail(f"U{off:04X}: extract encode roundtrip mismatch")
        except Exception as exc:
            fail(f"U{off:04X}: decode error at {off:#x}: {exc}")
            continue
        eid = f"U{off:04X}"
        e = script_entries.get(eid)
        if e is None:
            fail(f"{eid}: missing from script/")
        else:
            if e.get("jp") != jp:
                fail(f"{eid}: jp differs from ROM decode")
            if e.get("ptr") != f"0x{extract.OVA + off:08X}":
                fail(f"{eid}: ptr differs from overlay address")
        ui_ranges.append((off, off + used, eid, raw))
        ui_terms.add(off + used - 2)
    # nested pointers must be exact shared suffixes of a containing string
    nested = 0
    by_start = {a: (b, eid, raw) for a, b, eid, raw in ui_ranges}
    for a, b, eid, raw in ui_ranges:
        for pa in sorted(by_start):
            if pa >= a:
                break
            pb, peid, praw = by_start[pa]
            if a < pb:
                if not (b == pb and praw.endswith(raw)):
                    fail(f"{eid}: overlaps {peid} but is not a shared suffix")
                nested += 1
    covered = bytearray(len(ov0))
    for a, b, eid, raw in ui_ranges:
        if a % 2 or b % 2:
            fail(f"{eid}: odd UI range {a:#x}..{b:#x}")
        for i in range(a, b):
            covered[i] = 1
    gaps = [i for i, c in enumerate(covered) if not c]
    nz = [i for i in gaps if ov0[i] != 0]
    if nz:
        fail(f"ov9_00: {len(nz)} non-zero uncovered bytes, first {nz[:8]}: {ov0[nz[0]]:#x}")
    ffff = {i for i in range(0, len(ov0) - 1, 2)
            if ov0[i] == 0xFF and ov0[i + 1] == 0xFF}
    if not ffff <= ui_terms:
        fail(f"ov9_00: {len(ffff - ui_terms)} uncovered FFFF halfwords")
    # every real pointer target is represented by an entry
    if len(ui_ranges) != len(starts):
        fail(f"UI entries {len(ui_ranges)} != pointer targets {len(starts)}")
    for off in starts:
        if f"U{off:04X}" not in script_entries:
            fail(f"U{off:04X}: pointer target missing from script/")
    if verbose:
        print(f"  ov9_00: {len(ui_ranges)} pointer targets, {len(ui_terms)} distinct terminators, "
              f"{len(base_refs)} base literal skipped, {nested} tail-shared suffix pointer(s), "
              f"{len(gaps)} zero gaps")

    # --- wireless Shift-JIS prompts ---
    w_expected = []
    for va, eid in extract.WIRELESS:
        off = va - 0x02000000
        z = arm9.find(b"\x00", off)
        raw = bytes(arm9[off:z])
        try:
            jp = raw.decode("shift_jis")
        except Exception as exc:
            fail(f"{eid}: shift_jis decode failed: {exc}")
            continue
        if jp.encode("shift_jis") != raw:
            fail(f"{eid}: shift_jis roundtrip mismatch")
        e = script_entries.get(eid)
        if e is None:
            fail(f"{eid}: missing from script/")
        else:
            if e.get("jp") != jp:
                fail(f"{eid}: jp differs from arm9 decode")
            if e.get("ptr") != f"0x{va:08X}":
                fail(f"{eid}: ptr differs from arm9 address")
        w_expected.append(eid)
    if len(w_expected) != 2:
        fail(f"expected 2 wireless prompts, checked {len(w_expected)}")

    # --- global counts ---
    n_dlg = sum(1 for eid in script_entries if eid.startswith("D"))
    n_ui = sum(1 for eid in script_entries if eid.startswith("U"))
    n_w = sum(1 for eid in script_entries if eid.startswith("W"))
    if n_dlg != 9980:
        fail(f"script dialogue count {n_dlg} != 9980")
    if len(script_entries) != 9980 + len(starts) + 2:
        fail(f"script entry total {len(script_entries)} != 9980 + {len(starts)} + 2")
    if n_w != 2:
        fail(f"script wireless count {n_w} != 2")
    # all script ids must be one of the expected prefixes/ids
    for eid in script_entries:
        if not (eid.startswith("D") or eid.startswith("U") or eid.startswith("W")):
            fail(f"unexpected script id {eid}")

    if errors:
        print(f"extract: FAIL: {len(errors)} problem(s)")
        for msg in errors[:100]:
            print(" ", msg)
        if len(errors) > 100:
            print(f"  ... and {len(errors) - 100} more")
        return 1
    print(f"extract: ok: 1792 glyphs (1415 kanji, unique), 9980 dialogue + {len(ui_ranges)} UI "
          f"({len(ui_terms)} distinct FFFF spans) + 2 wireless, roundtrip and coverage green")
    return 0


def main():
    return run_checks(verbose=True)


if __name__ == "__main__":
    sys.exit(main())
