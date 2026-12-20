# Graphics Text Survey (Phase 1)

Method (**verified**):
1. Cold-boot DeSmuME tours (`work/qa/recon_tour`, `work/qa/recon_story2`, `work/qa/recon_story3`) covering boot, ARIKA logo, opening animation (`SWF_DATA.R00`), title/mode-select screen, Link Mode (`通信モード`) screen, and Story Mode opening dialogue.
2. Complete static sweep of **all 875 `bmp/*.ancg`**, **all 669 non-empty `bmp/*.atex`**, and **all 106 embedded 4bpp tile blocks in `arm9.bin`** (`0x02096700..0x021835C8`, including the 34 live button blocks in `0x020E2178..0x020E3578`, `0x021059A4..0x021063A4`, and `0x02179ECC..0x021835C8` added during the phase-6 review fix), visually inspected in contact sheets (`work/re/ui_sheets/ui_01..08.png`, `work/re/arm9_sheets/arm9_01..05.png`, `work/re/misc_ancg_check.png`, `work/re/g09_tail.png`, `work/re/atex_spotcheck.png`).
3. Cross-referenced every NitroFS UI `.ancg` filename against `arm9.bin` to distinguish live NitroFS files from unused copies whose pixels were baked into `arm9.bin` C arrays.

> **Important architectural discovery:** Many UI buttons and character/country name sheets exist as `.ancg` files in `bmp/` with **zero** filename references in `arm9.bin` because the developers compiled them directly into `arm9.bin` as uncompressed 4bpp C arrays — often **duplicated 2–4 times** across separate C modules (verified by exact MD5 hash!). Any redraw of those embedded sheets MUST patch **all identical copies** in `arm9.bin` (and we should confirm via poison test in Phase 6/7 whether any unreferenced `.ancg` is ever loaded dynamically).

Per D5 and D9 (`docs/decisions.md`): translate **all** graphics text (titles, menus, banners, cards, buttons); keep the Japanese `ツバサクロニクル` title logo (`title_rogo00/01`, `#01..#06` eyecatch, `swf:945` opening) because this game has no official English release or logo.

---

## 1. Live NitroFS `.ancg` Graphics Text (Referenced in `arm9.bin`)

| File(s) in `bmp/` | Companion `.ancl` | Layout / BPP | Japanese Text / Meaning | Screen / Use | State |
|---|---|---|---|---|---|
| `title_rogo00.ancg`, `title_rogo01.ancg` | `title_rogo00/01.ancl` | 1D OBJ 4bpp | ツバサクロニクル Vol.2 (title logo) | Title screen top | verified (tour + sheet) |
| `title_credit00.ancg` | `title_credit00.ancl` | 1D OBJ 4bpp | ©CLAMP・講談社 / NHK・NEP ©ARIKA | Title screen top | verified (tour + sheet) |
| `sys_modeselect0.ancg`, `sys_modeselect1.ancg`, `sys_modeselect2.ancg` | `sys_modeselect0/1/2.ancl` | 1D OBJ 4bpp | ストーリーモード / 通信モード / モコナ占い | Title mode select bottom | verified (tour + sheet) |
| `#01.ancg`, `#03.ancg`, `#04.ancg`, `#05.ancg`, `#06.ancg` | `#01/#03/#04/#05/#06.ancl` | 2D BG 8bpp (256x192) | ツバサクロニクル logo at bottom of 5 character eyecatch screens | Character eyecatch / chapter splash | verified (sheet + arm9 ref) |
| `card_joken0.ancg`, `card_joken1.ancg` | `card_joken0/1.ancl` | 1D OBJ 4bpp | 発動 / 特殊能力 (Activation / Special Ability) | Card detail / battle | verified (sheet + arm9 ref) |
| `card_status0.ancg` | `card_status0.ancl` | 1D OBJ 4bpp | Level / 攻撃力 / 防御力 / EXP | Card status panel | verified (sheet + arm9 ref) |
| `font_announce0_2.ancg` | `font_announce0_2.ancl` | 1D OBJ 4bpp | カードゲット (Card Get!) (`0_0`=`WIN`, `0_1`=`LOSE`, `0_3`=`LEVEL UP!` already EN) | Battle / reward banner | verified (sheet + arm9 ref) |
| `menu_bot_moco0.ancg` | `menu_bot_moco0.ancl` | 1D OBJ 4bpp | モコナナビ / モコナ… button | Menu button | verified (sheet + arm9 ref) |
| `mes_deck.ancg` | `mes_deck.ancl` | 2D BG 4bpp (256x192) | 注意！ デッキ内のカードの枚数が15枚ではありません。デッキ内のカードの枚数は15枚になるようにしてください。 | Deck edit warning popup | verified (sheet + arm9 ref) |
| `double01.ancg`, `double02.ancg`, `double03.ancg` | `double01/02/03.ancl` | 2D BG 8bpp (256x224) | Battle tutorial diagrams containing small `決定` button | Battle tutorial | verified (sheet + arm9 ref) |
| `B08_DOUBLE01.ancg`, `B08_DOUBLE02.ancg`, `B08_DOUBLE03.ancg`, `B08_DOUBLE04.ancg` | `B08_DOUBLE01..04.ancl` | 2D BG 8bpp (256x192) | Battle tutorial diagrams containing ornate `決定` button | Battle tutorial | verified (arm9 ref + redraw) |
| `B08_SITAGAMEN05.ancg` | `B08_SITAGAMEN05.ancl` | 2D BG 8bpp (256x192) | Battle tutorial bottom-screen diagram containing highlighted `決定` button | Battle tutorial | verified (arm9 ref + redraw) |
| `B08_HENSYU01.ancg`, `B08_HENSYU02.ancg` | `B08_HENSYU01/02.ancl` | 2D BG 8bpp (256x192) | Deck-edit tutorial banners (`バトル開始`, `デッキ編集`) | Deck-edit tutorial | verified (arm9 ref + redraw) |
| `B08_HENSYU03.ancg`, `B08_HENSYU04.ancg`, `B08_HENSYU05.ancg`, `B08_HENSYU06.ancg` | `B08_HENSYU03..06.ancl` | 2D BG 8bpp (256x192) | Deck-edit tutorial screens (`持ち物`, `攻順`, `デッキ`, card names, `編集終了`) | Deck-edit tutorial | verified (arm9 ref + redraw) |
| `B08_TOKUSYU01.ancg`, `B08_TOKUSYU02.ancg`, `B08_TOKUSYU03.ancg` | `B08_TOKUSYU01..03.ancl` | 2D BG 8bpp (256x192) | Ability tutorial screens (`小狼`, `攻撃力`, `防御力`, `発動条件`, `勝った時`, `特殊能力`, `攻撃力が手札のグー ×5アップ`) | Ability tutorial | verified (arm9 ref + redraw) |
| `ic08_11.ancg` | `ic08_11.ancl` | 2D BG/OBJ 4bpp (64x64) | `長庵` (Choan shop sign on Oto West District map icon, alongside `CLOVER` and `SHOP`) | World Map (`ch3_west_map`) | verified (phase 8 tour + redraw) |

---

## 2. Live Embedded 4bpp Graphics Text in `arm9.bin` (All Referenced by ARM9 Code!)

All blocks below are uncompressed 4bpp NDS 8x8 tile sheets (1D OBJ or 2D BG) directly referenced by ARM9 code literal pools. Exact duplicates (proven by MD5) are grouped so Phase 6/7 patches every copy together.

| ARM9 VA(s) (offset = VA - `0x02000000`) | Size | Copies (MD5) | Japanese Text / Meaning | Screen / Module | State |
|---|---|---|---|---|---|
| `0x020A218C`, `0x020C7788`, `0x020EBE04`, `0x0212E5A4` | `0x6000` (24 KB) | 4x identical (`1c972b4530`) | Character/world/label sprite sheet A (nameplates & labels) | Dialogue / Deck / Shop / Battle | verified (MD5 + sheet) |
| `0x020A818C`, `0x020BB788`, `0x020F1E04`, `0x021345A4` | `0x6000` (24 KB) | 4x identical (`3162bb3ee2`) | Character/world/label sprite sheet B (nameplates & labels) | Dialogue / Deck / Shop / Battle | verified (MD5 + sheet) |
| `0x020B9788` | `0x2000` (8 KB) | 1x | Country / world name sprites (`クロウ国`, `セレス国`, `小狼`, etc.) | Map / world banner | verified (sheet) |
| `0x0211C5A4` | `0x12000` (72 KB) | 1x | Battle cut-in / turn / status text sprites | Battle | verified (sheet) |
| `0x02109124` | `0x3B80` (15 KB) | 1x | Battle mode & card banners (`エクストラバトル`, `ノーマルバトル`, etc.) | Battle / Wireless | verified (sheet) |
| `0x02108BA4` | `0x0580` (1.4 KB) | 1x | `バトル開始` (Battle Start banner) | Battle | verified (sheet) |
| `0x021077A4` | `0x1400` (5 KB) | 1x | Battle `決定` + ornate frame buttons | Battle | verified (sheet) |
| `0x020CE97C` | `0x1A00` (6.5 KB) | 1x | Save/load & start buttons (`はじめから`, `つづきから`, `やめる`, `もどる`) | Story Mode / Save menu | verified (sheet) |
| `0x020CE37C` | `0x0600` (1.5 KB) | 1x | `注意！` (Notice banner) | Warning popup | verified (sheet) |
| `0x020B5D88` | `0x1A00` (6.5 KB) | 1x | Card sort buttons (`攻順`, `防順`, `LV順`, `国順`, `名順`, `☆順`) | Deck edit / Card list | verified (sheet) |
| `0x020B49A8` | `0x0C00` (3 KB) | 1x | `編集終了` (Finish Editing, normal + pressed) | Deck edit | verified (sheet) |
| `0x020B0828` | `0x0E00` (3.5 KB) | 1x | `持ち物` / menu tab labels | Menu / Shop | verified (sheet) |
| `0x020B2FDC`, `0x020E3578`, `0x021725B0` | `0x0500` each | 3x identical (`938d7050f9`) | `決定` button (normal) | Multiple menus | verified (MD5 + sheet) |
| `0x020B34DC`, `0x020E3A78`, `0x02172AB0` | `0x0500` each | 3x identical (`782efa66f6`) | `決定` button (pressed) | Multiple menus | verified (MD5 + sheet) |
| `0x02096700` | `0x0500` | 1x (`c5c84d4d2e`) | `決定` button (wireless variant) | Wireless | verified (sheet) |
| `0x02096C00` | `0x0500` | 1x | `やめる` button | Wireless | verified (sheet) |
| `0x02097100` | `0x0500` | 1x | `もどる` button | Wireless | verified (tour + sheet) |
| `0x02097600` | `0x0600` | 1x | `ルームを作る` (Create Room) | Wireless | verified (tour + sheet) |
| `0x02097C00` | `0x0600` | 1x | `ルームを探す` (Find Room) | Wireless | verified (tour + sheet) |
| `0x02099DB0` | `0x0500` | 1x | `終了` button | Wireless | verified (sheet) |
| `0x0209A2B0` | `0x0600` | 1x | Wireless card trade / room button | Wireless | verified (sheet) |
| `0x0209A8B0` | `0x0600` | 1x | `通信対戦` (Link Battle) | Wireless | verified (sheet) |
| `0x0209B1F8` | `0x0500` | 1x | `もらう` (Receive) | Wireless | verified (sheet) |
| `0x0209CA80` | `0x0500` | 1x | `続ける` (Continue) | Wireless | verified (sheet) |
| `0x0209EFE8` | `0x0500` | 1x | `再選択` (Reselect) | Wireless | verified (sheet) |
| `0x020A0D8C`, `0x02181ECC` | `0x0500` each | 2x identical (`420bcb4aa4`) | Hex `やめる` button (normal) | Menu / Wireless | verified (MD5 + sheet) |
| `0x020A1C8C`, `0x020E2678`, `0x021819CC`, `0x02182BC8` | `0x0500` each | 4x identical (`78688bf86a`) | Hex `やめる` button (pressed) | Menu / Save / Wireless | verified (MD5 + sheet) |
| `0x020A128C`, `0x020E2178`, `0x0217C4CC` | `0x0500` each | 3x identical (`a17aeee802`) | Hex `終了` button (normal) | Menu / Wireless | verified (MD5 + sheet) |
| `0x020A178C`, `0x0217D3CC` | `0x0500` each | 2x identical (`0ddeb14194`) | Hex `終了` button (pressed) | Menu / Wireless | verified (MD5 + sheet) |
| `0x020E2B78`, `0x0217BACC`, `0x021830C8` | `0x0500` each | 3x identical (`569468ba86`) | Hex `セーブ` button (normal) | Save / Menu | verified (MD5 + sheet) |
| `0x0217BFCC` | `0x0500` | 1x | Hex `セーブ` button (pressed) | Save / Menu | verified (sheet) |
| `0x02105EA4`, `0x021823CC` | `0x0500` each | 2x identical (`782cd62a77`) | Hex `もどる` button (normal) | Pause / Submenus | verified (MD5 + sheet) |
| `0x021059A4`, `0x021814CC` | `0x0500` each | 2x identical (`0539e8efcc`) | Hex `もどる` button (pressed) | Pause / Submenus | verified (MD5 + sheet) |
| `0x02180ACC`, `0x02180FCC` | `0x0500` each | 2x (normal/pressed) | Hex `決定` button | Menu | verified (sheet) |
| `0x0217AECC`, `0x0217B2CC` | `0x0400` each | 2x (normal/pressed) | Short hex `決定` button (56x24) | Menu / Config | verified (sheet) |
| `0x02179ECC`, `0x0217A2CC` | `0x0400` each | 2x (normal/pressed) | Short ornate plate `決定` button (56x24) | Shop / Menu | verified (sheet) |
| `0x0217E2CC`, `0x021805CC` | `0x0500` each | 2x (normal/pressed) | Rounded `次へ` button (Next) | Menu / Gallery | verified (sheet) |
| `0x020E3078`, `0x0217E7CC` | `0x0500` each | 2x identical (`4fbb2fb021`) | Rounded `続ける` button (Continue, normal) | Menu | verified (MD5 + sheet) |
| `0x0217F6CC` | `0x0500` | 1x | Rounded `続ける` button (Continue, pressed) | Menu | verified (sheet) |
| `0x0217C9CC`, `0x0217CECC` | `0x0500` each | 2x identical (`b803711dbf`) | Shop `売る` button (Sell) | Item Shop | verified (MD5 + sheet) |
| `0x0217D8CC`, `0x0217DDCC` | `0x0500` each | 2x (normal/pressed) | Shop `購入` button (Purchase) | Item / Gallery Shop | verified (sheet) |
| `0x0217ECCC`, `0x0217F1CC` | `0x0500` each | 2x (normal/pressed) | Shop `買う` button (Buy) | Item / Gallery Shop | verified (sheet) |
| `0x0217FBCC`, `0x021800CC` | `0x0500` each | 2x (normal/pressed) | Shop `もどる` button (Back) | Item / Gallery Shop | verified (sheet) |
| `0x020AEF28`, `0x020AF528` | `0x0600` each | 2x (normal/pressed) | `もどる` button | Deck / Menu | verified (sheet) |
| `0x02162B28`, `0x02163328` | `0x0800`, `0x2600` | 1x each | Menu / Cafe buttons (`やめる`, `もどる`, etc.) | Cafe / Shop | verified (sheet) |

---

## 3. `SWF_DATA/SWF_DATA.R00` (Opening Movie & Animations)
- In `work/qa/recon_story2/sheet_2.png`, the opening movie (played from `SWF_DATA.R00`) displays the **`ツバサクロニクル`** logo at the end of the intro animation.
- In Phase 6, identify the exact chunk ID(s) in `SWF_DATA.R00` carrying that opening logo (and scan the 1,241 chunks for any other Japanese text frames, e.g. battle cut-ins or ending cards) and redraw them through the Arika-LZ packer + `0x02093B7C` offset table.
- **Phase 6 scan (done, phase 6 review):** all 1,241 chunks decompressed; the 998 type-3 textures (header at 0x00: type, palette bytes, image bytes; tex w/h `0x0C`, visible w/h `0x10`; BGR555 palette `0x14`; linear 4bpp) rendered to contact sheets `work/qa/swf/sheet_00..20.png` and read; the other 243 chunks are animation scripts (types `0x2002..0x2004`). Japanese text found (keys `swf:N` = chunk index), redrawn by `tools/gfx_g_swf.py` -> `gfx/g_swf.tsv` (re-packed by `tools/final_build.py`; the greedy packer in `tools/gfx.py` reproduces the original chunk sizes):

| Key | Content | Status |
|---|---|---|
| `swf:32`, `swf:33`, `swf:34` | battle rule banners エクストラルール / 完全決着戦 / エネミーラッシュ | redrawn |
| `swf:45`, `swf:57`, `swf:69`, `swf:81`, `swf:459` | ターン turn counters (4 colours + Nth-turn set) | redrawn |
| `swf:46`, `swf:58`, `swf:70`, `swf:82` | 残り (turns left) | redrawn |
| `swf:373`..`swf:402`, `swf:409`..`swf:428` | 32x32 kanji cut-in letters of card effect / attack names (攻撃力, 防御, 地竜・陣円舞, 天魔・昇龍閃, 破魔・竜王刃, 蟹鍋旋回, 動落, 喰砲台, 回復, 特殊能力無効化, カード並び替え, 使用禁止); each word drawn across its sprites | redrawn (`378` ・ kept) |
| `swf:132` | 使用禁止 stamp painted over a Kurogane battle pose (referenced in 12 SWF anims `1164..1231`) | redrawn (`DO NOT USE`) |
| `swf:945` | ツバサクロニクル opening logo | kept (D9) |

Not text: `swf:903` (decorative inscriptions on a backdrop), `swf:371/372/403..408` (U P D O W N H P, already Latin), digits, `st/nd/rd/th`, `LOSE`. Which sprites spell which attack (`動落`, `喰砲台` grouping) comes from the chunk order only: check in the phase 8 battle tour.

---

## 4. Unreferenced NitroFS `.ancg` Files with Japanese Text (Verify Unused before Skipping)
These `.ancg` files in `bmp/` contain Japanese text, but have **0 filename hits** in `arm9.bin` (either unused leftover debug screens or superseded by the embedded `arm9.bin` C arrays in Section 2). Verify via poison/grep in Phase 6 before skipping:
- **Unused leftover debug screens:** `menubg.ancg` (`テストモード` dev launcher), `config.ancg` (`CONFIGURATION` debug screen), `soundtest.ancg` (`サウンド・テスト`), `calc.ancg`.
- **Superseded by `arm9.bin` arrays (confirm none loaded via `sprintf`):** `btl_nok_ret_btn1/10`, `deck_bot_end0/1`, `decked_sys1_mes`, `decked_sys2_mes`, `font_charactername1`, `font_countryname0`, `menu_bot_deck0/0_1`, `menu_bot_kau0/1`, `menu_bot_ketu0/1`, `menu_bot_konu0/1`, `menu_bot_next0/1`, `menu_bot_save0/1`, `menu_bot_uru0/1`, `menu_bot_yame0/1`, `menu_sbot_ketu0/1`, `notice`.
- **Verified unused (phase 6 review):** the game opens `bmp/` files by literal name strings in `arm9.bin` (e.g. `menu_bot_moco0.ancg` at `0x020CDAF0`, `btl_nokoricd0.ancg` at `0x021021F8`). None of the names above (nor the prefixes `deck_bot`, `decked_sys`, `font_char`, `font_country`, `menu_sbot`, `menubg`, `soundtest`, `calc`, `config`, `notice`) occurs in `arm9.bin` or any overlay, and its only printf formats are numeric (`%d`, `%2d`, `%3d`, `SETUZOKU %d:%4X LV:%d`), so no name is built at runtime. Skipped.

## 5. Assets Verified Free of Japanese Text
- **All 669 `bmp/*.atex` textures:** strictly character portraits (`c_*`, `bc_*`, `c\d+`, `b\d+`, `s_*`), cafe dishes (`a01..o05`), item icons (`item01..17`), cooking ingredients (`zai01..10`), and battle particles (`BKOUKA*`) — **0 graphics text**.
- **Credits / staff roll:** rendered as plain text from `ov9_00` (`0x021829F4`, 117 lines), NOT graphics tiles.
- **Already-English `.ancg` / `arm9.bin` graphics:** `arika`, `font_announce0_0` (`WIN`), `font_announce0_1` (`LOSE`), `font_announce0_3` (`LEVEL UP!`), `menu_sbot_on0/1`, `menu_sbot_off0/1`, `menu_title0` (`MENU`), `0x0209F4E8` (`COMPLETE`).
- **Mid-game screens to verify with Phase 2 debug warp:** verify in Phase 2/8 that no additional chapter card, game over, or ending graphic exists outside the cataloged files above.
