"""Redraw g_plates: speaker/label nameplates (64x16 px = two 32x16 sprites, 4 tiles wide, 8 tiles each) and
country plates.  Run: python -X utf8 tools/gfx_g_plates.py   (writes gfx/out/g_plates/*, gfx/g_plates.tsv)

Sheets A/B are arm9 4bpp 0x6000 blocks; render them with --tiles-w 4: sprite s = rows s*16..s*16+15, plate p = sprites
2p (left half) and 2p+1 (right half).  Ink = index 15, halo 14 (edges) / 13 (corners), like the originals.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402
import engfont  # noqa: E402
from PIL import Image  # noqa: E402

OUT = ROOT / "gfx" / "out" / "g_plates"
PW, PH = 64, 16

# plate index -> English (None = leave).  Japanese in comments.
A = {
    0: "Syaoran", 1: "Sakura", 2: "Touya", 3: "Yukito", 4: "Fujitaka", 5: "Sakura's Father", 6: "Landlady",
    7: "Ruins Researcher", 8: "Citizen", 9: "Guard", 10: "Fei Wong Soldier", 11: "Kurogane", 12: "Tomoyo",
    13: "Soma", 14: "Assassin", 15: "Dimension Witch", 16: "Watanuki", 17: "Maru", 18: "Moro",
    19: "Mokona (White)", 20: "Mokona (Black)", 21: "Fai", 22: "Chii", 23: "King Ashura", 24: "Sorata",
    25: "Arashi", 26: "Shogo", 27: "Kanio", 28: "Masayoshi", 29: "Kanio's Lackey", 30: "Kanio's Lackey",
    31: "Royal Guard", 32: "Primera", 33: "Flame Kudan", 34: "Water Kudan", 35: "Chinese Kudan",
    36: "Dragon Kudan", 37: "Shell Kudan", 38: "Wind Kudan", 39: "Pterosaur Kudan", 40: "Voice Kudan",
    41: "Chunyan", 42: "Tambal", 43: "Burgal", 44: "Kiishimu", 45: "Chunyan", 46: "Secret Agents",
    47: "Secret Agents",
}
B = {
    0: "Secret Agents", 1: "Pops", 2: "Secret Arts Soldier", 3: "Town Hero", 4: "Soldier", 5: "Monster",
    6: "Kyle", 7: "Grosam", 8: "Princess Emeraude", 9: "Young Man", 10: "Mayor", 11: "Shopkeeper",
    12: "Girl", 13: "Mother", 14: "Townsperson", 15: "Boy", 16: "Fei Wong", 17: "Xing Huo", 18: "Clerk",
    19: "Host Unit", 20: "Guest Unit", 21: "Yuzuriha", 22: "Kusanagi", 23: "Ryuoh", 24: "Soma",
    25: "Seishiro", 26: "Erii", 27: "Assistant", 28: "Assistant", 29: "Caldina", 30: "Oriha",
    31: "Old Shopkeeper", 32: "Sanyun", 33: "Welcome Section", 34: "Do-It-Now Section", 35: "Sumomo",
    36: "Kotoko", 37: "Chitose", 38: "Yuzuriha's Dog", 39: "Oni Hunter", 40: "Oni Hunter", 41: "Citizen",
    42: "Oni", 43: "Oni", 44: "Man", 45: "Customer",
}
# 44/45 are 男 / 客 in the sheet (plate 44 = 男, 45 = 客); 46 is ??? (left), 47 empty.

INK, E1, E2 = 15, 14, 13

_GL = None


def glyph(ch):
    """(columns list of 11-bit ints, width) trimmed proportional glyph."""
    global _GL
    if _GL is None:
        _GL = engfont.glyphs()
    if ch == " ":
        return [], 3
    rows = _GL[ch]
    cols = [sum(1 << y for y in range(11) if rows[y] & (1 << (4 - x))) for x in range(5)]
    lo = 0
    while lo < 5 and not cols[lo]:
        lo += 1
    hi = 4
    while hi >= 0 and not cols[hi]:
        hi -= 1
    return cols[lo:hi + 1], hi - lo + 1


def text_mask(text, gap=1):
    """set of (x, y) ink pixels, width"""
    pts, x = set(), 0
    for ch in text:
        cols, w = glyph(ch)
        for i, c in enumerate(cols):
            for y in range(11):
                if c & (1 << y):
                    pts.add((x + i, y))
        x += w + gap
    return pts, x - gap


_S = {  # compact 5-row caps for the labels that do not fit the 5x11 face in 60 px
    "A": ("010", "101", "111", "101", "101"), "B": ("110", "101", "110", "101", "110"),
    "C": ("011", "100", "100", "100", "011"), "D": ("110", "101", "101", "101", "110"),
    "E": ("111", "100", "110", "100", "111"), "F": ("111", "100", "110", "100", "100"),
    "G": ("011", "100", "101", "101", "011"), "H": ("101", "101", "111", "101", "101"),
    "I": ("111", "010", "010", "010", "111"), "J": ("001", "001", "001", "101", "010"),
    "K": ("101", "101", "110", "101", "101"), "L": ("100", "100", "100", "100", "111"),
    "M": ("1001", "1111", "1111", "1001", "1001"), "N": ("1001", "1101", "1111", "1011", "1001"),
    "O": ("010", "101", "101", "101", "010"), "P": ("110", "101", "110", "100", "100"),
    "Q": ("010", "101", "101", "110", "011"), "R": ("110", "101", "110", "101", "101"),
    "S": ("011", "100", "010", "001", "110"), "T": ("111", "010", "010", "010", "010"),
    "U": ("101", "101", "101", "101", "111"), "V": ("101", "101", "101", "101", "010"),
    "W": ("1001", "1001", "1111", "1111", "0110"), "X": ("101", "101", "010", "101", "101"),
    "Y": ("101", "101", "010", "010", "010"), "Z": ("111", "001", "010", "100", "111"),
    "-": ("000", "000", "111", "000", "000"), "'": ("1", "1", "0", "0", "0"),
    "(": ("01", "10", "10", "10", "01"), ")": ("10", "01", "01", "01", "10"),
}


def small_mask(line, y0):
    pts, x = set(), 0
    for ch in line.upper():
        if ch == " ":
            x += 2
            continue
        g = _S[ch]
        for y, row in enumerate(g):
            for i, c in enumerate(row):
                if c == "1":
                    pts.add((x + i, y0 + y))
        x += len(g[0]) + 1
    return pts, max(x - 1, 0)


def small_lines(text, max_w=PW - 4):
    """Keep single line whenever compact 5-row caps fit inside max_w; otherwise split at one space minimising max width."""
    if small_mask(text, 0)[1] <= max_w:
        return [text]
    cands = []
    for i, ch in enumerate(text):
        if ch == " ":
            cands.append([text[:i], text[i + 1:]])
    return min(cands, key=lambda ls: max(small_mask(l, 0)[1] for l in ls)) if cands else [text]


def draw_plate(text, width=PW, style="ab"):
    """-> list of PH rows of `width` palette indices; raises if too wide.
    style ab: ink 15, halo 14/13.  style c: ink 8 (top) / 5 (bottom), outline 15 (country plates)."""
    pts, w = text_mask(text, 2 if style == "c" else 1)
    compact = w > width - 4
    if compact:  # compact face, one or two lines, each centred
        lines = small_lines(text, width - 4)
        oy = 4 if len(lines) == 2 else 5
        ink = set()
        for n, l in enumerate(lines):
            lp, lw = small_mask(l, oy + n * 6)
            if lw > width - 4:
                raise ValueError("%r too wide: %d px" % (text, lw))
            ink |= {(x + (width - lw) // 2, y) for x, y in lp}
    else:
        ox = (width - w) // 2
        oy = 4 if (style == "ab" and max(y for _, y in pts) <= 10) else 3
        ink = {(x + ox, y + oy) for x, y in pts}
    im = [[0] * width for _ in range(PH)]
    if style == "c" and compact:  # thin 3x5 face: bright ink + 1 px dark drop shadow reads better than an outline
        for (x, y) in ink:
            if (x + 1, y + 1) not in ink:
                im[y + 1][x + 1] = 5
        for (x, y) in ink:
            im[y][x] = 15
        return im
    for (x, y) in ink:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if (dx or dy) and (x + dx, y + dy) not in ink:
                    if style == "c":
                        v = 15
                    else:
                        v = E1 if not (dx and dy) else E2
                    if im[y + dy][x + dx] != E1:
                        im[y + dy][x + dx] = v
    top = min(y for _, y in ink)
    bot = max(y for _, y in ink)
    for (x, y) in ink:
        if style == "c":
            im[y][x] = 8 if (y - top) * 2 < (bot - top + 1) else 5
        else:
            im[y][x] = INK
    return im


def put(px, rows, s0, n):
    """write plate rows (n sprites wide) into sprites s0..s0+n-1 of the 4-tile-wide sheet image"""
    for h in range(n):
        for y in range(PH):
            for x in range(32):
                px[x, (s0 + h) * 16 + y] = (rows[y][h * 32 + x] * 17,) * 3


def build_sheet(va, size, table):
    raw = gfx.arm9_block(va, size)
    im = gfx.render_tiles(raw, gfx.ARM9_PALETTE, 4, 4)
    px = im.load()
    for p, text in table.items():
        put(px, draw_plate(text), 2 * p, 2)
    return im


# sheet C (0x020B9788, 0x2000): (first sprite, sprites, English); "???" at sprites 29-30 is left alone.
C = [(1, 2, "Clow Country"), (5, 2, "Nihon Country"), (9, 2, "Celes Country"), (13, 2, "Japan"),
     (16, 4, "Hanshin Republic"), (20, 4, "Nayutaya Country"), (25, 2, "Jade Country")]


def build_c():
    raw = gfx.arm9_block(0x020B9788, 0x2000)
    im = gfx.render_tiles(raw, gfx.ARM9_PALETTE, 4, 4)
    px = im.load()
    for s0, n, text in C:
        # wipe the whole plate first (also clears the leftover 国 box / stray sprite edges)
        for s in range(s0, s0 + n):
            for y in range(16):
                for x in range(32):
                    px[x, s * 16 + y] = (0, 0, 0)
        put(px, draw_plate(text, 32 * n, "c"), s0, n)
    return im


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    jobs = (
        ("A", 0x6000, (0x020A218C, 0x020C7788, 0x020EBE04, 0x0212E5A4), build_sheet(0x020A218C, 0x6000, A)),
        ("B", 0x6000, (0x020A818C, 0x020BB788, 0x020F1E04, 0x021345A4), build_sheet(0x020A818C, 0x6000, B)),
        ("C", 0x2000, (0x020B9788,), build_c()),
    )
    for name, size, vas, im in jobs:
        png = OUT / ("sheet%s.png" % name)
        im.save(png)
        binf = OUT / ("sheet%s.bin" % name)
        va0 = vas[0]
        import subprocess
        subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools" / "gfx.py"), "import-arm9", hex(va0),
                        str(png), str(binf), "--size", hex(size), "--tiles-w", "4"], check=True, cwd=str(ROOT))
        for va in vas:
            rows.append("arm9\t0x%08X\tgfx/out/g_plates/%s\t4\tsize 0x%X; %s" % (
                va, binf.name, size, "nameplates, 64x16 plates = 2 sprites of 4x2 tiles" if name != "C" else
                "country plates, sprites of 4x2 tiles"))
    (ROOT / "gfx" / "g_plates.tsv").write_text("\n".join(rows) + "\n", encoding="utf8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
