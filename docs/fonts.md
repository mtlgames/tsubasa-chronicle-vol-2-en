# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `tools/engfont.py` embedded 5x11 ASCII bitmap data (rows 1..11 of Shinonome K12 ASCII glyphs) | Shinonome Font 0.9.11, The Electronic Font Open Laboratory, http://openlab.ring.gr.jp/efont/ | Public Domain (`fonts/shinonome-LICENSE.txt`, UTF-8 copy of the archive's EUC-JP LICENSE) | yes | English 12-px digraph glyph cells (two 5-px letters per 12x12 cell) for dialogue/UI text; letters of the redrawn graphics (`tools/gfx_g_*.py`, bold, x1/x2) | ASCII cropped to 5x11 ink, packed into 12x12 1bpp cells as 2 chars per cell; see `tools/engfont.py` |
