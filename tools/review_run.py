"""Run read-only reviews through the project's review agent (docs/decisions.md D8), up to 4 at once.

    python -X utf8 tools/review_run.py batch b001 b002 ..   pairs file per batch -> work/review/bNNN.md
    python -X utf8 tools/review_run.py story CH ..          work/qa/story/chapters/CH.txt -> work/qa/story/reports/CH.md

Skips a job whose report already exists (delete it to re-run). The reviewer reads the files itself (agy runs with
the repo as its workspace), so the prompt carries paths only.
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(Path(__file__).parent))
from skill import SKILL  # noqa: E402

SPEC = "antigravity:gemini-4-neon-high"
PY = [sys.executable, "-X", "utf8"]


def prompt(brief, target):
    return (f"You are a read-only reviewer. Read {brief} and follow it exactly. Your input file: {target} "
            "(read ALL of it, in parts if needed, to its '## END' line). Also read glossary.md, "
            "docs/style-reference.md and docs/synopsis.md. Do not edit any file. Reply with only the report "
            "in the brief's format.")


def run(job):
    kind, name = job
    if kind == "batch":
        target, out = ROOT / f"work/review/{name}.txt", ROOT / f"work/review/{name}.md"
        brief = "docs/reviewer-brief.md"
        if not out.exists():
            subprocess.run(PY + ["tools/batches.py", "pairs", name, "--out", str(target)], cwd=ROOT, check=True,
                           stdout=subprocess.DEVNULL)
    else:
        target, out = ROOT / f"work/qa/story/chapters/{name}.txt", ROOT / f"work/qa/story/reports/{name}.md"
        brief = "docs/story-reviewer-brief.md"
    if out.exists():
        return f"{name}: kept"
    out.parent.mkdir(parents=True, exist_ok=True)
    rel = target.relative_to(ROOT).as_posix()
    for attempt in range(2):
        r = subprocess.run(PY + [f"{SKILL}/scripts/review_agent.py", SPEC, "--out", str(out)], cwd=ROOT,
                           input=prompt(brief, rel).encode("utf-8"))
        if r.returncode == 0 and "Assessment" in out.read_text(encoding="utf-8", errors="replace"):
            return f"{name}: ok"
        out.unlink(missing_ok=True)
    return f"{name}: FAILED"


def main(argv):
    kind, names = argv[0], argv[1:]
    assert kind in ("batch", "story") and names, __doc__
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(run, [(kind, n) for n in names]))
    print("\n".join(res))
    return 1 if any(r.endswith("FAILED") for r in res) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
