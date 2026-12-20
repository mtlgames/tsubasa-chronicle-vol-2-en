"""English 5x11 digraph font and script text encoder for the 12x12 NDS glyph cell.

The game's renderer advances 12 px per 16-bit glyph id and draws a 12x12 1bpp
bitmap.  English text is packed two characters per glyph cell (each character
is a 5px-wide Shinonome K12-derived ASCII glyph at x=0 and x=6; the blitter
adds its normal 1px shadow).  A cell is assigned a glyph id 0..1791; the whole
font table replaces the original 1,792 Japanese cells.  Odd-length text runs
pad their final cell with a space on the right half.

Text uses the same square-bracket token syntax as script/*.json:
  dialogue: [nl], [color:1], [wait:02], ...  (encoded by tools/extract.py)
  UI:       [u0], [u1], [u2], [u3], [u5]
  placeholders [ph1000]/[ph1014]/[ph2000] render as '?'.
All non-token characters must be printable ASCII (0x20..0x7E).
"""
import base64
import re
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import extract  # noqa: E402

FONT_OFFSET = 0x0859B0
FONT_BYTES = 0x7E00
GLYPH_COUNT = 1792
GLYPH_SIZE = 18

# zlib+base64 of fonts/ascii5x11.txt (95 lines: code, eleven 5-bit row hex
# values from Shinonome K12, rows 1..11 mapped to 0..10; see docs/fonts.md).
_ASCII_B64 = (
    "eNqFV8lu2zAQvesrCPSSXAKSokipQA/WBgQ95gvSxK0DJHYRd3H/vuIMhxqKkgMMDJl+erM9DulPorooJXYP3f29+PH67+fhLL6/"
    "n97Ew+HleDqe3vbiq9Li5unw+H4W8qLl3Z28uOH2s3g6Pe/F4/FZTO+/n/6Kw/4i/jy+/t6fxc23l19nYSao+CIuYnrH3N4VWgr5"
    "gRVaCWnWTNLnhNFC7si2eMoAUOMMnp8Rg8yDUJU32QlphcTnAd0VenpuYGV6S1Mw03MvprIo5LH+Xf9VA0kNhPi1J18OyHXMYi3m"
    "WkgFGJ3mjisKMA04rcE4BlZCPLEsJuTiP03qq50xHjayOkdMtxFq9Dhh+uQnz5PnNWzzRMwICS7Sp6Qwr1JCDZs1s4GnBP2obltF"
    "E0ZDTZS34NGQo5EwZcB4gA2xhVcGwmBrLBgKTAMDpoCYSQlDSEFFwgUPMtQzRuW+HDDH+ui1vGqW1xZPk/wkedk7wuzWepRqo2zX"
    "AEEVhEFCVuEgZsUw/VI8mYSKEoPnr+vM18hy5/Vhc8NIwpRhy4d9yupjFNvjNDTmciFGszbptGWRpwxa9YuSTCVaNSBUDCAxDQJG"
    "TAUBSCah+ExaNXYbQ/UxjuLBdUcZTfE4wtRpGGMqIcQ0NBtzi7nvmErJ5vGImJYynYpQw6cJmNlXlySSWMy9pwhbstjZyIMNasDw"
    "pxKM5zUut0y+dyq57HVe50qt8VTJWVBlmuEaCBiaP565C7JfxsPn9sasq6r1pBIem67Hs5XzOFZYsvQULqo6ZaBNlOTVZJg85l06"
    "6/hBQH2vWtCt2TZXVN3sCwuVlAt5eqiD3rahqIaQi1KbZ3c1bt5qYswWzy8TT4cVHhtd4GFRwk0DRlbUj9WkOguSjr1r/ErAlAlP"
    "MoKo79bQ8O/n7bD0VaU8ikYN57EQp9mYDIhxxDNmjoIaC1tv5MX0Yxs21bd87a5ivJwK27Ka8CnE5o/trgoMMXR+qWFtgyCG7j/X"
    "8hqzOmf71MkNHug75FK4qJ/Vnvp2Fy7Krw331cTQV6ofv26X9xYXN+aQkdCcd6Sf5fxhGnN2icnnj3MMk08hxNQzJh9BAdMkvvzx"
    "x33VUMMd27mLEUR72bXpZUyzi3q4rhfuun68Fa7PbvJ6qVU3fPy/6T+QDmo+"
)

TOKEN_RE = re.compile(r"\[([^\]\n]+)\]")
PLACEHOLDERS = {"ph1000", "ph1014", "ph2000"}


def ascii_glyphs():
    """dict char -> list of 11 5-bit rows (bit 4 = leftmost pixel x=0)."""
    raw = zlib.decompress(base64.b64decode(_ASCII_B64)).decode("utf-8")
    out = {}
    for line in raw.splitlines():
        if not line or line.startswith("#"):
            continue
        code_s, rest = line.split(None, 1)
        code = int(code_s, 16)
        rows = [int(x, 16) for x in rest.split()]
        assert len(rows) == 11
        out[chr(code)] = rows
    assert all(chr(c) in out for c in range(0x20, 0x7F))
    return out


_GLYPHS = None


def glyphs():
    global _GLYPHS
    if _GLYPHS is None:
        _GLYPHS = ascii_glyphs()
    return _GLYPHS


def pair_bitmap(left, right):
    """Return the 18-byte 12x12 1bpp glyph for two ASCII characters."""
    gl = glyphs()
    if len(left) != 1 or len(right) != 1:
        raise ValueError(f"pair needs two chars: {left!r},{right!r}")
    for ch in (left, right):
        if ch not in gl:
            raise ValueError(f"non-ASCII/unprintable character in English text: {ch!r}")
    lrows = gl[left]
    rrows = gl[right]
    bits = 0
    for y in range(11):
        lv = lrows[y]
        rv = rrows[y]
        for x in range(5):
            if lv & (1 << (4 - x)):
                bits |= 1 << (y * 12 + x)
            if rv & (1 << (4 - x)):
                bits |= 1 << (y * 12 + 6 + x)
    return bits.to_bytes(18, "little")


def split_tokens(text):
    """Yield (is_token, value) pieces: tokens yield inner text, plain text chunks."""
    pos = 0
    for m in TOKEN_RE.finditer(text):
        if m.start() > pos:
            yield False, text[pos:m.start()]
        yield True, m.group(1)
        pos = m.end()
    if pos < len(text):
        yield False, text[pos:]


def plain_pairs(seg):
    """Pair a plain text run left-to-right, padding odd tail with a space."""
    if not seg:
        return []
    if any(not (0x20 <= ord(c) <= 0x7E) for c in seg):
        bad = sorted({c for c in seg if not (0x20 <= ord(c) <= 0x7E)})
        raise ValueError(f"English text must be printable ASCII; found {bad!r} in {seg!r}")
    chars = list(seg)
    if len(chars) % 2:
        chars.append(" ")
    return [(chars[i], chars[i + 1]) for i in range(0, len(chars), 2)]


def collect_pairs(texts):
    pairs = set()
    for text in texts:
        for is_tok, val in split_tokens(text):
            if is_tok:
                if val in PLACEHOLDERS:
                    pairs.update(plain_pairs("?"))
            else:
                pairs.update(plain_pairs(val))
    return pairs


class Codec:
    def __init__(self, texts=None, pairs=None):
        if pairs is None:
            pairs = collect_pairs(texts or [])
        self.pairs = sorted(pairs)
        if len(self.pairs) > GLYPH_COUNT:
            raise ValueError(
                f"English text needs {len(self.pairs)} distinct 2-char glyph cells > {GLYPH_COUNT} slots")
        self.codes = {p: i for i, p in enumerate(self.pairs)}

    def encode_plain(self, seg):
        out = bytearray()
        for p in plain_pairs(seg):
            out += struct.pack("<H", self.codes[p])
        return bytes(out)

    def encode(self, text, mode):
        """Encode a script-format text (tokens + ASCII) -> bytes incl. FFFF terminator."""
        out = bytearray()
        for is_tok, val in split_tokens(text):
            if is_tok:
                if val in PLACEHOLDERS:
                    out += self.encode_plain("?")
                else:
                    out += extract.token_to_bytes(val, mode)
            else:
                out += self.encode_plain(val)
        out += b"\xff\xff"
        return bytes(out)

    def font_table(self):
        table = bytearray(FONT_BYTES)
        for pair, code in self.codes.items():
            table[code * GLYPH_SIZE:(code + 1) * GLYPH_SIZE] = pair_bitmap(*pair)
        return bytes(table)


def chunk_text(text):
    """Printable ASCII text -> list of 2-char cells (odd tail padded with space)."""
    return ["".join(p) for p in plain_pairs(text)]


def assign_cells(cells, start=0, max_code=0x6FF):
    """Deterministic cell -> glyph-code map."""
    out = {}
    code = start
    for cell in sorted(set(cells)):
        if code > max_code:
            raise ValueError("too many pair cells for 1,792 glyph slots")
        out[cell] = code
        code += 1
    return out


def build_font(mapping):
    font = bytearray(FONT_BYTES)
    for cell, code in mapping.items():
        if len(cell) != 2 or not (0 <= code <= 0x6FF):
            raise ValueError("bad mapping entry %r -> %r" % (cell, code))
        font[code * GLYPH_SIZE:(code + 1) * GLYPH_SIZE] = pair_bitmap(cell[0], cell[1])
    return bytes(font)


def encode_plain(text, mapping):
    out = bytearray()
    for cell in chunk_text(text):
        if cell not in mapping:
            raise ValueError("unmapped pair cell %r" % cell)
        out += struct.pack("<H", mapping[cell])
    return bytes(out)


def marker_text(entry_id):
    """Marker string (no brackets so it is not parsed as a control token)."""
    return f"<{entry_id}> Quick brown"


def make_marker_stream(jp, entry_id):
    """Replace glyph text with the marker while preserving all control tokens."""
    pieces = list(split_tokens(jp))
    # controls/placeholders list with plain chunks marked; drop placeholder glyph tokens
    items = []
    for is_tok, val in pieces:
        if is_tok:
            if val in PLACEHOLDERS:
                continue
            items.append(("tok", val))
        else:
            items.append(("text", val))
    marker = marker_text(entry_id)
    first_text = next((i for i, (k, _) in enumerate(items) if k == "text"), None)
    if first_text is None:
        # controls only: put marker first, then controls
        out = [marker]
        out += [f"[{v}]" for k, v in items if k == "tok"]
    else:
        out = []
        for i, (k, v) in enumerate(items):
            if k == "tok":
                out.append(f"[{v}]")
            elif i == first_text:
                out.append(marker)
        # if the first text was empty? not possible since split_tokens omits empty plain
    return "".join(out)
