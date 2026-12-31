"""Writes out the short words in Maryland's water system names, in the app's copy only (site-data/MD keeps EPA's names).

usage: .venv/bin/python -B -I pipeline-md/md_names.py <public/data/MD folder> [--write]

EPA's file has "MD AMERICAN WATER - PINTO", "HARFORD COUNTY D.P.W." and "TIMBER GROVE MHP". The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing.
Letters that nobody has read the meaning of stay as they are: "TENTHOUSE CREEK COMMUNITY - ACDS", "BB APARTMENTS", "COOK'S TRAILER COURT (AKA GARRETT TP)", "TAYLORSVILLE MHC, LLC".
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"\s+", " "), (r"^MD AMERICAN\b", "MARYLAND AMERICAN"), (r"--", " - "), (r"\bM\.H\.P\.S\b", "MOBILE HOME PARKS"), (r"\bM\.H\.P\.", "MOBILE HOME PARK"), (r"\bD\.P\.W\.", "DEPARTMENT OF PUBLIC WORKS"),
    (r"^MT\. ", "MOUNT "), (r"\bCO\.?, INC\b", "COMPANY, INC"), (r"\bCO\.$", "COMPANY"), (r"\bDISTRIB\. SYSTEM\b", "DISTRIBUTION SYSTEM"), (r"\bDISTRIBUTION SYS\.", "DISTRIBUTION SYSTEM"), (r"\bCOMMUNITY ASSOC\.", "COMMUNITY ASSOCIATION"),
    (r" \)", ")"), (r"(?<! )/ (?=[A-Z])", "/"), (r"(?<=[A-Z])\(", " ("), (r"^CHAPEL POINT WDS/JUDE HOUSE/COMM CTR$", "CHAPEL POINT WOODS/JUDE HOUSE/COMMUNITY CENTER"), (r"\bPREV WOC VILLAGE APTS\b", "PREVIOUSLY WOC VILLAGE APARTMENTS"),
    (r"^CLOVERHILL 3 - CONSECUTIVE TO MD0100015$", "CLOVERHILL 3"),
]
WORDS = {"MHP": "MOBILE HOME PARK", "DPW": "DEPARTMENT OF PUBLIC WORKS", "WTP": "WATER TREATMENT PLANT", "CONDO": "CONDOMINIUM", "SUBD": "SUBDIVISION", "REHAB": "REHABILITATION", "VA": "VETERANS AFFAIRS"}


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
        done += new != r["name"]
        r["name"] = new
    if write:
        p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(f"{done:,} names written out{'' if write else ' (nothing written)'}")


if __name__ == "__main__":
    main(sys.argv[1], "--write" in sys.argv)
