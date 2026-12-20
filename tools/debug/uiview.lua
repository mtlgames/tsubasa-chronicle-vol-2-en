-- In-game UI String Viewer / Coverage Runner for Tsubasa Chronicle Vol. 2 (NDS).
-- Cold-boots into Pause Menu (ov9_00 loaded at 0x023197E0), updates the literal pool pointer
-- at 0x02046D24 (loaded by 0x02046B80 into r0 for 0x02046B90: bl #0x20477d8) and retriggers
-- Pause Menu state 1 each frame so all 1,532 UI strings render through the real UI blitter
-- (0x020477D8 -> 0x020475CC -> 0x020227D0 -> 0x02022E90) at full JIT speed, logging TEXT <VA>.
--
-- Usage:
--   emu.py build/tsubasa2_en.nds --out work/qa/cover/ui_all \
--          --script tools/debug/warp.lua --script tools/debug/uiview.lua \
--          --var "SCENE='pause_menu'" --var "STRINGS='<abs>/build/strings.tsv'" --frames 4000

local strings_path = STRINGS or "build/strings.tsv"
local ui_addrs = {}
do
  local f = assert(io.open(strings_path, "r"), "uiview.lua: cannot open " .. strings_path)
  for line in f:lines() do
    local id, hex = line:match("^([^\t]+)\t([0-9A-Fa-f]+)")
    if id and id:sub(1, 1) == "U" then
      ui_addrs[#ui_addrs + 1] = tonumber(hex, 16)
    end
  end
  f:close()
end
if #ui_addrs == 0 then error("uiview.lua: no U* entries in " .. strings_path) end

local TASK_BASE = 0x022CD5FC
local T06 = TASK_BASE + 6 * 0x70 + 0x0C -- Pause Menu task data (0x022CD8A8)
local LIT_VA = 0x02046D24               -- Literal pool word for 0x02046B80 (ldr r0, [pc, #0x19c])

local idx = 0
local orig_va = nil

L.on_frame(function(n)
  local fn6 = memory.readdword(TASK_BASE + 6 * 0x70)
  if fn6 ~= 0x020469C8 then return end
  local st = memory.readwordsigned(T06)
  if st < 2 then return end

  if idx == 0 then
    orig_va = memory.readdword(LIT_VA)
  end
  idx = idx + 1
  if idx <= #ui_addrs then
    local va = ui_addrs[idx]
    memory.writedword(LIT_VA, va)
    memory.writeword(T06, 1) -- re-run state 1 -> calls 0x020477D8 on va
    L.log(string.format("TEXT %08X", va))
  else
    memory.writedword(LIT_VA, orig_va)
    L.log("UIVIEW done " .. #ui_addrs .. " strings frame " .. n)
    L.stop()
  end
end)
