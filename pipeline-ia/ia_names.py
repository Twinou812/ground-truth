"""Writes out the short words in Iowa's water system names, in the app's copy only (site-data/IA keeps EPA's names).

usage: .venv/bin/python -B -I pipeline-ia/ia_names.py <public/data/IA folder> [--write]

EPA's file has "RATHBUN REG WTR ASSN (BURLINGTON)" and "GRINNELL MHP MHC". The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing.
CIWW is Central Iowa Water Works and WDMWW is West Des Moines Water Works. SIRWA is the Southern Iowa Rural Water Association, IRUA the Iowa Regional Utilities Association.
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"\s+", " "), (r"\( ", "("), (r"^ISU$", "IOWA STATE UNIVERSITY"), (r"^IA (?=REGIONAL)", "IOWA "), (r"^IRUA - ", "IOWA REGIONAL UTILITIES ASSOCIATION, "), (r"^W CENTRAL RWA\b", "WEST CENTRAL RWA"),
    (r"^SIRWA - ", "SOUTHERN IOWA RURAL WATER ASSOCIATION, "), (r"^SIRWA\b", "SOUTHERN IOWA RURAL WATER ASSOCIATION"), (r"^CIWW\b", "CENTRAL IOWA WATER WORKS"), (r"\bWDMWW\b", "WEST DES MOINES WATER WORKS"),
    (r"^DMWW-", "DES MOINES WATER WORKS, "), (r"\bDMWW\b", "DES MOINES WATER WORKS"), (r"\bWTR CO-(?=[A-Z])", "WATER COMPANY, "), (r"\bAMERICAN WATER-(?=[A-Z])", "AMERICAN WATER, "),
    (r"\b(MARION|LOUISA) CO\b\.?", r"\1 COUNTY"), (r"\bCNTY$", "COUNTY"), (r"\bMOBILE HOME PK$", "MOBILE HOME PARK"), (r"^GRAND JCT\b", "GRAND JUNCTION"), (r"^FT\b", "FORT"), (r"\(FT ", "(FORT "),
    (r"\b(RWS|RWA) ?- ?", r"\1, "), (r"\bWATER CO\b\.?$", "WATER COMPANY"), (r"\bASSOCIATION\.$", "ASSOCIATION"),
]
WORDS = {"MUNI": "MUNICIPAL", "MUNIC": "MUNICIPAL", "WTR": "WATER", "REG": "REGIONAL", "DEPT": "DEPARTMENT", "SUPP": "SUPPLY", "ASSN": "ASSOCIATION", "ASSOC": "ASSOCIATION", "ASSC": "ASSOCIATION", "MANF": "MANUFACTURED",
         "MHP": "MOBILE HOME PARK", "MHC": "MANUFACTURED HOME COMMUNITY", "HOA": "HOMEOWNERS ASSOCIATION", "RWD": "RURAL WATER DISTRICT", "RWA": "RURAL WATER ASSOCIATION", "RWS": "RURAL WATER SYSTEM", "CTR": "CENTER", "SUBSYS": "SUBSYSTEM"}


def spelled(name):
    n = name.strip()
    for a, b in FIRST:
        n = re.sub(a, b, n)
    n = re.sub(r"\b(" + "|".join(WORDS) + r")\b\.?", lambda m: WORDS[m[1]], n)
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
