"""ndsrom.py ROM.nds   -- ndspy rebuild with no edits; exit 0 if byte-identical, else print the first diffs, exit 1.

In a build: `out = ndsrom.save(rom, orig)` instead of `rom.save()` (copy this file into tools/). ndspy's save is not
byte-exact against a retail dump; this version matches this ROM's layout byte for byte:
  - alignment padding between sections/files and the unused cart tail are 0x00-filled (ndspy pads with 0xFF);
  - ndspy drops zero-length files from sortedFileIds (their offset collides with the next file's), hoisting them to the
    end; we keep the original FAT order for unchanged file lists, so a zero-length file sits at the next file's offset;
  - header 0x80 is the used ROM size (end of the last file), not an RSA-signature offset; no RSA signature is appended
    and 0x1000 is left as the dump has it (zero);
  - the header CRC16 is computed after the logo CRC16 is written.
"""
import struct
import sys

import ndspy.rom
from ndspy import _common, fnt as fntLib


def _align(data, alignment=0x200):
    if len(data) % alignment:
        data.extend(b"\0" * (alignment - len(data) % alignment))


def _file_order(rom, orig):
    if orig is not None:
        fat, size = struct.unpack_from("<II", orig, 0x48)
        n = size // 8
        if n == len(rom.files):
            ents = [struct.unpack_from("<II", orig, fat + 8 * i) for i in range(n)]
            return sorted(range(n), key=lambda i: (ents[i][0], ents[i][1], i))
    order = list(rom.sortedFileIds)
    seen = set(order)
    order.extend(i for i in range(len(rom.files)) if i not in seen)
    return order


def save(rom, orig):
    data = bytearray(0x200)
    data.extend(rom.pad200)
    _align(data, 0x4000)

    arm9Offset = len(data)
    data.extend(rom.arm9)
    data.extend(rom.arm9PostData)
    _align(data)

    if rom.arm9OverlayTable:
        arm9OvTOffset = len(data)
        data.extend(rom.arm9OverlayTable)
        _align(data)
    else:
        arm9OvTOffset = 0

    fileOffsets = {}
    for i in range(0, len(rom.arm9OverlayTable), 32):
        fileId, = struct.unpack_from("<I", rom.arm9OverlayTable, i + 0x18)
        fileOffsets[fileId] = len(data)
        data.extend(rom.files[fileId])
        _align(data)

    arm7Offset = len(data)
    data.extend(rom.arm7)
    _align(data)

    if rom.arm7OverlayTable:
        arm7OvTOffset = len(data)
        data.extend(rom.arm7OverlayTable)
        _align(data)
    else:
        arm7OvTOffset = 0

    for i in range(0, len(rom.arm7OverlayTable), 32):
        fileId, = struct.unpack_from("<I", rom.arm7OverlayTable, i + 0x18)
        fileOffsets[fileId] = len(data)
        data.extend(rom.files[fileId])
        _align(data)

    fntOffset = len(data)
    fnt = fntLib.save(rom.filenames)
    data.extend(fnt)
    _align(data)

    fatOffset = len(data)
    data.extend(b"\0" * 8 * len(rom.files))
    _align(data)

    if rom.iconBanner:
        iconBannerOffset = len(data)
        data.extend(rom.iconBanner)
        _align(data)
    else:
        iconBannerOffset = 0

    if rom.debugRom:
        debugRomOffset = len(data)
        data.extend(rom.debugRom)
        _align(data)
    else:
        debugRomOffset = 0

    for fileNum in _file_order(rom, orig):
        if fileNum in fileOffsets:
            continue
        _align(data)
        fileOffsets[fileNum] = len(data)
        data.extend(rom.files[fileNum])

    for i, f in enumerate(rom.files):
        start = fileOffsets[i]
        struct.pack_into("<II", data, fatOffset + 8 * i, start, start + len(f))

    used = max(struct.unpack_from("<I", data, fatOffset + 8 * i + 4)[0] for i in range(len(rom.files)))

    data[0x00:0x0C] = rom.name.ljust(12, b"\0")[:12]
    data[0x0C:0x10] = rom.idCode
    data[0x10:0x12] = rom.developerCode
    data[0x12] = rom.unitCode
    data[0x13] = rom.encryptionSeedSelect
    data[0x14] = rom.deviceCapacity
    data[0x15:0x1D] = bytes((rom.pad015, rom.pad016, rom.pad017, rom.pad018,
                              rom.pad019, rom.pad01A, rom.pad01B, rom.pad01C))
    data[0x1D] = rom.region
    data[0x1E] = rom.version
    data[0x1F] = rom.autostart
    struct.pack_into("<IIII", data, 0x20, arm9Offset, rom.arm9EntryAddress, rom.arm9RamAddress, len(rom.arm9))
    struct.pack_into("<IIII", data, 0x30, arm7Offset, rom.arm7EntryAddress, rom.arm7RamAddress, len(rom.arm7))
    struct.pack_into("<IIII", data, 0x40, fntOffset, len(fnt), fatOffset, len(rom.files) * 8)
    struct.pack_into("<IIII", data, 0x50, arm9OvTOffset, len(rom.arm9OverlayTable),
                     arm7OvTOffset, len(rom.arm7OverlayTable))
    struct.pack_into("<II", data, 0x60, rom.normalCardControlRegisterSettings,
                     rom.secureCardControlRegisterSettings)
    struct.pack_into("<I", data, 0x68, iconBannerOffset)
    struct.pack_into("<HH", data, 0x6C, rom.secureAreaChecksum, rom.secureTransferDelay)
    struct.pack_into("<II", data, 0x70, rom.arm9CodeSettingsPointerAddress, rom.arm7CodeSettingsPointerAddress)
    data[0x78:0x80] = rom.secureAreaDisable.ljust(8, b"\0")[:8]
    struct.pack_into("<II", data, 0x80, used, 0x4000)
    data[0x88:0xC0] = rom.pad088
    data[0xC0:0x15C] = rom.nintendoLogo
    struct.pack_into("<H", data, 0x15C, _common.crc16(rom.nintendoLogo))
    struct.pack_into("<H", data, 0x15E, _common.crc16(data[0:0x15E]))
    struct.pack_into("<III", data, 0x160, debugRomOffset, len(rom.debugRom), rom.debugRomAddress)
    data[0x16C:0x200] = rom.pad16C

    cart = 1 << (rom.deviceCapacity + 17)
    if used > cart:
        raise ValueError("ROM %#x exceeds cart capacity %#x" % (used, cart))
    data.extend(b"\0" * (cart - len(data)))
    return bytes(data)


if __name__ == "__main__":
    if sys.argv[1:] in (["-h"], ["--help"]):
        sys.exit(print(__doc__))
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    orig = open(sys.argv[1], "rb").read()
    new = save(ndspy.rom.NintendoDSRom(orig), orig)
    if new == orig:
        sys.exit(print("identical"))
    diffs = [c for c in range(0, max(len(new), len(orig)), 0x1000) if new[c:c + 0x1000] != orig[c:c + 0x1000]]
    print("sizes %#x %#x; %d differing 4 KiB blocks, first at %s" % (
        len(orig), len(new), len(diffs), ", ".join(hex(c) for c in diffs[:8])))
    sys.exit(1)
