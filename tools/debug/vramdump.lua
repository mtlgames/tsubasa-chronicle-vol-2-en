-- Dump OAM (main+sub), OBJ VRAM (main 0x06400000, sub 0x06600000) and palettes at frame DUMP_AT to DUMP_DIR.
-- python emu.py ROM --out DIR --state-in S --frames N --script tools/debug/vramdump.lua --var "DUMP_AT=30" --var "DUMP_DIR='C:/x'"
local function dump(path, lo, n)
  local f = io.open(path, "wb")
  local t = {}
  for i = 0, n - 1 do
    t[#t + 1] = string.char(memory.readbyte(lo + i))
    if #t == 4096 then f:write(table.concat(t)); t = {} end
  end
  f:write(table.concat(t)); f:close()
end
L.on_frame(function(n)
  if n == (DUMP_AT or 30) then
    local d = DUMP_DIR or "."
    dump(d .. "/oam.bin", 0x07000000, 0x800)
    dump(d .. "/pal.bin", 0x05000000, 0x800)
    dump(d .. "/obj_main.bin", 0x06400000, 0x40000)
    dump(d .. "/obj_sub.bin", 0x06600000, 0x20000)
    dump(d .. "/regs.bin", 0x04000000, 0x1100)
    L.log("DUMPED " .. n)
    L.shot("dump")
  end
end)
