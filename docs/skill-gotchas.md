# Skill gotchas

One line each, naming the reference file it belongs in.

- `references/platform-nds.md` / `scripts/ndsrom.py`: a retail NDS dump may use `0x00` (not `0xFF`) for all alignment padding and the unused cart tail, and may have zero-length NitroFS files sharing the next file's offset; ndspy's `save()` pads with `0xFF` and hoists zero-length files to the ROM end, and its header CRC must be computed after writing the logo CRC. Preserve the dump's padding fill and original FAT order in the project's `tools/ndsrom.py`.
