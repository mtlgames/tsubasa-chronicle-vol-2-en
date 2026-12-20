# Glossary - Tsubasa Chronicle Vol. 2

Binding for every translator and reviewer. Agents propose additions in reports; only the controller edits this file.

## Rulings (asked of the user once; options and reasons in docs/decisions.md)
- Honorifics: kept, hyphenated (`Sakura-chan`, `Syaoran-kun`, `-san`, `-sama`, `-sensei`). Name order: Western.
- Romanisation source: official English (Del Rey manga / Funimation anime: Syaoran, Kurogane, Fai, Mokona), else earlier fan patch, else Hepburn without macrons.
- Credits: English.
- Register / flavour: conversational, character-voiced English; keep each speaker's register and quirks (see `docs/style-reference.md`). Sound effects: natural English readings, not romaji.
- Abbreviations: full names and terms everywhere; prefer engine work over shortening.

## Style rules
- Punctuation map: 「」 -> "...", 『』 -> '...', ・・・ -> ..., ！？ -> !?, 〜 -> ~ (ASCII only).
- Plain printable ASCII only; no curly quotes, Unicode ellipsis or full-width punctuation in English.
- Keep every non-newline control token in order; line breaks use `[nl]`/`[u0]`/`[u2]` and must keep each line within its width limit (see briefs).
- `[ph*]` placeholders stay in place; they draw as `?`.
- Keep honorifics hyphenated after Western-order names (`Sakura-chan`, `Kurogane-san`).
- Voice notes: see `docs/style-reference.md`.

## Characters
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| 小狼 | Syaoran | | earnest swordsman protagonist | Syaoron, Shaoran |
| サクラ | Sakura | | kind heroine | Sakura-hime except when 姫 used |
| 黒鋼 | Kurogane | | gruff warrior | Kurogane-san when absent in JP |
| ファイ | Fai | | playful mage; Fai D. Flowright in formal/full name | Fay, Fye |
| モコナ | Mokona | | cute mascot; "Mokona Modoki" only where JP says モコナ＝モドキ (full-name intro) | |
| 知世 | Tomoyo | | Princess Tomoyo when 姫 used | Tomoyo-hime unless 姫 |
| 雪兎 | Yukito | | gentle schoolteacher/priest | Yukitou |
| 桃矢 | Touya | | older brother | Touya-kun unless 君 |
| 藤隆 | Fujitaka | | father/archaeologist | Fujitaka-san unless さん |
| 侑子 | Yuko | | witch of dimensions | Yuuko, Yūko |
| 飛王 | Fei Wong | | antagonist, Fei Wong Reed in full | Feiwong |
| クロウ | Clow | | Clow Reed | Klow |
| 猫依護刃 | Yuzuriha Nekoi | | Yuzuriha Nekoi; Western order | Nekoi Yuzuriha |
| 犬鬼 | Inuki | | Yuzuriha's dog spirit | Inukai |
| エメロード | Emeraude | | Princess Emeraude when 姫 used | Emeroid |
| 星史郎 | Seishiro | | vampire-hunting rival | Seishirou |
| 正義 | Masayoshi | | Masayoshi Saito; Masayoshi-kun | Seigi |
| 空汰 | Sorata | | Hanshin Republic | Souta |
| 嵐 | Arashi | | | |
| 蘇摩 | Soma | | Nihon Country ninja | Souma |
| チュニャン | Chunyan | | Koryo-type world girl; Chunyan-chan | Chunhyang, Chun Hyang |
| カイル | Kyle | | Kyle-sensei | |
| カルディナ | Caldina | | | Cardina |
| キィシム | Kiishimu | | | Kiishim |
| グロサム | Grosam | | | |
| サンユン | Sanyun | | | |
| タンバル | Tambal | | | |
| プリメーラ | Primera | | | |
| ブルガル | Burgal | | | |
| 次元の魔女 | Dimension Witch | | Yuko's title | Witch of Dimensions, Dimensional Witch |
| 黒りん | Kuro-rin | | Fai's nickname for Kurogane | |
| 黒たん | Kuro-tan | | Fai's nickname for Kurogane | |
| 黒様 | Kuro-sama | | Fai's nickname for Kurogane | |
| 黒わん | Kuro-wan | | Fai's nickname for Kurogane | Kuro-pup, Kuro-woof |
| 黒ぽん | Kuro-pon | | | |
| 龍王 | Ryuoh | | official Del Rey | Ryuo, Ryuou |
| すもも | Sumomo | | | |
| 織葉 | Oriha | | | |
| 絵里衣 | Erii | | info broker | Eriya |

## Places
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| 桜都国 | Oto Country | | official Del Rey | Outo |
| 阪神共和国 | Hanshin Republic | | | |
| ハンシン | Hanshin | | | |
| ジェイド国 | Jade Country | | | |
| クロウ国 | Clow Country | | | |
| ナユタヤ国 | Nayutaya Country | | | Land of Nayutaya |
| エドニス国 | Edonis Country | | | Ednis |
| 猫の目 | Cat's Eye | | Fai's cafe in Oto | |
| 市役所 | City Hall | | | Town Hall |
| 裏通り | Back Streets | | | Back Alley |
| 駅前広場 | Station Plaza | | | Station Square |
| 白詰草 | Clover | | Oriha's bar; JP reading クローバー (D1766) | White Clover |

## Items / skills / terms
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| 鬼児 | Oni | | creatures of Oto Country; plural Oni | demon, Demon Beast |
| 鬼児狩り | Oni Hunter | | | demon hunter |
| 巧断 | Kudan | | Hanshin spirit companions | Choudan |
| 密偵 | Secret Agent | | plural Secret Agents; 密偵衆 too | Secret Scout, Spy Corps |
| 羽根 | feather | | Sakura's memory feathers | |
| 吸血鬼 | vampire | | | |
| イの一 / イの二 | I-1 / I-2 | | Oni ranks (I-1 Oni = top rank); ハ rank = Rank Ha | I-no-Ichi, Rank One, foremost Oni-child |
| 銀竜 | Ginryu | | Kurogane's sword | |
| 黒わんわん | Kuro-wan-wan | | Fai's nickname for Kurogane | Kuro-wan-pup, Kuro-wanwan |
| めきょ | Bweep! | | Mokona's eye-pop SFX | Mekyo |
| 黒網 | Kurogane | | game typo for 黒鋼 | Kuroami |
| 干渉者 | Interloper | | | Interferer |
| 情報屋 | info broker | | | informant, information broker |
| 白まんじゅう | White Bun | | | |
| 星火 | Xing Huo | | official name | Seika |
| 蒼氷 | Sohi | | Kurogane's sword (Del Rey) | Souhi |
| 志勇草薙 | Kusanagi Shiyu | | Western order | Shiyuu |
| すぐやる課 | Do-It-Now Section | | City Hall section | Quick Action Desk |
| 園 (yen glyph) | en | | currency in 千園 / 園（えん） | yen |

## Decisions from earlier batches
- Nicknames (not lint-enforced): ちっこいわんこ / ちっこいにゃんこ = Little Puppy / Little Kitty; わんこ / にゃんこ = Doggy / Kitty (honorific as context allows). 気配 = presence. 対価 (Yuko's) = price. Oni ranks ハ / ロ = Rank Ha / Rank Ro, tiers Ha-5, Ho-1 (like I-1). お客さん said of Oni = visitor. 桜 the flower = sakura / cherry blossoms.
- Nickname honorifics follow the JP line: `ちっこいにゃんこさん` = `Little Kitty-san`, bare `ちっこいにゃんこ` = `Little Kitty` (same for Puppy), even within one speaker's visit. 新種の鬼児 = new Oni. 試練 (the memory-world ordeal) = Trial.
- Syaoran's stiff 君 to Ryuoh (D2060/D2061) = `sir` ("Don't call me 'sir'"). A stranger child's おにいちゃん to Syaoran = `mister`. Mokona speaks of itself as `Mokona` (third person).
- UI fragments drawn at fixed cell offsets (disassembly, `docs/re/text.md` §3) keep their slot layout: `U3BC4` `This      to        ?` / `U3E34` `Pick      to        .` (card name at cell 2, action at cell 6; `Which` does not fit 2 cells), shop `U0D40`+N+`U0224` = `Coins: "N"` mirroring JP 「」, battle `Coins N won!` (`U09A4`+N+`U04D4`+`U1C58`), `U075C`+`U1394` = `Mokona takes it.`. Reviewers: do not re-flag these layouts.
- Name sweeps are applied with `tools/term_fix.py` (rules) + `batches.py fix`; add a rule when a term drifts.
