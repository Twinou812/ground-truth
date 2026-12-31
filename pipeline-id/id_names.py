"""Writes out the short words in Idaho's water system names, in the app's copy only (site-data/ID keeps EPA's names, and check.py compares those).

usage: .venv/bin/python -B -I pipeline-id/id_names.py <public/data/ID folder> [--write]

EPA's file shortens many words: "MISSION CREEK WATER ASSN" is an association. content/water-names.json can't do this, because a line there may not touch a name in any other
state. The number stays the same, and with it the link to EPA's own record. A second run changes nothing. Letters nobody could prove (EM2, JBS, NUR, REC, SBX) stay letters.
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"\s+", " "), (r"^EAGLE, CITY OF \((EAST|WEST)ERN ZONE\)$", r"CITY OF EAGLE - \1ERN ZONE"), (r"^(.+?),? (CITY|TOWN|VILLAGE) OF$", r"\2 OF \1"),
    (r"^IDOC ", "IDAHO DEPARTMENT OF CORRECTION - "), (r"^IDJC ", "IDAHO DEPARTMENT OF JUVENILE CORRECTIONS - "), (r"^IDHW ", "IDAHO DEPARTMENT OF HEALTH AND WELFARE - "), (r"^BIA ", "BUREAU OF INDIAN AFFAIRS - "),
    (r"\bW&S\b", "WATER & SEWER"), (r"\bCO OP\b", "CO-OP"), (r"\bDIV # (?=\d)", "DIVISION "), (r"#(?=\d)", "NO. "), (r" / |/", " - "), (r"\bROCKY MNT\b", "ROCKY MOUNTAIN"), (r"(?<=[A-Z]) CO$", " COMPANY"), (r"(?<=WATER) CO\b", " COMPANY"),
]
WORDS = {"DIST": "DISTRICT", "ASSOC": "ASSOCIATION", "ASSN": "ASSOCIATION", "CORP": "CORPORATION", "DEPT": "DEPARTMENT", "SUBD": "SUBDIVISION", "DIV": "DIVISION", "HOA": "HOMEOWNERS ASSOCIATION",
         "POA": "PROPERTY OWNERS ASSOCIATION", "MHP": "MOBILE HOME PARK", "MHC": "MOBILE HOME COMMUNITY", "COOP": "COOPERATIVE", "REHAB": "REHABILITATION"}


def spelled(name):
    n = name.strip()
    for a, b in FIRST:
        n = re.sub(a, b, n)
    n = re.sub(r"\b([A-Z]+)\.?(?![A-Z])", lambda m: WORDS.get(m[1], m[0]), n)
    return re.sub(r"\s+", " ", n).strip()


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
