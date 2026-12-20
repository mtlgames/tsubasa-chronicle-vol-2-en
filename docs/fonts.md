# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| <fonts/vwf_8px.png> | <drawn for this project> | <MIT, same as repo> | yes | <dialogue VWF> | <-> |
| <fonts/Title.ttf> | <url, v1.2> | <OFL 1.1> | <yes, as rendered glyphs> | <typeset.py title cards> | <-> |
| `tools/engfont.py` embedded ASCII 5x11 data (Shinonome K12 subset) | Shinonome Font 0.9.11, The Electronic Font Open Laboratory (`work/fonts/shinonome-0.9.11/LICENSE`: Public Domain) | Public Domain | yes | English digraph 12x12 font: two 5x11 ASCII chars per glyph cell | ASCII rows 1..11 cropped to 5 bits, two cells packed per 12px glyph; 0x7E00-byte table replaces arm9 font |
| `tools/engfont.py` embedded 5x11 ASCII bitmap data (from `fonts/ascii5x11.txt`, rows 1..11 of Shinonome K12 ASCII glyphs) | Shinonome Font 0.9.11 (The Electronic Font Open Laboratory, http://openlab.ring.gr.jp/efont/), `work/fonts/shinonome-0.9.11/LICENSE` | Public Domain (see LICENSE) | yes | English 12-px digraph glyph cells (two 5-px letters per 12x12 cell) for dialogue/UI text | Cropped ASCII to 5x11 ink, packed into 12x12 1bpp cells as 2 chars per cell; see `tools/engfont.py` |
