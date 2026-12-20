# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon (phase 0 setup done 2026-12-20). Last build: build.py copies the dump unchanged.
- **Done:** Step 0: template wired (`setup_repo.py`), pre-commit hook (`tools/check.py`), `rom.sha1`, DeSmuME QA fork qa-5 + armips + xdelta3 in `tools/`, selfcheck ok (touch `t128,96` needed, Start does nothing on the title), smoke route `tools/routes/boot.txt`, guard canary blocked in-session, owner's answers in `docs/decisions.md` D1-D8. Phase 0 check is `tools/setup_check.py` (build + doctor --guard --smoke, no `$(...)`: the harness shell doesn't expand it).
- **Next:** Phase 1 recon: NitroFS file list, text files/encoding, pointer format, compression, font (NFTR?), graphics-text survey into `docs/re/`. Phase 3 note: `tools/ndsrom.py` on the dump is not byte-identical (3641 x 4 KiB blocks differ, first at 0x0) — investigate there.
- **Open bugs:** none.
- **Waiting on the user:** GUI keyboard input in `tools/desmume/` not hand-checked (unattended run); Lua-driven input verified by selfcheck.
