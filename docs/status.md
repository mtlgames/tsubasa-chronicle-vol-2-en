# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool (phase 1 research and recon done 2026-12-20). Last build: `build.py` copies the dump unchanged.
- **Done:**
  - Step 0: template wired (`setup_repo.py`), pre-commit hook (`tools/check.py`), `rom.sha1`, DeSmuME QA fork qa-5 + armips + xdelta3 in `tools/`, selfcheck ok (touch `t128,96` needed), smoke route `tools/routes/boot.txt`, owner's answers in `docs/decisions.md` D1-D8.
  - Phase 1 (Research and recon): full RE documented in `docs/re/` (`overview.md`, `compression.md`, `text.md`, `font.md`, `graphics.md`, `README.md`):
    - No prior patch exists; 64 MiB ROM (`ATUJ`, Arika), ~7.66 MiB cart free space (`0x38564BF..0x4000000`), uncompressed ARM9 (`0x1839B8` B), main arena lo `0x02329C80` (`0x02005814`), 11 uncompressed text overlays `ov9_00..10` all loading at `0x023197E0` via `0x0201A378` / `0x020855D4`.
    - Arika sliding-window LZ decompressor (`0x02021170`) verified on 875/875 `bmp/*.ancg` and 1,241/1,241 `SWF_DATA.R00` chunks (`0x02093B7C` offset table).
    - Text engine verified: 12x12 1bpp font at `0x020859B0..0x0208D7B0` (1,792 glyphs x 18 B), blitter `0x02022E90`, 9,980 dialogue strings in `ov9_01..10` via `0x020F7E04` (`0x020532F4` multi-pair `0xFFFE` control codes, arg counts `0x020E12A8`), 1,531 UI/menu/card/fortune/credits strings in `ov9_00` (`0xFFFE <sub>` 2-halfword codes; 1,526 data ptrs + 160 code literal ptrs), 2 live Shift-JIS wireless prompts (`0x020A02E8`/`0x020A0308`), and 184 do-not-translate internal Shift-JIS speaker keys (`0x020D7FA0..0x020D8600`, `strcmp`'d at `0x0204D274`).
    - Graphics-text survey complete across all 875 `.ancg`, 669 `.atex` (0 text), `SWF_DATA.R00` opening logo, and all 72 embedded 4bpp blocks in `arm9.bin` (including 4x identical copies of the 24 KB nameplate/label sheets and 3x copies of buttons); unused leftover debug screens (`menubg`, `config`, `soundtest`, `calc`) cataloged.
- **Next:** Phase 2 (Debug tool): build `tools/debug/warp.lua` + `tools/debug/scenes.tsv` + string viewer (loading any `msg_id` `0..9979` or `ov9_00` string in the game's own box) + save editor / `--sav-cases`, and pass `scene_states.py regen`. Note `bmp/*.bin` scenario scripts (`0x020E3F78`) and event/mode dispatchers (`0x0205A0E8`, `0x02053570`) are already located for warping. Phase 3 note: `ndspy` diff is just `+0x141` B NitroFS alignment shift (`0x38564BF` vs `0x3856600`).
- **Open bugs:** none.
- **Waiting on the user:** GUI keyboard input in `tools/desmume/` not hand-checked (unattended run); Lua-driven input verified by selfcheck.
