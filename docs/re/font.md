# Font and Text Rendering Engine

## Main Bitmap Font (`0x020859B0..0x0208D7B0`) (**verified**)
Proven by disassembling `0x02022E90..0x02023180`, rendering sample glyphs from `arm9.bin`, and matching `msg[1]` (`次の世界に出発だよ～！`) on-screen in DeSmuME (`work/qa/recon_story3/sheet.png`).

- **Location:** `arm9.bin` offset `0x0859B0..0x08D7B0` (VA `0x020859B0..0x0208D7B0`).
- **Size:** `0x7E00` bytes (32,256 bytes) = **1,792 glyphs** (`0x0000..0x06FF`), immediately followed by non-font data (`0x08D7B0`) and `MEPATI_BMP_END` (`0x08D7C8`).
- **Per-glyph format:** **18 bytes (`0x12`)** = **12 x 12 pixels, 1 bpp**, packed LSB-first across 144 bits (12 bits per row, 1.5 bytes per row, 12 rows).

## Glyph Blitter (`0x02022E90`) (**verified**)
Signature: `draw_glyph(int tile_idx, int glyph_id, int color_idx)`
- Clears `0x80` bytes (4 tiles = one 16x16 4bpp OBJ tile block) in RAM tile buffer **`0x022D8204 + (tile_idx << 5)`**.
- Reads `18` bytes from `0x020859B0 + glyph_id * 18`.
- Maps `(x, y)` inside the 16x16 4bpp 2x2 tile block via the 128-byte offset lookup table at **`0x02084C94`**.
- Calls `0x02023068` to draw a **1-pixel drop shadow** (`color_idx + 1`) and `0x0202313C` to draw the glyph foreground (`color_idx`).
- Note: `0x020227D0` (16-bit glyph string renderer) and `0x02022834` (Shift-JIS string renderer) both call `0x02022E90` advancing `tile_idx += 4` (fixed 16x16 tile cell per character).

## String Rendering Paths (**verified**)
1. **Dialogue box (`0x02053570` / `0x02053744`)**:
   - Renders each glyph into 4 tiles (`tile_idx += 4`) via `0x02022E90`, uploads those 4 tiles to OBJ VRAM via `0x02023364`, and assigns an **individual 16x16 OAM sprite** (`0x02018638`, `0x02023404(oam, 1, 12)`) at `(x=[r4,#0x1C], y=[r4,#0x1E])`.
   - Initial box origin: `x = 0x10` (16 px), `y = 0x9A` (154 px); newline `{C2_0}` resets `x = 0x10`, `y += 0x10` (16 px line spacing).
   - Fixed horizontal advance per glyph: `12 px` (`0x0C`) -> ~18-19 Japanese characters per line across the 256 px screen (3 lines max per page).
   - Because each character is its own OAM sprite, there is a hard OAM sprite cap per page (~55-60 glyphs in a 3-line dialogue page!).
2. **UI / Menu / Card / List / Credits strings (`0x020475CC` via wrappers `0x02047718`, `0x02047778`, `0x020477D8`, plus direct `0x020227D0` callers)**:
   - Draws a contiguous run of glyphs into `0x022D8204 + (tile_slot << 7)` (`4` tiles per glyph), sets OAM/OBJ strip width via `0x02023404(obj, n_chars, 0x0C)`, and uploads to Main (`0x02023364`) or Sub (`0x020233B4`) VRAM.
   - Centering (`align == 1`, `0x0204761C`) and right-alignment (`align == 2`, `0x02047644`) both compute pixel width as `n_chars * 12` (`mov r0, #0xc; smulbb`).
   - Centered dialogue / popup line renderer `0x0204D784` (`0x0204D810`) likewise computes `x = 0x80 - (n_chars * 12) / 2`.

## Other Font Assets (**verified**)
- `bmp/bg_font.ancg`, `bmp/bg_font_02.ancg`, `bmp/bg_font_02_16.ancg`: 8x8 ASCII debug/system BG bitmap fonts.
- `bmp/font_number0*.ancg`, `bmp/font_btlstatus0_num.ancg`, `bmp/number.ancg`, `bmp/number_doko.ancg`: numeric digit sprite sheets (no Japanese text).

## Phase 5 English Digraph Font (implemented in `tools/engfont.py`, marker build `tools/marker_build.py`)

- Keep the existing 12x12 1bpp font table at `arm9+0x0859B0` (1,792 cells) and the 12-px glyph advance/OAM logic unchanged: replace the font cells with 244–N digraph cells mapping an ordered pair of printable ASCII chars to one 16-bit glyph id. Each 6-px half-cell holds a 5x11 Shinonome ASCII glyph (left at x=0..4, right at x=6..10; the blitter's shadow fits in the unused columns/row).
- `tools/engfont.py` assigns distinct ids 0..N-1 to all 2-char cells used by the English text (odd text runs pad their last cell with a space) and emits the full `0x7E00`-byte font table. `tools/marker_build.py` rebuilt dialogue + UI overlays with `<id> Quick brown` markers, kept original control tokens, updated all 1,686 UI pointer refs and the 9,980 dialogue pointer table entries, and boots in DeSmuME (`--smoke`, `SCENE='mode_select'` shot shows `[U357C] Quick brown`; `docs/boxes_shots/ui.png`). Marker build does not use the 2 Shift-JIS wireless prompt slots (font cells for their kana ids are blank in marker build).
- Measured boxes: dialogue auto-wraps at 17 JP glyph cells/line = 34 half-cells (`boxes.py` units; 2 lines/page); UI text standard line 19 glyph cells = 38 half-cells; wireless prompt slot 15 fullwidth chars = 30 half-cells. `docs/boxes.tsv` + `build/text.tsv` pass `tools/skill.py` skill `boxes.py` (`tools/phase5_check.py` exits 0).
- Phase 7 plan: encode English `en` fields with the same pair codec into each overlay (control tokens via `tools/extract.py` token bytes; placeholders render as `?`), replace the font table, update all pointer refs, and handle the 2 Shift-JIS wireless prompts (their raw slot is 15 fullwidth chars per address; patch or reserve glyph ids so the converter draws the English translation).

## Phase 5 Engine Spike Implications (Design Note)
- **Why plain 12 px fullwidth English won't fit:** At 12 px per glyph, a dialogue line holds only ~18 characters, and OAM sprite count limits a 3-line dialogue page to ~54-60 characters.
- **Two strong English font options for Phase 5:**
  1. **Digraphs (2 x 6 px letters per 12x12 glyph cell):** Zero OAM overhead, zero VRAM tile budget increase, works automatically across *every* caller (`0x02053750` dialogue, `0x020475CC` UI, `0x0204D7B8` centered text, `0x020227D0` lists/credits) without breaking OAM limits or 4-tile-per-char assumptions! Since 1,415 kanji slots (`0x0179..0x06FF`) become free once Japanese is replaced (plus `0x00D0..0x0178` kana = 1,584 free slots, AND the table can even be expanded in RAM/autoload past `0x0700` by raising `cmp r4, #0x800` at `0x020227F8`!), every English pair fits trivially with 5 px max letter + 1 px shadow = 6 px half-cell (per `pipeline.md` §Marker).
  2. **True VWF into a continuous tile strip** (or 2-glyphs-per-OAM-cell VWF) if we want proportional spacing — note that dialogue currently allocates 1 OAM sprite per glyph (`0x02053798`), so true VWF for dialogue would need to pack multiple variable-width characters into each 16x16 OAM sprite (still keeping the OAM sprite count <= original!).
- Phase 5 will benchmark and verify the cleanest option in-game before the width gate.
