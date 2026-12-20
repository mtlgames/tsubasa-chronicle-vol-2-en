"""Phase 6 (Translate) done-when, one command; exits 0 only when every part holds.

1. `batches.py lint`: every entry translated and clean (ids, tokens, widths, 2 lines/page, glossary).
2. Reviewer pass: every batch work/tl/bNNN.tsv has work/review/bNNN.md and work/review/bNNN.done (written once its
   Critical/Important findings are fixed or ruled).
3. Story pass: `qa_gate.py check work/qa/story/manifest.tsv work/qa/story/verdicts` (every chapter ok/fixed).
4. Graphics: every live survey key in docs/re/graphics.md sections 1-3 (bmp/*.ancg names, 0x0... VAs, swf:N chunk
   indices) has a row in gfx/*.tsv or a line in docs/gfx_kept.tsv (`key<TAB>reason`).
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(Path(__file__).parent))
from skill import SKILL  # noqa: E402

PY = [sys.executable, "-X", "utf8"]


def survey_keys():
    text = (ROOT / "docs/re/graphics.md").read_text(encoding="utf-8")
    live = text.split("## 4.")[0]  # sections 1-3: live assets (3: SWF_DATA.R00 chunks, keys swf:N)
    keys = set()
    for row in live.splitlines():
        if row.startswith("| `swf:"):
            for a, b in re.findall(r"`swf:(\d+)`(?:\.\.`swf:(\d+)`)?", row.split("|")[1]):
                keys |= {f"swf:{n}" for n in range(int(a), int(b or a) + 1)}
    for row in live.splitlines():
        if not row.startswith("| `"):
            continue
        first = row.split("|")[1]
        keys |= {f"bmp/{n}" for n in re.findall(r"`([^`/]+\.ancg)`", first)}
        keys |= {v.upper().replace("0X", "0x") for v in re.findall(r"`(0x[0-9A-Fa-f]{8})`", first)}
    return keys


def gfx_keys():
    done = set()
    for tsv in (ROOT / "gfx").glob("*.tsv"):
        for line in tsv.read_text(encoding="utf-8").splitlines():
            c = line.split("\t")
            if len(c) > 2 and c[0] == "swf":
                done.add(f"swf:{int(c[1])}")
            elif len(c) > 2 and c[0] in ("ancg", "arm9"):
                done.add(c[1].strip() if c[0] == "ancg" else c[1].strip().upper().replace("0X", "0x"))
    kept = ROOT / "docs/gfx_kept.tsv"
    if kept.exists():
        done |= {l.split("\t")[0].strip().replace("0X", "0x") for l in kept.read_text(encoding="utf-8").splitlines()
                 if l.strip() and not l.startswith("#")}
    return done


def main():
    bad = []
    if subprocess.run(PY + ["tools/batches.py", "lint"], cwd=ROOT, stdout=subprocess.DEVNULL).returncode:
        bad.append("batches.py lint fails")
    for b in sorted((ROOT / "work/tl").glob("b[0-9][0-9][0-9].tsv")):
        for ext in ("md", "done"):
            if not (ROOT / f"work/review/{b.stem}.{ext}").exists():
                bad.append(f"review: work/review/{b.stem}.{ext} missing")
    r = subprocess.run(PY + [f"{SKILL}/scripts/qa_gate.py", "check", "work/qa/story/manifest.tsv",
                             "work/qa/story/verdicts"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        bad.append("story pass: " + (r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip()
                   else "story pass: qa_gate check failed")
    missing = sorted(survey_keys() - gfx_keys())
    bad += [f"graphics: {k} neither redrawn (gfx/*.tsv) nor kept (docs/gfx_kept.tsv)" for k in missing]
    for line in bad:
        print(line)
    print("phase6:", "ok" if not bad else f"{len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
