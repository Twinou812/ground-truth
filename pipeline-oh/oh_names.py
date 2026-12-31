"""Writes out the short words in Ohio's water system names, in the app's copy only (site-data/OH keeps EPA's names, and check.py compares those).

usage: .venv/bin/python -B -I pipeline-oh/oh_names.py <public/data/OH folder> [--write]

Nearly half of Ohio's names end in "PWS" (public water system), which tells a reader nothing, and many turn the name around ("CELINA, CITY OF"). content/water-names.json can't do this, because a line there may
not touch a name in any other state. The number stays the same, and with it the link to EPA's own record. A second run changes nothing. Letters nobody could prove (ALF, DFC, HC, LE-AX, MC, MHC, NAWA, PCM, PM, SCI, S.D., WSD) stay letters.
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"\s*\bPWS?$", ""), (r"\bPWS(?= NO\b)", "WATER SYSTEM"), (r"^(.+?),? (CITY|VILLAGE) OF$", r"\2 OF \1"), (r"^(.+), VLG OF$", r"VILLAGE OF \1"),
    (r"^ATHENS CO\., THE PLAINS S\.D\. 1$", "ATHENS COUNTY - THE PLAINS S.D. 1"),
    (r"^HCWSD ?- ?", "HARRISON COUNTY WATER AND SEWER DISTRICT - "), (r"^TCMSD ?- ?", "TUSCARAWAS COUNTY METROPOLITAN SEWER DISTRICT - "), (r"^ODRC-", "OHIO DEPARTMENT OF REHABILITATION AND CORRECTION - "),
    (r"\bCO\.SAN\.DIST\.", "COUNTY SANITARY DISTRICT "), (r"\bCO\.WATER\b", "COUNTY WATER"), (r"\bW ?(?:AND|&) ?S\b", "WATER AND SEWER"), (r"\bW AND SD\b", "WATER AND SEWER DISTRICT"),
    (r"\bWATER (?:CO|CO\.)(?=$| INC|-)", "WATER COMPANY"), (r"\bCLUB CO\.", "CLUB COMPANY"), (r"\bCO RD\b", "COUNTY ROAD"), (r"(?<!DEL-)\bCO\.?(?=[ /]|-(?!OP\b)|$)", "COUNTY"), (r"\bCOUNTY WR\b", "COUNTY WATER RESOURCES"),
    (r"^MEDINA COUNTY/", "MEDINA COUNTY - "), (r"^WILLIAMS COUNTY/", "WILLIAMS COUNTY - "), (r"\bWTLN\b", "WATERLINE"), (r"\bSVC\b", "SERVICE"), (r"\bREG WATER\b", "REGIONAL WATER"), (r"\bCOMM WATER\b", "COMMUNITY WATER"), (r"\bWARREN COMM\b", "WARREN COMMUNITY"),
    (r"#0*(?=\d)", "NO. "), (r"\bVERMILION W DISTRICT\b", "VERMILION WEST DISTRICT"), (r"\bAURORA E$", "AURORA EAST"), (r"^FT\b", "FORT"), (r"\bST (?=(HENRY|LOUISVILLE|MARYS)\b)", "ST. "), (r"\bPORTAGE LA$", "PORTAGE LAKES"),
    (r"\s+-\s*|\s*-\s+", " - "), (r"(?<=COUNTY)-(?=[A-Z0-9])", " - "), (r"(?<=INC\.)-", " - "), (r"(?<=COMPANY)-", " - "),
]
WORDS = {"DIST": "DISTRICT", "ASSOC": "ASSOCIATION", "ASSN": "ASSOCIATION", "DEPT": "DEPARTMENT", "WD": "WATER DISTRICT", "WTP": "WATER TREATMENT PLANT", "MHP": "MOBILE HOME PARK",
         "TWP": "TOWNSHIP", "REHAB": "REHABILITATION", "CONDO": "CONDOMINIUM", "BLDG": "BUILDING", "APTS": "APARTMENTS", "RD": "ROAD", "MT": "MOUNT"}
WHOLE = {"ATHENS COUNTY - THE PLAINS S.D. 1": "Athens County - The Plains S.D. 1", "MAPLE DEL MANOR LLC": "Maple Del Manor LLC"}      # names the app's own rules would write with a small "the" or "del"


def spelled(name):
    n = name.strip()
    for a, b in FIRST:
        n = re.sub(a, b, n)
    n = re.sub(r"\b([A-Z]+)\.?(?![A-Z])", lambda m: WORDS.get(m[1], m[0]), n)
    n = re.sub(r"\s+", " ", n).strip()
    return WHOLE.get(n, n)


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
