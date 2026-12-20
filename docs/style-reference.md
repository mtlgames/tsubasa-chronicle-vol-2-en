# Style reference - Tsubasa Chronicle Vol. 2

## Voice and tone
- The game is a wonder-filled cross-world adventure with warm comedy, card battles, shop/cafe chatter and occasional
  mystery. English should read like a lively handheld RPG localization: clear, natural, never stiff or literal.
- **Syaoran**: earnest, dutiful, polite; short determined sentences; protective of Sakura; not sarcastic.
- **Sakura**: gentle, kind, bright; soft exclamations; sometimes worried or teasing; not foul-mouthed.
- **Mokona**: cute and childish, third-person "Mokona" or simple impulsive lines; playful sounds ("Mokona thinks...",
  "Pu!", "Yay!"); never formal.
- **Fai**: playful, breezy, teasing, evasive; light banter and nicknames; hides seriousness under a smile.
- **Kurogane**: blunt, gruff, impatient; clipped sentences, dry threats ("Tch.", "Don't push it."); rarely wordy.
- **Tomoyo**: serene, formal, elegant; gentle authority.
- **Yukito**: gentle, calm, kind; **Touya**: blunt, protective older-brother tone; **Fujitaka**: warm fatherly.
- **Fei Wong / Clow**: measured, weighty, cryptic/menacing.
- **NPCs**: townsfolk, shopkeepers, cafe staff, card battlers, kids, guards and ruffians each keep their own
  register (polite service speech, rough thugs, boastful rivals, shy children, fussy old people). Do not flatten
  everyone to neutral.
- Jokes, puns, nicknames and card-battle boasts: adapt them so the joke lands in English; no translator notes.
- Sound effects in dialogue: natural English equivalents, not romaji.

## Names and terms
- Binding glossary: `glossary.md` and `build/terms_<batch>.txt`. Never edit them; report new recurring terms.
- Official English Tsubasa names, Western order (given name first): Syaoran, Sakura, Kurogane, Fai, Mokona, Tomoyo,
  Yukito, Touya, Fujitaka, Yuko, Fei Wong, Clow, Yuzuriha Nekoi, Inuki, Emeraude.
- Keep honorifics hyphenated after the Western-order name: `Sakura-chan`, `Syaoran-kun`, `Kurogane-san`,
  `-sama`, `-sensei`. Do not remove them if the JP has them; do not add ones absent in JP.
- Punctuation: 「」 -> "...", 『』 -> '...', ・・・ -> `...`, ！？ -> `!?`, 〜 -> `~`. ASCII only.
- Cards, dishes, menu labels and place names: concise, natural English; keep each term consistent across entries.

## Layout reminders
- Dialogue: max 34 ASCII characters per drawn line (17 glyph cells); use `[nl]` between lines, `[nl][nl]` for an
  explicit page break; a page holds at most 2 lines. Avoid one-word orphan lines.
- UI: max 38 ASCII characters per line; use the same newline token the JP entry has (`[u0]`/`[u2]`), or `[u0]` if
  wrapping a line with none. Keep original leading/trailing spaces.
- Placeholders `[ph...]` draw as `?`; keep them in place. All non-newline tokens stay in order.
