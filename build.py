"""Build build/tsubasa2_en.nds from the original dump (checked against rom.sha1 first).

    python -X utf8 build.py [--out PATH]

Loads the dump with ndspy (header, ARM9 + post-data, both overlay tables, overlays, ARM7, FNT/FAT, icon/banner and
all 3,610 NitroFS files including SWF_DATA.R00 and bmp/*.ancg), then repacks it with tools/ndsrom.py's save().
With no edits the repack is byte-identical to the original dump; later phases insert text, overlays, code patches
and redrawn graphics before repacking.
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROM = ROOT / "rom" / "Tsubasa Chronicle Vol. 2 (Japan).nds"
OUT = ROOT / "build" / "tsubasa2_en.nds"

sys.path.insert(0, str(ROOT / "tools"))
import ndspy.rom  # noqa: E402
import ndsrom  # noqa: E402


def check_dump():
    if subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools/check_rom.py")]).returncode:
        raise SystemExit(1)


def build_bytes(orig=None):
    """Unpack the dump and repack it (no edits yet); returns the full cart image."""
    if orig is None:
        check_dump()
        orig = ROM.read_bytes()
    rom = ndspy.rom.NintendoDSRom(orig)
    # Later phases: apply script/gfx/asm edits to rom.files / rom.arm9 here, then ndsrom.save repacks.
    return ndsrom.save(rom, orig)


def build(out=OUT):
    data = build_bytes()
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    return out


def build_final(out=OUT):
    """Build the translated English ROM (script/*.json en + digraph font + wireless prompts)."""
    check_dump()
    import final_build
    return final_build.build_final(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--identity", action="store_true", help="no-edit identity repack (phase 3 test)")
    args = ap.parse_args(argv)
    out = build(args.out) if args.identity else build_final(args.out)
    print("built", out.relative_to(ROOT) if out.is_relative_to(ROOT) else out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
