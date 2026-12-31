"""Writes out the short words in Kansas's water system names, in the app's copy only (site-data/KS keeps EPA's names, and ks.py compares those).

usage: .venv/bin/python -B -I pipeline-ks/ks_names.py <public/data/KS folder> [--write]

EPA's file has "WILSON CO RWD 4" and "PUBLIC WHOLESALE WSD 25". The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing.
RWD is a rural water district and WSD a water supply district, the state's own words. Letters nobody could prove (FRUSI, LAN DEL, ENT, CC) stay letters.
"""
import json, re, sys
from pathlib import Path

FIRST = [(r"\s+", " "), (r"\bDESOTO\b", "DE SOTO"), (r"\bLACYGNE\b", "LA CYGNE"), (r"\bLACROSSE\b", "LA CROSSE"), (r"\bCO (?=(RWD|WATER DISTRICT|IMPROVEMENT)\b)|\bCO$", "COUNTY "), (r"\bWATER CO\b", "WATER COMPANY"), (r"\bOF KS & NE$", "OF KANSAS AND NEBRASKA"), (r"\bHAYS KS\b", "HAYS KANSAS"), (r"\bMOBILE HOME CT\b", "MOBILE HOME COURT"), (r"^ST (?=[A-Z])", "ST. "), (r" $", "")]
WORDS = {"RWD": "RURAL WATER DISTRICT", "WSD": "WATER SUPPLY DISTRICT", "MHP": "MOBILE HOME PARK", "DIST": "DISTRICT", "ASSN": "ASSOCIATION", "AUTH": "AUTHORITY", "MGT": "MANAGEMENT", "AFB": "AIR FORCE BASE"}


def spelled(name):
    n = name.strip()
    for a, b in FIRST:
        n = re.sub(a, b, n)
    return re.sub(r"\b[A-Z]+\b", lambda m: WORDS.get(m[0], m[0]), n).strip()


def main(folder, write=False):
    done = 0
    p = Path(folder) / "water-systems.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    for r in d["rows"]:
        new = spelled(r["name"])
        assert spelled(new) == new, (r["name"], new, spelled(new))
        done += new != r["name"]
        r["name"] = new
    if write:
        p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(f"{done:,} names written out{'' if write else ' (nothing written)'}")


if __name__ == "__main__":
    main(sys.argv[1], "--write" in sys.argv)
