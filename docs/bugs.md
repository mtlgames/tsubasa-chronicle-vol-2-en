# Bugs

Agent playtest of release candidate rc1 (sha1 `7cda1039...`), 3 playtesters, saves `work/saves/pt_w0..pt_w10.dsv`.
Coverage was partial: every chapter reached its opening scene; chapters 1, 2, 8 got menus, card battle, shop, credits.
Shots and sessions are under `work/playtest/` (gitignored).

- [x] (fixed in rc2) Bottom-left map location label lost its tail once dialogue text started ("Chunyan's", "Main Stree",
  "Nanpa Brid", "Okonomiyak", "Kyle's Man"): dialogue text tiles from OBJ slot ~0x3F overwrote the 9-cell area name at
  0x3A..0x42. World name slot 0x32 -> 0x2A, area slot -> 0x32 (`tools/final_build.py` group 12; test updated).
  Re-checked from the same route on the fixed build: "Chunyan's House" intact.
- [x] (ruled, cosmetic) A stray space before `?` after a colour code, or a leading space on a wrapped line ("beat the
  I-1 Oni ?", "Me ?"): the digraph font pads odd-length plain runs, so a colour boundary can show one blank half-cell.
  Source text is clean (`script/dialogue_06.json`). Fixing needs engine work on the pair packer; not release-blocking.
- [x] (ruled, game's own) Background art "すぐやる課" sign and shop-street signs, title logo: baked scene art, not in the
  survey's text list; the logo is kept per D9. Sign art in scenes was not redrawn.
- [x] (ruled, game's own) Items description panel holds the previous item's text while paging; missing final punctuation
  before auto-advance pages follows the JP.
- [x] (ruled, cosmetic) DO-IT-NOW SECTION speaker plate is two small lines; legible.
