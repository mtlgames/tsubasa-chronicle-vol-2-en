"""Verify centred and choice boxes across cold-boot tour screenshots using $SKILL/scripts/inkbox.py."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL  # noqa: E402

PY = [sys.executable, "-X", "utf8"]
INKBOX = str(Path(SKILL) / "scripts" / "inkbox.py")
RAW = ROOT / "work" / "qa" / "tour_raw"

# (scene, [rects], extra inkbox flags)
# Each rect is strictly inside the box's border on the 256x384 stacked NDS frame (bottom screen starts at y=192).
CHECKS = [
    # Widened 15-tile World Map location boxes (inner black x=6..114, y=328..376)
    ("ch1_outo_map", ["6,328,108,48"], ["--bg", "0,0,0", "--tol", "3"]),
    ("ch3_west_map", ["6,328,108,48"], ["--bg", "0,0,0", "--tol", "3"]),
    ("ch5_map", ["6,328,108,48"], ["--bg", "0,0,0", "--tol", "3"]),
    # Mode Select: 3 centred mode buttons (strictly inside the wooden ribbon borders, excluding scroll ends)
    ("mode_select", ["44,218,168,22", "44,266,168,22", "92,306,72,18"], ["--ink", "255,248,120", "--diff", "80", "--tol", "4"]),
    # Story Select: New Game, Continue, Back buttons (strictly inside frame border)
    ("story_select", ["90,220,76,18", "90,260,76,18", "104,300,48,14"], ["--ink", "255,248,140", "--diff", "90", "--tol", "4"]),
    # Wireless Menu: Create Room, Find Room (white text), Back (dark text on white button), bottom prompt
    ("wireless_menu", ["84,228,88,20", "84,262,88,20"], ["--ink", "255,255,255", "--diff", "60", "--tol", "4"]),
    ("wireless_menu", ["98,298,60,18"], ["--ink", "40,40,40", "--diff", "80", "--tol", "4"]),
    ("wireless_menu", ["10,358,236,18"], ["--bg", "0,0,0", "--tol", "4"]),
    # Wireless Room: Quit button (dark text on white button)
    ("wireless_room", ["98,334,60,18"], ["--ink", "40,40,40", "--diff", "80", "--tol", "4"]),
    # Pause Menu: Back button + bottom-left "Menu" box (11x8 box: inner black x=6..82, y=328..376)
    ("pause_menu", ["104,360,48,14"], ["--ink", "255,248,140", "--diff", "90", "--tol", "4"]),
    ("pause_menu", ["6,328,76,48"], ["--bg", "0,0,0", "--tol", "3"]),
    # Save Menu, Gallery Characters, Shops, Cafe bottom-left centred boxes (inner black x=6..82, y=328..376)
    ("menu_save", ["6,328,76,48"], ["--bg", "0,0,0", "--tol", "3"]),
    ("menu_gallery_char", ["6,328,76,48"], ["--bg", "0,0,0", "--tol", "3"]),
    ("shop_items", ["6,328,76,48"], ["--bg", "0,0,0", "--tol", "3"]),
    ("shop_cards", ["6,328,76,48"], ["--bg", "0,0,0", "--tol", "3"]),
    # Cafe Menu: bottom-left "Cafe" box (bottom-right rank box has animated stylus prompt on final frame)
    ("cafe_menu", ["6,328,76,48"], ["--bg", "0,0,0", "--tol", "3"]),
]


def main():
    failed = 0
    for scene, rects, extra in CHECKS:
        shot = RAW / scene / "final.png"
        if not shot.exists():
            print(f"FAIL {scene}: missing {shot} (run tools/tour.py first)")
            failed += 1
            continue
        cmd = PY + [INKBOX, str(shot)] + rects + extra
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        status = "OK" if r.returncode == 0 else f"FAIL ({r.returncode})"
        print(f"[{status}] {scene}: " + " | ".join(r.stdout.strip().splitlines()))
        if r.returncode != 0:
            if r.stderr.strip():
                print("  " + r.stderr.strip())
            failed += 1
    print(f"inkbox_check: {len(CHECKS) - failed}/{len(CHECKS)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
