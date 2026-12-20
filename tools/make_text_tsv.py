"""Write build/text.tsv from script/*.json for tools/boxes.py (id, group, jp, en).

Newlines: dialogue [nl] and UI [u0]/[u2] become the literal two characters \\n;
all other control tokens are stripped.
Groups: D* -> dialogue (self-wrapping box, 17 glyph cells = 34 half-cells per line);
U* -> ui (self-wrapping box, 19 glyph cells = 38 half-cells); W* -> wireless (single line, 15 fullwidth = 30 half-cells).
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import engfont  # noqa: E402

SCRIPT = ROOT / "script"
OUT = ROOT / "build" / "text.tsv"
# Match UI colour codes [u1][uN] before generic tokens so [u1][u0]/[u1][u2] are not turned into newlines.
TOKEN = re.compile(r"\[u1\]\[u\d\]|\[([^\]\n]+)\]")
LINE_TAGS = {"nl", "u0", "u2"}


def flat(text, mode, encoded=False):
    if encoded and mode in ("dialogue", "ui") and text:
        out = []
        for is_tok, val in engfont.normalize_pieces(text):
            if is_tok:
                if val in LINE_TAGS:
                    out.append("\\n")
                elif val in engfont.PLACEHOLDERS:
                    out.append("? ")
            else:
                out.append(val + (" " if len(val) % 2 else ""))
        return "".join(out)
    out = []
    pos = 0
    for m in TOKEN.finditer(text):
        if m.start() > pos:
            out.append(text[pos:m.start()])
        if m.group(1) in LINE_TAGS:
            out.append("\\n")
        pos = m.end()
    if pos < len(text):
        out.append(text[pos:])
    return "".join(out)


def group_for(eid):
    if eid.startswith("D"):
        return "dialogue", "dialogue"
    if eid.startswith("U"):
        return "ui", "ui"
    if eid.startswith("W"):
        return "wireless", "wireless"
    raise ValueError("unknown entry id %r" % eid)


def rows():
    n = 0
    for path in sorted(SCRIPT.glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        for e in doc.get("entries", []):
            eid = e["id"]
            group, mode = group_for(eid)
            jp = flat(e.get("jp", ""), mode)
            en = flat(e.get("en", ""), mode, encoded=True)
            if "\t" in jp or "\t" in en:
                raise ValueError("tab in text for %r" % eid)
            yield eid, group, jp, en
            n += 1


def write_text_tsv(path=OUT):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# id\tgroup\tjp\ten"]
    n = 0
    for eid, group, jp, en in rows():
        lines.append(f"{eid}\t{group}\t{jp}\t{en}")
        n += 1
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return n


if __name__ == "__main__":
    n = write_text_tsv()
    print("wrote", OUT.relative_to(ROOT), n, "rows")
    sys.exit(0)
