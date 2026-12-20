# Reverse-engineering notes

One file per subsystem (overview/memory map, compression/archives, text engine/pointers, font, graphics survey). Every
finding is marked **verified** (with how it was proven) or **guess** (with why).

Addresses are for the dump in `rom.sha1` (`Tsubasa Chronicle Vol. 2 (Japan).nds`, SHA-1
`6a91a8a374d7b7d52670ff9c253b7e7f91b61afd`).

| File | Covers | State |
|---|---|---|
| [overview.md](overview.md) | Prior work, ROM header, NitroFS tree, ARM9/overlay memory map, free space, ndspy rebuild diff | verified |
| [compression.md](compression.md) | Arika LZ (`0x02021170`), `ANCG`/`ANCL`/`ATEX` formats, `SWF_DATA.R00` archive | verified |
| [text.md](text.md) | 16-bit glyph encoding, overlay text pools (`ov9_00..10`), pointer tables, control codes, Shift-JIS & do-not-translate keys | verified (kanji table `0x0179..0x06FF` to be built in phase 4) |
| [font.md](font.md) | 12x12 1bpp font (`0x020859B0`), 4bpp drop-shadow blitter (`0x02022E90`), dialogue/UI rendering & Phase 5 VWF notes | verified |
| [graphics.md](graphics.md) | Phase 1 graphics-text survey: NitroFS `.ancg`, embedded `arm9.bin` 4bpp sheets & duplicates, `SWF_DATA.R00`, unused debug assets | verified (static sweep + cold-boot tour; mid-game screens to be warp-verified in phase 2/8) |
