"""Map on-screen OAM sprites back to an arm9 4bpp block: which block tiles each visible sprite draws, and where.

    python -X utf8 tools/debug/oamfind.py DUMPDIR 0xVA 0xSIZE   (DUMPDIR from tools/debug/vramdump.lua)

Prints one line per sprite whose tiles come from the block: engine, OAM#, x, y, w, h, block tile offsets (32 B units,
row-major for 1D mapping). Assumes 1D OBJ mapping with the boundary in DISPCNT bits 20-21.
"""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SIZES = {(0, 0): (8, 8), (0, 1): (16, 16), (0, 2): (32, 32), (0, 3): (64, 64), (1, 0): (16, 8), (1, 1): (32, 8),
         (1, 2): (32, 16), (1, 3): (64, 32), (2, 0): (8, 16), (2, 1): (8, 32), (2, 2): (16, 32), (2, 3): (32, 64)}


def main(d, va, size):
    d = Path(d)
    arm9 = (ROOT / "build/arm9.bin").read_bytes() if (ROOT / "build/arm9.bin").exists() else None
    if arm9 is None:
        import ndspy.rom
        rom = ndspy.rom.NintendoDSRom.fromFile(str(next((ROOT / "rom").glob("*.nds"))))
        arm9 = rom.arm9
    block = bytes(arm9[va - 0x02000000: va - 0x02000000 + size])
    tiles = {}
    for i in range(0, len(block), 32):
        t = block[i:i + 32]
        if any(t):
            tiles.setdefault(t, i // 32)
    oam = (d / "oam.bin").read_bytes()
    regs = (d / "regs.bin").read_bytes()
    for eng, vram, oambase, dispcnt in (("main", "obj_main.bin", 0, regs[0:4]), ("sub", "obj_sub.bin", 0x400, regs[0x1000:0x1004])):
        v = (d / vram).read_bytes()
        dc = struct.unpack("<I", dispcnt)[0]
        bound = 32 << ((dc >> 20) & 3)
        for n in range(128):
            a0, a1, a2 = struct.unpack_from("<HHH", oam, oambase + n * 8)
            if (a0 >> 8) & 3 == 2:  # hidden
                continue
            w, h = SIZES.get(((a0 >> 14) & 3, (a1 >> 14) & 3), (0, 0))
            if not w:
                continue
            x, y, tile = a1 & 0x1FF, a0 & 0xFF, a2 & 0x3FF
            base = tile * bound
            hits = []
            for k in range((w // 8) * (h // 8)):
                t = v[base + k * 32: base + k * 32 + 32]
                hits.append(tiles.get(t))
            if any(hh is not None for hh in hits):
                print(eng, n, "x", x, "y", y, f"{w}x{h}", "tiles", hits)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3], 16))
