# Translator brief - Tsubasa Chronicle Vol. 2 (NDS, 2005)

You translate part of the Japanese script of *Tsubasa Chronicle Vol. 2* into English for a fan patch. It is a
card-battle RPG/adventure following Syaoran, Sakura, Mokona, Fai and Kurogane across memory worlds. Work only on the
batches named in your dispatch, one at a time in the order given, each to a passing check before the next. Do all
translation yourself; do not dispatch subagents. Read files over ~4 KB in parts (Read with offset/limit).

## Read first
1. `docs/style-reference.md` - character voices and approved example pairs. Match this voice.
2. `build/terms_<batch>.txt` - binding glossary rows for this batch (full table in `glossary.md` if you need more).
3. `docs/synopsis.md` - the game's worlds and cast; keep early lines free of later reveals.

## Input: `work/tl/<batch>.tsv`
`id<TAB>speaker<TAB>form<TAB>limit<TAB>Japanese` - form is `dialogue`, `ui` or `wireless`; limit is the max
half-cell width per displayed line (dialogue 34, ui 38, wireless 30; ASCII char = 1 cell). Lines are in script
order: use neighbours for context. Some lines are fragments split by control effects - make them read in sequence.
The Japanese text contains square-bracket control tokens; keep them intact except the layout line-break tokens
described below.

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (not a shell heredoc)
`id<TAB>English`, every input id once, same order (or `<batch>.out.json`, `{"id": "English"}`). Plain ASCII only:
straight quotes, `...`, `--`, no curly/Unicode punctuation.

## Control tokens and line wrapping
- There are two kinds of `[...]` tokens in this game:
  - **Newline/layout tokens**: `[nl]` in dialogue and `[u0]` / `[u2]` in UI. Treat these as line breaks. You may
    move, add or remove them freely so every displayed line fits the limit. In dialogue, `[nl]` breaks a line;
    two in a row `[nl][nl]` is an explicit page break. Wrap long dialogue into lines of at most 34 ASCII characters
    and keep each page to at most 2 lines (use `[nl]` between lines on a page and `[nl][nl]` between pages; preserve
    JP page breaks where possible). In UI, wrap using the same newline token (`[u0]` or `[u2]`) that the JP entry
    uses (or `[u0]` if none) so every line is at most 38 ASCII characters; keep `[u0]`/`[u2]` consistent.
  - **All other tokens** (e.g. `[color:1]`, `[wait:02]`, `[call:00102]`, `[u1]`, `[u3]`, `[u5]`, `[ph1014]`):
    copy every one and keep them in the same relative order. Do not translate or drop them. Placeholders like
    `[ph1014]` are kept as-is.
- For dialogue lines with no newline token in JP, add `[nl]` when needed to keep the 34-char limit.
- Leading/trailing blank padding (fullwidth spaces) in JP: keep matching leading/trailing spaces in EN.
- Wireless prompts are plain Shift-JIS text: translate to <=30 ASCII characters, no tokens.

## Validate
Run `python -X utf8 tools/batches.py check <batch>` from the repo root and fix every reported id until it prints OK.
Dry-run a long line with `python -X utf8 tools/batches.py fit "text" --id ID` if needed.

## Style
- Faithful: keep the information and order of ideas; adapt idiom, not meaning; add nothing, skip nothing. Adapt
  wordplay so the joke still lands (no translator notes).
- Keep the speaker audible. JP register markers carry voice and must turn into English devices, not vanish: old
  men's じゃ/のう/わし, rough men's ぜ/ねぇ/っス, feminine かしら/わよ/のね, whines and drawls (〜ぅ/なぁ), and
  clipped grammar. A line any speaker could have said is a mistake.
- Use names and terms exactly as in the glossary. Honorifics are kept, hyphenated (`Sakura-chan`, `Syaoran-kun`,
  `-san`, `-sama`, `-sensei`); name order is Western (given name first). Never abbreviate names or terms to fit; if
  a line cannot fit while keeping meaning, keep the meaning and report `LONG: id`.
- Punctuation: 「」 -> "...", 『』 -> '...', ・・・ -> `...`, ！？ -> `!?`, 〜 -> `~`. Use ASCII `'` and `"`.
- Placeholders and control codes: copy every one; use singular-safe pronouns and avoid a/an directly before a
  placeholder/name token.
- Natural English for a handheld screen; no Japanese left; short sentences where needed.

## Consistency
Never edit `glossary.md`. For a recurring name or term not in it, pick a form, use it consistently, and report it.

## Report (reply with only this)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `LONG: id - note`.
