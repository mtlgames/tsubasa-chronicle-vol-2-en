"""Build build/tsubasa2_en.nds from the original dump (checked against rom.sha1 first).

    python -X utf8 build.py

shortcut: copies the dump unchanged until phase 3 (identity rebuild) and later phases add the repack and patches.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROM = ROOT / "rom" / "Tsubasa Chronicle Vol. 2 (Japan).nds"
OUT = ROOT / "build" / "tsubasa2_en.nds"

if subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools/check_rom.py")]).returncode:
    sys.exit(1)
OUT.parent.mkdir(exist_ok=True)
shutil.copyfile(ROM, OUT)
print("built", OUT.relative_to(ROOT))
