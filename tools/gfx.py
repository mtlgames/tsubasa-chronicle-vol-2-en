"""Graphics-text redraw helpers (render / import ANCG, arm9 4bpp blocks, draw pixel text).

    python -X utf8 tools/gfx.py render-ancg NAME OUT.png [--tiles-w N] [--scale S]
    python -X utf8 tools/gfx.py import-ancg NAME EN.png OUT.ancg [--tiles-w N]
    python -X utf8 tools/gfx.py render-arm9 VA OUT.png --size HEX --tiles-w N [--scale S]
    python -X utf8 tools/gfx.py import-arm9 VA EN.png OUT.bin --size HEX --tiles-w N
    python -X utf8 tools/gfx.py list-ancg

NAME is a NitroFS path like bmp/sys_modeselect0.ancg.  VA is an arm9 virtual address like 0x02096700.
Render writes an RGB PNG at native tile size (optionally scaled for viewing; import takes native size only).
Import compares every pixel with the original render: unchanged pixels keep their original palette index, changed
pixels are mapped to the nearest palette colour (4bpp crops use a fixed 16-colour index palette where RGB
components are i*17, so exact index recovery is trivial).  ANCG files are recompressed with greedy Arika LZ
(`compress_arika`), matching the original compressor; the FAT handles any size change.
"""
import argparse
import json
import math
import struct
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import ndspy.rom  # noqa: E402
import ndspy.fnt  # noqa: E402

ROM_PATH = ROOT / "rom" / "Tsubasa Chronicle Vol. 2 (Japan).nds"

# Fixed palette for raw 4bpp arm9 tile blocks (palette index i -> (i*17, i*17, i*17)).
ARM9_PALETTE = [(i * 17, i * 17, i * 17) for i in range(16)]

_rom = None
_files = None


def rom():
    global _rom, _files
    if _rom is None:
        _rom = ndspy.rom.NintendoDSRom.fromFile(str(ROM_PATH))
        files = {}

        def walk(folder, prefix=""):
            for name in folder.files:
                files[prefix + name] = folder.idOf(name)
            for subname, sub in folder.folders:
                walk(sub, prefix + subname + "/")

        walk(_rom.filenames)
        _files = files
    return _rom, _files


def file_id(name):
    r, files = rom()
    if name not in files:
        # case-insensitive fallback
        low = name.lower()
        hits = [k for k in files if k.lower() == low]
        if not hits:
            raise SystemExit("NitroFS file not found: %s" % name)
        name = hits[0]
    return files[name]


def find_bmp(stem, ext):
    _, files = rom()
    for k in files:
        if k.lower() == ("bmp/" + stem + ext).lower():
            return k
    for k in files:
        if k.lower().endswith("/" + stem.lower() + ext):
            return k
    raise SystemExit("NitroFS file not found: %s%s" % (stem, ext))


def ancl_for(ancg_name):
    return find_bmp(Path(ancg_name).stem, ".ancl")


def parse_ancl(data):
    magic, ncols, bpp = struct.unpack_from("<4sHH", data, 0)
    if magic != b"ANCL":
        raise ValueError("bad ANCL magic")
    pal = []
    for i in range(ncols):
        c = struct.unpack_from("<H", data, 8 + i * 2)[0]
        pal.append(((c & 0x1F) * 255 // 31, ((c >> 5) & 0x1F) * 255 // 31, ((c >> 10) & 0x1F) * 255 // 31))
    while len(pal) < 256:
        pal.append((0, 0, 0))
    return pal, bpp


def decomp_arika(data, start=0):
    if len(data) < start + 3:
        raise ValueError("short Arika stream")
    size = (data[start] << 16) | (data[start + 1] << 8) | data[start + 2]
    out = bytearray()
    p = start + 3
    while len(out) < size and p < len(data):
        b = data[p]
        p += 1
        if b < 0x80:
            cnt = b + 1
            out.extend(data[p:p + cnt])
            p += cnt
        else:
            b2 = data[p]
            p += 1
            length = ((b & 0x7C) >> 2) + 3
            disp = (((b & 3) << 8) | b2) + 1
            if disp > len(out):
                raise ValueError("bad Arika backreference")
            for _ in range(length):
                out.append(out[-disp])
    if len(out) != size:
        raise ValueError("Arika size mismatch: got %d want %d" % (len(out), size))
    return bytes(out)


def compress_arika(raw):
    """Greedy Arika LZ (format: decomp_arika): back-refs of 3..34 bytes up to 1024 back, else literal runs <= 128."""
    raw = bytes(raw)
    nraw = len(raw)
    if nraw > 0xFFFFFF:
        raise ValueError("too large for 24-bit Arika header")
    out = bytearray([(nraw >> 16) & 0xFF, (nraw >> 8) & 0xFF, nraw & 0xFF])
    lit = bytearray()

    def flush():
        for k in range(0, len(lit), 128):
            out.append(len(lit[k:k + 128]) - 1)
            out.extend(lit[k:k + 128])
        lit.clear()
    p = 0
    while p < nraw:
        best, bdisp = 0, 0
        if p + 3 <= nraw:
            win = max(0, p - 1024)
            pat = raw[p:p + 3]
            q = raw.rfind(pat, win, p)
            while q != -1:
                disp = p - q
                ml = min(34, nraw - p)
                n = 3
                while n < ml and raw[p + n] == raw[q + n]:
                    n += 1
                if n > best:
                    best, bdisp = n, disp
                    if n == 34:
                        break
                q = raw.rfind(pat, win, q)
        if best >= 3:
            flush()
            out += bytes([0x80 | ((best - 3) << 2) | ((bdisp - 1) >> 8), (bdisp - 1) & 0xFF])
            p += best
        else:
            lit.append(raw[p])
            p += 1
    flush()
    assert decomp_arika(bytes(out)) == raw  # self-check: round-trips
    return bytes(out)


def compress_arika_literal(raw):
    if len(raw) > 0xFFFFFF:
        raise ValueError("too large for 24-bit Arika header")
    out = bytearray([(len(raw) >> 16) & 0xFF, (len(raw) >> 8) & 0xFF, len(raw) & 0xFF])
    for i in range(0, len(raw), 128):
        chunk = raw[i:i + 128]
        out.append(len(chunk) - 1)
        out += chunk
    return bytes(out)


def render_tiles(raw, pal, bpp, tiles_w):
    tile_size = 32 if bpp == 4 else 64
    nt = len(raw) // tile_size
    if nt == 0:
        raise ValueError("empty tile data")
    if nt % tiles_w:
        raise ValueError("%d tiles not divisible by tiles_w %d" % (nt, tiles_w))
    th = nt // tiles_w
    im = Image.new("RGB", (tiles_w * 8, th * 8), pal[0])
    px = im.load()
    for t in range(nt):
        tx = (t % tiles_w) * 8
        ty = (t // tiles_w) * 8
        base = t * tile_size
        if bpp == 4:
            for y in range(8):
                row = base + y * 4
                for x4 in range(4):
                    b = raw[row + x4]
                    px[tx + x4 * 2, ty + y] = pal[b & 0xF]
                    px[tx + x4 * 2 + 1, ty + y] = pal[b >> 4]
        else:
            for y in range(8):
                row = base + y * 8
                for x in range(8):
                    px[tx + x, ty + y] = pal[raw[row + x]]
    return im


def pack_tiles(im, pal, bpp, tiles_w):
    if im.width != tiles_w * 8 or im.height % 8:
        raise ValueError("image must be tiles_w*8 wide and a multiple of 8 high")
    px = im.load()
    raw = bytearray()
    for ty in range(0, im.height, 8):
        for tx in range(0, im.width, 8):
            if bpp == 4:
                for y in range(8):
                    for x4 in range(4):
                        a = nearest_index(px[tx + x4 * 2, ty + y], pal)
                        b = nearest_index(px[tx + x4 * 2 + 1, ty + y], pal)
                        raw.append((a & 0xF) | ((b & 0xF) << 4))
            else:
                for y in range(8):
                    for x in range(8):
                        raw.append(nearest_index(px[tx + x, ty + y], pal) & 0xFF)
    return bytes(raw)


def nearest_index(rgb, pal):
    if isinstance(rgb, int):
        rgb = (rgb, rgb, rgb)
    best = None
    bestd = 1 << 30
    for i, c in enumerate(pal):
        d = (c[0] - rgb[0]) ** 2 + (c[1] - rgb[1]) ** 2 + (c[2] - rgb[2]) ** 2
        if d < bestd:
            bestd = d
            best = i
        if d == 0:
            break
    return best


def ancg_parts(name):
    r, files = rom()
    if name not in files:
        name = find_bmp(Path(name).stem, Path(name).suffix)
    fid = files[name]
    comp = bytes(r.files[fid])
    dec = decomp_arika(comp)
    magic, dlen = struct.unpack_from("<4sI", dec, 0)
    if magic != b"ANCG":
        raise ValueError("not ANCG: %s" % magic)
    payload = dec[8:8 + dlen]
    ancl_name = ancl_for(name)
    pal, bpp = parse_ancl(bytes(r.files[files[ancl_name]]))
    return name, comp, payload, pal, bpp, ancl_name


def cmd_render_ancg(a):
    name, _comp, payload, pal, bpp, _ancl = ancg_parts(a.name)
    im = render_tiles(payload, pal, bpp, a.tiles_w)
    if a.scale != 1:
        im = im.resize((im.width * a.scale, im.height * a.scale), Image.NEAREST)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    im.save(a.out)
    print("%s: %s bpp=%d tiles_w=%d -> %s %dx%d" % (name, "4" if bpp == 4 else "8", bpp, a.tiles_w, a.out,
                                                     render_tiles(payload, pal, bpp, a.tiles_w).width,
                                                     render_tiles(payload, pal, bpp, a.tiles_w).height))
    return 0


def cmd_import_ancg(a):
    name, _comp, payload, pal, bpp, _ancl = ancg_parts(a.name)
    orig = render_tiles(payload, pal, bpp, a.tiles_w)
    im = Image.open(a.png).convert("RGB")
    if im.size != orig.size:
        raise SystemExit("image size %s != original %s (import takes native-size PNG, tiles_w=%d)" %
                         (im.size, orig.size, a.tiles_w))
    opx, npx = orig.load(), im.load()
    ppx = im.load()
    # Map pixel-by-pixel; unchanged pixels keep their exact original index (duplicate palette entries stay clean).
    raw = bytearray()
    tile_size = 32 if bpp == 4 else 64
    nt = len(payload) // tile_size
    for t in range(nt):
        tx0 = (t % a.tiles_w) * 8
        ty0 = (t // a.tiles_w) * 8
        base = t * tile_size
        if bpp == 4:
            for y in range(8):
                for x4 in range(4):
                    orig_b = payload[base + y * 4 + x4]
                    oa, ob = orig_b & 15, orig_b >> 4
                    vals = []
                    for k, oldi in ((x4 * 2, oa), (x4 * 2 + 1, ob)):
                        rgb = npx[tx0 + k, ty0 + y]
                        if rgb == opx[tx0 + k, ty0 + y]:
                            vals.append(oldi)
                        else:
                            vals.append(nearest_index(rgb, pal))
                    raw.append((vals[0] & 0xF) | ((vals[1] & 0xF) << 4))
        else:
            for y in range(8):
                for x in range(8):
                    rgb = npx[tx0 + x, ty0 + y]
                    if rgb == opx[tx0 + x, ty0 + y]:
                        raw.append(payload[base + y * 8 + x])
                    else:
                        raw.append(nearest_index(rgb, pal) & 0xFF)
    dec = b"ANCG" + struct.pack("<I", len(raw)) + bytes(raw)
    out = compress_arika(dec)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_bytes(out)
    print("%s -> %s (%d -> %d bytes compressed)" % (name, a.out, len(_comp), len(out)))
    return 0


def arm9_block(va, size):
    r, _files = rom()
    arm9 = bytes(r.arm9)
    off = va - 0x02000000
    if off < 0 or off + size > len(arm9):
        raise SystemExit("arm9 block outside arm9: %#x+%#x" % (va, size))
    return arm9[off:off + size]


def cmd_render_arm9(a):
    raw = arm9_block(a.va, a.size)
    im = render_tiles(raw, ARM9_PALETTE, 4, a.tiles_w)
    orig = im
    if a.scale != 1:
        im = im.resize((im.width * a.scale, im.height * a.scale), Image.NEAREST)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    im.save(a.out)
    print("arm9 %#x size %#x tiles_w=%d -> %s %dx%d" % (a.va, a.size, a.tiles_w, a.out, orig.width, orig.height))
    return 0


def cmd_import_arm9(a):
    raw = arm9_block(a.va, a.size)
    orig = render_tiles(raw, ARM9_PALETTE, 4, a.tiles_w)
    im = Image.open(a.png).convert("RGB")
    if im.size != orig.size:
        raise SystemExit("image size %s != original %s (tiles_w=%d)" % (im.size, orig.size, a.tiles_w))
    out = pack_tiles(im, ARM9_PALETTE, 4, a.tiles_w)
    if len(out) != len(raw):
        raise SystemExit("packed size mismatch")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_bytes(out)
    print("arm9 %#x -> %s (%d bytes)" % (a.va, a.out, len(out)))
    return 0


def cmd_list_ancg(_a):
    _, files = rom()
    for k in sorted(files):
        if k.lower().startswith("bmp/") and k.lower().endswith(".ancg"):
            print(k)
    return 0


def draw_text(im, x, y, text, color=1, scale=1, spacing=0, shadow=None):
    """Draw printable ASCII text onto an RGB or palette-index ('P') image using the 5x11 Shinonome glyphs.
    Returns the x coordinate after the text.  shadow: optional colour drawn at +scale,+scale first."""
    import engfont
    gl = engfont.glyphs()
    px = im.load()
    cx = x
    for ch in text:
        rows = gl.get(ch)
        if rows is None:
            raise ValueError("non-ASCII char %r" % ch)
        for dx_off, dy_off, col in ((1, 1, shadow), (0, 0, color)) if shadow is not None else ((0, 0, color),):
            for gy in range(11):
                bits = rows[gy]
                if not bits:
                    continue
                for gx in range(5):
                    if bits & (1 << (4 - gx)):
                        for sy in range(scale):
                            for sx in range(scale):
                                xx = cx + (gx + dx_off) * scale + sx
                                yy = y + (gy + dy_off) * scale + sy
                                if 0 <= xx < im.width and 0 <= yy < im.height:
                                    px[xx, yy] = col
        cx += (5 + 1 + spacing) * scale
    return cx


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("render-ancg")
    p.add_argument("name")
    p.add_argument("out")
    p.add_argument("--tiles-w", type=int, default=16)
    p.add_argument("--scale", type=int, default=1)
    p.set_defaults(func=cmd_render_ancg)

    p = sub.add_parser("import-ancg")
    p.add_argument("name")
    p.add_argument("png")
    p.add_argument("out")
    p.add_argument("--tiles-w", type=int, default=16)
    p.set_defaults(func=cmd_import_ancg)

    p = sub.add_parser("render-arm9")
    p.add_argument("va", type=lambda s: int(s, 0))
    p.add_argument("out")
    p.add_argument("--size", type=lambda s: int(s, 0), required=True)
    p.add_argument("--tiles-w", type=int, default=16)
    p.add_argument("--scale", type=int, default=1)
    p.set_defaults(func=cmd_render_arm9)

    p = sub.add_parser("import-arm9")
    p.add_argument("va", type=lambda s: int(s, 0))
    p.add_argument("png")
    p.add_argument("out")
    p.add_argument("--size", type=lambda s: int(s, 0), required=True)
    p.add_argument("--tiles-w", type=int, default=16)
    p.set_defaults(func=cmd_import_arm9)

    p = sub.add_parser("list-ancg")
    p.set_defaults(func=cmd_list_ancg)

    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
