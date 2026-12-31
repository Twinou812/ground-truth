"""Writes out the short words in South Carolina's water system names, in the app's copy only (site-data/SC keeps EPA's names, and check.py compares those).

usage: .venv/bin/python -B -I pipeline-sc/sc_names.py <public/data/SC folder> [--write]

Most of South Carolina's names end in the system's own number ("(SC0110001)" or "(2010001)"), and towns come back to front ("GAFFNEY CITY OF"). content/water-names.json can't do this, because a line
there may not touch a name in any other state. The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing. Letters that a system uses itself (SJWD,
LCF, CPW) or that nobody could prove (DPW, COMM WA, SVC C) stay letters.
BGWC is Blue Granite Water Company, by its own water quality reports for 2025 (read December 30, 2026).
"""
import json, re, sys
from pathlib import Path

W = "WATER AND SEWER"
FIRST = [
    (r" *\(? *(?:SC)?\d{7}\)? *$", ""), (r"\s+", " "),
    (r"^BGWC ", "BLUE GRANITE WATER COMPANY - "), (r"^DCW[SA][ /]", f"DORCHESTER COUNTY {W} - "), (r"^BJWSA |^BJW&SA(?=$)", f"BEAUFORT-JASPER {W} AUTHORITY - "), (r"^BCWSA ", "BERKELEY COUNTY WATER AND SANITATION - "),
    (r"^GCWSD ", f"GEORGETOWN COUNTY {W} DISTRICT - "), (r"^GSWS?A - |^GSW&SA-", f"GRAND STRAND {W} AUTHORITY - "), (r"^WCWSA$", f"WILLIAMSBURG COUNTY {W} AUTHORITY"), (r"^SWS-", "SPARTANBURG WATER SYSTEM - "),
    (r"^LCJMWSC-", f"LEXINGTON COUNTY JOINT MUNICIPAL {W} COMMISSION - "), (r"^JOINT MUNI WSC$", f"LEXINGTON COUNTY JOINT MUNICIPAL {W} COMMISSION"), (r"^DAUFUSKIE ISL UTIL-", "DAUFUSKIE ISLAND UTILITY - "),
    (r" - $", ""),
    (r"^BLUE GRANITE WATER COMPANY - THE LANDINGS$", "Blue Granite Water Company - The Landings"),      # the app would write "the" small
    (r"^N (?=MYRTLE BEACH CITY OF$)", "NORTH "), (r"^(?!AIKEN-VALE)(.+ - )?(.+) (CITY|TOWN) OF$", r"\1\3 OF \2"), (r"^(.+) THE$", r"THE \1"), (r"^(CITY|TOWN) OF ST ", r"\1 OF ST. "), (r"^ST (?=JOHN)", "ST. "), (r"^MT ", "MOUNT "),
    (r"^WA BURBAGE", "W.A. BURBAGE"), (r"\bRWA$", "REGIONAL WATER AUTHORITY"), (r"\bBELTON-HONEA PATH WA$", "BELTON-HONEA PATH WATER AUTHORITY"), (r"\bREGIONAL JOINT WS$", "REGIONAL JOINT WATER SYSTEM"),
    (r"\bWTR\b", "WATER"), (r"\bWT CO$", "WATER COMPANY"), (r"\bMANUF HOME COMM\.", "MANUFACTURED HOME COMMUNITY"), (r"\bMH ESTATE$", "MOBILE HOME ESTATE"),
    (r"\bWATER ?& ?SEWER\b|\bW ?& ?S\b|\bW/S\b|\bWS(?= DIST\b)", W), (r"\bW ?& ?SA\b", f"{W} AUTHORITY"), (r"\bW ?& ?SD\b", f"{W} DISTRICT"), (r"(?<=SEWER) COMM$", " COMMISSION"),
    (r"\bW/D\b", "WATER DISTRICT"), (r"\bS/D\b", "SUBDIVISION"), (r"\bMHP(?= ?\d| \d|$)", "MOBILE HOME PARK"), (r"\bMHC$", "MANUFACTURED HOME COMMUNITY"), (r"\bWATER CO\b(?!UNTY)", "WATER COMPANY"), (r"\bUTILITY CO\b", "UTILITY COMPANY"), (r"\bCO\b", "COUNTY"),
    (r"(?<=\S)/(?=CLAY)", " - "), (r"#(?=\d)", "NO. "), (r"\bBPW$", "BOARD OF PUBLIC WORKS"), (r"\bDPU$", "DEPARTMENT OF PUBLIC UTILITIES"),
]
WORDS = {"DIST": "DISTRICT", "DEPT": "DEPARTMENT", "WD": "WATER DISTRICT", "WTP": "WATER TREATMENT PLANT", "WSP": "WATER SUPPLY PROJECT", "PSD": "PUBLIC SERVICE DISTRICT", "PSA": "PUBLIC SERVICE AUTHORITY",
         "AUTH": "AUTHORITY", "INST": "INSTITUTION", "UTIL": "UTILITY", "SYS": "SYSTEM", "CONDOS": "CONDOMINIUMS", "APTS": "APARTMENTS", "HWY": "HIGHWAY", "CWS": "WATER SYSTEM"}


def spelled(name):
    n = name.strip()
    for a, b in FIRST:
        n = re.sub(a, lambda m, b=b: m.expand(b), n)
    n = re.sub(r"\b([A-Z]+)\b", lambda m: WORDS.get(m[1], m[0]), n)
    n = re.sub(r"\bPWS$", "", n)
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
