"""Redraw group g_buttons (arm9 4bpp button blocks) in English.

Usage: python -X utf8 tools/gfx_g_buttons.py [--scratch DIR]   (writes gfx/out/g_buttons/*.png/.bin and gfx/g_buttons.tsv)
Each asset is edited in a Canvas: a grid of tiles of the original block shown as one image, so wide buttons that the
game stores as several sprite pieces can be drawn across the seam.  Only palette indices already in the sheet are used.
"""
import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import engfont  # noqa: E402
import gfx  # noqa: E402

OUT = ROOT / "gfx" / "out" / "g_buttons"
GL = engfont.glyphs()


def load_tiles(va, size):
    raw = gfx.arm9_block(va, size)
    n = size // 32
    t = np.zeros((n, 8, 8), np.uint8)
    for i in range(n):
        for y in range(8):
            for x4 in range(4):
                b = raw[i * 32 + y * 4 + x4]
                t[i, y, x4 * 2] = b & 15
                t[i, y, x4 * 2 + 1] = b >> 4
    return t


class Canvas:
    """grid: list of rows, each a list of tile indices; image = tiles laid out as the grid says."""

    def __init__(self, tiles, grid):
        self.t, self.grid = tiles, grid
        self.h, self.w = len(grid) * 8, len(grid[0]) * 8
        self.a = np.zeros((self.h, self.w), np.uint8)
        for r, row in enumerate(grid):
            for c, ti in enumerate(row):
                self.a[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = tiles[ti]
        self.orig = self.a.copy()
        self.rects = []  # canvas-space clear rects

    def commit(self):
        for r, row in enumerate(self.grid):
            for c, ti in enumerate(row):
                self.t[ti] = self.a[r * 8:r * 8 + 8, c * 8:c * 8 + 8]

    def rows_fill(self, x0, x1, y0, y1, srcx):
        """clear [x0,x1) x [y0,y1) by copying each row's pixel from column srcx"""
        self.rects.append((x0, y0, x1, y1))
        for y in range(y0, y1):
            self.a[y, x0:x1] = self.orig[y, srcx(y) if callable(srcx) else srcx]

    def patch_fill(self, x0, x1, y0, y1, fn):
        self.rects.append((x0, y0, x1, y1))
        for y in range(y0, y1):
            for x in range(x0, x1):
                self.a[y, x] = fn(x, y)

    def text(self, s, cx, top, ink, shadow=None, adv=6, outline=None, clip=None, bold=False):
        """5x11 glyphs, cap box rows 0-8; centred on column cx, cap top at row `top`.  bold: 1-px smear right."""
        if bold:
            adv = max(adv, 7)
        wtot = (len(s) - 1) * adv + (6 if bold else 5)
        x = cx - wtot // 2
        cells = []
        for ch in s:
            rows = GL[ch]
            for gy in range(11):
                for gx in range(5):
                    if rows[gy] & (1 << (4 - gx)):
                        cells.append((x + gx, top + gy))
                        if bold:
                            cells.append((x + gx + 1, top + gy))
            x += adv
        ring = 1 if (outline is not None or shadow is not None) else 0
        if clip:
            for (px_, py_) in cells:
                assert clip[0] <= px_ - ring and px_ + ring < clip[2] and clip[1] <= py_ - ring and py_ + ring < clip[3], \
                    (s, px_, py_, clip)
        if shadow is not None:  # drop shadow: glyph shifted (+1,+1)
            for px_, py_ in cells:
                self.a[py_ + 1, px_ + 1] = shadow
        if outline is not None:
            for px_, py_ in cells:
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        self.a[py_ + dy, px_ + dx] = outline
        for px_, py_ in cells:
            self.a[py_, px_] = ink
        return x - adv + (6 if bold else 5)  # right edge

    def sheet_rects(self):
        out = []
        for (x0, y0, x1, y1) in self.rects:
            for r in range(y0 // 8, (y1 - 1) // 8 + 1):
                for c in range(x0 // 8, (x1 - 1) // 8 + 1):
                    ti = self.grid[r][c]
                    out.append((ti, max(x0, c * 8) - c * 8, max(y0, r * 8) - r * 8,
                                min(x1, c * 8 + 8) - c * 8, min(y1, r * 8 + 8) - r * 8))
        return out


def simple(t, n=24, w=8, base=0):
    """64x24 piece of a button block starting at tile `base`"""
    return Canvas(t, [list(range(base + r * w, base + r * w + w)) for r in range(n // w)])


def sheet_png(t, tw):
    n = len(t)
    th = n // tw
    im = Image.new("RGB", (tw * 8, th * 8))
    px = im.load()
    for i in range(n):
        for y in range(8):
            for x in range(8):
                v = int(t[i, y, x]) * 17
                px[(i % tw) * 8 + x, (i // tw) * 8 + y] = (v, v, v)
    return im


# ---------------------------------------------------------------- assets
ASSETS = []  # (name, [vas], size, tw, builder(t) -> list of Canvas, note)


def asset(name, vas, size, tw=8, note=""):
    def deco(fn):
        ASSETS.append((name, vas if isinstance(vas, list) else [vas], size, tw, fn, note))
        return fn
    return deco


def wide(t, m=0, tl=32):
    """button stored as a 64x24 piece (tiles m..m+23) and a 32x24 piece (tiles tl..tl+11), shown side by side"""
    return Canvas(t, [list(range(m + 8 * r, m + 8 * r + 8)) + list(range(tl + 4 * r, tl + 4 * r + 4)) for r in range(3)])


HATCH_EDGE = [int(ch) for ch in "3444443333333334444333344333333444443344443344444433444433"]  # clean bottom border row


def hatch_clear(c, x0=3, x1=95, y0=2, y1=22):
    """erase the label from a diagonal-hatch (9/c, stripes repeat every 7 px, shift 2 px per row) button face"""
    P, K = 7, 2
    votes = np.zeros((P, 2), int)
    for y in range(y0, y1):
        for x in range(x0, x1):
            v = c.a[y, x]
            if v in (9, 12):
                votes[(x + K * y) % P, int(v == 12)] += 1
    tab = [12 if votes[r, 1] > votes[r, 0] else 9 for r in range(P)]
    c.patch_fill(x0, x1, y0, y1, lambda x, y: tab[(x + K * y) % P])
    c.patch_fill(x0, x1, 22, 23, lambda x, y: HATCH_EDGE[(x - 2) % len(HATCH_EDGE)])
    c.patch_fill(x0, x1, 23, 24, lambda x, y: 2)


def hatch_button(word, cx=48, top=7):
    def build(t):
        c = wide(t)
        hatch_clear(c)
        c.text(word, cx, top, 15, outline=1, adv=7, clip=(3, 2, 95, 24))
        return [c]
    return build


def light_button(word, ink=1, cx=37, top=7):
    """light rounded button family: per-row gradient taken from column 63, glyph zone x 12..62"""
    def build(t):
        c = simple(t)
        c.rows_fill(10, 64, 1, 22, 63)
        c.text(word, cx, top, ink, clip=(12, 1, 63, 22), bold=len(word) <= 7)
        return [c]
    return build


asset("wl_ok", 0x02096700, 0x500, note="size 0x500; OK")(light_button("OK"))
asset("wl_quit", 0x02096C00, 0x500, note="size 0x500; Quit")(light_button("Quit"))
asset("wl_back", 0x02097100, 0x500, note="size 0x500; Back")(light_button("Back"))
asset("wl_end", 0x02099DB0, 0x500, note="size 0x500; End")(light_button("End"))
asset("wl_receive", 0x0209B1F8, 0x500, note="size 0x500; Receive")(light_button("Receive"))
asset("wl_continue", 0x0209CA80, 0x500, note="size 0x500; Continue")(light_button("Continue"))


asset("wh_create", 0x02097600, 0x600, note="size 0x600; Create Room; 96x24 canvas = tiles 0-23 (8 wide) + tiles 32-43 (4 wide)")(hatch_button("Create Room"))
asset("wh_find", 0x02097C00, 0x600, note="size 0x600; Find Room; 96x24 canvas = tiles 0-23 (8 wide) + tiles 32-43 (4 wide)")(hatch_button("Find Room"))
asset("wh_trade", 0x0209A2B0, 0x600, note="size 0x600; Card Trade; 96x24 canvas = tiles 0-23 (8 wide) + tiles 32-43 (4 wide)")(hatch_button("Card Trade"))
asset("wh_link", 0x0209A8B0, 0x600, note="size 0x600; Link Battle; 96x24 canvas = tiles 0-23 (8 wide) + tiles 32-43 (4 wide)")(hatch_button("Link Battle"))


def ornate_ok(word, pressed):
    """dark ornate plate with swirls: interior is flat index 1 under a d/8 (normal) or f/a (pressed) header"""
    d = 1 if pressed else 0

    def build(t):
        c = simple(t, 24 + 8 + 0, 8)  # rows 0-3 of the 64-wide sheet (32 px)
        top, bot = (3 + d, 27 + d)
        head = [15, 10] if pressed else [13, 8]  # f,a / d,8
        c.patch_fill(16, 58, top, bot, lambda x, y: head[y - top] if y - top < 2 else (2 if y == bot - 1 else 1))
        c.text(word, 36, 11 + d, 15, adv=7, bold=True, clip=(16, top + 2, 58, bot - 1))
        return [c]
    return build


def hex_edit(t, word, m=0, left_glyph=False):
    c = simple(t, base=m)
    # column 9 is bare face on the hex plates; on the Back plate the kana starts at x=9 in rows 9-14, so use column 8 there
    c.rows_fill(9 if left_glyph else 10, 63, 1, 21, (lambda y: 8 if 9 <= y <= 14 else 9) if left_glyph else 9)
    c.text(word, 36, 7, 15, outline=1, bold=True, clip=(10, 1, 63, 21))
    return c


def hex_button(word):
    return lambda t: [hex_edit(t, word)]


def swirl_edit(t, word, m, tl):
    """dark striped plate with a swirl at each end, 96x24 canvas; column 12 is bare face on every row"""
    c = wide(t, m, tl)
    c.rows_fill(13, 85, 3, 20, 12)
    # fake-bold turns 'm' and 'w' into blobs, so those words stay 1-px strokes with wide spacing
    c.text(word, 48, 7, 15, outline=1, adv=7, bold=not set("mw") & set(word), clip=(13, 3, 85, 20))
    return c


def start_sheet(t):
    return [hex_edit(t, "Back", 32, True),hex_edit(t, "Quit", 72),
            swirl_edit(t, "New Game", 112, 144), swirl_edit(t, "Continue", 160, 192)]


asset("start_sheet", 0x020CE97C, 0x1A00, note="size 0x1A00; Back/Quit/New Game/Continue; pieces at tiles 32, 72, 112+144, 160+192 (no OK button in this block)")(start_sheet)


def reselect(t):
    # no clean column here: banded face rebuilt from a per-row table read off the original (rows 1..22)
    face = [2, 4, 10, 12, 12, 13, 13, 13, 13, 13, 12, 12, 12, 10, 10, 8, 8, 8, 6, 6, 4, 11]
    c = simple(t)
    c.patch_fill(9, 64, 1, 23, lambda x, y: face[y - 1])
    c.text("Reselect", 36, 8, 15, outline=1, clip=(9, 1, 64, 23))
    return [c]


asset("wl_reselect", 0x0209EFE8, 0x500, note="size 0x500; Reselect")(reselect)
asset("ok_n", [0x020B2FDC, 0x020E3578, 0x021725B0], 0x500, note="size 0x500 each (3 identical copies); OK normal")(ornate_ok("OK", False))
asset("ok_p", [0x020B34DC, 0x020E3A78, 0x02172AB0], 0x500, note="size 0x500 each (3 identical copies); OK pressed")(ornate_ok("OK", True))
asset("hx_quit_n", 0x020A0D8C, 0x500, note="size 0x500; Quit normal")(hex_button("Quit"))
asset("hx_quit_p", 0x020A1C8C, 0x500, note="size 0x500; Quit pressed")(hex_button("Quit"))
asset("hx_end_n", 0x020A128C, 0x500, note="size 0x500; End normal")(hex_button("End"))
asset("hx_end_p", 0x020A178C, 0x500, note="size 0x500; End pressed")(hex_button("End"))


def dark_back(t):
    c = wide(t)
    c.rows_fill(20, 70, 3, 20, 16)  # striped face: each row is flat outside the label
    c.text("Back", 45, 7, 15, outline=1, bold=True, clip=(20, 3, 70, 20))
    return [c]


asset("dk_back_n", 0x020AEF28, 0x600, note="size 0x600; Back normal; 88x24 canvas = tiles 0-23 (8 wide) + tiles 32-43 (4 wide)")(dark_back)
asset("dk_back_p", 0x020AF528, 0x600, note="size 0x600; Back pressed; 88x24 canvas = tiles 0-23 (8 wide) + tiles 32-43 (4 wide)")(dark_back)


def notice(t):
    """free-standing banner word (tiles 16-39, 64x24): white outline, vertical e->1 grey gradient, glyphs stretched 2x tall"""
    c = Canvas(t, [list(range(r * 8, r * 8 + 8)) for r in range(6)])
    c.patch_fill(0, 64, 18, 39, lambda x, y: 0)
    grad = [14, 14, 13, 13, 12, 12, 11, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1]
    word, adv, top = "NOTICE!", 8, 20
    x = 32 - ((len(word) - 1) * adv + 6) // 2
    cells = set()
    for ch in word:
        for gy in range(9):
            for gx in range(5):
                if GL[ch][gy] & (1 << (4 - gx)):
                    for dx in (0, 1):  # 1-px smear right = bold
                        for dy in (0, 1):
                            cells.add((x + gx + dx, top + gy * 2 + dy))
        x += adv
    for (px_, py_) in cells:
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                assert 0 <= px_ + dx < 64 and 17 <= py_ + dy < 39
                c.a[py_ + dy, px_ + dx] = 15
    for (px_, py_) in cells:
        c.a[py_, px_] = grad[py_ - top]
    return [c]


asset("notice", 0x020CE37C, 0x600, note="size 0x600; Notice!; word is tiles 16-39 (8 wide), tiles 0-15 leaves untouched")(notice)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    ap.add_argument("--scratch", default=None)
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, vas, size, tw, fn, note in ASSETS:
        if a.only and a.only != name:
            continue
        t = load_tiles(vas[0], size)
        cv = fn(t)
        for c in cv:
            c.commit()
        png = OUT / (name + ".png")
        sheet_png(t, tw).save(png)
        binf = OUT / (name + ".bin")
        subprocess.run([sys.executable, "-X", "utf8", str(HERE / "gfx.py"), "import-arm9", hex(vas[0]), str(png),
                        str(binf), "--size", hex(size), "--tiles-w", str(tw)], check=True, stdout=subprocess.DEVNULL)
        for va in vas:
            rows.append("arm9\t0x%08X\tgfx/out/g_buttons/%s.bin\t%d\t%s" % (va, name, tw, note))
        if a.scratch:
            rects = []
            for c in cv:
                for (ti, x0, y0, x1, y1) in c.sheet_rects():
                    rects.append("%d,%d,%d,%d" % ((ti % tw) * 8 + x0, (ti // tw) * 8 + y0, x1 - x0, y1 - y0))
            (Path(a.scratch) / (name + ".rects")).write_text(" ".join(rects))
    if not a.only:
        (ROOT / "gfx" / "g_buttons.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
