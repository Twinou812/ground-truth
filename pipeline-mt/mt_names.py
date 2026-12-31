"""Writes out the short words in Montana's water system names, in the app's copy only (site-data/MT keeps EPA's names, and check.py compares those).

usage: .venv/bin/python -B -I pipeline-mt/mt_names.py <public/data/MT folder> [--write]

EPA's file shortens many words: "BROOK DRIVE WATER ASSN" is an association, and two spaces stand between a name and its town. content/water-names.json can't do this, because a line there may not touch a name in any other
state. The number stays the same, and with it the link to EPA's own record. A second run changes nothing. Letters nobody could prove (AP, BLR, BMP, CCC, GC, HVHA, VWA) stay letters.
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"^(.+?),? +(CITY|TOWN) OF$", r"\2 OF \1"), (r"^(.+?)  THE$", r"THE \1"), (r"^(.+) DIST THE$", r"THE \1 DISTRICT"), (r"^WILD FLOWER HOA THE$", "THE WILD FLOWER HOA"),
    (r"^BILLINGS HEIGHTS CO WATER DIST OF$", "COUNTY WATER DISTRICT OF BILLINGS HEIGHTS"), (r"^BEDROCKBABB\b", "BEDROCK - BABB"),
    (r"\bWATER  SEWER\b", "WATER AND SEWER"), (r"\bMOUNTAIN  HOA$", "MOUNTAIN HOA"), (r"\bUSERS  SYSTEM$", "USERS SYSTEM"), (r"\bW AND S D$", "W AND S DIST"), (r"\bHEIGHTS W DIST$", "HEIGHTS WATER DIST"), (r"\bHOA  ASSOC INC$", "HOA INC"), (r"^B & M  ZOO\b", "B & M ZOO"),
    (r"\s+-\s+|\s{2,}", " - "), (r"\bNCMRWA\b ?-? ?(?=[A-Z])", "NORTH CENTRAL MONTANA REGIONAL WATER AUTHORITY - "), (r"^CMRWA ", "CENTRAL MONTANA REGIONAL WATER AUTHORITY - "),
    (r"\bW (AND|&) S\b", "WATER AND SEWER"), (r"\bCOUNTY WSD$", "COUNTY WATER AND SEWER DISTRICT"), (r"\bCWD\b", "COUNTY WATER DISTRICT"), (r"\bWATER ASSO\b|\bUSERS ASSO\b", lambda m: m[0] + "CIATION"),
    (r"\bTR PK\b", "TRAILER PARK"), (r"\bTR PARK\b", "TRAILER PARK"), (r"\b(?:TR|TLR|TRAILER) (?:CT|COURT)\b", "TRAILER COURT"), (r"\b(?:MB|MBLE|MOB|MOBILE) (?:HM|HOME) (?:PK|PARK)\b", "MOBILE HOME PARK"), (r"\bMB HOME\b", "MOBILE HOME"),
    (r"\bMOBILE CT\b", "MOBILE COURT"), (r"\bMOBILE HOME CT\b", "MOBILE HOME COURT"), (r"\bMB PK\b", "MOBILE PARK"), (r"\bHO AND WUA\b", "HOMEOWNERS AND WATER USERS ASSOCIATION"), (r"\bGRT FLS\b", "GREAT FALLS"),
    (r"\bSILVERBOW\b", "SILVER BOW"), (r"#(?=\d)", "NO. "), (r"\bSEW DISTRICT\b", "SEWER DISTRICT"), (r"\bSO\.SIDE\b", "SOUTH SIDE"), (r"\bJUDITH BASIN CTY\b", "JUDITH BASIN COUNTY"), (r"\bCORRECT FACIL$", "CORRECTIONAL FACILITY"),
    (r"(?<=[A-Z]) CO (?=(WATER|SERVICE|DISTRICT|W|VALLEY)\b)", " COUNTY "), (r"\bCOUNTY WATER DISTRICT 101$", "COUNTY WATER DISTRICT 101"), (r"\bST IGNATIUS\b", "ST. IGNATIUS"), (r"\bST LABRE\b", "ST. LABRE"), (r"\bST MARY\b", "ST. MARY"),
]
WORDS = {"DIST": "DISTRICT", "DIS": "DISTRICT", "DISTR": "DISTRICT", "ASSOC": "ASSOCIATION", "ASSN": "ASSOCIATION", "CORP": "CORPORATION", "DEPT": "DEPARTMENT", "SUBD": "SUBDIVISION", "SUB": "SUBDIVISION",
         "HOA": "HOMEOWNERS ASSOCIATION", "WUA": "WATER USERS ASSOCIATION", "MHP": "MOBILE HOME PARK", "COOP": "COOPERATIVE", "APTS": "APARTMENTS", "MSLA": "MISSOULA", "KSPL": "KALISPELL", "WTR": "WATER", "TRLR": "TRAILER", "PK": "PARK",
         "HM": "HOME", "CG": "CAMPGROUND", "WS": "WATER SYSTEM", "SYS": "SYSTEM", "CT": "COURT", "DORM": "DORMITORY"}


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
