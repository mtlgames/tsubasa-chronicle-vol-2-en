# Tsubasa Chronicle Vol. 2 English translation

Unofficial English fan translation of **Tsubasa Chronicle Vol. 2** (ツバサ・クロニクル Vol.2, Nintendo DS, Arika): the
source text and tools that build the patch.

**Just want to play?** Download the patch from [Releases](../../releases) and follow "Apply the patch" below. This
repository holds no game data you can play; you need your own dump of the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Apply the patch (release v1.0)

1. Get your own dump of the Japanese game (**Tsubasa Chronicle Vol. 2 (Japan).nds**):
   67,108,864 bytes, CRC32 67822096, SHA-1 6a91a8a374d7b7d52670ff9c253b7e7f91b61afd
2. Apply the `.xdelta` patch from the release zip with [xdelta3](https://github.com/jmacd/xdelta) (or a GUI front end such as
   Delta Patcher): `xdelta3 -d -s "Tsubasa Chronicle Vol. 2 (Japan).nds" Tsubasa_Chronicle_Vol2_EN_v1.0.xdelta tsubasa2_en.nds`
3. The patched game should read:
   67,108,864 bytes, CRC32 7253270C, SHA-1 aab5a6f46145594ee6e831c09f20843c1f4c2c7c
4. Play `tsubasa2_en.nds` on a DS, or in an emulator (tested in DeSmuME). The patch does not change the save layout, but
   existing Japanese saves were not tested.

## Translation status

| Part | Status |
|---|---|
| Dialogue / story (9,980 lines, all chapters) | Translated |
| Menus, items, cards, skills, system messages | Translated |
| Title screen, buttons, banners, card art and other graphics with text | Translated; the ツバサクロニクル logo is kept (no official English logo) |
| Name entry | None in this game |
| Credits roll | Translated |
| Local-multiplayer Wi-Fi Card Trade prompts | Translated, but not shown in any emulator test |

Known issues: none known / see [Issues](../../issues).

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English. Translation fixes go here. |
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python build chain: extract, insert, lint, release. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Build your own patched ROM

Needs Python 3.12+ and your own dump of the Japanese game.

```sh
git clone https://github.com/mtlgames/tsubasa-chronicle-vol-2-en
cd tsubasa-chronicle-vol-2-en
# copy your dump to: rom/Tsubasa Chronicle Vol. 2 (Japan).nds
#   (67,108,864 bytes, SHA-1 6a91a8a374d7b7d52670ff9c253b7e7f91b61afd; the build refuses any other dump, see rom.sha1)
python -X utf8 build.py                                # -> build/tsubasa2_en.nds
python -X utf8 tools/check.py                          # tests + text lint
```

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text in `script/` is Arika's and is included only so
the translation can be checked against it. Tsubasa Chronicle Vol. 2 is (c) Arika and its licensors; this project is not
affiliated with them. Do not share patched ROMs.

The translation was made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
