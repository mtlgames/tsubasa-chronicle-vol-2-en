# Save File Layout (`Tsubasa Chronicle Vol. 2`, NDS)

Verified from ARM9 disassembly (`0x0201D660` write checksum, `0x0201DB58` verify checksum, `0x0201DE54` CARD backup init, `0x020847F4` descriptor table, `0x02034B20` `SavePack`, `0x020321E0`/`0x02034250` `SaveLoad`) and cross-checked against a live DeSmuME-written `.dsv` (`work/saves/base.dsv`) and `bmp/mem.bin`.

## Container (`.dsv` / 64 Kbit EEPROM)
- Hardware backup type: `0x0D01` (`CARD_BACKUP_TYPE_EEPROM_64KBITS` = `0x2000` bytes / 8,192 bytes).
- DeSmuME `.dsv` size: `8,314` bytes = `0x2000` bytes raw EEPROM + `122`-byte DeSmuME savedata footer (`|<--Snip above here...|-DESMUME SAVE-|`).
- Save block location in raw EEPROM: offset **`0x0010..0x1E67`** (`0x1E58` bytes total = `0x1E38` payload + `0x20` footer).
- RAM buffer address: **`0x022D1950`** (pointed to by `0x022CFAF4`), shadow copy at `0x022CFAF8`.

## Checksum & Footer (`payload + 0x1E38..0x1E57`, EEPROM `0x1E48..0x1E67`)
| Payload Offset | EEPROM Offset | Size | Value / Meaning |
|---|---|---|---|
| `+0x1E38` | `0x1E48` | `u16` | Valid marker (`0x0001`) |
| `+0x1E40` | `0x1E50` | 16 B | ASCII magic `SAMPLE00 aff0.80` (copied from `0x02085714`) |
| `+0x1E50` | `0x1E60` | `u32` | Frame/RTC timestamp (`0x02019044`) |
| `+0x1E54` | `0x1E64` | `u16` | `sum = sum(payload[0x0000:0x1E38]) & 0xFFFF` |
| `+0x1E56` | `0x1E66` | `u16` | `negsum = (-sum) & 0xFFFF` (both must match and `sum \| negsum != 0`) |

## Payload Fields (`payload = eeprom[0x10 : 0x10 + 0x1E38]`)
| Payload Offset | Size | Live RAM VA | Meaning |
|---|---|---|---|
| `+0x0000` | 4 B | — | Save header magic ASCII `"1100"` (`31 31 30 30`) |
| `+0x0004` | `0x318` B | `0x023193B4` | Map node visited/cleared flags (`0xFF` = hidden/unvisited, `0..2` = state) |
| `+0x031C` | 1 B | `0x02318AF4` | Misc progress flag |
| `+0x031D` | 1 B | `0x0230EAB4` | Game clear flag (`0`/`1`; unlocks Gallery / Staff Roll / extras) |
| `+0x031E` | 2 B | `0x0230EAC0` | Current `(world, stage)` (0-indexed: `world 0..10`, `stage 0..4`) |
| `+0x0320` | `0x200` B | `0x0230EBE8` | Story event flags A (`0..511`, 1 byte each; any byte `== 1` marks save non-empty in `0x02033CBC`) |
| `+0x0520` | `0x100` B | `0x0230EAE8` | Story event flags B (`0..255`, 1 byte each) |
| `+0x0620` | `0x6C` B | `0x02318F24` | Cafe dish / recipe unlock flags |
| `+0x068C` | 1 B | `0x0215FCCC` | Cafe state byte |
| `+0x068D` | 1 B | `0x0230EAB8` | BGM volume/state byte |
| `+0x068E` | `s16` | `0x02318EFC` | Cafe counter |
| `+0x0780` | `u32` | `0x0230EAC8` | Misc state word |
| `+0x0784` | `u32` | `0x0230EADC` | Active BGM track ID |
| `+0x0788` | `u32` | `0x02318B38` | Battle counter / state |
| `+0x078C` | 12 B | `0x02101C30` | Character 0 (Syaoran) stats: `s16 level, s16 hp, s16 max_hp, s16[3]` |
| `+0x0798` | 12 B | `0x02101C18` | Character 1 (Kurogane) stats: `s16 level, s16 hp, s16 max_hp, s16[3]` |
| `+0x07A4` | 12 B | `0x02101C24` | Character 2 (Fai) stats: `s16 level, s16 hp, s16 max_hp, s16[3]` |
| `+0x07B0` | `0x12A` B | `0x02101C3C` | Money (`u32` at `+0x7B0`), item/ingredient counts (`+0x7B4..+0x7E7`), Gallery unlock flags (`+0x7E8..+0x8D9` -> `0x02101C74..0x02101D65`, `1` = unlocked) |
| `+0x08DC` | `0x80` B | `0x02317D64` | Active deck: 16 packed cards x 8 B (`u8 card_id, s8 attr, s16 atk, s16 def, u16 exp`) |
| `+0x095C` | `0x400` B | `0x02317EE4` | Owned stock cards: 128 packed cards x 8 B |
| `+0x0D5C` | `0x10A4` B | — | Quick/suspend save slot & saved task snapshot (`+0xE00..+0xE2B` Continue-screen preview fields) |
