"""Redraw group g_cards (card status label plates) in English.

Usage: python -X utf8 tools/gfx_g_cards.py [--scratch DIR]   (writes gfx/out/g_cards/*.png/.ancg and gfx/g_cards.tsv)
bmp/card_status0.ancg is a 1D sprite strip: four 64x16 plates (8x2 tiles each, tiles 16k..16k+15): Level, ATK, DEF, EXP.
Level and EXP are already English; plates 1 and 2 carry 攻撃力 / 防御力.  Only palette indices 0-15 of the sheet are used.
"""
import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import gfx  # noqa: E402
from gfx_g_buttons import Canvas  # noqa: E402

OUT = ROOT / "gfx" / "out" / "g_cards"
NAME = "bmp/card_status0.ancg"
TW = 8  # tiles per row of the native PNG (64 tiles -> 64x64)


def unpack(payload):
    n = len(payload) // 32
    t = np.zeros((n, 8, 8), np.uint8)
    for i in range(n):
        for y in range(8):
            for x4 in range(4):
                b = payload[i * 32 + y * 4 + x4]
                t[i, y, x4 * 2] = b & 15
                t[i, y, x4 * 2 + 1] = b >> 4
    return t


def pack(t):
    raw = bytearray()
    for i in range(len(t)):
        for y in range(8):
            for x4 in range(4):
                raw.append(int(t[i, y, x4 * 2]) | (int(t[i, y, x4 * 2 + 1]) << 4))
    return bytes(raw)


def plate(t, s, word):
    """64x16 plate s: erase the kana, rebuild the plate under it, draw `word` (dark ink, white outline) like 'Level'."""
    c = Canvas(t, [list(range(16 * s + 8 * r, 16 * s + 8 * r + 8)) for r in range(2)])
    o = c.orig
    body = lambda y: o[y, 44]  # noqa: E731  column 44 is bare plate on every row
    c.patch_fill(0, 40, 0, 8, lambda x, y: 0)  # above the plate's lower band: transparent
    c.patch_fill(0, 42, 8, 15, lambda x, y: o[0, 50] if y == 8 else body(y))  # row 8 = the plate's top highlight
    # left-aligned at x=2 like 'Level' with proportional glyph spacing so 'Defense' leaves a clear gap before the stat value
    import engfont
    gl = engfont.glyphs()
    ws = []
    for ch in word:
        rows = gl[ch]
        cols = [col for col in range(5) if any(rows[gy] & (1 << (4 - col)) for gy in range(11))]
        ws.append(cols[-1] - cols[0] + 1 if cols else 2)
    wtot = sum(ws) + len(ws) - 1
    x0 = 1 if wtot > 37 else 2
    c.text(word, x0 + wtot // 2, 2, 1, outline=15, prop=True, clip=(0, 0, 42, 14))
    return c


# ---------------------------------------------------------------- the other sheets
import gfx_g_title as T  # noqa: E402  (OBJ-sheet layouts + text helpers)
from PIL import Image  # noqa: E402

PREVIEW = ROOT / "work" / "qa" / "gc"
WHITE = (255, 255, 255)


def inside(x, y, rects):
    return any(rx <= x < rx + rw and ry <= y < ry + rh for rx, ry, rw, rh in rects)


def check_rects(orig, new, rects, what):
    a, b = orig.load(), new.load()
    for y in range(new.height):
        for x in range(new.width):
            if a[x, y] != b[x, y] and not inside(x, y, rects):
                raise SystemExit("%s: pixel %d,%d changed outside declared rects" % (what, x, y))


def preview(stem, orig, new):
    PREVIEW.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", (orig.width, orig.height * 2 + 2), (0, 0, 80))
    im.paste(orig, (0, 0))
    im.paste(new, (0, orig.height + 2))
    z = 4 if orig.width <= 128 else 3
    im.resize((im.width * z, im.height * z), 0).save(PREVIEW / (stem + "_cmp.png"))


# --- card detail labels (card_joken0/1): 80x16 plate, text cell x 8..62, rows 4..14
JK_FACE = {5: 13, 6: 13, 7: 13, 8: 13, 9: 13, 10: 13, 11: 12, 12: 12, 13: 12, 14: 13}  # palette idx per row (d/c)
JK_INK = [4, 3, 2, 1, 1, 1, 1, 1, 1, 1, 1]  # dark ink, rows 4..14 (the kanji's light-blue top rows read badly on thin Latin strokes)


def build_joken(stem, word):
    s = T.sheet(stem)
    px = s.canvas.load()
    for y, i in JK_FACE.items():  # also wipes the divider bars between the old character cells
        for x in range(8, 64):
            px[x, y] = s.pal[i]
    pts, w = T.glyph_mask(word, 0, 1)
    x0 = 36 - w // 2
    for (x, y) in pts:
        px[x0 + x, 4 + y] = s.pal[JK_INK[y]]
    return s, [(8, 4, 56, 11)]


# --- Mokona fortune button (menu_bot_moco0): wooden plate 96x24, label x 10..84
def build_moco():
    s = T.sheet("menu_bot_moco0")
    px, o = s.canvas.load(), s.orig.load()
    tab = [o[11, y] for y in range(3, 20)]  # column 11 is bare plank on every row
    for y in range(3, 20):
        for x in range(10, 85):
            px[x, y] = tab[y - 3]
    pts, w = T.glyph_mask("Fortune", 0, 1)
    x0, y0 = 48 - w // 2, 7
    grad = [15, 15, 14, 14, 12, 12, 10, 10, 7, 7, 7]
    T.put(s.canvas, T.dilate({(x + x0, y + y0) for x, y in pts}, 1) - {(x + x0, y + y0) for x, y in pts}, 0, 0, s.pal[1])
    for (x, y) in pts:
        px[x0 + x, y0 + y] = s.pal[grad[y]]
    return s, [(10, 3, 75, 17)]


# --- V Card Match banner (font_announce0_2): four 64x32 pieces = 256x32
def build_announce():
    s = T.sheet("font_announce0_2")
    cv, pal = s.canvas, s.pal
    cv.paste(s.t0, (0, 0, cv.width, cv.height))
    pts, w, _h = T.big_mask("V CARD MATCH", 2, (1, 1), 14, max_rows=19)
    x0, y0 = 133 - w // 2, 6
    P = {(x + x0, y + y0) for x, y in pts}
    grad = [15] * 6 + [14] * 2 + [13] * 2 + [12] * 2 + [11] * 3 + [10] * 2 + [9] * 2  # fill rows, as the original V
    prev = P
    for r, idx in ((1, 5), (2, 4), (3, 3), (5, 1)):  # black, two greys, 2-px white
        ring = T.dilate(P, r)
        T.put(cv, ring - prev, 0, 0, pal[idx])
        prev = ring
    px = cv.load()
    for (x, y) in P:
        c = pal[grad[y - y0]]
        if (x - 1, y) not in P:
            c = pal[8]
        if (x, y + 1) not in P:
            c = pal[7]
        px[x, y] = c
    return s, [(0, 0, cv.width, cv.height)]


OBJ_ASSETS = {
    "card_joken0": (lambda: build_joken("card_joken0", "Trigger"), "Trigger (発動条件); 80x16 plate = tiles 0-7 + 8-15 side by side + 16-19 cap"),
    "card_joken1": (lambda: build_joken("card_joken1", "Ability"), "Ability (特殊能力, Special Ability will not fit); 80x16 plate = tiles 0-7 + 8-15 + 16-19 cap"),
    "font_announce0_2": (build_announce, "V CARD MATCH (the sheet reads Vカードマッチ, not カードゲット); 4 pieces of 8x4 tiles = 256x32"),
    "menu_bot_moco0": (build_moco, "Fortune (モコナ占い); 8x3 + two 4x3 pieces"),
}


# --- 2D BG sheets edited as RGB images
def load_rgb(stem):
    _n, _c, payload, pal, bpp, _a = gfx.ancg_parts("bmp/%s.ancg" % stem)
    return gfx.render_tiles(payload, pal, bpp, 32), pal, bpp


def save_rgb(stem, im, pal, bpp, compress=False):
    png, out = OUT / (stem + ".png"), OUT / (stem + ".ancg")
    im.save(png)
    if compress:
        _n, _c, payload, _p, _b, _a = gfx.ancg_parts("bmp/%s.ancg" % stem)
        orig = gfx.render_tiles(payload, pal, bpp, 32)
        opx, npx = orig.load(), im.load()
        raw = bytearray()
        tile_size = 32 if bpp == 4 else 64
        nt = len(payload) // tile_size
        cache = {}
        for t in range(nt):
            tx0, ty0 = (t % 32) * 8, (t // 32) * 8
            base = t * tile_size
            for y in range(8):
                for x in range(8):
                    rgb = npx[tx0 + x, ty0 + y]
                    if rgb == opx[tx0 + x, ty0 + y]:
                        raw.append(payload[base + y * 8 + x])
                    else:
                        idx = cache.get(rgb)
                        if idx is None:
                            idx = gfx.nearest_index(rgb, pal) & 0xFF
                            cache[rgb] = idx
                        raw.append(idx)
        dec = b"ANCG" + len(raw).to_bytes(4, "little") + bytes(raw)
        out.write_bytes(gfx.compress_arika(dec))
    else:
        subprocess.run([sys.executable, "-X", "utf8", str(HERE / "gfx.py"), "import-ancg", "bmp/%s.ancg" % stem, str(png),
                        str(out), "--tiles-w", "32"], check=True, stdout=subprocess.DEVNULL)
    back = gfx.render_tiles(gfx.decomp_arika(out.read_bytes())[8:], pal, bpp, 32)
    if back.tobytes() != im.tobytes():
        raise SystemExit("%s: imported tiles differ from the edited image (off-palette colour?)" % stem)


def snap(pal, c):
    return tuple(pal[gfx.nearest_index(c, pal)])


def build_deck():
    im, pal, bpp = load_rgb("mes_deck")
    orig = im.copy()
    px = im.load()
    for y in range(22, 107):  # popup interior; the frame is rows 16-20 / 107-111 and x < 6 / > 249
        for x in range(10, 247):
            px[x, y] = (0, 0, 0)
    pts, w, _h = T.big_mask("NOTICE!", 2, (1, 0), 14)
    T.bevel_text(im, pts, 128 - w // 2, 26, dict(outline=WHITE, fill=(255, 82, 49), hi=(255, 148, 98),
                                                  left=(255, 148, 98), low=(222, 16, 16)))
    for text, y in (("Your deck does not have 16 cards.", 56), ("Please make it exactly 16 cards.", 76)):
        pts, _w = T.glyph_mask(text)
        T.put(im, pts, 17 + 1, y + 1, (32, 24, 57))
        T.put(im, pts, 17, y, WHITE)
    rects = [(10, 22, 237, 85)]
    check_rects(orig, im, rects, "mes_deck")
    save_rgb("mes_deck", im, pal, bpp)
    preview("mes_deck", orig, im)
    return "ancg\tbmp/mes_deck.ancg\tgfx/out/g_cards/mes_deck.ancg\t32\tNotice! + 2 lines (the graphic says 16 cards, not 15)"


def build_double(stem):
    im, pal, bpp = load_rgb(stem)
    orig = im.copy()
    px, o = im.load(), orig.load()
    rects = []
    # 決定 button: blue label on a pill whose face is uniform per row, so copy each row from column 80
    blue = [(x, y) for y in range(124, 164) for x in range(14, 90) if o[x, y][2] > o[x, y][0] + 60 and o[x, y][2] > 150]
    ty0 = min(y for _x, y in blue)
    for y in range(ty0 - 4, ty0 + 22):
        for x in range(26, 80):
            px[x, y] = o[80, y]
    rects.append((26, ty0 - 4, 54, 26))
    pts, w, _h = T.big_mask("OK", 2, (1, 0), 13)
    T.bevel_text(im, pts, 53 - w // 2, ty0 + 1, dict(outline=(0, 8, 8), fill=(0, 123, 164), hi=(57, 139, 164),
                                                      left=(57, 139, 164), low=(0, 115, 164)))
    # character name tags: white 5x11-ish glyphs on gold wood; erase by interpolating each row across the tag
    for name, rect in (("Sakura", (44, 18, 90, 35)), ("Syaoran", (44, 164, 90, 178))):
        wp = [(x, y) for y in range(rect[1], rect[3]) for x in range(rect[0], rect[2]) if min(o[x, y]) >= 150]  # tutorial art is dimmed: its "white" is 164
        bx0, bx1 = min(x for x, _y in wp) - 2, max(x for x, _y in wp) + 2
        by0, by1 = min(y for _x, y in wp) - 2, max(y for _x, y in wp) + 2
        for y in range(by0, by1 + 1):
            a, b = o[bx0 - 2, y], o[bx1 + 2, y]
            for x in range(bx0 - 1, bx1 + 2):
                t = (x - (bx0 - 2)) / float(bx1 + 4 - bx0)
                px[x, y] = snap(pal, tuple(int(round(a[k] + (b[k] - a[k]) * t)) for k in range(3)))
        rects.append((bx0 - 1, by0, bx1 - bx0 + 3, by1 - by0 + 1))
        gp, gw = T.glyph_mask(name)
        cx, cy = (bx0 + bx1) // 2, (by0 + by1) // 2
        P = {(x + cx - gw // 2, y + cy - 5) for x, y in gp}
        T.put(im, T.dilate(P, 1) - P, 0, 0, snap(pal, (0, 0, 0)))
        T.put(im, P, 0, 0, (164, 164, 164))
        rects.append((cx - gw // 2 - 1, cy - 6, gw + 2, 13))
    check_rects(orig, im, rects, stem)
    save_rgb(stem, im, pal, bpp)
    preview(stem, orig, im)
    return ("ancg\tbmp/%s.ancg\tgfx/out/g_cards/%s.ancg\t32\t8bpp 256x224 tutorial diagram: 決定 -> OK, name tags -> Sakura / Syaoran"
            % (stem, stem))


# --- B08 tutorial 8bpp 256x192 screens (14 live arm9-referenced files)
def prop_mask(text, bold=False, gap=1, space=2):
    """Proportional 5x11 Shinonome glyph mask -> (set of (x,y), width)."""
    import engfont
    gl = engfont.glyphs()
    pts, x = set(), 0
    for ch in text:
        rows = gl[ch]
        cols = [c for c in range(5) if any(r & (1 << (4 - c)) for r in rows)]
        if not cols:
            x += space
            continue
        c0, w = cols[0], cols[-1] - cols[0] + 1
        do_b = bold and ch not in "mwMW"
        for y, r in enumerate(rows):
            for c in cols:
                if r & (1 << (4 - c)):
                    pts.add((x + c - c0, y))
                    if do_b:
                        pts.add((x + c - c0 + 1, y))
        x += w + (1 if do_b else 0) + gap
    return pts, max(x - gap, 0)


def luma(c):
    return c[0] * 3 + c[1] * 6 + c[2]


def sample_ink_grad(orig, rect):
    """Sample darkest (outline) and brightest top/mid/bot ink colours from a rect of the original."""
    o = orig.load()
    x0, y0, x1, y1 = rect
    cols = [o[x, y] for y in range(y0, y1) for x in range(x0, x1)]
    dark = min(cols, key=luma)
    # top bright pixels (top 15% by luma) split into upper/lower halves of rect
    bright = sorted(cols, key=luma, reverse=True)
    hi = bright[max(0, len(bright) // 40)]
    low_cols = [o[x, y] for y in range((y0 + y1) // 2, y1) for x in range(x0, x1)]
    low_b = sorted(low_cols, key=luma, reverse=True)
    lo = low_b[max(0, len(low_b) // 25)]
    return dark, hi, lo


def draw_outlined(im, pal, pts, x0, y0, fill_hi, fill_lo, outline):
    P = {(x0 + x, y0 + y) for x, y in pts}
    out_c = snap(pal, outline)
    ring = T.dilate(P, 1) - P
    T.put(im, ring, 0, 0, out_c)
    px = im.load()
    ys = [y for _, y in pts]
    ymid = (min(ys) + max(ys)) // 2
    hi_c, lo_c = snap(pal, fill_hi), snap(pal, fill_lo)
    for x, y in pts:
        px[x0 + x, y0 + y] = hi_c if y <= ymid else lo_c


def build_b08_ok_button(stem):
    """B08_DOUBLE01..04 and B08_SITAGAMEN05: ornate 決定 button at x=29..75, y=131..153."""
    im, pal, bpp = load_rgb(stem)
    orig = im.copy()
    px, o = im.load(), orig.load()
    # Sample dark/hi/lo gold from the original 決定 glyphs before clearing
    dark, hi, lo = sample_ink_grad(orig, (32, 134, 72, 151))
    # Clear x=29..75, y=131..153: rows 131-132 = top rail (from x=48), 133-151 = interior (mode of dark-mid pixels),
    # 152-153 = bottom rail (from x=48, 152-153)
    body = o[49, 148]
    for x in range(29, 76):
        px[x, 131] = o[48, 131]
        px[x, 132] = o[48, 132]
        for y in range(133, 152):
            px[x, y] = body
        px[x, 152] = o[49, 152]
        px[x, 153] = o[49, 153]
    pts, w, h = T.big_mask("OK", 2, (1, 0), 12)
    draw_outlined(im, pal, pts, 52 - w // 2, 134, hi, lo, dark)
    rects = [(29, 131, 47, 23)]
    check_rects(orig, im, rects, stem)
    save_rgb(stem, im, pal, bpp, compress=True)
    preview(stem, orig, im)
    return "ancg\tbmp/%s.ancg\tgfx/out/g_cards/%s.ancg\t32\t8bpp 256x192 tutorial: 決定 -> OK" % (stem, stem)


def row_dark_mode(orig, x0, x1, y):
    """Pick the most common darker-quarter pixel on row y (the brown panel background behind bright green/gold text)."""
    o = orig.load()
    row = [o[x, y] for x in range(x0, x1)]
    cut = sorted(luma(c) for c in row)[len(row) // 3]
    cands = [c for c in row if luma(c) <= cut]
    return max(set(cands), key=cands.count)


def build_b08_hensyu12(stem):
    """B08_HENSYU01/02: バトル開始 -> Battle Start, デッキ編集 -> Deck Edit."""
    im, pal, bpp = load_rgb(stem)
    orig = im.copy()
    px, o = im.load(), orig.load()
    rects = []
    # 1. バトル開始 banner: x=8..76, y=130..145
    dark1, hi1, lo1 = sample_ink_grad(orig, (10, 131, 74, 143))
    bg1 = row_dark_mode(orig, 12, 72, 136)
    rim1 = o[29, 145]
    for y in range(130, 146):
        c = rim1 if y == 145 else bg1
        for x in range(8, 76):
            px[x, y] = c
    pts, w = prop_mask("Battle Start", bold=False, gap=1, space=2)
    draw_outlined(im, pal, pts, 42 - w // 2, 133, hi1, lo1, dark1)
    rects.append((8, 130, 68, 16))
    # 2. デッキ編集 banner: x=12..84, y=163..179
    dark2, hi2, lo2 = sample_ink_grad(orig, (14, 164, 82, 178))
    for y in range(163, 180):
        c = row_dark_mode(orig, 12, 84, y)
        for x in range(12, 84):
            px[x, y] = c
    pts, w = prop_mask("Deck Edit", bold=True, gap=1, space=3)
    draw_outlined(im, pal, pts, 48 - w // 2, 166, hi2, lo2, dark2)
    rects.append((12, 163, 72, 17))
    check_rects(orig, im, rects, stem)
    save_rgb(stem, im, pal, bpp, compress=True)
    preview(stem, orig, im)
    return "ancg\tbmp/%s.ancg\tgfx/out/g_cards/%s.ancg\t32\t8bpp 256x192 tutorial: バトル開始 -> Battle Start, デッキ編集 -> Deck Edit" % (stem, stem)


def build_b08_hensyu36(stem, left_names, right_names):
    """B08_HENSYU03..06: top tabs/sort, card names, bottom 編集終了 -> Done."""
    im, pal, bpp = load_rgb(stem)
    orig = im.copy()
    px, o = im.load(), orig.load()
    rects = []
    # Top pills: (x0, x1, clean_x, word, bold)
    for x0, x1, cx_clean, word, bold in (
        (8, 56, 7, "Items", True),
        (91, 120, 90, "ATK", False),
        (136, 184, 135, "Deck", True),
        (219, 248, 218, "ATK", False),
    ):
        dark, hi, _ = sample_ink_grad(orig, (x0, 4, x1, 16))
        for y in range(3, 17):
            c = o[cx_clean, y]
            for x in range(x0, x1):
                px[x, y] = c
        pts, w = prop_mask(word, bold=bold, gap=1, space=2)
        draw_outlined(im, pal, pts, (x0 + x1) // 2 - w // 2, 5, dark, dark, hi)
        rects.append((x0, 3, x1 - x0, 14))
    # Card name rows: left x=25..96, right x=153..234; y0 in (36, 68, 100, 132)
    for col_names, x0, x1, border_x, paper_x in (
        (left_names, 25, 96, 12, 92),
        (right_names, 153, 234, 240, 232),
    ):
        for row_i, name in enumerate(col_names):
            if not name:
                continue
            y0 = 36 + row_i * 32
            top_line = o[border_x, y0]
            paper = o[paper_x, y0 + 5]
            dark, hi, _ = sample_ink_grad(orig, (x0, y0 + 1, x1, y0 + 13))
            for x in range(x0, x1):
                px[x, y0] = top_line
                for y in range(y0 + 1, y0 + 15):
                    px[x, y] = paper
            pts, w = prop_mask(name, bold=False, gap=1, space=2)
            draw_outlined(im, pal, pts, (x0 + x1) // 2 - w // 2, y0 + 2, paper, paper, dark)
            rects.append((x0, y0, x1 - x0, 15))
    # Bottom 編集終了 button: x=96..160, y=171..187
    dark, hi, lo = sample_ink_grad(orig, (98, 172, 158, 186))
    for y in range(171, 188):
        c = row_dark_mode(orig, 96, 160, y)
        for x in range(96, 160):
            px[x, y] = c
    pts, w = prop_mask("Done", bold=True, gap=1, space=2)
    draw_outlined(im, pal, pts, 128 - w // 2, 174, hi, lo, dark)
    rects.append((96, 171, 64, 17))
    check_rects(orig, im, rects, stem)
    save_rgb(stem, im, pal, bpp, compress=True)
    preview(stem, orig, im)
    return "ancg\tbmp/%s.ancg\tgfx/out/g_cards/%s.ancg\t32\t8bpp 256x192 deck-edit tutorial: tabs/sort/names/Done" % (stem, stem)


def build_b08_tokusyu(stem):
    """B08_TOKUSYU01..03: card header Syaoran, Attack/Defense, Trigger/On Win, Ability/Attack up by hand's Rock x5."""
    im, pal, bpp = load_rgb(stem)
    orig = im.copy()
    px, o = im.load(), orig.load()
    rects = []
    # 1. Header 小狼: x=56..104, y=0..15
    paper = o[115, 6]
    dark, _, _ = sample_ink_grad(orig, (60, 0, 96, 15))
    for y in range(0, 15):
        for x in range(56, 104):
            px[x, y] = paper
    pts, w = prop_mask("Syaoran", bold=False, gap=1, space=2)
    draw_outlined(im, pal, pts, 80 - w // 2, 3, paper, paper, dark)
    rects.append((56, 0, 48, 15))
    # 2. 攻撃力 (y=49..62) & 防御力 (y=65..78), x=45..86
    for y0, word in ((49, "Attack"), (65, "Defense")):
        dark, hi, _ = sample_ink_grad(orig, (46, y0, 84, y0 + 13))
        for y in range(y0, y0 + 13):
            c = o[84, y]
            for x in range(45, 86):
                px[x, y] = c
        pts, w = prop_mask(word, bold=False, gap=1, space=2)
        draw_outlined(im, pal, pts, 46, y0 + 2, dark, dark, hi)
        rects.append((45, y0, 42, 13))
    # 3. 発動条件 (y=105..116) & 特殊能力 (y=146..157) blue tabs, x=98..158
    for y0, word in ((105, "Trigger"), (146, "Ability")):
        dark, hi, _ = sample_ink_grad(orig, (98, y0, 158, y0 + 11))
        for y in range(y0, y0 + 11):
            c = o[97, y]
            for x in range(98, 158):
                px[x, y] = c
        pts, w = prop_mask(word, bold=True, gap=1, space=2)
        T.put(im, pts, 128 - w // 2, y0, snap(pal, dark))
        rects.append((98, y0, 60, 11))
    # 4. 勝った時 -> On Win (x=76..180, y=120..134) & 攻撃力が手札のグー ×5アップ -> Attack up by hand's Rock x5 (x=48..208, y=160..174)
    for x0, y0, x1, y1, text in (
        (76, 120, 180, 134, "On Win"),
        (48, 160, 208, 174, "Attack up by hand's Rock x5"),
    ):
        bg = o[x0, y0 + 4]
        _, hi, _ = sample_ink_grad(orig, (x0, y0, x1, y1))
        for y in range(y0, y1):
            for x in range(x0, x1):
                px[x, y] = bg
        pts, w = prop_mask(text, bold=False, gap=1, space=3)
        T.put(im, pts, (x0 + x1) // 2 - w // 2, y0 + 2, snap(pal, hi))
        rects.append((x0, y0, x1 - x0, y1 - y0))
    check_rects(orig, im, rects, stem)
    save_rgb(stem, im, pal, bpp, compress=True)
    preview(stem, orig, im)
    return "ancg\tbmp/%s.ancg\tgfx/out/g_cards/%s.ancg\t32\t8bpp 256x192 ability tutorial: Syaoran/Attack/Defense/Trigger/On Win/Ability" % (stem, stem)


def build_ic08_11():
    """bmp/ic08_11.ancg (64x64 4bpp map icon for Choan in Oto West District): replace 長庵 with CHOAN."""
    stem = "ic08_11"
    _n, _c, payload, pal, bpp, _a = gfx.ancg_parts("bmp/%s.ancg" % stem)
    t = unpack(payload)
    c = Canvas(t, [list(range(8 * r, 8 * r + 8)) for r in range(8)])
    # Cream signboard interior: x=9..40, y=13..25; fill with warm cream (15) and edge shading (14) matching original
    def bg(x, y):
        if x <= 10 or x >= 38 or y == 25:
            return 14
        return 15
    c.patch_fill(9, 40, 13, 26, bg)
    # Draw crisp dark CHOAN (index 1) with subtle tan drop-shadow (index 11) centred on x=24, y=15
    c.text("CHOAN", 24, 15, 1, shadow=11, adv=6, clip=(9, 13, 40, 26))
    c.commit()
    new = pack(t)
    png = OUT / ("%s.png" % stem)
    out = OUT / ("%s.ancg" % stem)
    orig_im = gfx.render_tiles(payload, pal, bpp, 8)
    new_im = gfx.render_tiles(new, pal, bpp, 8)
    check_rects(orig_im, new_im, [(9, 13, 31, 13)], stem)
    new_im.save(png)
    subprocess.run([sys.executable, "-X", "utf8", str(HERE / "gfx.py"), "import-ancg", "bmp/%s.ancg" % stem,
                    str(png), str(out), "--tiles-w", "8"], check=True, stdout=subprocess.DEVNULL)
    preview(stem, orig_im, new_im)
    return "ancg\tbmp/%s.ancg\tgfx/out/g_cards/%s.ancg\t8\t4bpp 64x64 Oto West District map icon: CHOAN (長庵)" % (stem, stem)


def build_rest():
    rows = []
    for stem, (fn, note) in OBJ_ASSETS.items():
        s, rects = fn()
        s.save_import(OUT)
        check_rects(s.orig, s.canvas, rects, stem)
        preview(stem, s.orig, s.canvas)
        rows.append("ancg\tbmp/%s.ancg\tgfx/out/g_cards/%s.ancg\t1\t%s; tile stream edited as 1-tile-wide raster" % (stem, stem, note))
    rows.append(build_ic08_11())
    rows.append(build_deck())
    for stem in ("double01", "double02", "double03"):
        rows.append(build_double(stem))
    for stem in ("B08_DOUBLE01", "B08_DOUBLE02", "B08_DOUBLE03", "B08_DOUBLE04", "B08_SITAGAMEN05"):
        rows.append(build_b08_ok_button(stem))
    for stem in ("B08_HENSYU01", "B08_HENSYU02"):
        rows.append(build_b08_hensyu12(stem))
    for stem in ("B08_HENSYU03", "B08_HENSYU04", "B08_HENSYU05"):
        rows.append(build_b08_hensyu36(stem, ["Syaoran", "Tomoyo", "Fai", "Chii"], ["Sakura", "Kurogane", "Mokona (White)"]))
    rows.append(build_b08_hensyu36("B08_HENSYU06", ["Tomoyo", "Fai", "Chii"], ["Syaoran", "Sakura", "Kurogane", "Mokona (White)"]))
    for stem in ("B08_TOKUSYU01", "B08_TOKUSYU02", "B08_TOKUSYU03"):
        rows.append(build_b08_tokusyu(stem))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", default=None)
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    _name, _comp, payload, pal, bpp, _ancl = gfx.ancg_parts(NAME)
    t = unpack(payload)
    cs = [plate(t, 1, "Attack"), plate(t, 2, "Defense")]
    for c in cs:
        c.commit()
    new = pack(t)
    png = OUT / "card_status0.png"
    gfx.render_tiles(new, pal, bpp, TW).save(png)
    out = OUT / "card_status0.ancg"
    subprocess.run([sys.executable, "-X", "utf8", str(HERE / "gfx.py"), "import-ancg", NAME, str(png), str(out),
                    "--tiles-w", str(TW)], check=True, stdout=subprocess.DEVNULL)
    rows = ["ancg\t%s\tgfx/out/g_cards/card_status0.ancg\t%d\tAttack (plate tiles 16-31) and Defense (tiles 32-47); "
            "plates are 64x16 = 8x2 tiles each; Level and EXP. plates already English" % (NAME, TW)]
    if a.scratch:
        rects = ["0,%d,46,15" % (16 * s) for s in (1, 2)]  # 8-wide PNG: plate s = pixel rows 16s..16s+15
        (Path(a.scratch) / "card_status0.rects").write_text(" ".join(rects))
    rows += build_rest()
    (ROOT / "gfx" / "g_cards.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
