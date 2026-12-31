"""Writes out the short words in Connecticut's water system names, in the app's copy only (site-data/CT keeps EPA's names, and check.py compares those).

usage: .venv/bin/python -B -I pipeline-ct/ct_names.py <public/data/CT folder> [--write]

EPA's file shortens many words: "BETHEL WATER DEPT" is Bethel's water department. content/water-names.json can't do this, because a line there may not touch a name in any other state. The number
stays the same, and with it the link to EPA's own record. A second run changes nothing. CTWC is the Connecticut Water Company and SCWA the Southeastern Connecticut Water Authority: both run
these systems under those names. Letters nobody could prove (WPCA, CLC, GQC, N.A.F.I.) stay letters.
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"\s+", " "), (r"^CTWC - ", "CONNECTICUT WATER COMPANY - "), (r"^SCWA, ", "SOUTHEASTERN CONNECTICUT WATER AUTHORITY - "), (r"^AQUARION-", "AQUARION - "), (r" \((?:BAR|CWD|MTV|HLC|RBN|BWD|OAK|NST|MASH)\)$", ""),
    (r"\bNAUGATUCK REG(?:ION)?-", "NAUGATUCK REGION - "), (r"\bNORTHERN REG ?- ?", "NORTHERN REGION - "), (r"\bSHORELINE REG(?:ION)?-", "SHORELINE REGION - "), (r"\bVLLG\b", "VILLAGE"),
    (r"\bCOUNTRY MOBILE DIV\.$", "COUNTRY MOBILE DIVISION"), (r"\bUCONN\b", "UNIVERSITY OF CONNECTICUT"), (r"\bPROP OWNERS\b", "PROPERTY OWNERS"), (r"\bAPT COMPLEX$", "APARTMENT COMPLEX"),
    (r"\bWATER CO-HILL-N-DALE$", "WATER COMPANY - HILL-N-DALE"), (r"\bWATER CO\b\.?", "WATER COMPANY"), (r"\bWELL# ", "WELLS "), (r"# ?(?=\d)", "NO. "), (r"\bREHAB\b", "REHABILITATION"), (r"\bPREP SCHOOL\b", "PREPARATORY SCHOOL"),
    (r"\bCONDOMINIUM UNIT OWNERS$", "CONDOMINIUM UNIT OWNERS"), (r"\bDEPT-", "DEPARTMENT - "), (r"\bLLC-", "LLC - "), (r"\bAPARTMENTS-WELL\b", "APARTMENTS - WELL"), (r"\bHOMES-WELL\b", "HOMES - WELL"),
    (r"\bSCHOOL-", "SCHOOL - "), (r"\bAUTHORITY-(LOWER|UPPER)\b", r"AUTHORITY - \1"), (r"\bAPARTMENTS,LLC$", "APARTMENTS, LLC"), (r"^GRISWOLD MHP LLC$", "GRISWOLD MOBILE HOME PARK, LLC"), (r"^SEELY - BROWN\b", "SEELY-BROWN"),
]
WORDS = {"ASSOC": "ASSOCIATION", "ASSN": "ASSOCIATION", "CORP": "CORPORATION", "DEPT": "DEPARTMENT", "DIV": "DIVISION", "SYS": "SYSTEM", "CONDO": "CONDOMINIUM", "CONDOS": "CONDOMINIUMS"}


def spelled(name):
    n = name.strip()
    for a, b in FIRST:
        n = re.sub(a, b, n)
    n = re.sub(r"\b([A-Z]+)\b\.?(?![A-Z])", lambda m: WORDS.get(m[1], m[0]), n)
    return re.sub(r"\s+", " ", n).strip()


def main(folder, write=False):
    done = 0
    p = Path(folder) / "water-systems.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    for r in d["rows"]:
        new = spelled(r["name"])
        assert spelled(new) == new, (r["name"], new, spelled(new))
        if new != r["name"] and "-v" in sys.argv: print(r["name"], "=>", new)
        done += new != r["name"]
        r["name"] = new
    if write:
        p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(f"{done:,} names written out{'' if write else ' (nothing written)'}")


if __name__ == "__main__":
    main(sys.argv[1], "--write" in sys.argv)
