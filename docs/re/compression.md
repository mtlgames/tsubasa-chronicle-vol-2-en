# Compression and Binary Asset Formats

## Arika Sliding-Window LZ (`0x02021170`) (**verified**)
Proven by disassembling `0x02021170..0x02021294` in `arm9.bin` AND testing decompression on all **875/875** `bmp/*.ancg` files (`875 OK, 0 bad`, every file consumed to exact EOF with `ANCG` magic) and all **1,241/1,241** chunks of `SWF_DATA/SWF_DATA.R00` (exact EOF `0x8D58C0 / 0x8D58BF`).

### Stream Format
- **Header (3 bytes, big-endian):**
  - `uncompressed_size = (src[0] << 16) | (src[1] << 8) | src[2]`
- **Token stream** (repeat until `len(out) >= uncompressed_size`):
  - Read control byte `b = *src++`
  - **Literal run (`(b & 0x80) == 0`):**
    - `count = b + 1` (`1..128`)
    - Copy the next `count` raw bytes from `src` to `out`.
  - **Backreference (`(b & 0x80) != 0`):**
    - Read second byte `b2 = *src++`
    - `length = ((b & 0x7C) >> 2) + 3` (`3..34`)
    - `disp = (((b & 0x03) << 8) | b2) + 1` (`1..1024`)
    - Copy `length` bytes from `dst - disp` byte-by-byte (overlapping copy / RLE is valid and heavily used, e.g. `0xFC 0x00` repeats the last byte 34 times).
- **Important warning (verified from disassembly):** `disp` is a **relative backward distance (`dst - disp`)**, NOT a ring-buffer index! Earlier naive inspection of `B01_BLACK.ancg` (`fc 00 fc 22 fc 44 ...`) looked like a ring buffer only because Arika's compressor picks the earliest match in the 1024-byte window. Always use `out[-disp]`.
- **Recompression:** A literal-only encoder (`0x7F` + 128 bytes per chunk) is valid for prototyping, and a greedy sliding-window matcher (`window <= 1024`, `len 3..34`) easily matches or beats original sizes.

## `ANCG` (`bmp/*.ancg`) — 875 files (**verified**)
- Stored compressed with Arika LZ (`0x02021170`).
- Decompressed layout:
  - `0x00..0x03`: ASCII magic `b"ANCG"`
  - `0x04..0x07`: `u32 data_len` (equals `len(decompressed) - 8`)
  - `0x08..`: raw NDS 8x8 tile pixel data (4bpp or 8bpp; bit depth is declared in the companion `.ancl` file).
  - Note: BG assets use 2D tile rows (e.g. 32 tiles = 256 px wide for 256x192 screens); OAM sprite sheets (e.g. `title_rogo00`, `sys_modeselect0..2`, `font_announce0_*`) use 1D OBJ tile ordering.

## `ANCL` (`bmp/*.ancl`) — 1,553 files (**verified**)
- Stored uncompressed.
- Layout:
  - `0x00..0x03`: ASCII magic `b"ANCL"`
  - `0x04..0x05`: `u16 n_colors` (`16` or `256`)
  - `0x06..0x07`: `u16 bpp` (`4` or `8`)
  - `0x08..`: `n_colors` x `u16` little-endian BGR555 palette entries (`total = 8 + 2 * n_colors`, i.e. 40 B or 520 B).

## `ATEX` (`bmp/*.atex`) — 671 files (2 empty) (**verified**)
- Stored uncompressed.
- Layout:
  - `0x00..0x03`: ASCII magic `b"ATEX"`
  - `0x04..0x07`: `u32 data_len`
  - `0x08..0x09`: `u16 width` (pixels, e.g. `256`)
  - `0x0A..0x0B`: `u16 height` (pixels, e.g. `192` or `256`)
  - `0x0C..0x0D`: `u16 bpp` (`4` or `8`)
  - `0x0E..0x0F`: `u16 unk` (`0`)
  - `0x10..`: raw row-major linear pixel data (`data_len = width * height * bpp // 8`), paired with companion `.ancl`.

## `SWF_DATA/SWF_DATA.R00` — 9,263,295 bytes (**verified**)
- Concatenation of **1,241** 4-byte-aligned Arika-LZ-compressed chunks (animation frames and Flash-style sprite assets, including the opening movie).
- Indexed by a 1,241-entry `(u32 offset, u32 comp_size)` table in `arm9.bin` at **`0x02093B7C..0x02096244`** (`1,241 * 8 = 9,928` bytes; last entry `0x8D4704 + 4539 = 0x8D58BF`, exact file size).
- Decompressed chunk header (typical type `3`): `u16 type`, `u16 pal_bytes`, `u32 img_bytes`, followed by metadata, BGR555 palette, and 4bpp/8bpp image payload.

## `bmp/*.bin` — 507 files (**verified** as event scripts, bytecode details **guess** pending Phase 2)
- Indexed by `arm9.bin` filename pointer table at **`0x020E3F78`** (`[0]=OP.bin`, `[1]=EV_01_03_00.bin`, ...), loaded by `0x0205A184` into RAM buffer `0x02313D64`.
- Contain zero inline text (0 Shift-JIS/UTF-16 strings across all 507 files); instead, script commands reference dialogue message IDs in `0x020F7E04` and graphics IDs in `0x020E45F8`.
