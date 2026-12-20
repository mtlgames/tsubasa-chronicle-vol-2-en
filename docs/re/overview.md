# ROM Overview, Memory Map, and Free Space

## Prior work (**verified** — web search 2026-12-20)
- No public English fan-translation patch, partial patch, or dedicated ROM-hacking tool exists for *Tsubasa Chronicle Vol. 2* (NDS, Arika) or *Vol. 1*.
- Earlier *Captain Tsubasa Vol. 2* (NES) patches are unrelated.

## ROM Header (**verified** — direct header unpack + `ndspy`)
- Title: `TSUBASA-VOL2` | Game code: `ATUJ` | Developer code: `AR` (Arika) | Unit: `0` (NDS) | Revision: `0`
- Cart size: `0x4000000` (64 MiB, 67,108,864 bytes)
- Used ROM size (header `0x80`): `0x38564BF` (59,073,727 bytes)
- SHA-1: `6a91a8a374d7b7d52670ff9c253b7e7f91b61afd`
- ARM9: ROM `0x00004000`, RAM `0x02000000`, entry `0x02000800`, size `0x1839B8` (uncompressed; `comp_static_end = 0`), `arm9PostData = 12` bytes
- ARM7: ROM `0x0021B600`, RAM `0x02380000`, entry `0x02380000`, size `0x277E0`
- ARM9 overlay table: ROM `0x00187A00`, size `0x160` (11 overlays, `ov9_00`..`ov9_10`, all uncompressed)
- ARM7 overlay table: none (`0x0`, size `0`)
- FNT: ROM `0x00242E00`, size `0xE22D` | FAT: ROM `0x00251200`, size `0x7128` (3,621 file entries: 11 overlays `fid 0..10` + 3,610 named NitroFS files)

## NitroFS Layout (**verified** — full NitroFS tree walk)
3,610 named files across 4 directories:
- `bmp/` (3,606 files):
  - `.ancl` (1,553): uncompressed RGB555 palettes (`ANCL`)
  - `.ancg` (875): Arika-LZ-compressed 4bpp/8bpp 8x8 tile images (`ANCG`)
  - `.atex` (671; 2 empty): uncompressed 4bpp/8bpp linear textures (`ATEX`) — character portraits, card art, item/ingredient icons, battle effects
  - `.bin` (507): event/scenario script bytecode files (`OP.bin`, `EV_*.bin`, `CAFE_*.bin`, `B_*.bin`, `SHOP*.bin`, plus one non-ASCII filename `0xFE 0x23 .bin`); indexed by `arm9.bin` filename table at `0x020E3F78`
- `mbList/` (2 files): `icon.char` (512 B), `icon.plt` (32 B) — DS Download Play / multi-boot icon
- `sou/` (1 file): `sound_data.sdat` (10,665,344 B) — standard Nitro SDAT audio
- `SWF_DATA/` (1 file): `SWF_DATA.R00` (9,263,295 B) — 1,241 4-byte-aligned Arika-LZ-compressed animation frames (opening movie, battle/cut-in animations); indexed by `arm9.bin` table at `0x02093B7C`

## ARM9 Memory Map and Overlays (**verified** — module params `0x02000B4C`, literal scan)
- Module params (`2106C0DE` footer at `arm9+0xB68`, params at `0x02000B4C`):
  - `autoload_start = 0x021839A0`, `autoload_end = 0x021839B8` (2 entries: ITCM `0x01FF8000` len `0x320`, DTCM `0x027C0000` len `0x60`)
  - `bss_start = 0x02183620`, `bss_end = 0x023197E0`
  - `comp_static_end = 0x00000000` (ARM9 is **uncompressed**)
- ARM9 code section: `0x02000000..~0x02080000` (ARM mode)
- ARM9 rodata / embedded data: `0x02080000..0x02183620`:
  - `0x02084680..0x020847E0`: NitroSDK SJIS-to-Unicode table
  - `0x020855D0`: currently loaded overlay slot (1..11); `0x020855D4`: 11-entry `u32` overlay ID table `[0, 1, 10, 9, 8, 7, 6, 5, 4, 3, 2]`
  - `0x020859B0..0x0208D7B0`: 12x12 1bpp bitmap font (1,792 glyphs x 18 B = `0x7E00` B)
  - `0x0209013C..0x021835C8`: embedded 4bpp UI/label tile sheets, `ov9_00` pointer tables, `SWF_DATA.R00` offset table (`0x02093B7C`), `bmp/*.bin` filename table (`0x020E3F78`), dialogue pointer table (`0x020F7E04`, 9,980 `u32` pointers)
- All 11 ARM9 overlays load at **`0x023197E0`** (mutually exclusive data-only text overlays, `bss = 0`, all uncompressed):
  - `ov9_00` (`fid 0`): `0x0E440` bytes (`0x023197E0..0x02327C20`) — system, menus, cards, items, Mokona Fortune, gallery, credits
  - `ov9_01` (`fid 1`): `0x104A0` bytes (`0x023197E0..0x02329C80`) — dialogue `msg 0..1099`
  - `ov9_10` (`fid 10`): `0x0F400` bytes — dialogue `msg 1100..2199`
  - `ov9_09` (`fid 9`): `0x0F380` bytes — dialogue `msg 2200..3299`
  - `ov9_08` (`fid 8`): `0x0DB20` bytes — dialogue `msg 3300..4399`
  - `ov9_07` (`fid 7`): `0x101A0` bytes — dialogue `msg 4400..5499`
  - `ov9_06` (`fid 6`): `0x0CC00` bytes — dialogue `msg 5500..6599`
  - `ov9_05` (`fid 5`): `0x0EB80` bytes — dialogue `msg 6600..7699`
  - `ov9_04` (`fid 4`): `0x0E160` bytes — dialogue `msg 7700..8799`
  - `ov9_03` (`fid 3`): `0x0DD80` bytes — dialogue `msg 8800..9899`
  - `ov9_02` (`fid 2`): `0x00F60` bytes — dialogue `msg 9900..9979`

## Free Space (**verified**)
- **ROM cart free space:** `0x038564BF..0x04000000` = **8,035,137 bytes (~7.66 MiB)** of `0x00` padding inside the 64 MiB cart image (verified: every byte in the tail is `0x00`; all inter-file alignment gaps are also `0x00`). Expanding NitroFS files or overlays fits comfortably with zero cart expansion needed.
- **Main RAM free space for hooks / expanded overlays:**
  - The main arena start literal (`SDK_MAIN_ARENA_LO`) is at `0x02005814` = **`0x02329C80`** (immediately past the largest overlay `ov9_01`, which ends at `0x02329C80`).
  - Per `platform-nds.md`, resident hooks (e.g. VWF or debug warp code) should be added as a new autoload block at/above `0x02329C80` while raising the arena-lo literal at `0x02005814` (and if any text overlay grows past `0x104A0` bytes, raise `0x02005814` above the new max overlay end too). Verify RAM headroom with a write watch if raising substantially.

## Identity Rebuild (**verified** — Phase 3)
- `tools/ndsrom.py` repacks the dump byte-identically (`tools/identity_check.py` -> `identity: ok`, SHA-1 `6a91a8a374d7b7d52670ff9c253b7e7f91b61afd`). ndspy's own `rom.save()` differs because:
  - alignment padding between sections and files (and the cart tail) is `0x00` in the dump, while ndspy pads with `0xFF`;
  - two zero-length files (`battle_lose.atex` fid 309, `battle_win.atex` fid 311) sit at the next file's offset (`0x735A00`, `0x735E00`); ndspy drops them from `sortedFileIds` (shared offset) and appends them at the ROM end;
  - header `0x80` is the used ROM size `0x38564BF` (end of the last file), not an RSA-signature offset; `0x1000` is zero (no signature);
  - header CRC16 (`0x15E`) is computed after the logo CRC16 (`0x15C`).
- `build.py` loads the dump through `ndspy` (ARM9, overlays, FNT/FAT, all NitroFS files incl. `SWF_DATA.R00` and `bmp/*.ancg`) and repacks with `tools/ndsrom.py`; `tests/test_identity_build.py` asserts the rebuild is byte-identical.
