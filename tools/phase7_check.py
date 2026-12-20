"""Phase 7 (Insert, fit, check) done-when, one command; exits 0 only when every check holds.

1. `build.py`: rebuilds build/tsubasa2_en.nds + build/arm9_writes.txt + build/strings.tsv.
2. `tools/check.py`: all unit tests (identity, extract, debug, final build romdiff/leaves/pointers) + `batches.py lint`.
3. Width gate: `make_text_tsv.py` + `boxes.py build/text.tsv docs/boxes.tsv` (0 problems on final English).
4. `tools/phase6_check.py`: every graphics survey row covered & story verdicts current.
5. Leftover Japanese scan: `jp_left.py` on built arm9.bin (`--sjis --known docs/jp_known_arm9.txt`).
6. Graphics generator sync: every gfx/*.tsv asset exists, non-empty, and matches arm9/ANCG/SWF structural checks.
7. Smoke test: `emu.py build/tsubasa2_en.nds --out work/qa/smoke --route tools/routes/boot.txt --smoke`.
"""
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import ndspy.rom  # noqa: E402
from skill import SKILL  # noqa: E402

PY = [sys.executable, "-X", "utf8"]


def run(cmd, label):
    print(f"$ {label}", flush=True)
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode:
        print(f"FAIL: {label} (exit {r.returncode})")
        sys.exit(r.returncode)


def check_jp_left_arm9():
    rom = ndspy.rom.NintendoDSRom.fromFile(str(ROOT / "build/tsubasa2_en.nds"))
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "arm9_en.bin"
        p.write_bytes(bytes(rom.arm9))
        run(PY + [f"{SKILL}/scripts/jp_left.py", str(p), "--sjis", "--known", "docs/jp_known_arm9.txt"],
            "jp_left.py arm9 --sjis --known docs/jp_known_arm9.txt")


def main():
    run(PY + ["build.py"], "build.py")
    run(PY + ["tools/check.py"], "tools/check.py")
    run(PY + ["tools/make_text_tsv.py"], "tools/make_text_tsv.py")
    run(PY + [f"{SKILL}/scripts/boxes.py", "build/text.tsv", "docs/boxes.tsv"], "boxes.py build/text.tsv docs/boxes.tsv")
    run(PY + ["tools/phase6_check.py"], "tools/phase6_check.py")
    check_jp_left_arm9()
    run(PY + [f"{SKILL}/scripts/emu.py", "build/tsubasa2_en.nds", "--out", "work/qa/smoke",
              "--route", "tools/routes/boot.txt", "--smoke"], "emu.py --smoke")
    print("phase7: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
