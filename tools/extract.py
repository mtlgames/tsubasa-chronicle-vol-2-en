"""Extract all translatable text from the original ROM into script/*.json.

    python -X utf8 tools/extract.py

Sources (see docs/re/text.md):
- ov9_01..ov9_10: 9,980 dialogue strings (msg_id 0..9979), 16-bit glyph ids,
  FFFE-prefixed control sequences, FFFF terminator.
- ov9_00: system/UI/menu/card/fortune/credits strings, 16-bit glyph ids,
  FFFE <sub> control codes, FFFF terminator.  Starts come from every aligned
  u32 pointer in arm9.bin into the overlay (excluding the overlay base literal
  0x023197E0 and the dialogue pointer table).
- arm9.bin: 2 live Shift-JIS wireless prompts (NUL terminated).

Glyph runs are decoded/encoded through tbl/jp.tbl (tools/tbl.py).  Control
units are exposed to translators as square-bracket tokens; e.g. dialogue
`[nl]`, `[color:1]`, `[wait:02]`, `[call:00102]`, UI `[u0]`, `[u2]`, and
placeholder glyphs `[ph1014]`.  Roundtrip is exact: encode(decode(bytes)) ==
bytes including terminator.

script/*.json is written with indent=1 and UTF-8 (ensure_ascii=False).
Existing English and layout fields (en, box, max, speaker, status, notes) are
preserved by id, so re-running extraction never clobbers translation work.
"""
import argparse
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from tbl import Table  # noqa: E402

ROM_PATH = ROOT / "rom" / "Tsubasa Chronicle Vol. 2 (Japan).nds"
TBL_PATH = ROOT / "tbl" / "jp.tbl"
SCRIPT_DIR = ROOT / "script"

OVA = 0x023197E0
DLG_PTR_OFF = 0x0F7E04
DLG_COUNT = 9980
DLG_PTR_LO = DLG_PTR_OFF
DLG_PTR_HI = DLG_PTR_OFF + DLG_COUNT * 4

# slot (1..11) -> rom.files index; see docs/re/text.md
SLOT_FID = {1: 0, 2: 1, 3: 10, 4: 9, 5: 8, 6: 7, 7: 6, 8: 5, 9: 4, 10: 3, 11: 2}
FID_NAME = {0: "ov9_00", 1: "ov9_01", 2: "ov9_02", 3: "ov9_03", 4: "ov9_04",
            5: "ov9_05", 6: "ov9_06", 7: "ov9_07", 8: "ov9_08", 9: "ov9_09", 10: "ov9_10"}
DIALOGUE_OVERLAYS = ["ov9_01", "ov9_02", "ov9_03", "ov9_04", "ov9_05",
                     "ov9_06", "ov9_07", "ov9_08", "ov9_09", "ov9_10"]

# (group, sub) -> (token name, argc) from docs/re/text.md
DIALOGUE_CONTROLS = [
    ((0, 1), "auto", 2), ((0, 2), "color", 1), ((0, 3), "speed", 2),
    ((0, 4), "wait", 2), ((0, 5), "fx1", 2), ((0, 6), "fx2", 3),
    ((0, 7), "fx4", 0), ((0, 8), "fx8", 0), ((0, 9), "fx16", 0),
    ((1, 0), "waitinput", 0), ((1, 6), "flag6", 0), ((1, 7), "flag7", 0),
    ((1, 8), "flag8", 0), ((1, 9), "state", 2),
    ((2, 0), "nl", 0), ((2, 1), "call", 5), ((2, 2), "var", 5),
    ((2, 3), "dyn", 0), ((2, 4), "ui", 3), ((2, 5), "close", 3),
]
DIALOGUE_ARGC = {(g, s): argc for (g, s), _, argc in DIALOGUE_CONTROLS}
DIALOGUE_NAMES = {(g, s): name for (g, s), name, _ in DIALOGUE_CONTROLS}
DIALOGUE_BY_NAME = {name: (g, s, argc) for (g, s), name, argc in DIALOGUE_CONTROLS}
UI_SUBS = {0, 1, 2, 3, 5}
PLACEHOLDERS = {0x1000: "[ph1000]", 0x1014: "[ph1014]", 0x2000: "[ph2000]"}
PLACEHOLDER_TOKENS = {tok: val for val, tok in PLACEHOLDERS.items()}

WIRELESS = [(0x020A02E8, "W020A02E8"), (0x020A0308, "W020A0308")]

# table text produced by tbl.Table.decode() for our tbl/jp.tbl:
#   {fffe:XXXX} = one FFFE control unit (XXXX = 2 value bytes hex, file order)
#   {end}       = FFFF terminator
#   [phNNNN]    = placeholder glyph code mapped from its 2 raw bytes
_TABLE_TOKEN_RE = re.compile(r"\{fffe:([0-9A-Fa-f]{4})\}|\{end\}|\[ph[0-9]+\]")
_SCRIPT_TOKEN_RE = re.compile(r"\[([^\]\n]+)\]")
# glyph characters in tbl/jp.tbl are all single non-ASCII Unicode characters
# (plus fullwidth space); these ASCII bytes never occur inside glyph text.
_FORBIDDEN_PLAIN = set("{}[]")


def load_table(path=TBL_PATH):
    return Table.load(path)


def load_rom(path=ROM_PATH):
    """Return (arm9 bytes, {fid: bytes} for fids 0..10)."""
    import ndspy.rom
    rom = ndspy.rom.NintendoDSRom(Path(path).read_bytes())
    arm9 = bytes(rom.arm9)
    ov = {i: bytes(rom.files[i]) for i in range(11)}
    return arm9, ov


def _dialogue_token(group, sub, args):
    try:
        name = DIALOGUE_NAMES[(group, sub)]
        argc = DIALOGUE_ARGC[(group, sub)]
    except KeyError:
        raise ValueError(f"unknown dialogue control ({group},{sub})")
    if len(args) != argc:
        raise ValueError(f"control {name} wants {argc} args, got {args}")
    if any(not (0 <= a <= 9) for a in args):
        raise ValueError(f"non-digit argument in control {name}: {args}")
    if argc == 0:
        return f"[{name}]"
    return f"[{name}:{''.join(str(a) for a in args)}]"


def table_text_to_jp(text, mode):
    """Convert tbl.decode()'s table text into script jp tokens.

    mode is 'dialogue' or 'ui'.  'ui' controls are single (FFFE, sub) units;
    dialogue controls group n units as (FFFE,g)(FFFE,s)[(FFFE,arg)]*argc.
    """
    out = []
    pos = 0
    ended = False
    group = sub = argc = None
    args = []

    def flush_plain(chunk):
        nonlocal group
        if not chunk:
            return
        if group is not None or sub is not None:
            raise ValueError(f"text inside a control sequence: {chunk!r}")
        if any(c in _FORBIDDEN_PLAIN for c in chunk):
            raise ValueError(f"unexpected ASCII delimiter in decoded text: {chunk!r}")
        out.append(chunk)

    for m in _TABLE_TOKEN_RE.finditer(text):
        flush_plain(text[pos:m.start()])
        tok = m.group(0)
        if tok == "{end}":
            if mode == "dialogue" and (group is not None or sub is not None):
                raise ValueError("unterminated dialogue control before {end}")
            if sub is not None:
                raise ValueError("unterminated dialogue control before {end}")
            ended = True
            pos = m.end()
            break
        if m.group(1):
            val = struct.unpack("<H", bytes.fromhex(m.group(1)))[0]
            if mode == "ui":
                out.append(f"[u{val}]")
            else:
                if group is None:
                    group = val
                elif sub is None:
                    sub = val
                    argc = DIALOGUE_ARGC.get((group, sub))
                    if argc is None:
                        raise ValueError(f"unknown dialogue control ({group},{sub})")
                    if argc == 0:
                        out.append(_dialogue_token(group, sub, []))
                        group = sub = argc = None
                    else:
                        args = []
                else:
                    args.append(val)
                    if len(args) == argc:
                        out.append(_dialogue_token(group, sub, args))
                        group = sub = argc = None
                        args = []
        else:
            # placeholder token ([phNNNN]) - belongs to plain glyph text
            if group is not None or sub is not None:
                raise ValueError(f"text inside a control sequence: {tok!r}")
            out.append(tok)
        pos = m.end()

    if not ended:
        raise ValueError("table text has no {end} terminator")
    if text[pos:]:
        raise ValueError(f"text after {{end}}: {text[pos:]!r}")
    if group is not None or sub is not None:
        raise ValueError("incomplete dialogue control at end of string")
    return "".join(out)


def token_to_bytes(token, mode):
    """Encode the inner text of a square-bracket token to raw bytes."""
    if f"[{token}]" in PLACEHOLDER_TOKENS:
        return struct.pack("<H", PLACEHOLDER_TOKENS[f"[{token}]"])
    if mode == "ui":
        if not (token.startswith("u") and token[1:].isdigit()):
            raise ValueError(f"unknown UI token [{token}]")
        sub = int(token[1:])
        if sub not in UI_SUBS:
            raise ValueError(f"unknown UI control subcode {sub}")
        return struct.pack("<HH", 0xFFFE, sub)
    if mode == "dialogue":
        if token in DIALOGUE_BY_NAME:
            name = token
            rest = ""
        elif ":" in token and token.split(":", 1)[0] in DIALOGUE_BY_NAME:
            name, rest = token.split(":", 1)
        else:
            raise ValueError(f"unknown dialogue token [{token}]")
        group, sub, argc = DIALOGUE_BY_NAME[name]
        if argc == 0:
            if rest:
                raise ValueError(f"dialogue token [{token}] takes no arguments")
            digits = []
        else:
            if len(rest) != argc or not rest.isdigit():
                raise ValueError(f"dialogue token [{token}] needs {argc} digit arguments")
            digits = [int(ch) for ch in rest]
        out = bytearray()
        out += struct.pack("<HH", 0xFFFE, group)
        out += struct.pack("<HH", 0xFFFE, sub)
        for d in digits:
            out += struct.pack("<HH", 0xFFFE, d)
        return bytes(out)
    raise ValueError(f"tokens are not valid in {mode} text: [{token}]")


def encode_jp(table, jp, mode):
    """Encode script jp (with bracket tokens) for mode -> bytes incl. FFFF terminator."""
    out = bytearray()
    pos = 0

    def plain(chunk):
        if not chunk:
            return
        if any(c in _FORBIDDEN_PLAIN for c in chunk):
            raise ValueError(f"unexpected bracket/brace in plain text: {chunk!r}")
        out.extend(table.encode(chunk))

    for m in _SCRIPT_TOKEN_RE.finditer(jp):
        plain(jp[pos:m.start()])
        if m.start() != pos and any(c in _FORBIDDEN_PLAIN for c in jp[pos:m.start()]):
            raise ValueError(f"malformed token text near {jp[pos:m.start()]!r}")
        out.extend(token_to_bytes(m.group(1), mode))
        pos = m.end()
    if any(c in _FORBIDDEN_PLAIN for c in jp[pos:]):
        raise ValueError(f"malformed token text near {jp[pos:]!r}")
    plain(jp[pos:])
    out += b"\xff\xff"
    return bytes(out)


def decode_string(table, data, offset, mode):
    """Decode one terminated string at data[offset:] -> (jp, raw bytes incl FFFF, used bytes)."""
    text, used = table.decode(data, offset)
    jp = table_text_to_jp(text, mode)
    raw = bytes(data[offset:offset + used])
    if not raw.endswith(b"\xff\xff"):
        raise ValueError(f"string at {offset:#x} did not end with FFFF")
    return jp, raw, used


def scan_ui_starts(arm9, ov0_len):
    """Return (sorted offsets, refs_by_offset, skipped_base_refs).

    Every 4-byte aligned arm9 word inside the overlay is a pointer reference.
    The exact overlay base literal 0x023197E0 is the loader base, not a string
    pointer (docs/re/text.md), and is skipped.
    """
    lo, hi = OVA, OVA + ov0_len
    refs = {}
    base_refs = []
    for off in range(0, len(arm9) - 3, 4):
        if DLG_PTR_LO <= off < DLG_PTR_HI:
            continue
        v = struct.unpack_from("<I", arm9, off)[0]
        if lo <= v < hi:
            if v == OVA:
                base_refs.append((off, v))
                continue
            refs.setdefault(v - lo, []).append(off)
    return sorted(refs), refs, base_refs


def extract_docs(rom_path=ROM_PATH, table_path=TBL_PATH):
    """Extract everything into [{filename, doc}, ...] without writing files."""
    table = load_table(table_path)
    arm9, ov = load_rom(rom_path)

    # dialogue strings, grouped by overlay
    by_overlay = {name: [] for name in DIALOGUE_OVERLAYS}
    ptrs = struct.unpack_from(f"<{DLG_COUNT}I", arm9, DLG_PTR_OFF)
    for mid, p in enumerate(ptrs):
        slot = mid // 1100 + 2
        fid = SLOT_FID[slot]
        name = FID_NAME[fid]
        data = ov[fid]
        off = p - OVA
        if not (0 <= off < len(data)) or off % 2:
            raise ValueError(f"bad dialogue pointer msg {mid}: {p:#x} -> {name}+{off:#x}")
        jp, raw, used = decode_string(table, data, off, "dialogue")
        by_overlay[name].append({
            "id": f"D{mid:04d}",
            "ptr": f"0x{p:08X}",
            "box": "dialogue",
            "max": 34,
            "jp": jp,
            "en": "",
        })
    docs = []
    for slot in range(2, 12):
        fid = SLOT_FID[slot]
        name = FID_NAME[fid]
        lo = (slot - 2) * 1100
        hi = min((slot - 1) * 1100, DLG_COUNT)
        docs.append((f"dialogue_{slot - 1:02d}.json", {
            "source": f"{name} (dialogue; msg_id {lo}..{hi - 1})",
            "slot": slot,
            "entries": by_overlay[name],
        }))

    # UI overlay ov9_00
    ov0 = ov[0]
    starts, refs, base_refs = scan_ui_starts(arm9, len(ov0))
    ui_entries = []
    ranges = []
    for off in starts:
        jp, raw, used = decode_string(table, ov0, off, "ui")
        entry = {
            "id": f"U{off:04X}",
            "ptr": f"0x{OVA + off:08X}",
            "box": "ui",
            "max": 38,
            "jp": jp,
            "en": "",
        }
        ranges.append((off, off + used, entry, raw))
    # annotate pointers that land inside another string at a shared suffix
    for off, end, entry, raw in ranges:
        for poff, pend, pentry, praw in ranges:
            if poff < off < pend:
                if not praw.endswith(raw) or not (end == pend):
                    raise ValueError(
                        f"pointer U{off:04X} lands inside U{poff:04X} but is not a shared suffix")
                entry["notes"] = (
                    f"original pointer targets the tail shared with {pentry['id']}")
    ui_entries = [entry for _, _, entry, _ in ranges]
    docs.append(("ui.json", {
        "source": "ov9_00 (slot 1) system/UI/menu/card/fortune/credits",
        "entries": ui_entries,
    }))

    # Shift-JIS live prompts in arm9
    wireless_entries = []
    for va, eid in WIRELESS:
        if not (0x02000000 <= va < 0x02000000 + len(arm9)):
            raise ValueError(f"wireless prompt outside arm9: {va:#x}")
        off = va - 0x02000000
        z = arm9.find(b"\x00", off)
        if z < 0:
            raise ValueError(f"wireless prompt at {va:#x} has no NUL terminator")
        raw = arm9[off:z]
        jp = raw.decode("shift_jis")
        if jp.encode("shift_jis") != raw:
            raise ValueError(f"wireless prompt at {va:#x} does not roundtrip")
        wireless_entries.append({
            "id": eid,
            "ptr": f"0x{va:08X}",
            "box": "wireless",
            "max": 30,
            "jp": jp,
            "en": "",
        })
    docs.append(("wireless.json", {
        "source": "arm9.bin Shift-JIS live wireless prompts",
        "encoding": "shift_jis",
        "entries": wireless_entries,
    }))
    return docs


def write_docs(docs, script_dir=SCRIPT_DIR):
    """Write script JSON, preserving existing en/layout/review fields by id."""
    script_dir = Path(script_dir)
    script_dir.mkdir(parents=True, exist_ok=True)
    preserve = ("en", "box", "max", "speaker", "status", "notes", "dup", "refs")
    total = 0
    for filename, doc in docs:
        path = script_dir / filename
        old = {}
        if path.exists():
            try:
                od = json.loads(path.read_text(encoding="utf-8"))
                old = {e["id"]: e for e in od.get("entries", [])}
            except Exception:
                old = {}
        new_entries = []
        for e in doc["entries"]:
            ne = {"id": e["id"]}
            for k, v in e.items():
                if k != "id":
                    ne[k] = v
            oe = old.get(e["id"], {})
            for k in preserve:
                if k in oe and oe[k] not in (None, ""):
                    ne[k] = oe[k]
            ne.setdefault("en", "")
            new_entries.append(ne)
        doc = dict(doc)
        doc["entries"] = new_entries
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n",
                        encoding="utf-8", newline="\n")
        total += len(new_entries)
    return total


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rom", type=Path, default=ROM_PATH)
    ap.add_argument("--tbl", type=Path, default=TBL_PATH)
    ap.add_argument("--out", type=Path, default=SCRIPT_DIR)
    args = ap.parse_args(argv)
    docs = extract_docs(args.rom, args.tbl)
    total = write_docs(docs, args.out)
    counts = ", ".join(f"{fn}={len(doc['entries'])}" for fn, doc in docs)
    print(f"wrote {total} entries to {args.out}: {counts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
