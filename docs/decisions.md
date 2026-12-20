# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-20 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western order (given name first). Owner's harness answers. |
| D2 | 2026-12-20 | Romanization source for names | official art, earlier patch, Hepburn | Official English names (Del Rey manga / Funimation anime) where they exist, else an earlier fan patch, else Hepburn without macrons. |
| D3 | 2026-12-20 | Credits | stay Japanese, translate | English. |
| D4 | 2026-12-20 | Abbreviations | engine work first (default), abbreviate | Default: engine work first, abbreviate only as flagged last resort. |
| D5 | 2026-12-20 | Graphics text left in Japanese | none (default), list | Translate all (titles, menus, banners, cards); keep the Japanese logo only if no official English version exists. |
| D6 | 2026-12-20 | Specs and plans | need approval, pre-approved | Pre-approved; keep going through checkpoints. |
| D7 | 2026-12-20 | Existing saves / states | provided, none | None provided; build the debug tool as usual. |
| D8 | 2026-12-20 | Review agent | this agent, other | antigravity:gemini-4-neon-high (harness setting; overrides any other choice here). |
| D9 | 2026-12-21 | Title logo ツバサクロニクル (title_rogo, #01..#06 eyecatch, SWF opening) | redraw, keep | Keep Japanese: the game has no official English release or logo (D5 allows keeping a logo without an official English version). |
| D10 | 2026-12-21 | Name spellings with variants | majority, official | Official Del Rey forms: Oto Country, Oni, Kudan, Ryuoh, Seishiro, Caldina, Dimension Witch; swept with `tools/term_fix.py`. |
| D11 | 2026-12-21 | Redrawn graphics in git | commit gfx/out, regenerate | Commit `gfx/out/**` (PNG + imported .bin) so a clone builds; release still ships only the xdelta patch. |
