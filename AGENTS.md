# Tsubasa Chronicle Vol. 2 (NDS) English translation

Skill: translate-retro-game (Claude Code: plugin, enabled in .claude/settings.json; other agents: `~/.claude/plugins/marketplaces/retro-translation/skills/translate-retro-game/SKILL.md`; its directory is printed by `python tools/skill.py`). Read it before ROM, text or QA work.

One-time per clone: `git config core.hooksPath tools/hooks` (pre-commit runs the check).

## Commands (run from repo root)
- Build:    `python -X utf8 build.py`        -> build/tsubasa2_en.nds (checks the dump against `rom.sha1` first)
- Check:    `python -X utf8 tools/check.py`  (tests + lint; the pre-commit hook runs this)
- Smoke:    `python -X utf8 "$(python tools/skill.py)/scripts/emu.py" build/tsubasa2_en.nds --out work/qa/smoke --route tools/routes/boot.txt --smoke`
- Warp:     `python -X utf8 "$(python tools/skill.py)/scripts/emu.py" build/tsubasa2_en.nds --out work/qa/warp --script tools/debug/warp.lua --var "SCENE='<name>'" --frames 1200 --sheet` (scenes: `tools/debug/scenes.tsv`; never ask the user to play to a scene)
- Regen:    `python -X utf8 tools/debug/phase2_check.py` (regenerates all 48 scene states + 3 edited saves via `scene_states.py regen` and checks `tools/debug/msgview.lua`)
- Save/Msg: `python -X utf8 tools/debug/save.py work/saves/base.dsv -o work/saves/<out>.dsv --stress` | string viewer: `--script tools/debug/msgview.lua --var "MSG_FROM=0" --var "MSG_TO=99"`
- Release:  `python -X utf8 tools/release.py --version X.Y` (xdelta patch + verify; never publish without the user)
- Clean:    `python -X utf8 tools/clean.py` (published projects: lists rebuildable/downloadable files; `--yes` deletes)

## Paths
- Original ROM: `rom/Tsubasa Chronicle Vol. 2 (Japan).nds` (gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`). Emulator: this repo's own copy in `tools/desmume/` (DeSmuME QA fork qa-5, https://github.com/mtlgames/desmume/releases/download/qa-5/desmume-qa-f676d0d-win64.zip; gitignored). Also `tools/armips/` (v0.11.0), `tools/xdelta3/` (v3.1.0), via the skill's `scripts/fetch_emu.py`. Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.
- Text: `script/*.json` (dialogue_01..10, ui, wireless; phase 4). Tables: `tbl/`. Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`.

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: dispatch the agent types (translator, reviewer, visual-qa, playtester, graphics) shipped by the plugin as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose: their short tool list cuts each agent's start-up context from ~43k to ~9k tokens.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, and update `docs/status.md`.
- Title screen waits for a touch, not Start: routes use `t128,96` (selfcheck needs `--mash-key t128,96`).
- `tools/ndsrom.py` repacks byte-identically to the dump (verified by `tools/identity_check.py`).

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
