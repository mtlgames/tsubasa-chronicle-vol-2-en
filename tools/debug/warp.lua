-- Debug warp for Tsubasa Chronicle Vol. 2 (NDS) — from assets/warp.lua.template.
-- Cold-boots, skips the opening movie via Title task state flags, writes scene RAM and triggers the load.
--   emu.py build/tsubasa2_en.nds --out work/qa/warp --script tools/debug/warp.lua --var "SCENE='ch3_west_map'" --frames 1200 --sheet
--   options (--var NAME=1): GOD (pin player HP to MaxHP), NOENC (no random encounters; N/A here), FAST (instant text)
--   scene_states.py regen passes SCENE_FLAG / SCENE_VAL: logs SCENE_OK / SCENE_FAIL when peek(SCENE_FLAG)==SCENE_VAL flips.
-- Addresses are ARM9 CPU bus addresses (0x02000000..0x023FFFFF). Lua 5.1 safe (DeSmuME).

local function peek(a) return memory.readbyte(a) end
local function poke(a, v) memory.writebyte(a, v) end
local function peek16(a) return memory.readwordsigned(a) end
local function poke16(a, v) memory.writeword(a, v) end
local function peek32(a) return memory.readdword(a) end
local function poke32(a, v) memory.writedword(a, v) end

-- Task table: 64 slots x 0x70 bytes at 0x022CD5FC; +0x00=fn, +0x08=flags/delay, +0x0C=data
local TASK_BASE = 0x022CD5FC
local function slot_addr(s) return TASK_BASE + s * 0x70 end
local function slot_fn(s) return peek32(slot_addr(s)) end
local function slot_active(s)
  local b = slot_addr(s)
  return peek32(b) ~= 0 and peek32(b + 8) < 0x80000000
end
local function slot_idle(s)
  local b = slot_addr(s)
  return peek32(b) ~= 0 and peek32(b + 8) < 0x80000000 and (peek32(b + 8) % 0x10000) <= 1
end

local T08 = slot_addr(8) + 0x0C    -- 0x022CD988: Title / Mode Select (0x0203EC6C)
local T28 = slot_addr(0x28) + 0x0C -- 0x022CE788: Story Hub / World Map (0x02079464)
local T06 = slot_addr(6) + 0x0C    -- 0x022CD8A8: Story Pause Menu (0x020469C8)
local T1D = slot_addr(0x1D) + 0x0C -- 0x022CE2B8: Scenario / Event Interpreter (0x02056DE0)

-- PROJECT 1: SAFE_ADDR / SAFE_VAL (Title task state 5 = Mode Select idle)
local SAFE_ADDR, SAFE_VAL = T08, 0x05

-- Populate rich state (money, items, cards, clear flag, gallery/cafe unlocks) after NewGameInit
local function fill_rich_state(opts)
  poke(0x0230EAB4, 1)            -- game_clear = 1 (unlocks Gallery / Staff Roll / extras)
  poke32(0x02101C3C, 50000)      -- 50,000 coins
  -- Party stats (Level 25, HP 300 / 300)
  for _, base in ipairs({ 0x02101C30, 0x02101C18, 0x02101C24 }) do
    poke16(base + 0, 25)
    poke16(base + 2, 300)
    poke16(base + 4, 300)
  end
  -- Give all 26 items/ingredients (0x02101C40: 26 x (u8 item_id, u8 count), longest names first)
  -- and unlock ALL Gallery items (0x02101C74..0x02101D65 == 1!)
  local item_order = { 14, 8, 13, 15, 3, 7, 0, 4, 2, 5, 6, 1, 9, 12, 21, 23, 22, 10, 24, 11, 18, 19, 20, 25, 16, 17 }
  for i = 1, #item_order do
    poke(0x02101C40 + (i - 1) * 2, item_order[i])
    poke(0x02101C40 + (i - 1) * 2 + 1, 5)
  end
  for i = 0, 0xF1 do
    poke(0x02101C74 + i, 1)
  end
  -- Unlock cafe dishes/recipes (0x02318F24, 0x6C bytes)
  for i = 0, 0x6B do
    poke(0x02318F24 + i, 1)
  end
  -- Unlock event flags for Gallery replay / skipping arrival cutscenes (0x0230EBE8, 0x200 B; 0x0230EAE8, 0x100 B)
  if opts and opts.unlock_events then
    for i = 0, 0x1FF do poke(0x0230EBE8 + i, 1) end
    for i = 0, 0xFF do poke(0x0230EAE8 + i, 1) end
  end
  -- Fill stock cards (0x02317EE4, 128 entries x 0x18 B) so Card Album & Deck Edit are populated
  if opts and opts.fill_cards then
    for i = 0, 63 do
      local c = 0x02317EE4 + i * 0x18
      poke16(c + 0x0C, i + 1)  -- card_id (1..64)
      poke16(c + 0x0E, 1)      -- level / count
      poke(c + 0x02, (i % 5) + 1)
      poke16(c + 0x04, 20 + i) -- atk
      poke16(c + 0x06, 20 + i) -- def
    end
  end
end

-- PROJECT 2: per-scene table (every chapter/world, menu/submenu, shop, cafe, battle, wireless, fortune, ending/credits)
local SCENES = {
  -- Top-level modes
  title                 = { kind = "title" },
  mode_select           = { kind = "mode_select" },
  story_select          = { kind = "story_select" },
  wireless_menu         = { kind = "wireless" },
  wireless_room         = { kind = "wireless", presses = { { 60, "t128,48", 6 } } },
  mokona_fortune        = { kind = "fortune" },
  mokona_fortune_result = { kind = "fortune", presses = {
    { 70, "a", 6 }, { 120, "a", 6 }, { 170, "t128,96", 6 }, { 230, "a", 6 },
    { 320, "a", 6 }, { 420, "a", 6 }, { 920, "t28,50", 6 }, { 980, "t206,175", 6 },
    { 1700, "t104,48", 6 }, { 1820, "t212,182", 6 }, { 2050, "a", 6 }, { 2200, "a", 6 },
  } },

  -- Story chapters / World Maps (all 11 worlds in 0x0216D88C)
  ch1_outo_map   = { kind = "world", world = 0,  stage = 1 },
  ch2_koryo_map  = { kind = "world", world = 1,  stage = 0 },
  ch3_west_map   = { kind = "world", world = 2,  stage = 2 },
  ch4_map        = { kind = "world", world = 3,  stage = 1, rich = true, unlock_events = true },
  ch5_map        = { kind = "world", world = 4,  stage = 2, rich = true, unlock_events = true },
  ch6_map        = { kind = "world", world = 5,  stage = 1 },
  ch7_finale_map = { kind = "world", world = 6,  stage = 0, rich = true, unlock_events = true },
  ch8_map        = { kind = "world", world = 7,  stage = 1 },
  ch9_map        = { kind = "world", world = 8,  stage = 0 },
  ch10_map       = { kind = "world", world = 9,  stage = 0 },
  ch11_map       = { kind = "world", world = 10, stage = 0 },

  -- Story chapter dialogue events (bmp/*.bin via 0x020E3F78)
  ch0_opening     = { kind = "event", bin_idx = 0,   presses = { { 120, "a", 6 }, { 180, "a", 6 } } }, -- OP.bin
  ch1_outo_event  = { kind = "event", bin_idx = 1,   presses = { { 160, "a", 6 }, { 240, "a", 6 } } }, -- EV_01_03_00.bin
  ch2_koryo_event = { kind = "event", bin_idx = 48,  presses = { { 120, "a", 6 } } },                 -- EV_02_01_01.bin
  ch3_event       = { kind = "event", bin_idx = 211, presses = { { 160, "a", 6 }, { 240, "a", 6 } } }, -- EV_03_00_00.bin
  ch4_event       = { kind = "event", bin_idx = 246, presses = { { 120, "a", 6 } } },                 -- EV_04_00_00.bin
  ch5_event       = { kind = "event", bin_idx = 270, presses = { { 120, "a", 6 } } },                 -- EV_05_00_00.bin
  ch6_event       = { kind = "event", bin_idx = 310, presses = { { 120, "a", 6 } } },                 -- EV_06_01_00.bin
  ch7_event       = { kind = "event", bin_idx = 328, presses = { { 120, "a", 6 } } },                 -- EV_07_02_01.bin
  ch8_event       = { kind = "event", bin_idx = 336, presses = { { 120, "a", 6 } } },                 -- EV_08_02_01.bin
  ch9_event       = { kind = "event", bin_idx = 343, presses = { { 120, "a", 6 } } },                 -- EV_09_02_01.bin
  gallery_event   = { kind = "event", bin_idx = 352, presses = { { 180, "a", 6 }, { 260, "a", 6 } } }, -- GA_EV_01.bin

  -- Story Pause Menu & every submenu (world=2, stage=2 -> slot 6; list screens open an entry!)
  pause_menu         = { kind = "menu", world = 2, stage = 2, rich = true },
  menu_items         = { kind = "menu", world = 2, stage = 2, rich = true,
                         presses = { { 45, "t96,44", 6 }, { 85, "t224,44", 6 }, { 145, "t96,44", 6 } } },
  menu_gallery       = { kind = "menu", world = 2, stage = 2, gallery_root = true, rich = true, unlock_events = true },
  menu_gallery_char  = { kind = "menu", world = 2, stage = 2, gallery_root = true, rich = true, unlock_events = true,
                         presses = { { 45, "t96,44", 6 }, { 85, "t220,44", 6 }, { 145, "t96,44", 6 } } },
  menu_gallery_bgm   = { kind = "menu", world = 2, stage = 2, gallery_root = true, rich = true, unlock_events = true,
                         presses = { { 45, "t96,64", 6 }, { 85, "t220,64", 6 } } },
  menu_gallery_event = { kind = "menu", world = 2, stage = 2, gallery_root = true, rich = true, unlock_events = true,
                         presses = { { 45, "t96,84", 6 }, { 85, "t220,84", 6 }, { 145, "t96,44", 6 } } },
  menu_deck_edit     = { kind = "menu", world = 2, stage = 2, sub = 16, rich = true, fill_cards = true,
                         presses = { { 90, "t64,44", 6 }, { 150, "t64,44", 6 } } }, -- selects first card -> detail on top screen!
  menu_card_album    = { kind = "menu", world = 2, stage = 2, sub = 21, rich = true, fill_cards = true,
                         presses = { { 80, "t24,32", 6 } } }, -- opens Syaoran card profile on top screen!
  menu_save          = { kind = "menu", world = 2, stage = 2, sub = 17, rich = true },
  menu_config        = { kind = "menu", world = 2, stage = 2, sub = 19, rich = true },

  -- Shops & Cafe (choice box appears at top of bottom screen -> tap choice button!)
  shop_items       = { kind = "event", bin_idx = 183, rich = true, mash_seq = { "a", "t128,22" }, mash_a_until = { 0x022CE00C, 0x58 },
                       after_flag_presses = { { 50, "t128,144", 6 }, { 120, "t96,44", 6 } } }, -- SHOP0.bin -> s17 (Item Shop -> Buy list)
  shop_cards       = { kind = "event", bin_idx = 185, rich = true, mash_seq = { "a", "t128,22" }, mash_a_until = { 0x022CE07C, 0x60 } }, -- SHOP2.bin -> s18 (Card Shop)
  cafe_menu        = { kind = "event", bin_idx = 172, rich = true, mash_seq = { "a", "t128,44" }, mash_a_until = { 0x022CEA1C, 0x50 },
                       after_flag_presses = { { 110, "a", 6 } } }, -- CAFFE1.bin -> おてつだい -> s2E (Cafe menu buttons)
  cafe_event       = { kind = "event", bin_idx = 376, rich = true, presses = { { 160, "a", 6 }, { 240, "a", 6 } } },                      -- CAFE_00.bin

  -- Battles & Defeat / Game Over
  battle_normal = { kind = "event", bin_idx = 205, rich = true, mash_a_until = { 0x022CE0ED, 0x11 } }, -- B_03_04.bin pre-battle
  battle_active = { kind = "event", bin_idx = 205, rich = true, mash_a_until = { 0x022CE0ED, 0x11 },
                    after_flag_presses = { { 50, "t128,142", 6 }, { 110, "t128,142", 6 }, { 170, "a", 6 } } }, -- B_03_04.bin active combat
  battle_boss   = { kind = "event", bin_idx = 210, rich = true, mash_a_until = { 0x022CE0ED, 0x11 } }, -- B_05_06.bin boss pre-battle
  battle_lose   = { kind = "event", bin_idx = 191, rich = true, presses = { { 160, "a", 6 }, { 240, "a", 6 } } }, -- LOSE.bin

  -- Ending Credits / Staff Roll
  credits       = { kind = "menu", world = 2, stage = 2, sub = 22, rich = true },
}

-- PROJECT 4: opt-in cheats, applied every frame
local function cheats()
  if GOD then
    local maxhp = peek16(0x02101C34)
    if maxhp > 0 then poke16(0x02101C32, maxhp) end
  end
  if FAST then
    local t0c = slot_addr(0x0C) + 0x0C
    if slot_fn(0x0C) == 0x02053570 then
      poke(t0c + 0x23, 0)
    end
  end
end

local cfg = (SCENE and SCENE ~= "") and SCENES[SCENE] or nil
local warped = (SCENE == nil or SCENE == "")
if not warped and not cfg then error("warp.lua: no scene " .. tostring(SCENE)) end

local boot_step = 0
local ready_frame = nil
local flag_hit_frame = nil
local press_idx = 1
local afp_idx = 1
local mash_idx = 0
local last_mash = -999
local last_ok = nil

-- PROJECT 3: trigger() executes the scene transition once Mode Select is ready
local function trigger_from_mode_select(n)
  local k = cfg.kind
  if k == "mode_select" then
    warped = true
    ready_frame = n
    boot_step = 5
    L.log("WARP " .. SCENE .. " frame " .. n)
  elseif k == "story_select" then
    -- Enter Story Mode New Game / Continue screen (0x0203DFCC -> sub 3) directly with valid saved-location indices
    local sav_ptr = peek32(0x022CFAF4)
    if sav_ptr ~= 0 then poke(sav_ptr + 0x320, 1) end
    poke32(0x0230EACC, 1)
    poke32(0x0230EAE4, 15)
    poke32(0x0230EAD8, 15)
    poke16(T08 + 2, 2) -- 0x0203DFCC draws はじめから / つづきから and transitions to sub 3
    warped = true
    ready_frame = n
    boot_step = 5
    L.log("WARP " .. SCENE .. " frame " .. n)
  elseif k == "wireless" then
    poke16(T08 + 2, 14) -- 0x0203E8D0 -> spawns s2C (0x02029988)
    warped = true
    ready_frame = n
    boot_step = 5
    L.log("WARP " .. SCENE .. " frame " .. n)
  elseif k == "fortune" then
    poke16(T08 + 2, 18) -- 0x0203E938 -> spawns s2D (0x0207D160)
    warped = true
    ready_frame = n
    boot_step = 5
    L.log("WARP " .. SCENE .. " frame " .. n)
  else
    poke16(T08 + 2, 5) -- NewGameInit (0x02033D24)
    boot_step = 3
  end
end

L.on_frame(function(n)
  cheats()

  if not warped then
    local s8_st  = peek16(T08)
    local s8_sub = peek16(T08 + 2)

    if boot_step == 0 and s8_st == 2 and s8_sub == 3 and slot_active(8) then
      L.press("t128,96", 6) -- skip opening movie
      boot_step = 1
    elseif boot_step == 1 and s8_st == 3 and s8_sub == 2 and slot_active(8) then
      if cfg.kind == "title" then
        warped = true
        ready_frame = n
        boot_step = 5
        L.log("WARP " .. SCENE .. " frame " .. n)
      else
        L.press("t128,96", 6) -- enter Mode Select
        boot_step = 2
      end
    elseif boot_step == 2 and peek(SAFE_ADDR) == SAFE_VAL and s8_sub == 0 and slot_idle(8) then
      trigger_from_mode_select(n)
    elseif boot_step == 3 and s8_st == 5 and s8_sub == 9 then
      poke32(0x0230EACC, 0)
      poke32(0x0230EAC4, 0)
      if cfg.rich then fill_rich_state(cfg) end
      if cfg.kind == "event" then
        poke(0x0230EAC0, 0)
        poke(0x0230EAC1, 0)
        boot_step = 4
      else
        poke(0x0230EAC0, cfg.world or 2)
        poke(0x0230EAC1, cfg.stage or 2)
        if cfg.kind == "world" then
          warped = true
          ready_frame = n
          boot_step = 5
          L.log("WARP " .. SCENE .. " frame " .. n)
        else
          boot_step = 4
        end
      end
    elseif boot_step == 4 then
      if cfg.kind == "event" then
        if slot_fn(0x1D) == 0x02056DE0 and peek16(T1D) == 0 then
          poke16(T1D + 4, cfg.bin_idx)
          warped = true
          ready_frame = n
          boot_step = 5
          L.log("WARP " .. SCENE .. " bin_idx=" .. cfg.bin_idx .. " frame " .. n)
        end
      elseif cfg.kind == "menu" then
        if slot_active(0x28) and peek16(T28) == 6 then
          poke16(T28, 7) -- open Story Pause Menu (slot 6)
          boot_step = 45
        end
      end
    elseif boot_step == 45 then
      -- Wait until Pause Menu has finished sub 0 init and is idle in sub 1!
      if slot_idle(6) and peek16(T06) == 3 and peek16(T06 + 2) == 1 then
        if cfg.gallery_root then
          poke32(0x02312BD8, 0x020D5F44) -- switch menu pointer to Gallery submenu
          poke16(T06 + 2, 0)
          poke16(T06 + 4, 0)
        elseif cfg.sub then
          poke16(T06 + 2, cfg.sub)
          poke16(T06 + 4, 0)
        end
        warped = true
        ready_frame = n
        boot_step = 5
        L.log("WARP " .. SCENE .. " frame " .. n)
      end
    end
  elseif cfg and boot_step == 5 and ready_frame then
    if cfg.presses and press_idx <= #cfg.presses then
      local p = cfg.presses[press_idx]
      if n >= ready_frame + p[1] then
        L.press(p[2], p[3])
        press_idx = press_idx + 1
      end
    end
    if cfg.mash_a_until then
      local a, v = cfg.mash_a_until[1], cfg.mash_a_until[2]
      if peek(a) ~= v then
        if n >= ready_frame + 60 and n - last_mash >= 24 then
          local key = "a"
          if cfg.mash_seq then
            mash_idx = (mash_idx % #cfg.mash_seq) + 1
            key = cfg.mash_seq[mash_idx]
          elseif cfg.mash_key then
            key = cfg.mash_key
          end
          L.press(key, 6)
          last_mash = n
        end
      else
        if not flag_hit_frame then flag_hit_frame = n end
        if cfg.after_flag_presses and afp_idx <= #cfg.after_flag_presses then
          local p = cfg.after_flag_presses[afp_idx]
          if n >= flag_hit_frame + p[1] then
            L.press(p[2], p[3])
            afp_idx = afp_idx + 1
          end
        end
      end
    end
  end

  if SCENE_FLAG then
    local ok = warped and peek(SCENE_FLAG) == SCENE_VAL
    if ok ~= last_ok then
      L.log((ok and "SCENE_OK " or "SCENE_FAIL ") .. (SCENE or "-") .. " frame " .. n)
      last_ok = ok
    end
  end
end)
