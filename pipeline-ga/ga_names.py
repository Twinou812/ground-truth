"""Writes out the short words in Georgia's water system names, in the app's copy only (site-data/GA keeps EPA's names, and check.py compares those).

usage: .venv/bin/python -B -I pipeline-ga/ga_names.py <public/data/GA folder> [--write]

EPA's file has "NOAH`S LANDING S/D" and "COWETA WATER & SEWER AUTH.". The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing.
Letters nobody could prove (C&D, JIM-N-I, CC) stay letters.
"""
import json, re, sys
from pathlib import Path

FIRST = [
    ("`", "'"), (r"\s+", " "), (r"# ?(?=\d)", ""), (r"\((HOA)\)", r"\1"), (r" -(?=[A-Z])|(?<=[A-Z])- ", " - "),
    (r"\bS/D\b|\bSD\b", "SUBDIVISION"), (r"\bRV PK\b", "RV PARK"), (r"\bPK$", "PARK"), (r"\bHOME EST$", "HOME ESTATES"), (r"\bEST(?=/)", "ESTATES"),
    (r"\bW&S COMM\b", "WATER AND SEWER COMMISSION"), (r"\bW&SA\b", "WATER AND SEWER AUTHORITY"), (r"\bWSA\b", "WATER AND SEWER AUTHORITY"), (r"\bCOMMUNITY WS\b", "COMMUNITY WATER SYSTEM"),
    (r"\bCONDO\. ASSOC\.INC\.", "CONDOMINIUM ASSOCIATION INC."), (r"\bUTIL\. DIST\.", "UTILITY DISTRICT"), (r"\bRD\.TP\b", "ROAD TRAILER PARK"), (r"^GA (?=BAPTIST\b)", "GEORGIA "), (r"\bPT(?=-)", "POINT"),
    (r"\bCO\. ?(?=(WATER|DEPT|AUTH|WS)\b)", "COUNTY "), (r"^((?!SAVANNAH)[A-Z]+(?:-[A-Z]+)?) CO\b\.?", r"\1 COUNTY"), (r"\bNORTH LOWNDES CO\.", "NORTH LOWNDES COUNTY"), (r"\bMCDUFFIE CO\b", "MCDUFFIE COUNTY"),
    (r"\bWATER CO\.?$", "WATER COMPANY"), (r"\bTRUST SUBDIVISION WATER SYS\.", "TRUST SUBDIVISION WATER SYSTEM"), (r"\bSPRINGS INST\.", "SPRINGS INSTITUTE"), (r"\bCOUNTY(?=[A-Z])", "COUNTY "), (r"\bSUBD\.", "SUBDIVISION"), (r",(?=INC)", ", "), (r"\bFT\. ", "FORT "), (r"\bMT\. ", "MOUNT "), (r"^DESOTO$", "DE SOTO"), (r" $", ""),
]
WORDS = {"MHP": "MOBILE HOME PARK", "MHC": "MOBILE HOME COMMUNITY", "MH": "MOBILE HOME", "HOA": "HOMEOWNERS ASSOCIATION", "POA": "PROPERTY OWNERS ASSOCIATION", "WS": "WATER SYSTEM", "PWS": "PUBLIC WATER SYSTEM",
         "ASSOC": "ASSOCIATION", "AUTH": "AUTHORITY", "DEPT": "DEPARTMENT", "ESTS": "ESTATES", "MTN": "MOUNTAIN", "RD": "ROAD"}


def spelled(name):
    n = name.strip()
    for a, b in FIRST:
        n = re.sub(a, b, n)
    n = re.sub(r"\b(" + "|".join(WORDS) + r")\b\.?", lambda m: WORDS[m[1]], n)
    return re.sub(r"\s+", " ", re.sub(r" ,", ",", n)).strip()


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
