# Skill gotchas

One line each, naming the reference file it belongs in.

- `references/platform-nds.md` / `scripts/ndsrom.py`: a retail NDS dump may use `0x00` (not `0xFF`) for all alignment padding and the unused cart tail, and may have zero-length NitroFS files sharing the next file's offset; ndspy's `save()` pads with `0xFF` and hoists zero-length files to the ROM end, and its header CRC must be computed after writing the logo CRC. Preserve the dump's padding fill and original FAT order in the project's `tools/ndsrom.py`.
- `references/emulator-qa.md` §DeSmuME: `memory.setregister("arm9.r15", ...)` inside `L.on_exec` does not rewind the fetched PC in DeSmuME; for a fast full-JIT UI string viewer, overwrite the routine's RAM literal-pool string pointer and re-trigger its draw state from `L.on_frame`.
- `references/platform-nds.md`: raising fixed per-row cell caps on NDS menus can push Sub-engine OAM (`0x07000400`, 128 entries) past 128 sprites, clipping labels or wrapping sprites onto the top screen (`0x07000000`); compute actual visible cell count inside the UI draw core so both centering and OAM allocation match the English string length.
- release.py (assets): a stale `work/qa/*_old/manifest.tsv` is globbed by the tour gate; rename it `.retired`. `jp_left`/`boxes` steps take one command: use `python -c` wrappers. (pipeline.md §Release)
- qa_gate story: `batches.py chapters` + `init` in release rehash chapters; write story verdicts after the last text edit or they go stale. (translation.md)
