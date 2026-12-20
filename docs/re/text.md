# Text Engine, Encoding, Pointers, and Control Codes

## Summary of All Text Regions (**verified**)
Every translatable string in the game falls into one of three buckets:
1. **Dialogue overlays (`ov9_01`..`ov9_10`)**: **9,980 strings** (`msg_id 0..9979`), 16-bit custom glyph IDs, multi-pair `0xFFFE` control codes, `0xFFFF` terminator.
2. **System / UI / Menu / Card / Item / Fortune / Credits overlay (`ov9_00`)**: **1,531 strings**, 16-bit custom glyph IDs, 2-halfword `0xFFFE <sub>` control codes, `0xFFFF` terminator.
3. **Shift-JIS strings in `arm9.bin`**: **2 identical live prompt strings** (`0x020A02E8` and `0x020A0308`: `このカードでトレードしますか？`, wireless card trade prompt) plus 1-char quotation marks (`0x020D656C`: `「`, `0x02101A98`/`0x02101AA4`/`0x02101AA8`: `」`), rendered by `0x02022834`.

### Non-Text / Do-Not-Translate Shift-JIS Strings (**verified**)
- **`0x020D7FA0..0x020D8A10`** (referenced by pointer table `0x020E1858`, 184 entries, e.g. `黒鋼`, `カイル`, `サクラ`, `男の子`, `モコナ`, `グロサム`, `町の仲間`):
  - **DO NOT TRANSLATE.** Disassembly of `0x0204D274..0x0204D2DC` proves the engine compares these strings with `strcmp` (`0x0204731C`) against `0x020E5920` to look up the speaker's portrait/nameplate index. They are never drawn to screen (`0x02022834` cannot even render kanji!).

---

## Character Encoding (**verified** for `0x0000..0x0178`; **verified** custom order for `0x0179..0x06FF`)
Strings in `ov9_00..ov9_10` are arrays of little-endian `s16` (`uint16`) values:
- `0x0000..0x06FF` (1,792 glyphs): direct index into the 12x12 1bpp font at `arm9` offset `0x0859B0` (`0x020859B0`).
- `0x0000..0x0178` (377 glyphs): **100% verified** from the Shift-JIS converter at `0x02022834`:

| Glyph ID Range | Shift-JIS Range | Delta (`gid = sjis + delta`) | Contents |
|---|---|---|---|
| `0x0000..0x003E` | `0x8140..0x817E` | `-0x8140` | Fullwidth space (`0x0000`), punctuation, brackets (`「`=`0x0035`, `」`=`0x0036`, `【`=`0x0039`, `】`=`0x003A`) |
| `0x003F..0x006B` | `0x8180..0x81AC` | `-0x8141` | Symbols (`＋`..`〓`) |
| `0x006C..0x0073` | `0x81B8..0x81BF` | `-0x814C` | Math/logic symbols |
| `0x0074..0x007A` | `0x81C8..0x81CE` | `-0x8154` | Symbols |
| `0x007B..0x0089` | `0x81DA..0x81E8` | `-0x815F` | Symbols |
| `0x008A..0x0091` | `0x81F0..0x81F7` | `-0x8166` | Symbols |
| `0x0092..0x009B` | `0x824F..0x8258` | `-0x81BD` | Fullwidth digits `０`..`９` |
| `0x009C..0x00B5` | `0x8260..0x8279` | `-0x81C4` | Fullwidth uppercase `Ａ`..`Ｚ` |
| `0x00B6..0x00CF` | `0x8281..0x829A` | `-0x81CB` | Fullwidth lowercase `ａ`..`ｚ` |
| `0x00D0..0x0122` | `0x829F..0x82F1` | `-0x81CF` | Hiragana `ぁ`..`ん` |
| `0x0123..0x0161` | `0x8340..0x837E` | `-0x821D` | Katakana `ァ`..`ミ` |
| `0x0162..0x0178` | `0x8380..0x8396` | `-0x821E` | Katakana `ム`..`ヶ` |

- **`0x0179..0x06FF` (1,415 kanji):** custom-ordered subset (NOT Shift-JIS order; e.g., `0x017D..0x0185` are `一二三四五六七八九`, `[01D8]=次`, `[03BB]=世`, `[03BC]=界`, `[019C]=出`, `[0280]=発` — verified in-game on `msg[1]` = `次の世界に出発だよ～！` in `work/qa/recon_story3/sheet.png`). No kanji-to-SJIS table exists in `arm9.bin`; Phase 4 built and cross-checked `tbl/jp.tbl` for all 1,415 kanji from rendered 12x12 glyph bitmaps + script context (all 1,792 glyph mappings are distinct; `tools/extract_check.py` verifies). Font/script quirk: glyph `0x0465` is the `園` bitmap and is used by the script as the yen symbol in `千園`/`園（えん）` lines, while `0x0554` is the `円` bitmap (used in `陣円舞`); the literal glyph text is preserved.
- **Special positive placeholders in `ov9_00`:** `0x1014` (192x), `0x1000` (1x), `0x2000` (1x). Renderer `0x020227D0` checks `if (code > 0x800) code = 8` (`0x0008` = `？`), so these are blank/unmapped placeholder codes. Preserve verbatim unless proven otherwise.

---

## Overlay Switching and Pointer Tables (**verified**)
All 11 overlays load at RAM `0x023197E0`. Overlay switcher `0x0201A378(slot)` takes a 1-indexed `slot` (`1..11`) and maps it through the `u32[11]` table at **`0x020855D4`**:
`slot_to_ov9 = [0, 1, 10, 9, 8, 7, 6, 5, 4, 3, 2]` (for `slot = 1..11`).

### 1. Dialogue Pointer Table (`0x020F7E04`, 9,980 pointers) (**verified**)
- Table in `arm9.bin` at `0x0F7E04..0x1019F4` (VA `0x020F7E04..0x021019F4`): 9,980 `u32` RAM pointers.
- Overlay loader `0x02055C28(msg_id)` computes `slot = (msg_id // 1100) + 2` (via magic multiply `0x77280773 >> 41`) and calls `0x0201A378(slot)`:

| `msg_id` range | `slot` | Overlay | Size | Unique ptrs | `0xFFFF` count |
|---|---|---|---|---|---|
| `0..1099` | 2 | `ov9_01` | `0x104A0` | 1,100 | 1,100 |
| `1100..2199` | 3 | `ov9_10` | `0x0F400` | 1,100 | 1,100 |
| `2200..3299` | 4 | `ov9_09` | `0x0F380` | 1,100 | 1,100 |
| `3300..4399` | 5 | `ov9_08` | `0x0DB20` | 1,100 | 1,100 |
| `4400..5499` | 6 | `ov9_07` | `0x101A0` | 1,100 | 1,100 |
| `5500..6599` | 7 | `ov9_06` | `0x0CC00` | 1,100 | 1,100 |
| `6600..7699` | 8 | `ov9_05` | `0x0EB80` | 1,100 | 1,100 |
| `7700..8799` | 9 | `ov9_04` | `0x0E160` | 1,100 | 1,100 |
| `8800..9899` | 10 | `ov9_03` | `0x0DD80` | 1,100 | 1,100 |
| `9900..9979` | 11 | `ov9_02` | `0x00F60` | 80 | 80 |

- Every single pointer (`0` bad out of 9,980) lands inside its assigned overlay at an even offset and matches `0xFFFF` count 1:1.

### 2. System/UI Overlay (`ov9_00`, `slot = 1`, 1,531 terminated spans; 1,532 pointer targets) (**verified**)
- Size `0x0E440` (`0x023197E0..0x02327C20`), `0xFFFF` count = **1,531**.
- Referenced by **1,526** `u32` pointers in `arm9.bin` data tables (`0x02080000..0x021839B8`, excluding `0x020F7E04..0x021019F4`) PLUS **160** `u32` literal-pool pointers in `arm9.bin` code (`0x02000000..0x02080000`, excluding `0x023197E0` base and `0x02329C80` arena-lo): 1,686 pointer refs (excluding the single base literal at arm9 offset `0xB5C`, value `0x023197E0`). Zero pointers outside `ov9_00`!
- The refs hit **1,532 unique pointer-target offsets**: 1,531 distinct `0xFFFF`-terminated spans plus one extra pointer (`0x02144400` -> `ov9_00+0x6B0E`) to a tail-shared suffix (`教えてくれるかもしれないよ！`) of `U6AB0` (`ov9_00+0x6AB0`). Both are extracted as separate script entries so the shared suffix can be translated independently; `tools/extract_check.py` allows only exact shared-suffix overlaps and requires every real pointer target and every `0xFFFF` to be covered (all gaps are `0x00` padding).
- Major `arm9.bin` data tables pointing into `ov9_00`:
  - `0x0209013C` (52 ptrs): card effects / abilities
  - `0x0209101C` (359 ptrs): card names / list
  - `0x020B43E0..0x020B49A4` (~120 ptrs, struct arrays): deck/card condition/status strings
  - `0x020CDB18` (5 ptrs): title/mode-select prompts (e.g. `画面をタッチしてね。`, `モードを選んでください。`)
  - `0x020D4888..0x020D6894` (~40 ptrs): shop/menu UI prompts
  - `0x020E16D8` (96 ptrs): character/term labels
  - `0x020E19D8` (99 ptrs): gallery / collection / completion reward messages
  - `0x02103290` (25 ptrs): battle quotes / victory lines
  - `0x02160E7C..0x02161C88` (~105 ptrs): cafe menu / recipe hints
  - `0x021627CC` (215 ptrs): cafe dishes & ingredient descriptions (`【材料】...`)
  - `0x0216CFD0` (99 ptrs): location / area / shop names
  - `0x02171F70` (160 ptrs): Mokona's Fortune (`モコナ占い`) readings
  - `0x021829F4` (117 ptrs): **Ending credits / staff roll** (`「ツバサクロニクル　Ｖｏｌ．２」`, `■原作`, `ＣＬＡＭＰ`, ...)
- **Pointer count note (phase 4):** `0xFFFF` count is **1,531**; aligned-u32 scan excluding the overlay base literal `0x023197E0` finds **1,532** unique pointer targets (1,526 data refs + 160 code literal refs = 1,686 refs): `U0020` (a single fullwidth-space string at ov9_00+0x20) and one tail-shared suffix pointer `U6B0E` (at arm9 offset `0x144400`, targeting the suffix of `U6AB0`); 1,531 distinct terminators result. Both overlapping entries are extracted in `script/ui.json`.
- **Relocation rule:** Because every pointer into `ov9_00` is a plain aligned 32-bit VA in `0x023197E0..0x02327C1E` (both in data tables and in code literal pools), Phase 4/7 must update **both** data-table pointers and the 160 code literal-pool pointers whenever `ov9_00` strings move. Also update the overlapping `U6B0E` pointer slot.

### 3. UI messages built from fragments (**verified** from disassembly, phase 6 review; in-game check in phase 8)

Arm9 data refs in `0x020F7xxx..0x02101xxx` are mostly one big all-strings index; a string's real uses are its
code literal-pool refs and small tables next to code. Findings that bind the English (fixed in `ui.json`):
- **Draw call `0x020477D8` / `0x02047778` / `0x02047718` -> core `0x020475CC`**: `r0` string, `r2`,`r3` = x,y px, `[sp+8]` = cell count (`r4`). **Verified in phase 7**: `0x020475CC` clears/uploads/displays exactly `r4` cells (clipping anything past `r4` and overflowing into subsequent tile slots). `tools/final_build.py` patches all 53 card-ability table cell counts (`0x020B43DC..0x020B49A8`, fitting existing VRAM slots `0..11`/`12..25`/`26+`), all 15 clipped literal draw call sites (incl. duplicate `0x0204F674`), the Clover Cafe menu buttons (`0x02077750`, `0x02077810`, `0x02077818`), the 359-entry card/gallery name table callers (`0x02041CF8`, `0x02040934`/`0x0204094C`, `0x02044040`/`0x0204517C`, `0x02041448`/`0x02041450`, `0x020412C8`/`0x02041A28`), and the Save/Continue world/area/status fields (`0x0203E008`..`0x0203E154`). All 159 draw call sites are checked automatically by `tests/test_final_build.py`.
- **Battle result `0x02064A00`** (table `0x02103290`, index x4): `memcpy` (`0x02006730`, byte count) of JP-sized
  lengths: `U09A4` prefix (0x80 B, number at cell 3) + number + `U04D4` (6 B = 2 cells) / `U1C58` (14 B = 6 cells);
  `U101C` (number at cell 4) + `U2688` (18 B); `U09B4` (number at cell 3) + `U2168` (16 B); card name + `U1034`, then
  `U33AC` or `U2178`. English prefixes are exactly 3/4 cells; suffixes fit their byte caps.
- **Numbers are drawn as glyph `0x92 + digit`** (`0x020650A8`, also shop `0x02054CC0`): **fixed in phase 7** (`tools/final_build.py` preserves `RESERVED_GLYPHS = {0x00, 0x08, 0x35, 0x36} | 0x92..0x9B` verbatim from the original font table).
- **Wireless notices `0x0202D3C4`, `0x0202DC20`**: name, then `U0EE4` at name+0 cells, then the activity at name+4 cells,
  then `U246C` / `U2DAC`: `U0EE4` holds at most 4 cells.
- **Card change `0x0204F030` / `0x0204F1B8`**: template `U3BC4` / `U3E34` at x=16 with `U076C` drawn at cell 2
  (3 cells) and `U0D4C` at cell 6 (4 cells).
- **New-game warning `0x0203E21C`**: `U3DEC` / `U2268` + `U2700` (cell 7) / `U3C84` / `U2AAC` / `U22A0` + `U228C`
  (cell 8). **Save prompt** (`0x02045F98`, `0x0204DF5C`, `0x0207F9A0`): `U3A64` / `U1460`. **Mokona hand-over**
  `0x0204F968`: `U1F38` / `U075C` (3 cells) + `U1394` (x=52). **Shop coins** `0x02054C38`: `U0D40` (4 cells),
  number at x=96, `U0224`, then `U1F28` on the next line. Battle goal `0x020678B0`: `U2188` / `U1C68`.
- `U2714` has no code ref (only string lists): likely unused.

---

## Control Codes (**verified** from disassembly; tokenized in script/ by `tools/extract.py`)
**Critical distinction:** There are **TWO** `0xFFFE` encodings depending on whether the string is in `ov9_01..ov9_10` (dialogue) or `ov9_00` (UI/system).
In `script/*.json`, dialogue controls are `[name:digits]` tokens (e.g. `[nl]`, `[color:1]`, `[wait:02]`, `[call:00102]`; each argument is one decimal digit 0..9), UI controls are `[u0]`/`[u1]`/`[u2]`/`[u3]`/`[u5]`, and the three special placeholder codes are `[ph1000]`/`[ph1014]`/`[ph2000]`.

### A. Dialogue Control Codes (`ov9_01..ov9_10`, tokenizer `0x020532F4`)
- `0xFFFF` (`-1`): end of string (token `0x15`).
- `0xFFFE` (`-2`): control sequence encoded as `(0xFFFE, group), (0xFFFE, sub), [(0xFFFE, arg0), ...]`, where every `arg` is a single decimal digit `0..9` (multi-digit parameters are combined as `d0*10 + d1` or `d0*100 + d1*10 + d2` in `0x02053B7C..0x02054F78`).
- Argument count table at `arm9` **`0x020E12A8`** (`s16[3][10]`):

| Group | Sub | Token | `argc` | Effect (verified from `0x020536A0` switch) |
|---|---|---|---|---|
| 0 | 1 | `0x01` | 2 (`d0,d1`) | Auto-advance flag/timer `[r4,#0x3A] = d0*10 + d1` |
| 0 | 2 | `0x02` | 1 (`c`) | Text color index `[r4,#0x24] = c` (`0`=white/default, `1`=red/pink, `3`=char name, `6`=place, etc.) |
| 0 | 3 | `0x03` | 2 (`d0,d1`) | Speed/portrait param `*[r4,#8] = d0*10 + d1` |
| 0 | 4 | `0x04` | 2 (`d0,d1`) | Wait frames `[r4,#0x23] = d0*10 + d1` (enters wait state 3) |
| 0 | 5 | `0x05` | 2 (`d0,d1`) | Toggle text effect bit 0 (`[r4,#0x25] ^= 1`, param `d0*10+d1`) |
| 0 | 6 | `0x06` | 3 (`d0,d1,d2`) | Toggle text effect bit 1 (`[r4,#0x25] ^= 2`, param `d0*100+d1*10+d2`) |
| 0 | 7 | `0x07` | 0 | Toggle text effect bit 2 (`[r4,#0x25] ^= 4`) |
| 0 | 8 | `0x08` | 0 | Toggle text effect bit 3 (`[r4,#0x25] ^= 8`, shake/emphasis) |
| 0 | 9 | `0x09` | 0 | Toggle text effect bit 4 (`[r4,#0x25] ^= 0x10`, wave/bounce) |
| 1 | 0 | `0x0A` | 0 | Clear / wait-for-input |
| 1 | 6 | `0x0B` | 0 | Dialogue state flag (case 11, `0x02053DB0`) |
| 1 | 7 | `0x0C` | 0 | Dialogue state flag (case 12, `0x02053E18`) |
| 1 | 8 | `0x0D` | 0 | Dialogue state flag (case 13, `0x02053E48`) |
| 1 | 9 | `0x0E` | 2 (`d0,d1`) | State/event arg (case 14) |
| 2 | 0 | `0x0F` | 0 | **Newline** (`x = 0x10`, `y += 0x10`). Two back-to-back `{C2_0}{C2_0}` trigger a **page break / wait** (`0x02053EA0`) |
| 2 | 1 | `0x10` | 5 (`a0..2, b0..1`) | Switch to `ov9_00`, insert dynamic card/item string `id = a0*100+a1*10+a2`, param `b0*10+b1` |
| 2 | 2 | `0x11` | 5 (`a0..1, b0..2`) | Insert dynamic variable/value (`a0*10+a1`, `b0*100+b1*10+b2`) |
| 2 | 3 | `0x12` | 0 | Dynamic table lookup from `0x020E1B64` |
| 2 | 4 | `0x13` | 3 (`d0,d1,d2`) | Switch to `ov9_00`, insert string `id = d0*100+d1*10+d2` |
| 2 | 5 | `0x14` | 3 (`d0,d1,d2`) | Set `[r4,#0x3C] = d0*100+d1*10+d2` (auto-close / SFX / anim trigger) |

### B. Non-Dialogue (`ov9_00`) Control Codes (tokenizers `0x0207C628`, `0x02076AC8`, `0x0205058C`)
- `0xFFFF` (`-1`): end of string.
- `0xFFFE <subcode>` (**2 halfwords total**, NOT paired!):
  - Only 5 subcodes exist across all of `ov9_00`: `0x0000` (383x, newline in item/cafe descriptions), `0x0001` (147x), `0x0002` (1,027x, newline in Mokona Fortune / collection notices; `FFFE 0002 FFFE 0002` = page break), `0x0003` (17x), `0x0005` (65x).
- Single-line UI strings drawn directly via `0x020227D0` stop at any negative halfword (`< 0`).
