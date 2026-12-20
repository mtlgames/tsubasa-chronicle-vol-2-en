"""Run $SKILL/scripts/rectcover.py checks over all redrawn graphics assets in gfx/*.tsv.

Verifies that:
  1. Every 2D BG / 1D OBJ redrawn .ancg sheet (g_title, g_cards) and 2D arm9 plate sheet (g_battle/d.bin)
     covers 100% of the original Japanese text strokes within its clear rects (`rectcover.check`) and
     changes 0 pixels outside those rects (`rectcover.outside`).
  2. Untouched regions of packed arm9 sheets (g_battle/banners_b.bin star ornaments, g_plates/sheetB
     plates 46-47) have 0 changed pixels.
  3. Full-canvas packed atlases (g_buttons tile-stream button blocks, g_plates full-plate nameplates,
     g_battle 1D banners, g_swf standalone text textures) are accounted for with explicit waivers.

    python -X utf8 tools/rectcover_check.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402
sys.path.append(str(Path(SKILL) / "scripts"))
import rectcover  # noqa: E402
import gfx  # noqa: E402
import gfx_g_title as T  # noqa: E402
import gfx_g_cards as C  # noqa: E402

# Explicit waivers for packed atlases / full-sprite redraws where each sprite cell is rebuilt cleanly from scratch.
WAIVERS = {
    "g_buttons": "packed 4bpp arm9 button tile streams; each button interior rebuilt on Canvas with clip assertions",
    "g_plates": "packed 64x16 nameplate/country atlases; every translated plate rebuilt from scratch (untouched plates checked)",
    "g_swf": "standalone SWF battle text/cut-in sprites (whole canvas is text) plus swf:132 stamp redraw",
    "g_battle/banners_b.bin": "1D battle banner strip (each banner redrawn whole; untouched tiles 332+ checked below)",
    "g_battle/banners_c.bin": "single 1D Battle Start banner (whole sprite is text)",
}


def img_px(im):
    w, h = im.size
    data = list(im.getdata())
    return [data[y * w:(y + 1) * w] for y in range(h)]


def check_pair(label, orig_im, new_im, rects, pad=4, diff=0):
    opx = img_px(orig_im)
    npx = img_px(new_im)
    msgs = []
    rc = rectcover.check(opx, rects, pad=pad, diff=diff, out=msgs.append)
    bad = rectcover.outside(opx, npx, rects)
    if rc or bad:
        print(f"FAIL {label}: spill={rc}, outside={len(bad)}")
        for m in msgs:
            if not m.endswith(": ok") and "joins art" not in m:
                print("  ", m)
        if bad:
            print("  changed outside rects:", bad[:10])
        return 1
    return 0


def main():
    fails = 0
    checked = 0

    # 1. g_title 1D OBJ sheets (4 ANCG)
    for stem, (fn, _) in T.TITLE_ASSETS.items():
        s, rects = fn()
        chk = T.Sheet_from_file(s, ROOT / "gfx/out/g_title" / f"{stem}.ancg")
        fails += check_pair(f"g_title/{stem}", s.orig, chk.canvas, rects)
        checked += 1

    # 2. g_cards 1D OBJ sheets (4 ANCG; card_joken plates have a subtle horizontal bevel gradient of ~16 RGB at x=7/63)
    for stem, (fn, _) in C.OBJ_ASSETS.items():
        s, rects = fn()
        chk = T.Sheet_from_file(s, ROOT / "gfx/out/g_cards" / f"{stem}.ancg")
        diff = 32 if stem.startswith("card_joken") else 0
        fails += check_pair(f"g_cards/{stem}", s.orig, chk.canvas, rects, diff=diff)
        checked += 1

    # 3. g_cards/card_status0 (8-tile-wide 4bpp strip) & ic08_11 (8-tile-wide 4bpp map icon)
    _n, _c, payload, pal, bpp, _a = gfx.ancg_parts("bmp/card_status0.ancg")
    orig = gfx.render_tiles(payload, pal, bpp, 8)
    new = gfx.render_tiles(gfx.decomp_arika((ROOT / "gfx/out/g_cards/card_status0.ancg").read_bytes())[8:], pal, bpp, 8)
    fails += check_pair("g_cards/card_status0", orig, new, [(0, 16, 46, 15), (0, 32, 46, 15)])
    checked += 1

    _n, _c, payload, pal, bpp, _a = gfx.ancg_parts("bmp/ic08_11.ancg")
    orig = gfx.render_tiles(payload, pal, bpp, 8)
    new = gfx.render_tiles(gfx.decomp_arika((ROOT / "gfx/out/g_cards/ic08_11.ancg").read_bytes())[8:], pal, bpp, 8)
    fails += check_pair("g_cards/ic08_11", orig, new, [(9, 13, 31, 13)], diff=48)
    checked += 1

    # 4. g_cards 2D BG sheets (18 ANCG: mes_deck, double01..03, 14 B08_* tutorials)
    bg_specs = [
        ("mes_deck", [(10, 22, 237, 85)]),
    ]
    for stem in ("B08_DOUBLE01", "B08_DOUBLE02", "B08_DOUBLE03", "B08_DOUBLE04", "B08_SITAGAMEN05"):
        bg_specs.append((stem, [(29, 131, 47, 23)]))
    for stem in ("B08_HENSYU01", "B08_HENSYU02"):
        bg_specs.append((stem, [(8, 130, 68, 16), (12, 163, 72, 17)]))
    for stem, n_left, n_right in (
        ("B08_HENSYU03", 4, 3), ("B08_HENSYU04", 4, 3), ("B08_HENSYU05", 4, 3), ("B08_HENSYU06", 3, 4),
    ):
        rects = [(8, 3, 48, 14), (91, 3, 29, 14), (136, 3, 48, 14), (219, 3, 29, 14), (96, 171, 64, 17)]
        rects += [(25, 36 + i * 32, 71, 15) for i in range(n_left)]
        rects += [(153, 36 + i * 32, 81, 15) for i in range(n_right)]
        bg_specs.append((stem, rects))
    for stem in ("B08_TOKUSYU01", "B08_TOKUSYU02", "B08_TOKUSYU03"):
        bg_specs.append((stem, [
            (56, 0, 48, 15), (45, 49, 42, 13), (45, 65, 42, 13),
            (98, 105, 60, 11), (98, 146, 60, 11), (76, 120, 104, 14), (48, 160, 160, 14),
        ]))
    for stem, rects in bg_specs:
        orig, pal, bpp = C.load_rgb(stem)
        new = gfx.render_tiles(gfx.decomp_arika((ROOT / f"gfx/out/g_cards/{stem}.ancg").read_bytes())[8:], pal, bpp, 32)
        fails += check_pair(f"g_cards/{stem}", orig, new, rects)
        checked += 1

    for stem in ("double01", "double02", "double03"):
        orig, pal, bpp = C.load_rgb(stem)
        new = gfx.render_tiles(gfx.decomp_arika((ROOT / f"gfx/out/g_cards/{stem}.ancg").read_bytes())[8:], pal, bpp, 32)
        o = orig.load()
        blue = [(x, y) for y in range(124, 164) for x in range(14, 90) if o[x, y][2] > o[x, y][0] + 60 and o[x, y][2] > 150]
        ty0 = min(y for _x, y in blue)
        rects = [(26, ty0 - 4, 54, 26)]
        for name, rect in (("Sakura", (44, 18, 90, 35)), ("Syaoran", (44, 164, 90, 178))):
            wp = [(x, y) for y in range(rect[1], rect[3]) for x in range(rect[0], rect[2]) if min(o[x, y]) >= 150]
            bx0, bx1 = min(x for x, _y in wp) - 2, max(x for x, _y in wp) + 2
            by0, by1 = min(y for _x, y in wp) - 2, max(y for _x, y in wp) + 2
            rects.append((bx0 - 1, by0, bx1 - bx0 + 3, by1 - by0 + 1))
            gp, gw = T.glyph_mask(name)
            cx, cy = (bx0 + bx1) // 2, (by0 + by1) // 2
            rects.append((cx - gw // 2 - 1, cy - 6, gw + 2, 13))
        fails += check_pair(f"g_cards/{stem}", orig, new, rects)
        checked += 1

    # 5. g_battle/d.bin (2D OK plates) + untouched tail of banners_b.bin + untouched plates 46-47 of sheetB.bin
    orig_d = gfx.render_tiles(gfx.arm9_block(0x021077A4, 0x1400), gfx.ARM9_PALETTE, 4, 8)
    new_d = gfx.render_tiles((ROOT / "gfx/out/g_battle/d.bin").read_bytes(), gfx.ARM9_PALETTE, 4, 8)
    fails += check_pair("g_battle/d.bin", orig_d, new_d, [(10, 83, 53, 26), (10, 124, 53, 26)])
    checked += 1

    orig_bb = gfx.arm9_block(0x02109124, 0x3B80)
    new_bb = (ROOT / "gfx/out/g_battle/banners_b.bin").read_bytes()
    if orig_bb[332 * 32:] != new_bb[332 * 32:]:
        print("FAIL g_battle/banners_b.bin: untouched star-ornament tiles 332+ changed")
        fails += 1
    orig_sb = gfx.arm9_block(0x020A818C, 0x6000)
    new_sb = (ROOT / "gfx/out/g_plates/sheetB.bin").read_bytes()
    if orig_sb[46 * 16 * 32:] != new_sb[46 * 16 * 32:]:
        print("FAIL g_plates/sheetB.bin: untouched plates 46-47 changed")
        fails += 1

    # Confirm every ANCG row in gfx/*.tsv was checked
    ancg_rows = set()
    for tsv in sorted((ROOT / "gfx").glob("*.tsv")):
        for line in tsv.read_text(encoding="utf-8").splitlines():
            cols = line.split("\t")
            if len(cols) >= 3 and cols[0] == "ancg":
                ancg_rows.add(cols[1].strip())
    if checked != len(ancg_rows) + 1:
        print(f"FAIL rectcover_check: checked {checked}, expected {len(ancg_rows) + 1} (all {len(ancg_rows)} ANCG + d.bin)")
        fails += 1

    print(f"rectcover_check: {checked} sheets checked ({len(WAIVERS)} atlas waivers), {fails} failures")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
