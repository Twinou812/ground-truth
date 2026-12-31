"""Writes out the short words in North Dakota's water system names, in the app's copy only (site-data/ND keeps EPA's names).

usage: .venv/bin/python -B -I pipeline-nd/nd_names.py <public/data/ND folder> [--write]

EPA's file has "ALL SEASONS WD-SYSTEM I" and "SOUTHEAST WUD (WEST)". The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing.
OMND stays as it is: no page that was read says what it stands for.
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"\s+", " "), (r"^SOUTHWEST WA-(.+?) ?\(MISSOURI WEST\)$", r"SOUTHWEST WATER AUTHORITY, \1 (MISSOURI WEST)"), (r"\bWD-GF$", "WD, GRAND FORKS"), (r"\bWD ?- ?CARRINGTON$", "WD, CARRINGTON"),
    (r"(\bWD|\bRWD|\bDISTRICT)[ -]SYSTEM\b", r"\1, SYSTEM"), (r"\bDISTRICT-PHASE\b", "DISTRICT, PHASE"), (r"\bRWD ?- ?(?=[A-Z])", "RWD, "), (r"\bWD-(?=[A-Z])", "WD, "), (r"\bRWD NORTH BURLEIGH$", "RWD, NORTH BURLEIGH"),
    (r"\bDISTRICT FARGO$", "DISTRICT, FARGO"), (r"^MC (?=CLUSKY)", "MC"), (r"\bASSOC$", "ASSOCIATION"), (r"\bCO$", "COMPANY"), (r"\bMTN\b", "MOUNTAIN"),
]
WORDS = {"WD": "WATER DISTRICT", "RWD": "RURAL WATER DISTRICT", "WUD": "WATER USERS DISTRICT", "WRD": "WATER RESOURCE DISTRICT", "RWS": "RURAL WATER SYSTEM", "WTP": "WATER TREATMENT PLANT", "HOA": "HOMEOWNERS ASSOCIATION"}


def spelled(name):
    n = name.strip()
    for a, b in FIRST:
        n = re.sub(a, b, n)
    n = re.sub(r"\b(" + "|".join(WORDS) + r")\b", lambda m: WORDS[m[1]], n)
    return re.sub(r"\s+", " ", n).strip()


def main(folder, write=False):
    done = 0
    p = Path(folder) / "water-systems.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    for r in d["rows"]:
        new = spelled(r["name"])
        assert spelled(new) == new, (r["name"], new, spelled(new))
        if new != r["name"]:
            done += 1
            if not write:
                print(f"  {r['name']}  ->  {new}")
        r["name"] = new
    if write:
        p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(f"{done:,} names written out{'' if write else ' (nothing written)'}")


if __name__ == "__main__":
    main(sys.argv[1], "--write" in sys.argv)
