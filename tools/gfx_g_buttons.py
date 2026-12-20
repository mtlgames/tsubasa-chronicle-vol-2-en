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

    def text(self, s, cx, top, ink, shadow=None, adv=6, outline=None, clip=None, bold=False, prop=False):
        """5x11 glyphs, cap box rows 0-8; centred on column cx, cap top at row `top`.  bold: 1-px smear right."""
        if prop:
            glyphs = []
            for ch in s:
                rows = GL[ch]
                cols = [c for c in range(5) if any(rows[gy] & (1 << (4 - c)) for gy in range(11))]
                if not cols:
                    glyphs.append((rows, 0, 2, False))
                else:
                    glyphs.append((rows, cols[0], cols[-1] - cols[0] + 1, bold and ch not in "mwMW"))
            gap = 1
            wtot = sum(w + (1 if b else 0) + gap for _, _, w, b in glyphs) - gap
            x = cx - wtot // 2
            cells = []
            for rows, c0, w, b in glyphs:
                if w > 0 and any(rows):
                    for gy in range(11):
                        for gx in range(c0, c0 + w):
                            if rows[gy] & (1 << (4 - gx)):
                                cells.append((x + gx - c0, top + gy))
                                if b:
                                    cells.append((x + gx - c0 + 1, top + gy))
                x += w + (1 if b else 0) + gap
            right_edge = x - gap
        else:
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
            right_edge = x - adv + (6 if bold else 5)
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
        return right_edge  # right edge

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


HEX_FACE_N = [12, 2, 9, 5, 6, 5, 5, 9, 9, 5, 6, 9, 5, 6, 6, 6, 6, 10, 2, 14]  # rows 1..20 (normal)
HEX_FACE_P = [13, 2, 10, 6, 7, 6, 6, 10, 10, 6, 7, 10, 4, 7, 6, 7, 7, 11, 2, 14]  # rows 2..21 (pressed)


def hex_edit(t, word, m=0, left_glyph=False):
    c = simple(t, base=m)
    pressed = int(c.orig[0, 32]) == 0
    y0, y1 = (2, 22) if pressed else (1, 21)
    face = HEX_FACE_P if pressed else HEX_FACE_N
    c.patch_fill(10, 64, y0, y1, lambda x, y: face[y - y0])
    if left_glyph:
        c.patch_fill(9, 10, y0 + 5, y1 - 3, lambda x, y: face[y - y0])
    c.text(word, 36, 8 if pressed else 7, 15, outline=1, bold=True, clip=(10, y0, 63, y1))
    return c


def hex_button(word):
    return lambda t: [hex_edit(t, word, left_glyph=True)]


def shex_ok(t):
    """56x24 (0x400) short hex OK plate, normal or pressed (row 0 blank)."""
    c = Canvas(t, [[r * 8 + col for col in range(7)] for r in range(3)])
    pressed = int(c.orig[0, 28]) == 0
    y0, y1 = (2, 22) if pressed else (1, 21)
    face = HEX_FACE_P if pressed else HEX_FACE_N
    c.patch_fill(9, 46, y0, y1, lambda x, y: face[y - y0])
    c.text("OK", 27, 8 if pressed else 7, 15, outline=1, bold=True, adv=8, clip=(9, y0, 46, y1))
    return [c]


SPLATE_N = [12, 2, 4, 4, 12, 2, 3] + [4] * 9 + [12, 2, 3, 4, 2, 12]
SPLATE_P = [12, 2, 9, 9, 12, 2, 4] + [9] * 9 + [12, 2, 4, 9, 2, 12]


def splate_ok(pressed):
    face = SPLATE_P if pressed else SPLATE_N

    def build(t):
        c = Canvas(t, [[r * 8 + col for col in range(7)] for r in range(3)])
        c.patch_fill(10, 46, 1, 23, lambda x, y: face[y - 1])
        c.text("OK", 28, 7, 15, outline=1, adv=9, bold=True, clip=(10, 1, 46, 23))
        return [c]
    return build


def rnd_canvas(t):
    """72x24 (0x500) rounded/knob or shop button: tiles 0..23 (8x3) + tiles 32,34,36 (1x3 right cap)."""
    return Canvas(t, [[r * 8 + col for col in range(8)] + [32 + r * 2] for r in range(3)])


def rnd_button(word, pressed):
    """72x24 rounded/knob button (Next / Continue).  Copies clean knobs from rnd_next_n/p so Continue's wide kana
    are erased cleanly without leaving artifacts on the left/right knobs."""
    ref_va = 0x021805CC if pressed else 0x0217E2CC
    y0, y1 = (2, 22) if pressed else (1, 21)

    def build(t):
        ref = rnd_canvas(load_tiles(ref_va, 0x500))
        c = rnd_canvas(t)
        # restore clean knobs + top/bottom edge (rows 1..21 across x=8..64) from rnd_next_n/p
        c.patch_fill(8, 64, 1, 22, lambda x, y: int(ref.orig[y, 50]) if 16 <= x < 56 and y0 <= y < y1 else int(ref.orig[y, x]))
        use_prop = len(word) > 5
        c.text(word, 36, 8 if pressed else 7, 15, outline=2 if pressed else 1,
               bold=not use_prop, prop=use_prop, clip=(10, y0, 62, y1))
        return [c]
    return build


SHOP_FACE_N = [4, 12, 2, 3] + [4] * 9 + [12, 2, 3]  # rows 4..19
SHOP_FACE_P = [9, 12, 2, 4] + [9] * 9 + [12, 2, 4]  # rows 4..19


def shop_button(word, pressed):
    """72x24 scalloped red/gold shop button (Buy / Sell / Purchase / Back)."""
    ref_back = 0x021800CC if pressed else 0x0217FBCC
    ref_buy = 0x0217F1CC if pressed else 0x0217ECCC
    face = SHOP_FACE_P if pressed else SHOP_FACE_N

    def build(t):
        rb = rnd_canvas(load_tiles(ref_back, 0x500))
        rk = rnd_canvas(load_tiles(ref_buy, 0x500))
        c = rnd_canvas(t)
        # rows 1, 2, 22 are 100% clean on shop_back; rows 3, 20, 21 repeat every 8 px cleanly in x=44..52 of shop_buy
        scallop = {y: [int(rk.orig[y, 44 + ((x - 44) % 8)]) for x in range(8)] for y in (3, 20, 21)}

        def bg(x, y):
            if y in (1, 2, 22):
                return int(rb.orig[y, x])
            if y in (3, 20, 21):
                return scallop[y][(x - 44) % 8]
            return face[y - 4]

        c.patch_fill(11, 61, 1, 23, bg)
        use_prop = len(word) > 5
        c.text(word, 36, 7, 15, outline=1, adv=8 if len(word) >= 4 else 9,
               bold=not use_prop, prop=use_prop, clip=(11, 3, 61, 21))
        return [c]
    return build


def swirl_edit(t, word, m, tl, bg_ref=None):
    """dark striped plate with a swirl at each end, 96x24 canvas; column 12 of New Game is bare face on every row"""
    c = wide(t, m, tl)
    ref = bg_ref if bg_ref is not None else c
    c.patch_fill(13, 85, 3, 20, lambda x, y: int(ref.orig[y, 12]))
    if bg_ref is not None:
        # Clear つ pixels that leaked into x=11..12 on rows 7..13 of Continue
        c.patch_fill(11, 13, 7, 14, lambda x, y: int(ref.orig[y, x]))
    # fake-bold turns 'm' and 'w' into blobs, so those words stay 1-px strokes with wide spacing
    c.text(word, 48, 7, 15, outline=1, adv=7, bold=not set("mw") & set(word), clip=(13, 3, 85, 20))
    return c


def start_sheet(t):
    ng = swirl_edit(t, "New Game", 112, 144)
    return [hex_edit(t, "Back", 32, True), hex_edit(t, "Quit", 72),
            ng, swirl_edit(t, "Continue", 160, 192, bg_ref=ng)]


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
asset("hx_quit_n", [0x020A0D8C, 0x02181ECC], 0x500, note="size 0x500 each (2 identical copies); Quit normal")(hex_button("Quit"))
asset("hx_quit_p", [0x020A1C8C, 0x020E2678, 0x021819CC, 0x02182BC8], 0x500, note="size 0x500 each (4 identical copies); Quit pressed")(hex_button("Quit"))
asset("hx_end_n", [0x020A128C, 0x020E2178, 0x0217C4CC], 0x500, note="size 0x500 each (3 identical copies); End normal")(hex_button("End"))
asset("hx_end_p", [0x020A178C, 0x0217D3CC], 0x500, note="size 0x500 each (2 identical copies); End pressed")(hex_button("End"))
asset("hx_save_n", [0x020E2B78, 0x0217BACC, 0x021830C8], 0x500, note="size 0x500 each (3 identical copies); Save normal")(hex_button("Save"))
asset("hx_save_p", 0x0217BFCC, 0x500, note="size 0x500; Save pressed")(hex_button("Save"))
asset("hx_back_n", [0x02105EA4, 0x021823CC], 0x500, note="size 0x500 each (2 identical copies); Back normal")(hex_button("Back"))
asset("hx_back_p", [0x021059A4, 0x021814CC], 0x500, note="size 0x500 each (2 identical copies); Back pressed")(hex_button("Back"))
asset("hx_ok_n", 0x02180ACC, 0x500, note="size 0x500; OK normal (hex)")(hex_button("OK"))
asset("hx_ok_p", 0x02180FCC, 0x500, note="size 0x500; OK pressed (hex)")(hex_button("OK"))
asset("shex_ok_n", 0x0217AECC, 0x400, note="size 0x400; OK normal (short hex 56x24)")(shex_ok)
asset("shex_ok_p", 0x0217B2CC, 0x400, note="size 0x400; OK pressed (short hex 56x24)")(shex_ok)
asset("splate_ok_n", 0x02179ECC, 0x400, note="size 0x400; OK normal (ornate plate 56x24)")(splate_ok(False))
asset("splate_ok_p", 0x0217A2CC, 0x400, note="size 0x400; OK pressed (ornate plate 56x24)")(splate_ok(True))
asset("rnd_next_n", 0x0217E2CC, 0x500, note="size 0x500; Next normal")(rnd_button("Next", False))
asset("rnd_next_p", 0x021805CC, 0x500, note="size 0x500; Next pressed")(rnd_button("Next", True))
asset("rnd_cont_n", [0x020E3078, 0x0217E7CC], 0x500, note="size 0x500 each (2 identical copies); Continue normal")(rnd_button("Continue", False))
asset("rnd_cont_p", 0x0217F6CC, 0x500, note="size 0x500; Continue pressed")(rnd_button("Continue", True))
asset("shop_sell", [0x0217C9CC, 0x0217CECC], 0x500, note="size 0x500 each (2 identical copies); Sell (shop)")(shop_button("Sell", False))
asset("shop_purchase_n", 0x0217D8CC, 0x500, note="size 0x500; Purchase normal (shop)")(shop_button("Purchase", False))
asset("shop_purchase_p", 0x0217DDCC, 0x500, note="size 0x500; Purchase pressed (shop)")(shop_button("Purchase", True))
asset("shop_buy_n", 0x0217ECCC, 0x500, note="size 0x500; Buy normal (shop)")(shop_button("Buy", False))
asset("shop_buy_p", 0x0217F1CC, 0x500, note="size 0x500; Buy pressed (shop)")(shop_button("Buy", True))
asset("shop_back_n", 0x0217FBCC, 0x500, note="size 0x500; Back normal (shop)")(shop_button("Back", False))
asset("shop_back_p", 0x021800CC, 0x500, note="size 0x500; Back pressed (shop)")(shop_button("Back", True))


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


# ---- deck edit: Done button (編集終了), 88x24 plate = tiles m..m+23 (8 wide) + tiles tl..tl+11 (4 wide)
DONE_FACE = [5, 6, 5, 6, 7, 5, 6, 6, 6, 7, 5, 6, 7, 5, 5]  # rows 4..18, read off the bare stripes right of the label


def done_button(m, tl):
    def build(t):
        c = wide(t, m, tl)
        c.patch_fill(11, 77, 4, 19, lambda x, y: DONE_FACE[y - 4])
        c.text("Done", 45, 7, 15, outline=1, adv=9, bold=True, clip=(11, 4, 77, 19))
        return [c]
    return build


asset("db_done_n", 0x020B49A8, 0xC00, note="size 0xC00; Done (deck edit), normal=tiles 0-23+32-43, pressed=tiles 48-71+80-91; 96x24 canvas each")(
    lambda t: done_button(0, 32)(t) + done_button(48, 80)(t))


# ---- cafe/shop buttons: banners (64x24, tiles b..b+23) and short plates (56x24, 7 tiles per row)
def grid8(t, base, w=8):
    return Canvas(t, [list(range(base + r * 8, base + r * 8 + w)) for r in range(3)])


def vote_scallop(cs, rows=(3, 20), x0=17, x1=64):
    """the scalloped top/bottom border repeats every 8 px; the label hides different bits in each banner of a family, so
    take the most common pixel per (row, x mod 8) across the family and restore it under the label"""
    for y in rows:
        tab = {}
        for ph in range(8):
            vals = [int(c.orig[y, x]) for c in cs for x in range(x0, x1) if x % 8 == ph]
            tab[ph] = max(set(vals), key=vals.count)
        for c in cs:
            c.patch_fill(x0, x1, y, y + 1, lambda x, y_: tab[x % 8])


def banner_face(cs):
    for c in cs:  # rows 4..19 are flat per row at x=12 (clean on every banner)
        c.patch_fill(11, 64, 4, 20, lambda x, y: cs[0].orig[y, 12])  # banner 0's column: the others' kana touch x=12


def cafe_sheet(t):
    bn = [grid8(t, b) for b in (64, 144, 224)]
    bp = [grid8(t, b) for b in (104, 184, 264)]
    out = []
    for fam in (bn, bp):
        banner_face(fam)
        vote_scallop(fam)
    for c, w in zip(bn + bp, ("Back", "Cook", "Quit") * 2):
        c.text(w, 36, 7, 15, outline=1, adv=9, bold=True, clip=(14, 4, 64, 20))
        out.append(c)
    # OK plates (決定): face rows read off the banner family, interior x 12..44
    for base, fam in ((0, bn), (32, bp)):
        out.append(plate(t, base, "OK", [int(fam[0].orig[y, 12]) for y in range(4, 20)]))
    return out


def plate(t, base, word, face, x0=12, x1=45):
    """56x24 ornate plate: face = flat colour per row 4..19 (rows 3 and 20 repeat face[0]), interior x0..x1-1"""
    c = grid8(t, base, 7)
    c.patch_fill(x0, x1, 3, 21, lambda x, y: face[y - 4] if 4 <= y < 20 else face[0])
    c.text(word, 28, 7, 15, outline=1, adv=9 if len(word) < 3 else 8, bold=True, clip=(x0, 3, x1, 21))
    return c


PLATE_N = [7, 13, 3, 4] + [7] * 9 + [13, 3, 4]
PLATE_P = [10, 13, 2, 3] + [10] * 9 + [13, 2, 3]
asset("cafe_quit", 0x02162B28, 0x800, note="size 0x800; Quit normal (tiles 0-22, 7 wide x 3 rows) + pressed (tiles 32-54)")(
    lambda t: [plate(t, 0, "Quit", PLATE_N, 8, 49), plate(t, 32, "Quit", PLATE_P, 8, 49)])


asset("cafe_sheet", 0x02163328, 0x2600, note="size 0x2600; OK x2 (tiles 0, 32; 7 wide), Back/Cook/Quit normal (tiles 64,144,224) + pressed (104,184,264), 8 wide x 3 rows each")(cafe_sheet)


# ---- deck edit sort buttons: 12 x (32x24, 4 wide x 3 rows) from tile 64; 6 normal then 6 pressed. 攻 防 LV 国 名 ☆ + 順
SORT_WORDS = ["ATK", "DEF", "Lv", "World", "Name", "Star"]


def sort_sheet(t):
    out = []
    for k in range(12):
        b = 64 + 12 * k
        c = Canvas(t, [list(range(b + 4 * r, b + 4 * r + 4)) for r in range(3)])
        # light label band (rows 1..14); the glyph strokes are index 1 on it, so the band is the per-row mode of the rest
        # of the right-hand kanji (x 21..31)
        tab = []
        for y in range(1, 15):
            vals = [int(v) for v in c.orig[y, 21:32] if v != 1]
            tab.append(max(set(vals), key=vals.count))
        c.patch_fill(2, 32, 1, 15, lambda x, y: tab[y - 1])
        w = SORT_WORDS[k % 6]
        c.text(w, 17, 2, 1, adv=7 if len(w) < 4 else 6, prop=len(w) >= 5, clip=(2, 1, 32, 15))
        out.append(c)
    return out


asset("sort_sheet", 0x020B5D88, 0x1A00, note="size 0x1A00; sort buttons ATK/DEF/Lv/World/Name/Star (攻順/防順/LV順/国順/名順/☆順), normal tiles 64+12k (k0-5) and pressed (k6-11), each 4 wide x 3 rows; hand sprites tiles 0-63 untouched")(sort_sheet)


# ---- menu tabs: 64x16 pills stored as two 32x16 pieces (tiles b..b+7 left, b+8..b+15 right; 4 wide x 2 rows each)
def tab_canvas(t, b):
    return Canvas(t, [list(range(b, b + 4)) + list(range(b + 8, b + 12)),
                      list(range(b + 4, b + 8)) + list(range(b + 12, b + 16))])


def menu_tab(t, b, word, col, x1):
    c = tab_canvas(t, b)
    c.patch_fill(col + 1, x1, 1, 15, lambda x, y: c.orig[y, col])  # vertical shading only: the face is flat across the pill
    c.text(word, 29, 4, 1, adv=8, clip=(col + 1, 3, x1, 14))
    return c


asset("menu_tabs", 0x020B0828, 0xE00, note="size 0xE00; tab pills Items (tiles 16-31) and Deck (tiles 32-47), each 64x16 = 2 pieces of 4x2 tiles side by side; tiles 0-15 and 48+ untouched (noise block and arrow/hex buttons)")(
    lambda t: [menu_tab(t, 16, "Items", 5, 54), menu_tab(t, 32, "Deck", 6, 50)])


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
        im = sheet_png(t, tw)
        im.save(png)
        binf = OUT / (name + ".bin")
        packed = gfx.pack_tiles(im, gfx.ARM9_PALETTE, 4, tw)
        assert len(packed) == size, (name, len(packed), size)
        binf.write_bytes(packed)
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
