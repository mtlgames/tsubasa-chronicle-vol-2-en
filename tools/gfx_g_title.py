"""g_title redraws (title credit, mode-select buttons) plus the sprite-sheet helpers g_cards reuses.

1D OBJ sheets are tile streams; sprites are laid out by the game's OAM, which we do not have, so each sheet below
declares a LAYOUT = [(first_tile, tiles_w, tiles_h, x, y), ...] reconstructed by eye.  compose() pastes the sprites
onto a canvas (later sprites over earlier ones where opaque) and remembers where every canvas pixel came from;
save_import() writes edited canvas pixels back into the tile stream (a 1-tile-wide raster, tiles_w=1) and runs
`gfx.py import-ancg`.

    python -X utf8 tools/gfx_g_title.py [name ...]
"""
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402


class Sheet:
    def __init__(self, stem, layout):
        self.stem = stem
        self.name = "bmp/%s.ancg" % stem
        _n, _c, self.payload, self.pal, self.bpp, _a = gfx.ancg_parts(self.name)
        self.nt = len(self.payload) // 32
        self.layout = layout
        self.raster = gfx.render_tiles(self.payload, self.pal, 4, 1)  # 8 x 8*nt, tile i at y=8i
        self.t0 = self.pal[0]
        w = max(x + tw * 8 for _t, tw, _th, x, _y in layout)
        h = max(y + th * 8 for _t, _tw, th, _x, y in layout)
        self.canvas = Image.new("RGB", (w, h), self.t0)
        self.src = {}  # canvas (x, y) -> raster (rx, ry)
        cp = self.canvas.load()
        rp = self.raster.load()
        for t0, tw, th, x0, y0 in layout:
            for ty in range(th):
                for tx in range(tw):
                    tile = t0 + ty * tw + tx
                    for py in range(8):
                        for px in range(8):
                            c = rp[px, tile * 8 + py]
                            cx, cy = x0 + tx * 8 + px, y0 + ty * 8 + py
                            if c != self.t0 and 0 <= cx < w and 0 <= cy < h:  # negative y: clipped, transparent
                                cp[cx, cy] = c
                                self.src[(cx, cy)] = (px, tile * 8 + py)
        self.orig = self.canvas.copy()

    def col(self, i):
        return self.pal[i]

    def save_import(self, out_dir, edited=None):
        """Write edited canvas back, save raster PNG + imported .ancg under out_dir; returns (png, ancg)."""
        edited = edited or self.canvas
        ep, op = edited.load(), self.orig.load()
        new = self.raster.copy()
        npx = new.load()
        for y in range(edited.height):
            for x in range(edited.width):
                if ep[x, y] != op[x, y]:
                    if (x, y) not in self.src:
                        # painting onto a transparent pixel: claim it from the first sprite covering it
                        for t0, tw, th, x0, y0 in self.layout:
                            if x0 <= x < x0 + tw * 8 and y0 <= y < y0 + th * 8:
                                tile = t0 + ((y - y0) // 8) * tw + (x - x0) // 8
                                self.src[(x, y)] = ((x - x0) % 8, tile * 8 + (y - y0) % 8)
                                break
                        else:
                            raise SystemExit("%s: pixel %d,%d outside every sprite" % (self.stem, x, y))
                    rx, ry = self.src[(x, y)]
                    npx[rx, ry] = ep[x, y]
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        png = out_dir / (self.stem + ".png")
        ancg = out_dir / (self.stem + ".ancg")
        new.save(png)
        gfx.main(["import-ancg", self.name, str(png), str(ancg), "--tiles-w", "1"])
        # the imported tiles must decode to exactly the edited canvas
        chk = Sheet_from_file(self, ancg)
        if chk.canvas.tobytes() != edited.tobytes():
            bad = sum(1 for a, b in zip(chk.canvas.getdata(), edited.getdata()) if a != b)
            raise SystemExit("%s: %d canvas pixels differ after import (off-palette colour?)" % (self.stem, bad))
        return png, ancg


def Sheet_from_file(sheet, ancg):
    """Decode an imported .ancg with the same layout (verification)."""
    data = gfx.decomp_arika(Path(ancg).read_bytes())
    payload = data[8:]
    ras = gfx.render_tiles(payload, sheet.pal, 4, 1)
    s = object.__new__(Sheet)
    s.__dict__.update(sheet.__dict__)
    s.raster = ras
    s.payload = payload
    tmp = Image.new("RGB", sheet.canvas.size, sheet.t0)
    cp, rp = tmp.load(), ras.load()
    for (x, y), (rx, ry) in sheet.src.items():
        cp[x, y] = rp[rx, ry]
    s.canvas = tmp
    return s


_MS = [(0, 8, 8, 0, 0), (64, 8, 8, 64, 0), (128, 8, 8, 128, 0), (192, 4, 4, 192, 0), (208, 4, 4, 192, 32)]
_BAR = [(0, 4, 2, 0, 0), (8, 4, 2, 32, 0), (16, 2, 2, 64, 0)]
_BANNER = [(i * 32, 8, 4, i * 64, 0) for i in range(4)]
LAYOUTS = {
    "title_credit00": [(i * 64, 8, 8, i * 64, 0) for i in range(4)],
    "sys_modeselect0": _MS, "sys_modeselect1": _MS, "sys_modeselect2": _MS,
    # B (tiles 24-35) is the top strip of the right end, 16 rows above C (36-47); C sits 8 below A
    "menu_bot_moco0": [(0, 8, 3, 0, 0), (36, 4, 3, 64, 8), (24, 4, 3, 64, -16)],
    "card_joken0": _BAR, "card_joken1": _BAR,
    "card_status0": [(0, 8, 2, 0, 0), (16, 8, 2, 0, 16), (32, 8, 2, 0, 32), (48, 8, 2, 0, 48)],
    "font_announce0_0": _BANNER, "font_announce0_2": _BANNER, "font_announce0_3": _BANNER,
}


def sheet(stem):
    return Sheet(stem, LAYOUTS[stem])


def dump(im, rect, pal_index):
    """Print palette indices (hex) of a canvas rect, for finding fill patterns."""
    x0, y0, x1, y1 = rect
    px = im.load()
    for y in range(y0, y1):
        print("%3d " % y + "".join("%x" % pal_index.get(px[x, y], 0) if px[x, y] in pal_index else "?" for x in range(x0, x1)))


# ---------------------------------------------------------------- drawing helpers
def glyph_mask(text, spacing=0, bold=0):
    """5x11 Shinonome text as a set of (x, y); bold widens each stroke by `bold` px to the right."""
    import engfont
    gl = engfont.glyphs()
    pts = set()
    cx = 0
    for ch in text:
        rows = gl[ch]
        for gy in range(11):
            for gx in range(5):
                if rows[gy] & (1 << (4 - gx)):
                    for b in range(bold + 1):
                        pts.add((cx + gx + b, gy))
        cx += 5 + 1 + spacing + bold
    return pts, cx - 1 - spacing


def put(im, pts, x0, y0, col):
    px = im.load()
    for x, y in pts:
        if 0 <= x0 + x < im.width and 0 <= y0 + y < im.height:
            px[x0 + x, y0 + y] = col


def dilate(pts, r=1, diag=True):
    out = set()
    for x, y in pts:
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if diag or dx == 0 or dy == 0:
                    out.add((x + dx, y + dy))
    return out


def bbox(im, bg, rect=None):
    px = im.load()
    x0, y0, x1, y1 = rect or (0, 0, im.width, im.height)
    xs = [x for y in range(y0, y1) for x in range(x0, x1) if px[x, y] != bg]
    ys = [y for y in range(y0, y1) for x in range(x0, x1) if px[x, y] != bg]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def big_mask(text, scale=2, smear=(1, 1), advance=13, max_rows=None):
    """Chunky version of the 5x11 font: each pixel scale x scale, then smeared right/down.  -> (pts, width, height)."""
    import engfont
    gl = engfont.glyphs()
    pts = set()
    cx = 0
    scx, scy = scale if isinstance(scale, tuple) else (scale, scale)
    for ch in text:
        rows = gl[ch]
        for gy in range(11):
            for gx in range(5):
                if rows[gy] & (1 << (4 - gx)):
                    for sy in range(scy):
                        for sx in range(scx):
                            for ax in range(smear[0] + 1):
                                for ay in range(smear[1] + 1):
                                    pts.add((cx + gx * scx + sx + ax, gy * scy + sy + ay))
        cx += advance if ch != " " else advance // 2 + 1
    if max_rows:
        pts = {p for p in pts if p[1] < max_rows}
    return pts, max(x for x, _ in pts) + 1, max(y for _, y in pts) + 1


def erase_rows(im, x0, x1, y0, y1, xref):
    """Fill [x0,x1) x [y0,y1) row by row with the pixel at column xref (plate rows are uniform per row)."""
    px = im.load()
    for y in range(y0, y1):
        c = px[xref, y]
        for x in range(x0, x1):
            px[x, y] = c


def bevel_text(im, pts, x0, y0, c):
    """Paint mask pts at (x0,y0) as a chunky bevelled letter; c = dict(shadow, outline, fill, hi, left, low)."""
    px = im.load()
    P = {(x + x0, y + y0) for x, y in pts}

    def setp(p, col):
        if 0 <= p[0] < im.width and 0 <= p[1] < im.height:
            px[p] = col

    out = dilate(P, 1)
    if c.get("shadow") is not None:
        for p in {(x + 1, y + 1) for x, y in out} - out:
            setp(p, c["shadow"])
    for p in out - P:
        setp(p, c["outline"])
    for p in P:
        x, y = p
        col = c["fill"]
        if (x - 1, y) not in P:
            col = c["left"]
        if (x, y + 1) not in P:
            col = c["low"]
        if (x, y - 1) not in P:
            col = c["hi"]
        setp(p, col)
    return P


# ---------------------------------------------------------------- g_title assets
OUT = ROOT / "gfx" / "out" / "g_title"
SCRATCH = Path("C:/Users/Nathan/AppData/Local/Temp/claude/s/539092468161/scratchpad/gfx_title")


def thin_text(im, text, ox, oy, ink, edge):
    """1-px-stroke 5x11 text (pitch 6) with a 1-px outline, like the original credit glyphs."""
    pts, _w = glyph_mask(text)
    P = {(x + ox, y + oy) for x, y in pts}
    put(im, dilate(P, 1) - P, 0, 0, edge)
    put(im, P, 0, 0, ink)


def build_credit():
    s = sheet("title_credit00")
    cv = s.canvas
    old = s.orig.copy()
    bg, white, black = s.t0, (255, 255, 255), (0, 0, 0)
    assert {white, black} <= set(s.pal[:16]), s.pal[:16]
    cv.paste(bg, (50, 0, 216, 14))
    cv.paste(old.crop((53, 0, 99, 14)), (53, 0))              # (c)CLAMP
    thin_text(cv, "/Kodansha", 100, 2, white, black)           # 9 glyphs * 6 -> ends 154
    cv.paste(old.crop((149, 0, 173, 14)), (156, 0))           # " /NHK"
    thin_text(cv, "/", 181, 2, white, black)
    cv.paste(old.crop((185, 0, 204, 14)), (187, 0))           # NEP
    return s, [(50, 0, 166, 14)]


def build_mode(stem, text, rows, colors, cx=115, y0=27, advance=12):
    s = sheet(stem)
    cv = s.canvas
    pal = s.pal
    erase_rows(cv, 27, 207, rows[0] - 1, rows[1], 204)  # one row up: the JP glyph tips poke into the plate's top edge
    pts, w, h = big_mask(text, 2, (1, 0), advance, max_rows=20)
    bevel_text(cv, pts, int(round(cx - w / 2)), y0, {k: pal[v] for k, v in colors.items()})
    return s, [(27, rows[0] - 1, 180, rows[1] - rows[0] + 1)]


GOLD = dict(outline=1, fill=14, hi=15, left=12, low=11)
GREEN = dict(outline=1, fill=12, hi=14, left=8, low=5)

TITLE_ASSETS = {
    "title_credit00": (build_credit, "(c)CLAMP/Kodansha /NHK/NEP; line 2 (c)ARIKA already English"),
    "sys_modeselect0": (lambda: build_mode("sys_modeselect0", "Story Mode", (26, 48), GOLD, y0=27), "Story Mode"),
    "sys_modeselect1": (lambda: build_mode("sys_modeselect1", "Wireless Mode", (25, 47), GOLD, y0=26), "Wireless Mode"),
    "sys_modeselect2": (lambda: build_mode("sys_modeselect2", "Story Mode", (26, 48), GREEN, y0=27),
                        "Story Mode, green selected state"),
}


def run(assets, out_dir, rows_out):
    for stem, (fn, note) in assets.items():
        s, rects = fn()
        s.save_import(out_dir)
        prev = Image.new("RGB", (s.canvas.width, s.canvas.height * 2 + 2), (0, 0, 80))
        prev.paste(s.orig, (0, 0))
        prev.paste(s.canvas, (0, s.canvas.height + 2))
        SCRATCH.mkdir(parents=True, exist_ok=True)
        prev.resize((prev.width * 3, prev.height * 3), 0).save(SCRATCH / (stem + "_cmp.png"))
        # nothing may change outside the declared rects
        a, b = s.orig.load(), s.canvas.load()
        for y in range(s.canvas.height):
            for x in range(s.canvas.width):
                if a[x, y] != b[x, y] and not any(rx <= x < rx + rw and ry <= y < ry + rh for rx, ry, rw, rh in rects):
                    raise SystemExit("%s: pixel %d,%d changed outside declared rects" % (stem, x, y))
        rows_out.append("ancg\tbmp/%s.ancg\tgfx/out/%s/%s.ancg\t1\t%s; tile stream edited as 1-tile-wide raster" %
                        (stem, out_dir.name, stem, note))


if __name__ == "__main__":
    want = sys.argv[1:] or list(TITLE_ASSETS)
    rows = []
    run({k: TITLE_ASSETS[k] for k in want}, OUT, rows)
    if not sys.argv[1:]:
        (ROOT / "gfx" / "g_title.tsv").write_text("\n".join(rows) + "\n", encoding="utf8")
    print("\n".join(rows))
