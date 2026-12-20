"""Phase 2 done-when check: regenerate edited save fixtures, run scene_states.py regen with --sav-cases,
and verify the in-game string viewer (msgview.lua) across multiple dialogue overlays.

No shell substitution, so it runs identically from any shell or harness.
    python -X utf8 tools/debug/phase2_check.py
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "tools"))
from skill import SCRIPTS  # noqa: E402

PY = [sys.executable, "-X", "utf8"]
SAV_DIR = ROOT / "work" / "saves"
BASE_SAV = SAV_DIR / "base.dsv"
SAV_ROUTE = "180 -;6 t128,96;320 -;6 t128,96;200 -;6 t128,48;140 -;6 t128,74;260 -"


def run(cmd):
    print("$", " ".join(str(c) for c in cmd), flush=True)
    rc = subprocess.call(cmd, cwd=ROOT)
    if rc != 0:
        sys.exit(rc)


def ensure_base_save():
    if BASE_SAV.is_file():
        return
    # Generate a genuine game-written .dsv by warping to the Save Menu and tapping セーブ (128, 95)
    out = ROOT / "work" / "qa" / "base_save_gen"
    lua = out / "_make_save.lua"
    out.mkdir(parents=True, exist_ok=True)
    lua.write_text(
        'local done = false\n'
        'L.on_frame(function(n)\n'
        '  if not done and n == 1020 then L.press("t128,95", 6); done = true end\n'
        'end)\n',
        encoding="utf-8",
    )
    run(PY + [
        os.path.join(SCRIPTS, "emu.py"), "build/tsubasa2_en.nds",
        "--out", str(out),
        "--script", "tools/debug/warp.lua",
        "--script", str(lua),
        "--var", "SCENE='menu_save'",
        "--frames", "1300",
    ])
    dsv = out / "tsubasa2_en.dsv"
    if not dsv.is_file():
        sys.exit(f"failed to generate game-written base save at {dsv}")
    shutil.copy2(dsv, BASE_SAV)


def main():
    SAV_DIR.mkdir(parents=True, exist_ok=True)
    ensure_base_save()
    # 1. Build 3 edited save fixtures from the game-written base save
    run(PY + ["tools/debug/save.py", str(BASE_SAV), "--verify"])
    run(PY + ["tools/debug/save.py", str(BASE_SAV), "-o", "work/saves/test_ch1_outo.dsv",
              "--world", "0", "--stage", "1", "--level", "10", "--maxhp", "120", "--money", "12345"])
    run(PY + ["tools/debug/save.py", str(BASE_SAV), "-o", "work/saves/test_ch3_rich.dsv",
              "--world", "2", "--stage", "2", "--stress"])
    run(PY + ["tools/debug/save.py", str(BASE_SAV), "-o", "work/saves/test_ch9_late.dsv",
              "--world", "8", "--stage", "0", "--level", "50", "--maxhp", "500",
              "--money", "77777", "--clear", "1", "--unlock-events"])

    # 2. Regenerate all scenes + boot-check edited saves through Continue onto World Map (0x022CE788=0x06)
    run(PY + [
        os.path.join(SCRIPTS, "scene_states.py"), "regen", "tools/debug/scenes.tsv",
        "--rom", "build/tsubasa2_en.nds",
        "--warp", "tools/debug/warp.lua",
        "--out", "work/states",
        "--jobs", "6",
        "--sav-cases", "work/saves/test_*.dsv",
        "--sav-route", SAV_ROUTE,
        "--sav-flag", "0x022CE788=0x06",
    ])

    # 3. Verify string viewer across 5 overlays (ov9_01, ov9_10, ov9_07, ov9_05, ov9_02)
    view_out = ROOT / "work" / "qa" / "msgview_check"
    run(PY + [
        os.path.join(SCRIPTS, "emu.py"), "build/tsubasa2_en.nds",
        "--out", str(view_out),
        "--script", "tools/debug/msgview.lua",
        "--var", "MSG_IDS={0,1,1100,4400,9979}",
        "--frames", "3000",
        "--smoke",
    ])
    log_text = (view_out / "log.txt").read_text(encoding="utf-8")
    for expected in ("TEXT 0000", "TEXT 0001", "TEXT 044C", "TEXT 1130", "TEXT 26FB", "MSGVIEW done 5 strings"):
        if expected not in log_text:
            sys.exit(f"msgview check failed: missing {expected!r} in {view_out / 'log.txt'}")
    print("phase2_check: all scenes, edited saves, and string viewer OK!")


if __name__ == "__main__":
    main()
