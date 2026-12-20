"""Name-consistency sweep: writes id<TAB>English fix rows for `batches.py fix` (never edits script/ itself).

    python -X utf8 tools/term_fix.py --out work/tl/termfix.tsv
    python -X utf8 tools/batches.py fix work/tl/termfix.tsv

Each rule: (JP substring the entry must contain or None, regex, replacement). Add rules when a glossary term drifts.
"""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = r"((?:\[[^\]]*\])*)"  # control tokens between an article and the noun

RULES = [
    (None, r"Chunhyang", "Chunyan"),
    (None, r"Choudan", "Kudan"),
    (None, r"Seishirou", "Seishiro"),
    (None, r"Cardina", "Caldina"),
    (None, r"\bKiishim\b", "Kiishimu"),
    (None, r"Seigi-kun", "Masayoshi-kun"),
    (None, r"\bSouma\b", "Soma"),
    ("空汰", r"\bSouta\b", "Sorata"),
    (None, r"\bOuto\b", "Oto"),
    ("黒わん", r"\bKuro-wan-woof\b", "Kuro-wan-wan"),
    ("黒わん", r"\bKuro-(?:pup|puppy|woof|wanko|wanta|wanwan)\b", "Kuro-wan"),
    ("龍王", r"\bRyu(?:o|ou|uou)\b", "Ryuoh"),
    ("織葉", r"\bOruha\b", "Oriha"),
    ("市役所", r"\bTown Hall\b", "City Hall"),
    ("桜都", r"\bSakura (?:Country|Capital|City)\b", "Oto Country"),
    ("ナユタヤ国", r"\bLand of Nayutaya\b", "Nayutaya Country"),
    ("エドニス国", r"\bLand of Edonis\b", "Edonis Country"),
    (None, r"\bEdnis\b", "Edonis"),
    ("密偵", r"\b(?:Secret Scout|Spy Corps|Secret Agent)s?\b", "SECRET_AGENT"),
    ("鬼児", r"\b[Dd]emon[- ]?[Bb]easts?\b", "Oni"),
    ("鬼児", r"\b[Dd]emons? [Hh]unt(ers?|ing|)\b", r"Oni Hunt\1"),
    ("鬼児", r"\b[Dd]emons?\b", "Oni"),
    ("魔女", r"\bWitch of Dimensions\b|\bDimensional Witch\b", "Dimension Witch"),
    ("黒わんわん", r"\bKuro-wan(?:-pup)?\b(?!-wan)", "Kuro-wan-wan"),
    ("白詰草", r"\bWhite Clover\b", "Clover"),  # read クローバー in D1766
    ("情報屋", r"\b(?:information broker|informant)(s?)\b", r"info broker\1"),
    ("黒網",r"\bKuroami\b", "Kurogane"),  # 黒網 is the game's own typo for 黒鋼
    ("イの一", r"\bforemost Oni-child\b", "I-1 Oni"),
    ("イの一", r"\b(?:Rank I-1|I-no-Ichi|Rank One|I stage one)\b", "I-1"),
]


def secret_agent(m):
    return "Secret Agents" if m.group(0).endswith("s") and not m.group(0).endswith("Corps") else (
        "Secret Agents" if m.group(0) == "Spy Corps" else "Secret Agent")


def fix(jp, en):
    for need, pat, rep in RULES:
        if need and need not in jp:
            continue
        en = re.sub(pat, secret_agent if rep == "SECRET_AGENT" else rep, en)
    # article before a vowel-initial noun the rules introduced ("a Oni" -> "an Oni")
    en = re.sub(r"\b([Aa]) " + T + r"(Oni)\b", lambda m: m.group(1) + "n " + m.group(2) + m.group(3), en)
    return en


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    rows = []
    for f in sorted((ROOT / "script").glob("*.json")):
        for e in json.loads(f.read_text(encoding="utf-8"))["entries"]:
            if e["en"]:
                new = fix(e["jp"], e["en"])
                if new != e["en"]:
                    rows.append(f"{e['id']}\t{new}")
    a.out.write_text("".join(r + "\n" for r in rows), encoding="utf-8")
    print(len(rows), "rows ->", a.out)


if __name__ == "__main__":
    assert fix("鬼児", "a [color:1]demon[color:0] and Demon Beasts") == "an [color:1]Oni[color:0] and Oni"
    assert fix("密偵", "the Spy Corps and a Secret Scout") == "the Secret Agents and a Secret Agent"
    main()
