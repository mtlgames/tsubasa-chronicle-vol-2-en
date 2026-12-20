"""g_battle redraws.  python -X utf8 tools/gfx_g_battle.py [name ...]  (default: all)  -> gfx/out/g_battle/"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402

OUT = ROOT / "gfx" / "out" / "g_battle"
PAL = gfx.ARM9_PALETTE


def idx(c):
    return c[0] // 17


def put(px, x, y, i):
    px[x, y] = PAL[i]


def letter_masks():
    """'O' and 'K' bold block letters, 14 wide x 16 tall, stroke ~4 px."""
    o = Image.new("L", (14, 16), 0)
    d = ImageDraw.Draw(o)
    d.rounded_rectangle((0, 0, 13, 15), radius=5, fill=255)
    d.rounded_rectangle((4, 3, 9, 12), radius=2, fill=0)
    k = Image.new("L", (14, 16), 0)
    d = ImageDraw.Draw(k)
    d.rectangle((0, 0, 3, 15), fill=255)
    d.polygon([(4, 7), (10, 0), (14, 0), (14, 1), (8, 8), (4, 9)], fill=255)
    d.polygon([(4, 7), (8, 7), (14, 15), (10, 15)], fill=255)
    d.polygon([(5, 8), (9, 8), (11, 12), (7, 12)], fill=255)
    return [o, k]


def ok_button(im, base_y, rail, bg):
    """Redraw one 64x40 決定 plate whose frame is `rail`-lit; base_y = image y of plate top (0 = frame row 0)."""
    px = im.load()
    o = rail["off"]
    X0, X1 = 11, 61  # interior x range (frame bevel included)
    # rails: clean kanji intrusions
    for x in range(17, 56):
        put(px, x, base_y + 3 + o, rail["top"])
        put(px, x, base_y + 4 + o, rail["top2"])
    for x in range(17, 58):
        put(px, x, base_y + 5 + o, 1)
        put(px, x, base_y + 25 + o, 1)
        put(px, x, base_y + 26 + o, 2)
        put(px, x, base_y + 27 + o, rail["bot"])
    for y in range(6, 25):
        for x in range(X0, X1 + 1):
            put(px, x, base_y + y + o, bg)
    # frame bevel back on the sides of the interior (dark line next to ornament, light edge at right)
    for y in range(6, 25):
        put(px, 10, base_y + y + o, 2)
        put(px, 62, base_y + y + o, 2)
    # letters
    ms = letter_masks()
    total = 14 + 3 + 14
    lx = X0 + (X1 - X0 + 1 - total) // 2 + 1
    ly = 7 + o
    mask = Image.new("L", (64, 40), 0)
    for i, m in enumerate(ms):
        mask.paste(m.point(lambda v: 255 if v > 127 else 0), (lx + i * 17, ly))
    mp = mask.load()
    # shadow/outline: 1 px all round, plus extra pixel down-right
    for y in range(40):
        for x in range(64):
            if mp[x, y]:
                continue
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (1, -1), (-1, 1)):
                xx, yy = x + dx, y + dy
                if 0 <= xx < 64 and 0 <= yy < 40 and mp[xx, yy] == 255:
                    put(px, x, base_y + y, 1)
                    break
    for y in range(40):
        for x in range(64):
            if mp[x, y]:
                right = x + 1 < 64 and mp[x + 1, y]
                below = y + 1 < 40 and mp[x, y + 1]
                col = 15
                if not right:
                    col = 11  # shaded right edge
                if not below and not right:
                    col = 8
                put(px, x, base_y + y, col)


def build_d():
    raw = gfx.arm9_block(0x021077A4, 0x1400)
    im = gfx.render_tiles(raw, PAL, 4, 8)
    ok_button(im, 80, dict(off=0, top=13, top2=8, bot=8), bg=5)
    ok_button(im, 120, dict(off=1, top=15, top2=10, bot=10), bg=6)
    return im, 8


# ---- banners: 1D sprites, each (first tile, tiles wide, tiles high, x px) ----
START = [(0, 8, 4, 0), (32, 2, 4, 64), (40, 1, 4, 80)]  # 88x32
RULE = [(0, 8, 4, 0), (32, 4, 4, 64)]  # 96x32
BANNERS = {  # name: (first tile in block, layout, width px)
    "start_c": (0, START, 88),
    "start_b": (0, START, 88),
    "extra": (44, RULE, 96),
    "extra2": (92, RULE, 96),
    "normal": (140, RULE, 96),
    "normal2": (188, RULE, 96),
    "deck": (236, RULE, 96),
    "deck2": (284, RULE, 96),
}


def tiles_of(raw):
    return [raw[i:i + 32] for i in range(0, len(raw), 32)]


def assemble(raw, first, layout, width):
    tl = tiles_of(raw)
    im = Image.new("RGB", (width, 32), PAL[0])
    for t0, tw, th, x in layout:
        n = tw * th
        sp = gfx.render_tiles(b"".join(tl[first + t0:first + t0 + n]), PAL, 4, tw)
        im.paste(sp, (x, 0))
    return im


def split(raw, im, first, layout):
    """Return raw with the banner's tiles replaced from im."""
    tl = tiles_of(raw)
    for t0, tw, th, x in layout:
        sp = im.crop((x, 0, x + tw * 8, th * 8))
        packed = gfx.pack_tiles(sp, PAL, 4, tw)
        for i in range(tw * th):
            tl[first + t0 + i] = packed[i * 32:(i + 1) * 32]
    return b"".join(tl)


def dump_banners(va, size, names, path):
    raw = gfx.arm9_block(va, size)
    rows = [assemble(raw, *BANNERS[n][:2], BANNERS[n][2]) for n in names]
    o = Image.new("RGB", (96, 32 * len(rows)), (80, 0, 80))
    for i, r in enumerate(rows):
        o.paste(r, (0, 32 * i))
    o.save(path)


def text_mask(text, bold=True, gap=1, space=3):
    """Proportional 5x11 Shinonome text -> set of (x, y) ink pixels (y 0..8), width."""
    import engfont
    gl = engfont.glyphs()
    pts = set()
    x = 0
    for ch in text:
        rows = gl[ch]
        cols = [c for c in range(5) if any(r & (1 << (4 - c)) for r in rows)]
        if not cols:
            x += space
            continue
        c0 = cols[0]
        w = cols[-1] - c0 + 1
        for y, r in enumerate(rows):
            for c in cols:
                if r & (1 << (4 - c)):
                    pts.add((x + c - c0, y))
                    if bold and ch != "m":  # bold would fill m's counters
                        pts.add((x + c - c0 + 1, y))
        x += w + (1 if bold else 0) + gap
    return pts, x - gap


def draw_text_mask(im, pts, x0, y0, white=(15, 15, 15, 14, 14, 13, 12, 12, 11), outline=1):
    px = im.load()
    for (x, y) in pts:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                xx, yy = x0 + x + dx, y0 + y + dy
                if (x + dx, y + dy) not in pts:
                    put(px, xx, yy, outline)
    for (x, y) in pts:
        put(px, x0 + x, y0 + y, white[y])


RULE_BG = {  # variant -> row y -> palette index for the panel interior (rows 4..18)
    1: {4: 4, 5: 6, 6: 6, 7: 6, 8: 8, 9: 6, 10: 6, 11: 6, 12: 6, 13: 6, 14: 6, 15: 6, 16: 8, 17: 6, 18: 4},
    2: {4: 5, 5: 8, 6: 8, 7: 8, 8: 9, 9: 8, 10: 8, 11: 8, 12: 8, 13: 8, 14: 8, 15: 8, 16: 9, 17: 8, 18: 5},
}


def redraw_rule(im, caps, text, variant):
    """im: 96x32 banner; caps: clean 96x32 banner of same variant (デッキ編集) giving ornament end caps."""
    px = im.load()
    for x in list(range(0, 11)) + list(range(85, 96)):
        for y in range(32):
            px[x, y] = caps.getpixel((x, y))
    bg = RULE_BG[variant]
    for y, c in bg.items():
        for x in range(11, 85):
            put(px, x, y, c if 12 <= x <= 83 else bg[4])
    pts, w = text_mask(text)
    assert w + 2 <= 72, (text, w)
    x0 = 12 + (72 - w) // 2
    draw_text_mask(im, pts, x0, 7)  # glyph rows 7..15, outline 6..16 inside panel rows 4..18


def redraw_start(im, text="Battle Start"):
    px = im.load()
    # Row 9 has a few kanji top-stroke / outline pixels (1, 4, 9, c, e) intruding into the top swirl border:
    # replace only those kanji indices with dark panel shade 3 (preserving the gold swirl indices 2, 3, 5, 7, a, d, f).
    for x in range(12, 74):
        if idx(px[x, 9]) in (1, 4, 6, 8, 9, 11, 12, 14):
            put(px, x, 9, 3)
    for y in range(10, 26):
        x_end = 76 if y >= 13 else 74  # x=74..75 on y=13..25 clears the rightmost sliver of 始
        for x in range(12, x_end):
            put(px, x, y, 3)
    for y in range(11, 26):  # also clear the バ tail that runs into the left cap
        for x in range(8, 12):
            put(px, x, y, 3)
    for y in range(18, 24):  # clear remaining yellow-green バ pixels at x=6..7 on left swirl edge
        for x in range(6, 8):
            if idx(px[x, y]) in (1, 4, 7, 9, 12):
                put(px, x, y, 3)
    for x in range(8, 76):
        put(px, x, 25, 2)
    for x in range(12, 74):  # restore clean dark border row 26 where bottom of 開始 intruded
        if idx(px[x, 26]) in (1, 3, 5):
            put(px, x, 26, 2)
    pts, w = text_mask(text, bold=False, gap=1, space=2)
    assert w + 2 <= 62, w
    draw_text_mask(im, pts, 12 + (62 - w) // 2, 14)


def build_banners():
    raw_b = gfx.arm9_block(0x02109124, 0x3B80)
    raw_c = gfx.arm9_block(0x02108BA4, 0x580)
    outs = {}
    # block b
    ims = {n: assemble(raw_b, BANNERS[n][0], BANNERS[n][1], BANNERS[n][2]) for n in BANNERS}
    caps = {1: ims["deck"], 2: ims["deck2"]}
    new_b = raw_b
    for name, text, v in (("extra", "Extra Rules", 1), ("extra2", "Extra Rules", 2), ("normal", "Normal Rules", 1),
                          ("normal2", "Normal Rules", 2), ("deck", "Deck Edit", 1), ("deck2", "Deck Edit", 2)):
        im = ims[name].copy()
        redraw_rule(im, caps[v].copy() if name not in ("deck", "deck2") else ims[name].copy(), text, v)
        new_b = split(new_b, im, BANNERS[name][0], BANNERS[name][1])
        im.save(OUT / ("%s.png" % name))
    im = ims["start_b"].copy()
    redraw_start(im)
    new_b = split(new_b, im, 0, START)
    im.save(OUT / "start_b.png")
    ic = assemble(raw_c, 0, START, 88)
    redraw_start(ic)
    new_c = split(raw_c, ic, 0, START)
    ic.save(OUT / "start_c.png")
    return new_b, new_c


def banners_main():
    OUT.mkdir(parents=True, exist_ok=True)
    nb, nc = build_banners()
    (OUT / "banners_b.bin").write_bytes(nb)
    (OUT / "banners_c.bin").write_bytes(nc)
    print("banners_b.bin", len(nb), "banners_c.bin", len(nc))


JOBS = {"d": (build_d, "0x021077A4", "0x1400")}


def main(names):
    OUT.mkdir(parents=True, exist_ok=True)
    if names == ["banners"] or not names:
        banners_main()
        if names:
            return
    for n in names or JOBS:
        fn, va, size = JOBS[n]
        im, w = fn()
        im.save(OUT / ("%s.png" % n))
        (OUT / ("%s.bin" % n)).write_bytes(gfx.pack_tiles(im, PAL, 4, w))
        print(n, va, size, im.size)


if __name__ == "__main__":
    main(sys.argv[1:])
