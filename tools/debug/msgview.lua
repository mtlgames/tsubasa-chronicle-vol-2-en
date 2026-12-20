-- In-game String Viewer for Tsubasa Chronicle Vol. 2 (NDS).
-- Cold-boots into OP.bin, intercepts the dialogue task (slot 0x0C = 0x02053570) on the frame the event
-- interpreter (slot 0x1D = 0x02056DE0) spawns it (0x0C < 0x1D, so state 0 has not run yet!), swaps in any
-- dialogue msg_id (0..9979 across all 10 overlays ov9_01..ov9_10), rewinds the event PC by 4 bytes so the
-- next msg_id opens immediately after the box closes, logs "TEXT <hex id>" for textcover.py, and shoots
-- every page of every string in the game's real dialogue box!
--
-- Usage:
--   emu.py build/tsubasa2_en.nds --out work/qa/view_0 --script tools/debug/msgview.lua \
--          --var "MSG_FROM=0" --var "MSG_TO=19" --frames 20000 --sheet
--   emu.py build/tsubasa2_en.nds --out work/qa/view_sample --script tools/debug/msgview.lua \
--          --var "MSG_IDS={0,1,1100,2200,4400,6600,8800,9979}" --frames 10000 --sheet
-- Options:
--   MSG_FROM / MSG_TO : inclusive range of dialogue msg_ids (default 0..9)
--   MSG_IDS           : explicit Lua array of msg_ids (overrides MSG_FROM/MSG_TO)
--   NO_SHOT=1         : skip per-page PNG shots (log TEXT lines only for fast coverage)

local function peek(a) return memory.readbyte(a) end
local function poke(a, v) memory.writebyte(a, v) end
local function peek16(a) return memory.readwordsigned(a) end
local function poke16(a, v) memory.writeword(a, v) end
local function peek32(a) return memory.readdword(a) end
local function poke32(a, v) memory.writedword(a, v) end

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

local T08 = slot_addr(8) + 0x0C    -- Title / Mode Select
local T1D = slot_addr(0x1D) + 0x0C -- Event Interpreter (0x02056DE0)
local T0C = slot_addr(0x0C) + 0x0C -- Dialogue Box (0x02053570)

-- Build target ID list
local ids = {}
if MSG_IDS then
  for i = 1, #MSG_IDS do ids[i] = MSG_IDS[i] end
else
  local lo = MSG_FROM or 0
  local hi = MSG_TO or (lo + 9)
  for id = lo, hi do ids[#ids + 1] = id end
end
if #ids == 0 then error("msgview.lua: empty id list") end

local boot_step = 0
local idx = 0           -- 1-based index of currently displayed id in ids[]
local cur_id = nil
local page = 0
local shot_this_wait = false
local wait_frames = 0
local last_a = -999
local box_was_open = false
local shot_seq = 0
local msg_start_frame = 0
local MAX_MSG_FRAMES = 600 -- watchdog per message in case a control code hangs

L.on_frame(function(n)
  -- Phase 1: fast cold boot -> Mode Select -> New Game -> OP.bin
  if boot_step < 4 then
    local s8_st  = peek16(T08)
    local s8_sub = peek16(T08 + 2)
    if boot_step == 0 and s8_st == 2 and s8_sub == 3 and slot_active(8) then
      L.press("t128,96", 6)
      boot_step = 1
    elseif boot_step == 1 and s8_st == 3 and s8_sub == 2 and slot_active(8) then
      L.press("t128,96", 6)
      boot_step = 2
    elseif boot_step == 2 and s8_st == 5 and s8_sub == 0 and slot_idle(8) then
      poke16(T08 + 2, 5) -- NewGameInit
      boot_step = 3
    elseif boot_step == 3 and s8_st == 5 and s8_sub == 9 then
      poke32(0x0230EACC, 0)
      poke32(0x0230EAC4, 0)
      poke(0x0230EAC0, 0) -- World 1 Stage 1 -> OP.bin
      poke(0x0230EAC1, 0)
      boot_step = 4
      L.log("MSGVIEW booted frame " .. n .. " count=" .. #ids)
    end
    return
  end

  -- Phase 2: intercept dialogue box spawn & drive pages
  local fn0c = slot_fn(0x0C)
  if fn0c == 0x02053570 then
    local st = peek16(T0C)
    -- Speed up print rate (T1D + 6 = frames per glyph, T0C + 0x23 = wait timer)
    poke16(T1D + 6, 0)
    poke(T0C + 0x23, 0)

    if st == 0 and not box_was_open then
      -- Freshly spawned by s1D this frame, BEFORE s0C state 0 has executed!
      idx = idx + 1
      if idx > #ids then
        L.log("MSGVIEW done " .. #ids .. " strings frame " .. n)
        L.stop()
        return
      end
      cur_id = ids[idx]
      page = 0
      shot_this_wait = false
      wait_frames = 0
      msg_start_frame = n
      box_was_open = true
      -- Swap msg_id into slot 0x0C data + 2, and rewind s1D PC by 4 bytes so next dialogue repeats this op!
      poke16(T0C + 2, cur_id)
      if idx < #ids then
        poke32(T1D + 8, peek32(T1D + 8) - 4)
      end
      L.log(string.format("TEXT %04X", cur_id))
      L.log(string.format("MSG %d frame %d", cur_id, n))
      return
    end

    if box_was_open then
      if st == 2 or st == 5 or st == 6 then
        -- Waiting for player input (page break=2, clear=5, end-of-string=6).
        -- When taking screenshots, wait 22 frames so [fx8] 20-frame pop-in bounce settles cleanly.
        local settle = NO_SHOT and 2 or 22
        wait_frames = wait_frames + 1
        if wait_frames == settle and not shot_this_wait then
          page = page + 1
          shot_this_wait = true
          if not NO_SHOT then
            shot_seq = shot_seq + 1
            L.shot(string.format("f%06d.png", cur_id * 10 + math.min(page, 9)))
          end
        end
        if wait_frames >= settle + 1 and n - last_a >= 8 then
          L.press("a", 4)
          last_a = n
        end
      elseif st == 7 then
        -- Auto-advance timer ({C0_1}): shoot once, then expire timer immediately
        if not shot_this_wait then
          page = page + 1
          shot_this_wait = true
          if not NO_SHOT then
            shot_seq = shot_seq + 1
            L.shot(string.format("f%06d.png", cur_id * 10 + math.min(page, 9)))
          end
          poke(T0C + 0x3A, 1)
        end
      elseif st == -1 then
        -- Closing (handles strings that finish without pausing)
        if page == 0 and not NO_SHOT then
          page = 1
          L.shot(string.format("f%06d.png", cur_id * 10 + 1))
        end
      else
        -- Printing next page
        shot_this_wait = false
        wait_frames = 0
      end

      -- Watchdog if a message uses an unusual wait state
      if n - msg_start_frame > MAX_MSG_FRAMES then
        L.log(string.format("MSG_TIMEOUT %d st=%d frame=%d", cur_id, st, n))
        if page == 0 and not NO_SHOT then
          L.shot(string.format("f%06d.png", cur_id * 10 + 1))
        end
        poke16(T0C, -1)
        msg_start_frame = n
      end
    end
  else
    -- Dialogue box closed
    if box_was_open then
      box_was_open = false
      if idx >= #ids then
        L.log("MSGVIEW done " .. #ids .. " strings frame " .. n)
        L.stop()
        return
      end
    end
  end
end)
