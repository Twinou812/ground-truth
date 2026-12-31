"""Writes out the short words in Massachusetts' water system names, in the app's copy only (site-data/MA keeps EPA's names).

usage: .venv/bin/python -B -I pipeline-ma/ma_names.py <public/data/MA folder> [--write] [-v]

EPA's file shortens many words: "CHELSEA WATER DEPT. (MWRA)" is Chelsea's water department. content/water-names.json can't do this, because a line there may not touch a name in any other state.
The number stays the same, and with it the link to EPA's own record. A second run changes nothing. (MWRA) stays: it marks a system that buys water from the Massachusetts Water Resources Authority,
and a note in the report says so. MCI (a state prison, Massachusetts Correctional Institution) is written out. Letters nobody could prove (MASAC, DPI) stay letters.
"""
import json, re, sys
from pathlib import Path

WHOLE = {"MWRA": "MASSACHUSETTS WATER RESOURCES AUTHORITY (MWRA)", "ASH/WIN JOINT WATER AUTHORITY": "ASHBURNHAM/WINCHENDON JOINT WATER AUTHORITY", "NORTHBROOK VILLAGE I / BERLIN RET.": "NORTHBROOK VILLAGE I / BERLIN RETIREMENT",
         "MCI NORFOLK/CEDAR JUNCTION/WALPOLE": "MASSACHUSETTS CORRECTIONAL INSTITUTION - NORFOLK/CEDAR JUNCTION/WALPOLE", "MILLBURY IND. PARK/ PARK HILL VILLAGE": "MILLBURY INDUSTRIAL PARK / PARK HILL VILLAGE",
         "BEDFORD VA HOSPITAL (ROGERS MEM. HOSP.)": "BEDFORD VA HOSPITAL (ROGERS MEMORIAL HOSPITAL)", "CENTERVILLE OSTERVILLE MARSTONS MILLS WD": "CENTERVILLE-OSTERVILLE-MARSTONS MILLS WATER DEPARTMENT",
         "MATTAPOISETT RIVER VALLEY W.D.": "MATTAPOISETT RIVER VALLEY WATER DISTRICT", "SOUTH HADLEY FD #1 (MWRA)": "SOUTH HADLEY FIRE DISTRICT NO. 1 (MWRA)", "PALMER WATER DISTRICT NO.1": "PALMER WATER DISTRICT NO. 1",
         "THE MEETING HOUSE @ STOW CONDO": "THE MEETING HOUSE AT STOW CONDOMINIUM", "WESTFIELD DPWWATER DIVISION": "WESTFIELD DEPARTMENT OF PUBLIC WORKS WATER DIVISION", "ONSET FIRE DISTRICTWATER DEPT.": "ONSET FIRE DISTRICT WATER DEPARTMENT",
         "WORCESTER DPWP, WATER SUPPLY DIVISION": "WORCESTER WATER SUPPLY DIVISION", "SOUTHFIELD REDEVELOPEMENT AUTHORITY": "SOUTHFIELD REDEVELOPMENT AUTHORITY", "DEVENS  MASSDEVELOPMENT": "DEVENS - MASSDEVELOPMENT",
         "BOLTON OFFICE PARK  ALTA NASHOBA VALLEY": "BOLTON OFFICE PARK - ALTA NASHOBA VALLEY", "WINTHROP WATER DIVISION, (MWRA)": "WINTHROP WATER DIVISION (MWRA)", "JAKES PATH PWS": "JAKES PATH", "CHERRY VALLEY/ ROCHDALE WATER DISTRICT": "CHERRY VALLEY/ROCHDALE WATER DISTRICT",
         "BARRE MHP/WATERWHEEL VILLAGE": "BARRE MOBILE HOME PARK/WATERWHEEL VILLAGE", "MCI BRIDGEWATER": "MASSACHUSETTS CORRECTIONAL INSTITUTION - BRIDGEWATER", "MCI SHIRLEY": "MASSACHUSETTS CORRECTIONAL INSTITUTION - SHIRLEY",
         "ABINGTON/ROCKLAND JOINT WTR. WORKS": "ABINGTON/ROCKLAND JOINT WATER WORKS", "MEDWAY WATER DEPARTMENT": "MEDWAY WATER DEPARTMENT", "BERNARDSTON FIRE  WATER DIST": "BERNARDSTON FIRE AND WATER DISTRICT", "BELLINGHAM DPW WATER  SEWER DIVISION": "BELLINGHAM DEPARTMENT OF PUBLIC WORKS WATER AND SEWER DIVISION"}
FIRST = [(r"\s+", " "), (r" @ ", " AT "), (r"#(?=\d)", "NO. "), (r",? ?INC\.?$", ""), (r",? LLC$", ""), (r"\bMT (?=HERMON)", "MOUNT "), (r"\bST MARYS\b", "ST. MARY'S"), (r"\bJOSEPHS\b", "JOSEPH'S"), (r"\bCO\.? \(", "COMPANY ("),
         (r"\bMUNIC\.", "MUNICIPAL"), (r"\bCOOP\. CORP\.", "COOPERATIVE CORPORATION"), (r"\bDPW,? (?=WATER)", "DEPARTMENT OF PUBLIC WORKS "), (r"\bDPU (?=WATER)", "DEPARTMENT OF PUBLIC UTILITIES "), (r"\bDPW\b", "DEPARTMENT OF PUBLIC WORKS")]
WORDS = {"DEPT": "DEPARTMENT", "DIST": "DISTRICT", "DIV": "DIVISION", "CO": "COMPANY", "ASSN": "ASSOCIATION", "ASSOC": "ASSOCIATION", "CORP": "CORPORATION", "CONDO": "CONDOMINIUM", "CONDOS": "CONDOMINIUMS", "MHP": "MOBILE HOME PARK",
         "CTR": "CENTER", "REHAB": "REHABILITATION", "COMM": "COMMISSION", "AFB": "AIR FORCE BASE"}


def spelled(name):
    n = WHOLE.get(name.strip(), name.strip())
    for a, b in FIRST:
        n = re.sub(a, b, n)
    n = re.sub(r"\b([A-Z]+)\b\.?(?![A-Z'])", lambda m: WORDS.get(m[1], m[0]), n)
    return re.sub(r"\s+", " ", n).strip(" ,")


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
