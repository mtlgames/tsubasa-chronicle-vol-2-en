"""Redraw g_swf: Japanese text textures in SWF_DATA/SWF_DATA.R00 (battle banners, turn counters, the kanji cut-in
letters of card effect names).  Run: python -X utf8 tools/gfx_g_swf.py   (writes gfx/out/g_swf/*, gfx/g_swf.tsv)

Chunk = Arika-LZ; decompressed: u16 type 3, u16 palette bytes, u32 image bytes, u16 log2 w/h, u16 tex w, u16 tex h,
u16 visible w, u16 visible h, BGR555 palette at 0x14, then linear 4bpp pixels (low nibble first).  final_build.py
re-packs SWF_DATA.R00 from the `swf` rows and rewrites the (offset, size) table at arm9 0x02093B7C.
Letters: Shinonome 5x11 (public domain, docs/fonts.md), bold, x2 for one-line words; fill colour per row and the
outline colour are sampled from the original texture, so gradients and outlines match.
"""
import struct
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402
import engfont  # noqa: E402
from PIL import Image  # noqa: E402

OUT = ROOT / "gfx" / "out" / "g_swf"
TABLE = 0x93B7C  # arm9 offset of the (u32 offset, u32 size) chunk table

# One texture each: chunk -> (English, scale).  Japanese in comments.
SINGLE = {
    32: ("EXTRA RULES", 2),  # エクストラルール
    33: ("FIGHT TO THE FINISH", 2),  # 完全決着戦 (U15D4)
    34: ("ENEMY RUSH", 2),  # エネミーラッシュ
    45: ("TURNS", 2), 57: ("TURNS", 2), 69: ("TURNS", 2), 81: ("TURNS", 2),  # ターン after 残り N
    46: ("LEFT", 2), 58: ("LEFT", 2), 70: ("LEFT", 2), 82: ("LEFT", 2),  # 残り
    459: ("TURN", 2),  # ターン after Nst/nd/rd/th
}
# Kanji cut-in letters: consecutive 32x32 sprites spelling one word; the English is drawn across the strip and
# sliced back (line 2 optional).  U P / D O W N / H P (371-372, 403-408) and ・ (378) are already fine.
WORDS = [
    ((373, 374, 375), ["ATTACK"]),  # 攻撃力 (+UP / DOWN)
    ((376, 377), ["DEFENSE"]),  # 防御
    ((379, 380), ["EARTH", "DRAGON"]),  # 地竜 ・
    ((381, 382, 383), ["CIRCLE", "DANCE"]),  # 陣円舞 (D1182 Earth Dragon: Circle Dance)
    ((384, 385), ["SKY", "DEMON"]),  # 天魔 ・
    ((386, 387, 388), ["RISING DRAGON", "FLASH"]),  # 昇龍閃
    ((389, 390), ["DEMON", "BANE"]),  # 破魔 ・
    ((391, 392, 393), ["DRAGON KING", "BLADE"]),  # 竜王刃
    ((394, 395, 396, 397), ["CRAB HOTPOT", "SPIN"]),  # 蟹鍋旋回 (D4569)
    ((398, 399), ["QUAKE", "DROP"]),  # 動落 (composition unverified: phase 8)
    ((400, 401, 402), ["DEVOUR", "CANNON"]),  # 喰砲台 (composition unverified: phase 8)
    ((409, 410), ["HEAL"]),  # 回復 after H P
    ((411, 412, 413, 414, 415, 416, 417), ["SKILLS SEALED"]),  # 特殊能力無効化
    ((418, 419, 420), ["CARD"]),  # カード
    ((421, 422, 423, 424), ["SHUFFLE"]),  # 並び替え
    ((425, 426, 427, 428), ["BANNED"]),  # 使用禁止
]


def chunks():
    r, _ = gfx.rom()
    data = r.files[gfx.file_id("SWF_DATA/SWF_DATA.R00")]
    def get(i):
        off, size = struct.unpack_from("<II", r.arm9, TABLE + 8 * i)
        return gfx.decomp_arika(data[off:off + size])
    return get


def parse(ch):
    t, pb, ib = struct.unpack_from("<HHI", ch, 0)
    w, h, vw, vh = struct.unpack_from("<HHHH", ch, 0x0C)
    assert t == 3 and ib * 2 == w * h, (t, ib, w, h)
    px = ch[0x14 + pb:]
    idx = [[(px[(y * w + x) >> 1] >> (4 * (x & 1))) & 15 for x in range(w)] for y in range(h)]
    return idx, vw, vh, pb


def pack(ch, idx):
    pb = struct.unpack_from("<H", ch, 2)[0]
    flat = [v for row in idx for v in row]
    px = bytes(flat[k] | (flat[k + 1] << 4) for k in range(0, len(flat), 2))
    return ch[:0x14 + pb] + px


def to_png(ch, idx, path):
    pb = struct.unpack_from("<H", ch, 2)[0]
    pal = [struct.unpack_from("<H", ch, 0x14 + 2 * k)[0] for k in range(pb // 2)]
    pal = [((c & 31) * 8, (c >> 5 & 31) * 8, (c >> 10 & 31) * 8) for c in pal] + [(255, 0, 255)] * 16
    im = Image.new("RGB", (len(idx[0]), len(idx)))
    im.putdata([pal[v] for row in idx for v in row])
    im.save(path)


def text_mask(text, scale, bold=True):
    """Proportional 5x11 Shinonome -> set of (x, y) ink pixels, width, height."""
    gl = engfont.glyphs()
    pts, x = set(), 0
    for ch in text:
        if ch == " ":
            x += 3
            continue
        rows = gl[ch]
        cols = [c for c in range(5) if any(r & (1 << (4 - c)) for r in rows)]
        c0 = cols[0]
        for y, r in enumerate(rows):
            for c in cols:
                if r & (1 << (4 - c)):
                    pts.add((x + c - c0, y))
                    if bold:
                        pts.add((x + c - c0 + 1, y))
        x += cols[-1] - c0 + (3 if bold else 2)
    w = x - 1
    ys = [y for _, y in pts]
    top = min(ys)
    pts = {(xx * scale + i, (y - top) * scale + j) for xx, y in pts for i in range(scale) for j in range(scale)}
    return pts, w * scale, (max(ys) - top + 1) * scale


def palette(ch):
    pb = struct.unpack_from("<H", ch, 2)[0]
    return [struct.unpack_from("<H", ch, 0x14 + 2 * k)[0] for k in range(pb // 2)]


def rgb(c):
    return (c & 31, c >> 5 & 31, c >> 10 & 31)


def colours(strip, pals, cell):
    """(bg, outline, [fill per text row 0..1]) as BGR555 from the original strip; strip[y][x] indexes pals[x//cell]."""
    rows, cols = len(strip), len(strip[0])
    col = [[pals[x // cell][strip[y][x]] for x in range(cols)] for y in range(rows)]
    bg = Counter(c for row in col for c in row).most_common(1)[0][0]
    ink = [[c != bg for c in row] for row in col]
    def near_bg(y, x, d):
        return any(not ink[yy][xx] for yy in range(y - d, y + d + 1) for xx in range(x - d, x + d + 1)
                   if 0 <= yy < rows and 0 <= xx < cols)
    edge, fill = Counter(), [Counter() for _ in range(rows)]
    for y in range(rows):
        for x in range(cols):
            if ink[y][x]:
                if near_bg(y, x, 1):
                    edge[col[y][x]] += 1
                elif not near_bg(y, x, 2):
                    fill[y][col[y][x]] += 1
    out_c = edge.most_common(1)[0][0]
    # Exclude outline colour and dark counter-border pixels (sum of 5-bit RGB < 24) from vertical fill gradient sampling.
    fills = []
    for y in range(rows):
        if not fill[y]:
            continue
        bright = Counter({c: n for c, n in fill[y].items() if c != out_c and sum(rgb(c)) >= 24})
        if bright:
            fills.append(bright.most_common(1)[0][0])
    if not fills:
        fills = [fill[y].most_common(1)[0][0] for y in range(rows) if fill[y]]
    return bg, out_c, fills


def nearest(pal, c):
    r, g, b = rgb(c)
    return min(range(len(pal)), key=lambda i: (rgb(pal[i])[0] - r) ** 2 + (rgb(pal[i])[1] - g) ** 2
               + (rgb(pal[i])[2] - b) ** 2 + (0 if pal[i] == c else 1))


def draw(canvas, pals, cell, lines, scale, bg, out, fills, vw, vh, bold=True):
    """Clear canvas (rows of palette indices; column x uses pals[x//cell]) and draw centred lines, 1-px outline;
    fill colour by the row's place in its line, from the original's fill rows."""
    def put(x, y, c):
        canvas[y][x] = nearest(pals[x // cell], c)
    for y, row in enumerate(canvas):
        for x in range(len(row)):
            put(x, y, bg)
    masks = [text_mask(t, scale, bold=bold) for t in lines]
    gap = 2
    total = sum(m[2] for m in masks) + gap * (len(masks) - 1)
    assert total + 2 <= vh, (lines, total)
    y0 = (vh - total) // 2
    for pts, w, h in masks:
        assert w + 2 <= vw, (lines, w, vw)
        x0 = (vw - w) // 2
        for x, y in pts:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if (x + dx, y + dy) not in pts:
                        put(x0 + x + dx, y0 + y + dy, out)
        for x, y in pts:
            put(x0 + x, y0 + y, fills[min(len(fills) - 1, y * len(fills) // h)])
        y0 += h + gap


def redraw_132(ch):
    """swf:132 (Kurogane pose stamped 使用禁止): remove the thick index-1 kanji strokes (preserving thin 1-2 px
    character outlines), inpaint from surrounding non-kanji pixels, and stamp bold English 'DO NOT / USE'."""
    from collections import deque
    idx, vw, vh, _ = parse(ch)
    H, W = len(idx), len(idx[0])
    # 1. Identify thick index-1 kanji strokes in x=56..218, y=54..200 via morphological opening (r=2 erode, r=3 dilate)
    core = [[False] * W for _ in range(H)]
    for y in range(54, 200):
        for x in range(56, 218):
            if idx[y][x] == 1 and all(idx[yy][xx] == 1 for yy in range(y - 2, y + 3) for xx in range(x - 2, x + 3)):
                core[y][x] = True
    mask = [[False] * W for _ in range(H)]
    for y in range(54, 200):
        for x in range(56, 218):
            if idx[y][x] == 1 and any(core[yy][xx] for yy in range(max(0, y - 3), min(H, y + 4))
                                      for xx in range(max(0, x - 3), min(W, x + 4))):
                mask[y][x] = True
    # 2. BFS inpaint masked kanji pixels from nearest unmasked pixels (green outside, sword/shirt inside)
    q = deque()
    dist = [[-1] * W for _ in range(H)]
    for y in range(H):
        for x in range(W):
            if not mask[y][x]:
                dist[y][x] = 0
                q.append((y, x))
    while q:
        y, x = q.popleft()
        v = idx[y][x]
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < H and 0 <= nx < W and dist[ny][nx] < 0:
                dist[ny][nx] = dist[y][x] + 1
                idx[ny][nx] = v
                q.append((ny, nx))
    # 3. Stamp bold 'DO NOT' / 'USE' in index 1 (same visual weight & position as 使用禁止)
    lines = ["DO NOT", "USE"]
    masks = [text_mask(t, 4, bold=True) for t in lines]
    gap = 12
    total_h = sum(m[2] for m in masks) + gap
    y0 = 126 - total_h // 2
    for pts, w, h in masks:
        x0 = 136 - w // 2
        for x, y in pts:
            if 0 <= y0 + y < H and 0 <= x0 + x < W:
                idx[y0 + y][x0 + x] = 1
        y0 += h + gap
    return idx


def main():
    get = chunks()
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, (text, scale) in SINGLE.items():
        ch = get(i)
        idx, vw, vh, _ = parse(ch)
        pals = [palette(ch)]
        cell = len(idx[0])
        bg, out, fills = colours(idx, pals, cell)
        try:
            draw(idx, pals, cell, [text], scale, bg, out, fills, vw, vh)
        except AssertionError:  # too wide at x2: x1
            draw(idx, pals, cell, [text], 1, bg, out, fills, vw, vh)
        new = pack(ch, idx)
        (OUT / f"{i:04d}.bin").write_bytes(new)
        to_png(new, idx, OUT / f"{i:04d}.png")
        rows.append(f"swf\t{i}\tgfx/out/g_swf/{i:04d}.bin\t-\t{text}")
    for ids, lines in WORDS:
        chs = [get(i) for i in ids]
        parsed = [parse(c) for c in chs]
        pals = [palette(c) for c in chs]
        strip = [sum((p[0][y] for p in parsed), []) for y in range(32)]
        bg, out, fills = colours(strip, pals, 32)
        scale = 2 if len(lines) == 1 else 1
        for sc, bd in ((scale, True), (1, True), (1, False)):
            try:
                draw(strip, pals, 32, lines, sc, bg, out, fills, 32 * len(ids), 32, bold=bd)
                break
            except AssertionError:
                if (sc, bd) == (1, False):
                    raise
        for k, (i, ch) in enumerate(zip(ids, chs)):
            idx = [row[32 * k:32 * k + 32] for row in strip]
            new = pack(ch, idx)
            (OUT / f"{i:04d}.bin").write_bytes(new)
            to_png(new, idx, OUT / f"{i:04d}.png")
            rows.append(f"swf\t{i}\tgfx/out/g_swf/{i:04d}.bin\t-\t{' / '.join(lines)} ({k + 1}/{len(ids)})")
    ch132 = get(132)
    idx132 = redraw_132(ch132)
    new132 = pack(ch132, idx132)
    (OUT / "0132.bin").write_bytes(new132)
    to_png(new132, idx132, OUT / "0132.png")
    rows.append("swf\t132\tgfx/out/g_swf/0132.bin\t-\tDO NOT USE (使用禁止 stamp over Kurogane pose)")
    (ROOT / "gfx" / "g_swf.tsv").write_text("# kind\tkey\tfile\ttiles_w\tnote (tools/gfx_g_swf.py)\n"
                                            + "\n".join(rows) + "\n", encoding="utf-8")
    print(f"{len(rows)} swf chunks -> gfx/g_swf.tsv")


if __name__ == "__main__":
    main()
