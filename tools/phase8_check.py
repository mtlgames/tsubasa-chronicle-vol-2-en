"""Phase 8 done-when check for Tsubasa Chronicle Vol. 2 (NDS).

Verifies all Phase 8 criteria from SKILL.md:
  1. Build check (`tools/check.py`: unit tests, strict lint, rectcover, boxes)
  2. Cold-boot smoke test (`emu.py build/tsubasa2_en.nds --route tools/routes/boot.txt --smoke`)
  3. Choice and centred box ink symmetry (`tools/inkbox_check.py`)
  4. Stress save checksum integrity (`tools/debug/save.py --verify`)
  5. Live emulator text coverage (`textcover.py work/qa/cover build/strings.tsv --waive docs/text_unshown.tsv`)
  6. Visual QA gate (`qa_gate.py check work/qa/manifest.tsv work/qa/verdicts`)
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402
SKILL = Path(SKILL)

PY = [sys.executable, "-X", "utf8"]
ROM = ROOT / "build" / "tsubasa2_en.nds"


def run(label, cmd):
    print(f"$ {label}", flush=True)
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode != 0:
        sys.exit(f"phase8_check failed at: {label} (exit {r.returncode})")


def main():
    if not ROM.exists():
        sys.exit(f"missing {ROM}; run `python -X utf8 build.py` first")

    run("tools/check.py", PY + [str(ROOT / "tools" / "check.py")])
    run(
        "emu.py --smoke",
        PY + [
            str(SKILL / "scripts" / "emu.py"),
            str(ROM),
            "--out", str(ROOT / "work" / "qa" / "smoke"),
            "--route", str(ROOT / "tools" / "routes" / "boot.txt"),
            "--smoke",
        ],
    )
    run("tools/inkbox_check.py", PY + [str(ROOT / "tools" / "inkbox_check.py")])
    for sav in ("stress_max.dsv", "stress_low.dsv"):
        p = ROOT / "work" / "saves" / sav
        if not p.exists():
            sys.exit(f"missing stress save: {p}")
        run(f"save.py --verify {sav}", PY + [str(ROOT / "tools" / "debug" / "save.py"), str(p), "--verify"])
    run(
        "textcover.py",
        PY + [
            str(SKILL / "scripts" / "textcover.py"),
            str(ROOT / "work" / "qa" / "cover"),
            str(ROOT / "build" / "strings.tsv"),
            "--waive", str(ROOT / "docs" / "text_unshown.tsv"),
        ],
    )
    run(
        "qa_gate.py check",
        PY + [
            str(SKILL / "scripts" / "qa_gate.py"),
            "check",
            str(ROOT / "work" / "qa" / "manifest.tsv"),
            str(ROOT / "work" / "qa" / "verdicts"),
        ],
    )
    print("phase8_check: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
