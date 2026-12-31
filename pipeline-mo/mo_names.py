"""Writes out the short words in Missouri's water system names, in the app's copy only (site-data/MO keeps EPA's names, and check.py compares those).

usage: .venv/bin/python -B -I pipeline-mo/mo_names.py <public/data/MO folder> [--write]

EPA's file has "COLE COUNTY PWSD 1" and "SUNSET MHP". The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing.
In Missouri's file PWS is a public water system and PWSD a public water supply district, the state's own words. Letters nobody could prove (OCWC, ECM, LAF, WTP) stay letters.
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"\s+", " "), (r", (?=LLC$|INC\b)", " "), (r"\bINC\.$", "INC"), (r"# ?(?=\d)", ""),
    (r"^5 81 MOTEL\b", "5-81 MOTEL"), (r"^MO (?=AMERICAN\b)", "MISSOURI "), (r"\bST (?=(CHARLES|LOUIS|FRANCOIS|CLAIR|JAMES|ROBERT|PETERS|JOSEPH|MARYS|MARTINS|THOMAS|PAUL|ELIZABETH)\b)", "ST. "), (r"\bSTE (?=GENEVIEVE\b)", "STE. "),
    (r"^ST (?=[A-Z])", "ST. "), (r"\bST (?=ALBANS\b)", "ST. "), (r"\bWATER CO\b", "WATER COMPANY"), (r"\bDESOTO\b", "DE SOTO"), (r"\bCO (?=(PWSD|CONS|EAST)\b)|\bCO$", "COUNTY "), (r" $", ""), (r"\b(WATER|WTR) COMM\b", "WATER COMMISSION"), (r"\bWATER AND SEWER DIST\b", "WATER AND SEWER DISTRICT"), (r"\bCONS (?=PWSD\b)", "CONSOLIDATED "), (r"\bPWSD CONS\b", "PWSD CONSOLIDATED"),
]
WORDS = {"PWS": "PUBLIC WATER SYSTEM", "PWSD": "PUBLIC WATER SUPPLY DISTRICT", "WD": "WATER DISTRICT", "MHP": "MOBILE HOME PARK", "SUBD": "SUBDIVISION", "HOA": "HOMEOWNERS ASSOCIATION", "POA": "PROPERTY OWNERS ASSOCIATION",
         "ASSN": "ASSOCIATION", "ASSOC": "ASSOCIATION", "DIST": "DISTRICT", "MTN": "MOUNTAIN", "CORP": "CORPORATION", "APTS": "APARTMENTS", "WTR": "WATER", "SYS": "SYSTEM", "HTS": "HEIGHTS"}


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
