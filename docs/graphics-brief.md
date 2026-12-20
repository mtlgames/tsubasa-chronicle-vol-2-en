# Graphics brief - Tsubasa Chronicle Vol. 2 (NDS)

You redraw Japanese text drawn as graphics (banners, buttons, plates, menu sheets, title/menu art) in English
for a fan patch. Work only on the groups named in your dispatch, one at a time in the order given, each finished
before the next. Do all drawing yourself; do not dispatch subagents. Never run the build or an emulator, never
commit, never edit `glossary.md`, `tools/gfx.py` or another group's files.

## Read first
1. `work/gfx/<group>.txt` - your rows: source path or arm9 VA/size, tile grid width if known, Japanese text /
   meaning, English to draw, notes.
2. `glossary.md` and `docs/style-reference.md` - names exactly as in the glossary.
3. `tools/gfx.py --help` and `python -X utf8 tools/gfx.py --help` subcommands. It renders/imports:
   - `python -X utf8 tools/gfx.py render-ancg bmp/NAME.ancg OUT.png --tiles-w N --scale S`
   - `python -X utf8 tools/gfx.py import-ancg bmp/NAME.ancg EN.png OUT.ancg --tiles-w N`
   - `python -X utf8 tools/gfx.py render-arm9 0xVA OUT.png --size 0xSIZE --tiles-w N --scale S`
   - `python -X utf8 tools/gfx.py import-arm9 0xVA EN.png OUT.bin --size 0xSIZE --tiles-w N`
   It also exposes `draw_text(im, x, y, text, color, scale, shadow)` (5x11 Shinonome ASCII glyphs from
   `tools/engfont.py`) and `ARM9_PALETTE` (palette index i = (i*17,i*17,i*17)); use the original pixel indices
   around the text for your ink/shadow colours (do not invent new palette indices on an arm9 sheet, and only use
   colours already in the companion `.ancl` palette on an ANCG).
4. Never use system fonts: draw only with `tools/gfx.py`'s pixel glyphs or your own pixel art. Full words; shorten
   wording before abbreviating; keep text inside the original label's clear area.

## Tile layout
- `render-ancg`/`render-arm9` take `--tiles-w N` = number of 8-px tiles per image row. ANCG 256-px BG sheets use
  32 (or 16 for 1D sprite strips); arm9 4bpp button blocks are typically 8 tiles wide (64 px) or 16 (128 px). Try
  widths that divide the tile count until the rendered image reads as the original sprite; write the chosen
  `--tiles-w` in your TSV row.
- `render-ancg` shows the true `.ancl` palette; `render-arm9` shows palette indices as grey levels. To redraw an
  arm9 button: erase the Japanese glyph pixels by copying the surrounding fill/ornament pixels or a smooth
  background patch from the same button, then draw English centred in the same area with the original ink and
  shadow indices.

## You may write only
- `gfx/<group>.tsv` - one row per redrawn asset: `kind<TAB>key<TAB>file<TAB>tiles_w<TAB>note`, where kind is
  `ancg` (key = original NitroFS path, e.g. `bmp/sys_modeselect0.ancg`) or `arm9` (key = original VA hex, e.g.
  `0x02096700`; put size in the note), and file is the path of your imported output under `gfx/out/<group>/`.
  For duplicate arm9 VAs, write one row per VA pointing at the same output file.
- `gfx/out/<group>/` - native-size PNGs (optional) and imported output files (`.ancg` / `.bin`) made by
  `tools/gfx.py import-*`.
- `tools/gfx_<group>.py` if you need custom drawing.

## Check every image, offline
- `python -X utf8 "$SKILL/scripts/sheet.py" EN.png --compare JP.png --zoom 3 --out <scratch>.png` and read it:
  every letter readable, nothing left of the Japanese. (`python tools/skill.py` prints `$SKILL`.)
- `python -X utf8 "$SKILL/scripts/rectcover.py" JP.png x,y,w,h.. --new EN.png` exits 0 when your rects cover the
  original Japanese and no pixel changed outside them (use it on the native PNGs).
- For arm9 blocks, after import re-render the `.bin` or confirm `render-arm9` of the imported bytes matches EN.
- Keep a 1-px margin from clear-area edges.

## Report (your final message)
Per group: rows done (kind, key, file, tiles_w), rows not done and why, new terms (`JP<TAB>EN`), shared-code
changes you need.
