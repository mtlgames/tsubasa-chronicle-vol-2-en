"""Phase 0 check: build, then doctor --guard --smoke. No shell substitution, so it runs from any shell (the harness's has no `$(...)`)."""
import os, shlex, subprocess, sys
from skill import SCRIPTS

py = [sys.executable, "-X", "utf8"]
# doctor runs --smoke through sh: POSIX quoting, forward slashes
smoke = shlex.join(a.replace("\\", "/") for a in py + [os.path.join(SCRIPTS, "emu.py"), "build/tsubasa2_en.nds",
                                      "--out", "work/qa/smoke", "--route", "tools/routes/boot.txt", "--smoke"])
for cmd in (py + ["build.py"], py + [os.path.join(SCRIPTS, "doctor.py"), ".", "--guard", "--smoke", smoke]):
    if (rc := subprocess.call(cmd)):
        sys.exit(rc)
