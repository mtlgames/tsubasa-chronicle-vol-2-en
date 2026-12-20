"""Run full in-game text coverage (all 9,980 dialogue + 1,532 UI strings) and verify via textcover.py.

- Dialogue (D0000..D9979): 10 parallel cold-boot blocks via tools/debug/msgview.lua (NO_SHOT=1)
  running through the real dialogue box task (0x02053570).
- UI (U0000..Uxxxx): 1 cold-boot run via tools/debug/uiview.lua (--debugger) passing all 1,532
  ov9_00 UI strings through the real UI blitter (0x020477D8 -> 0x020475CC -> 0x020227D0).
- Copies build/strings.tsv into work/qa/cover/strings.tsv so logs stay bound to the build's layout.
- Runs $SKILL/scripts/textcover.py work/qa/cover build/strings.tsv --waive docs/text_unshown.tsv.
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
TEXTCOVER = str(SKILL / "scripts" / "textcover.py")
ROM = ROOT / "build" / "tsubasa2_en.nds"
STRINGS = ROOT / "build" / "strings.tsv"
WAIVE = ROOT / "docs" / "text_unshown.tsv"
COVER_DIR = ROOT / "work" / "qa" / "cover"
MSGVIEW = ROOT / "tools" / "debug" / "msgview.lua"
UIVIEW = ROOT / "tools" / "debug" / "uiview.lua"
WARP = ROOT / "tools" / "debug" / "warp.lua"

DLG_TOTAL = 9980
BLOCK_SIZE = 1000


def file_sha1(path: Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jobs", type=int, default=4, help="parallel DeSmuME workers (default 4)")
    ap.add_argument("--timeout", type=int, default=480, help="per-block timeout in seconds")
    ap.add_argument("--force", action="store_true", help="rerun even if markers match")
    args = ap.parse_args(argv)

    if not ROM.exists() or not STRINGS.exists():
        sys.exit("Run `python -X utf8 build.py` first so build/tsubasa2_en.nds and build/strings.tsv exist.")

    COVER_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(STRINGS, COVER_DIR / "strings.tsv")

    rom_h = file_sha1(ROM)
    msg_h = file_sha1(MSGVIEW)
    ui_h = file_sha1(UIVIEW)
    eng_h = file_sha1(ROOT / "tools" / "engfont.py") + file_sha1(ROOT / "tools" / "final_build.py")

    blocks = []
    for start in range(0, DLG_TOTAL, BLOCK_SIZE):
        end = min(DLG_TOTAL - 1, start + BLOCK_SIZE - 1)
        blocks.append((f"dlg_{start:04d}_{end:04d}", start, end))
    names = ["ui_all"] + [b[0] for b in blocks]
    block_map = {b[0]: (b[1], b[2]) for b in blocks}

    dlg_h = hashlib.sha1(b"".join(p.read_bytes() for p in sorted((ROOT / "script").glob("dialogue_*.json")))).hexdigest()[:16]

    def job_key(n):
        if n == "ui_all":
            return f"{rom_h}-{ui_h}-ui"
        return f"{dlg_h}-{eng_h}-{msg_h}-{n}"

    def job_marker(n):
        return COVER_DIR / n / "done.marker"

    def job_cost(n):
        return 50000 if n != "ui_all" else 2000

    def run_one(n):
        out = COVER_DIR / n
        if out.exists():
            shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True, exist_ok=True)
        if n == "ui_all":
            cmd = PY + [
                EMU, str(ROM), "--out", str(out),
                "--script", str(WARP), "--script", str(UIVIEW),
                "--var", "SCENE='pause_menu'",
                "--var", f"STRINGS='{STRINGS.as_posix()}'",
                "--frames", "15000", "--stall", "300",
            ]
        else:
            lo, hi = block_map[n]
            # ~42 frames/string avg + ~600 boot; give generous headroom (90 frames/string)
            frames = 1200 + (hi - lo + 1) * 90
            cmd = PY + [
                EMU, str(ROM), "--out", str(out),
                "--script", str(MSGVIEW),
                "--var", f"MSG_FROM={lo}", "--var", f"MSG_TO={hi}",
                "--var", "NO_SHOT=1",
                "--frames", str(frames), "--stall", "300",
            ]
        code = pool.run_cmd(cmd, out / "emu_run.log", args.timeout)
        if code != 0:
            return code
        log_f = out / "log.txt"
        if not log_f.exists():
            return 1
        txt = log_f.read_text(encoding="utf-8", errors="replace")
        if n == "ui_all":
            return 0 if "UIVIEW done" in txt else 1
        return 0 if "MSGVIEW done" in txt else 1

    print(f"cover: running {len(names)} jobs ({args.jobs} workers) on {ROM.name} ({rom_h})", flush=True)
    res = pool.run_pool(names, run_one, workers=args.jobs,
                        key=None if args.force else job_key,
                        marker=None if args.force else job_marker,
                        retries=1, cost=job_cost)
    bad = {k: v for k, v in res.items() if v not in ("ok", "skipped")}
    print(f"cover jobs: {sum(v=='ok' for v in res.values())} ok, {sum(v=='skipped' for v in res.values())} skipped, {len(bad)} failed", flush=True)
    if bad:
        for k, v in sorted(bad.items()):
            print(f"  FAIL {k}: {v}")
        return 1

    r = subprocess.run(PY + [TEXTCOVER, str(COVER_DIR), str(STRINGS), "--waive", str(WAIVE)], cwd=ROOT)
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
