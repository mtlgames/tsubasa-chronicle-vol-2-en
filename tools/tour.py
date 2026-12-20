"""Headless cold-boot QA tour runner for Tsubasa Chronicle Vol. 2 (NDS).

Runs all 48 scenes from tools/debug/scenes.tsv, stress saves (stress_max, stress_low), and targeted
dialogue viewer checks (msgview_special) on build/tsubasa2_en.nds (or the original JP ROM with --jp).
Built on $SKILL/scripts/pool.py (worker cap, timeouts, automatic retry, input-hash skip).

Usage:
    python -X utf8 tools/tour.py                           # EN tour -> work/qa/tour
    python -X utf8 tools/tour.py --jp                      # JP reference tour -> work/qa/tour_jp
    python -X utf8 tools/tour.py shop_items menu_items     # scoped re-tour of named scenes only
    python -X utf8 tools/tour.py --force                   # ignore cached markers
"""
import argparse
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402
SKILL = Path(SKILL)
sys.path.append(str(SKILL / "scripts"))
import pool  # noqa: E402

PY = [sys.executable, "-X", "utf8"]
EMU = str(SKILL / "scripts" / "emu.py")
SHEET = str(SKILL / "scripts" / "sheet.py")
EN_ROM = ROOT / "build" / "tsubasa2_en.nds"
JP_ROM = ROOT / "rom" / "Tsubasa Chronicle Vol. 2 (Japan).nds"
SCENES_TSV = ROOT / "tools" / "debug" / "scenes.tsv"
WARP_LUA = ROOT / "tools" / "debug" / "warp.lua"
MSGVIEW_LUA = ROOT / "tools" / "debug" / "msgview.lua"

DIALOGUE_SCENES = {
    "ch0_opening", "ch1_outo_event", "ch2_koryo_event", "ch3_event",
    "ch4_event", "ch5_event", "ch6_event", "ch7_event", "ch8_event",
    "ch9_event", "gallery_event", "cafe_event", "battle_lose",
}
MULTI_SCENES = {
    "mokona_fortune_result", "battle_active", "credits",
    "shop_items", "shop_cards", "cafe_menu",
    "menu_items", "menu_deck_edit", "menu_card_album",
    "menu_gallery_char", "menu_gallery_bgm", "menu_gallery_event",
}
# Targeted dialogue IDs: [fx4] items from status.md + Phase 7 review Rule 3/4/color cases
SPECIAL_MSG_IDS = [27, 45, 142, 1147, 2008, 2524, 3122, 4112, 4171, 4197, 4983, 5374, 5438]


def load_scenes():
    out = []
    for line in SCENES_TSV.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, flag, frames = line.split("\t")[:3]
        out.append((name, flag, int(frames)))
    return out


def file_sha1(path: Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def run_sheet(args):
    r = subprocess.run(PY + [SHEET] + args, cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"sheet.py failed ({r.returncode}): {r.stdout}\n{r.stderr}")


def _warp_frame(raw_dir: Path, default: int = 650) -> int:
    log_f = raw_dir / "log.txt"
    if not log_f.exists():
        return default
    for line in log_f.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("WARP ") and " frame " in line:
            try:
                return int(line.rsplit(" frame ", 1)[1].strip())
            except ValueError:
                pass
    return default


def _post_warp_shots(raw_dir: Path, min_offset: int = 60, keep_tail: int = 12):
    wf = _warp_frame(raw_dir)
    min_f = wf + min_offset
    shots = []
    for p in sorted(raw_dir.glob("f*.png")):
        try:
            fn = int(p.stem[1:])
        except ValueError:
            continue
        if fn >= min_f:
            shots.append(p)
    if len(shots) > keep_tail:
        shots = shots[-keep_tail:]
    return shots


def build_scene_sheets(name, frames, raw_dir: Path, out_dir: Path):
    final_png = raw_dir / "final.png"
    if not final_png.exists():
        raise RuntimeError(f"{name}: missing {final_png}")

    if name in DIALOGUE_SCENES:
        # 1. Zoomed 2x dialogue box + nameplate crop (top screen bottom half: y=116..192), post-warp frames only
        shot_files = _post_warp_shots(raw_dir, min_offset=40, keep_tail=10)
        src = [str(p) for p in shot_files] + [str(final_png)]
        tmp = raw_dir / "dlg_sheet.png"
        run_sheet(src + ["--crop", "0,116,256,76", "--zoom", "2", "--cols", "2",
                         "--changed", "0.01", "--max", "8", "--out", str(tmp)])
        if tmp.exists():
            shutil.copy2(tmp, out_dir / f"{name}_dlg.png")
        # 2. Full screen context at 2x zoom (post-warp frames only, ending on final.png)
        tmp_full = raw_dir / "full_sheet.png"
        run_sheet(src[-4:] + ["--zoom", "2", "--cols", "2", "--changed", "0.04", "--max", "4", "--out", str(tmp_full)])
        if tmp_full.exists():
            shutil.copy2(tmp_full, out_dir / f"{name}.png")
    elif name in MULTI_SCENES:
        # Take only the latest post-warp frames ending at final.png so boot/title/map-load frames never crowd the sheet
        min_off = 550 if name in ("battle_active", "shop_items", "shop_cards", "cafe_menu", "mokona_fortune_result") else 120
        shot_files = _post_warp_shots(raw_dir, min_offset=min_off, keep_tail=6)
        src = [str(p) for p in shot_files[-3:]] + [str(final_png)]
        tmp = raw_dir / "multi_sheet.png"
        run_sheet(src + ["--zoom", "2", "--cols", "2", "--changed", "0.03", "--max", "4", "--out", str(tmp)])
        if tmp.exists():
            shutil.copy2(tmp, out_dir / f"{name}.png")
        # Also keep a 2x zoomed copy of final.png for crisp single-frame detail review
        run_sheet([str(final_png), "--zoom", "2", "--out", str(out_dir / f"{name}_final.png")])
    else:
        # Static / single-screen scene: 2x zoomed final frame (512x768) for crystal-clear reading
        run_sheet([str(final_png), "--zoom", "2", "--out", str(out_dir / f"{name}.png")])


def run_warp_scene(name, frames, rom: Path, raw_root: Path, out_dir: Path, timeout: int) -> int:
    raw_dir = raw_root / name
    if raw_dir.exists():
        shutil.rmtree(raw_dir, ignore_errors=True)
    raw_dir.mkdir(parents=True, exist_ok=True)

    run_frames = frames
    cmd = PY + [EMU, str(rom), "--out", str(raw_dir), "--script", str(WARP_LUA),
                "--var", f"SCENE='{name}'"]
    if name in DIALOGUE_SCENES:
        cmd += ["--frames", str(run_frames), "--shot-every", "75", "--stall", "300"]
    elif name in MULTI_SCENES:
        if name == "credits":
            run_frames = max(frames, 1600)
            cmd += ["--frames", str(run_frames), "--shot-every", "120", "--stall", "300"]
        elif name == "battle_active":
            run_frames = max(frames, 2100)
            cmd += ["--frames", str(run_frames), "--shot-every", "90", "--stall", "300"]
        else:
            cmd += ["--frames", str(run_frames), "--shot-every", "120", "--stall", "300"]
    else:
        cmd += ["--frames", str(run_frames), "--stall", "300"]

    code = pool.run_cmd(cmd, raw_dir / "emu_run.log", timeout)
    if code != 0:
        return code
    try:
        build_scene_sheets(name, run_frames, raw_dir, out_dir)
    except Exception as exc:
        (raw_dir / "sheet_err.log").write_text(str(exc) + "\n", encoding="utf-8")
        return 1
    return 0


def run_stress_case(name, sav_path: Path, rom: Path, raw_root: Path, out_dir: Path, timeout: int) -> int:
    raw_dir = raw_root / name
    if raw_dir.exists():
        shutil.rmtree(raw_dir, ignore_errors=True)
    raw_dir.mkdir(parents=True, exist_ok=True)
    if not sav_path.exists():
        # Regenerate from base.dsv on the fly
        base = ROOT / "work" / "saves" / "base.dsv"
        args = [str(base), "-o", str(sav_path)]
        if name == "stress_max":
            args += ["--world", "0", "--stage", "1", "--stress"]
        else:
            args += ["--world", "0", "--stage", "1", "--level", "1", "--hp", "1", "--maxhp", "1", "--money", "0", "--clear", "0"]
        subprocess.run(PY + [str(ROOT / "tools/debug/save.py")] + args, cwd=ROOT, check=True)

    # Cold-boot route through Title -> Mode Select -> Story Mode -> Continue -> World Map -> Pause Menu -> Items
    # (uses --sav, no savestates! Continue button is at t128,74; Menu button on world 0 stage 1 is at t220,8.)
    sav_boot = "180 -;6 t128,96;320 -;6 t128,96;200 -;6 t128,48;140 -;6 t128,74;340 -;"
    if name == "stress_max":
        route = sav_boot + "6 t220,8;100 -;6 t96,44;50 -;6 t224,44;90 -;6 t96,44;80 -"
        frames = 1660
    else:
        route = sav_boot + "6 t220,8;100 -"
        frames = 1380

    cmd = PY + [EMU, str(rom), "--out", str(raw_dir), "--sav", str(sav_path),
                "--route-str", route, "--frames", str(frames), "--shot-every", "120", "--stall", "300"]
    code = pool.run_cmd(cmd, raw_dir / "emu_run.log", timeout)
    if code != 0:
        return code
    try:
        shots = sorted(raw_dir.glob("f*.png"))
        src = [str(p) for p in shots[-3:]] + [str(raw_dir / "final.png")]
        run_sheet(src + ["--zoom", "2", "--cols", "2", "--changed", "0.03", "--max", "4",
                         "--out", str(out_dir / f"{name}.png")])
        # Zoomed 2x crop of bottom screen (all status/number/item fields)
        run_sheet([str(raw_dir / "final.png"), "--crop", "0,192,256,192", "--zoom", "2",
                   "--out", str(out_dir / f"{name}_zoom.png")])
    except Exception as exc:
        (raw_dir / "sheet_err.log").write_text(str(exc) + "\n", encoding="utf-8")
        return 1
    return 0


def run_msgview_special(rom: Path, raw_root: Path, out_dir: Path, timeout: int) -> int:
    name = "msgview_special"
    raw_dir = raw_root / name
    if raw_dir.exists():
        shutil.rmtree(raw_dir, ignore_errors=True)
    raw_dir.mkdir(parents=True, exist_ok=True)
    lua_ids = "{" + ",".join(str(x) for x in SPECIAL_MSG_IDS) + "}"
    cmd = PY + [EMU, str(rom), "--out", str(raw_dir), "--script", str(MSGVIEW_LUA),
                "--var", f"MSG_IDS={lua_ids}", "--frames", "6000", "--stall", "300"]
    code = pool.run_cmd(cmd, raw_dir / "emu_run.log", timeout)
    if code != 0:
        return code
    shots = sorted(raw_dir.glob("f*.png"))
    if not shots:
        return 1
    try:
        # Produce zoomed 2x dialogue box sheets (up to 10 panels per sheet)
        per_page = 10
        for p_idx in range(0, len(shots), per_page):
            chunk = [str(p) for p in shots[p_idx:p_idx + per_page]]
            suffix = "" if p_idx == 0 else f"_{p_idx // per_page + 1}"
            run_sheet(chunk + ["--crop", "0,116,256,76", "--zoom", "2", "--cols", "2",
                               "--max", str(per_page), "--out", str(out_dir / f"{name}{suffix}.png")])
    except Exception as exc:
        (raw_dir / "sheet_err.log").write_text(str(exc) + "\n", encoding="utf-8")
        return 1
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scenes", nargs="*", help="optional subset of scene names to run")
    ap.add_argument("--jp", action="store_true", help="run reference tour on original JP ROM -> work/qa/tour_jp")
    ap.add_argument("--rom", type=Path, help="override ROM path")
    ap.add_argument("--out", type=Path, help="override output sheets directory")
    ap.add_argument("--jobs", type=int, default=4, help="parallel DeSmuME workers (default 4)")
    ap.add_argument("--timeout", type=int, default=240, help="per-scene timeout in seconds")
    ap.add_argument("--force", action="store_true", help="rerun even if marker matches")
    args = ap.parse_args(argv)

    rom = args.rom or (JP_ROM if args.jp else EN_ROM)
    out_dir = args.out or (ROOT / ("work/qa/tour_jp" if args.jp else "work/qa/tour"))
    raw_root = out_dir.parent / (out_dir.name + "_raw")
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_root.mkdir(parents=True, exist_ok=True)

    scenes = load_scenes()
    scene_map = {n: f for n, _, f in scenes}
    all_names = [n for n, _, _ in scenes] + ["stress_max", "stress_low", "msgview_special"]
    want = args.scenes if args.scenes else all_names
    unknown = [n for n in want if n not in scene_map and n not in ("stress_max", "stress_low", "msgview_special")]
    if unknown:
        sys.exit(f"unknown scenes: {unknown}")

    rom_h = file_sha1(rom)
    warp_h = file_sha1(WARP_LUA)
    msg_h = file_sha1(MSGVIEW_LUA)
    print(f"tour: rom={rom.name} ({rom_h}) -> {out_dir.relative_to(ROOT)} ({len(want)} jobs, {args.jobs} workers)", flush=True)

    def job_key(n):
        if args.force:
            return f"force-{rom_h}-{n}"
        if n == "msgview_special":
            return f"{rom_h}-{msg_h}-v2-{','.join(map(str, SPECIAL_MSG_IDS))}"
        if n in ("stress_max", "stress_low"):
            return f"{rom_h}-stress-{n}-v2"
        return f"{rom_h}-{warp_h}-v2-{scene_map[n]}"

    def job_marker(n):
        return raw_root / n / "done.marker"

    def job_cost(n):
        if n == "msgview_special":
            return 4000
        if n in ("stress_max", "stress_low"):
            return 1500
        return scene_map[n]

    def run_one(n):
        if n == "msgview_special":
            return run_msgview_special(rom, raw_root, out_dir, args.timeout)
        if n in ("stress_max", "stress_low"):
            return run_stress_case(n, ROOT / "work/saves" / f"{n}.dsv", rom, raw_root, out_dir, args.timeout)
        return run_warp_scene(n, scene_map[n], rom, raw_root, out_dir, args.timeout)

    res = pool.run_pool(want, run_one, workers=args.jobs,
                        key=None if args.force else job_key,
                        marker=None if args.force else job_marker,
                        retries=1, cost=job_cost)
    ok = sum(1 for v in res.values() if v == "ok")
    skip = sum(1 for v in res.values() if v == "skipped")
    bad = {k: v for k, v in res.items() if v not in ("ok", "skipped")}
    print(f"tour done: {ok} ok, {skip} skipped, {len(bad)} failed", flush=True)
    for k, v in sorted(bad.items()):
        print(f"  FAIL {k}: {v}", flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
