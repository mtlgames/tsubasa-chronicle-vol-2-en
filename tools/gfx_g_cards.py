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
    # left-aligned at x=2 like 'Level'; Canvas.text centres, so give it the centre; may run a little onto the plate
    c.text(word, 2 + ((len(word) - 1) * 6 + 5) // 2, 2, 1, outline=15, adv=6, clip=(0, 0, 46, 14))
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
        for x in range(8, 63):
            px[x, y] = s.pal[i]
    pts, w = T.glyph_mask(word, 0, 1)
    x0 = 36 - w // 2
    for (x, y) in pts:
        px[x0 + x, 4 + y] = s.pal[JK_INK[y]]
    return s, [(8, 4, 55, 11)]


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


def save_rgb(stem, im, pal, bpp):
    png, out = OUT / (stem + ".png"), OUT / (stem + ".ancg")
    im.save(png)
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


def build_rest():
    rows = []
    for stem, (fn, note) in OBJ_ASSETS.items():
        s, rects = fn()
        s.save_import(OUT)
        check_rects(s.orig, s.canvas, rects, stem)
        preview(stem, s.orig, s.canvas)
        rows.append("ancg\tbmp/%s.ancg\tgfx/out/g_cards/%s.ancg\t1\t%s; tile stream edited as 1-tile-wide raster" % (stem, stem, note))
    rows.append(build_deck())
    for stem in ("double01", "double02", "double03"):
        rows.append(build_double(stem))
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
