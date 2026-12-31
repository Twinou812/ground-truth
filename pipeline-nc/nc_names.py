"""Writes out the short words in North Carolina's water system names, in the app's copy only (site-data/NC keeps EPA's names, and check.py compares those).

usage: .venv/bin/python -B -I pipeline-nc/nc_names.py <public/data/NC folder> [--write]

EPA's file shortens many words: "HOLLOW S/D" is a subdivision, "WTR DIST" a water district. content/water-names.json can't do this, because a line there may not touch a name in any other
state. The number stays the same, and with it the link to EPA's own record. A second run changes nothing.
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"`", "'"), (r"\s+", " "), (r"--", " - "), (r" ?@ ?", " AT "),
    (r"^CFPUA ?- ?", "CAPE FEAR PUBLIC UTILITY AUTHORITY - "),
    (r"^USMC LEJEUNE - ", "MARINE CORPS BASE CAMP LEJEUNE - "), (r"\bNEW RIVER AIR ST$", "NEW RIVER AIR STATION"), (r"\bAFB$", "AIR FORCE BASE"), (r"/FT BRAGG$", " - FORT BRAGG"),
    (r"^FARM WATER SYSTEM \(THE\)$", "THE FARM WATER SYSTEM"), (r"^HOLLOWS WATER SYSTEM \(THE\)$", "THE HOLLOWS WATER SYSTEM"),
    (r"\bMHPFAYETTEVILLE PWC$", "MHP FAYETTEVILLE PWC"), (r"[/ ]+FAYETTEVILLE PWC$", " - FAYETTEVILLE PUBLIC WORKS COMMISSION"), (r"^FAYETTEVILLE PUBLIC WORKS COMM$", "FAYETTEVILLE PUBLIC WORKS COMMISSION"),
    (r"\bUTILITIES COMM$", "UTILITIES COMMISSION"), (r"^FELTONSVILLE COMM ", "FELTONSVILLE COMMUNITY "), (r"\bCOMM(?= (?:WATER|WTR|WS|ASSOC))", "COMMUNITY"),
    (r"\bASSISTED LIVI$", "ASSISTED LIVING"), (r"\bCOUNTRY CLU$", "COUNTRY CLUB"), (r"\bSERVICE DIS$", "SERVICE DISTRICT"), (r"\bDISTRCT$", "DISTRICT"), (r"\bPLAYHS$", "PLAYHOUSE"), (r"\bCOUNTRY XING$", "COUNTRY CROSSING"),
    (r"\bOWNERS ASSO\.$", "OWNERS ASSOCIATION"), (r"\bRETIRE PARK$", "RETIREMENT PARK"), (r"\bPUBLIC UTIL-", "PUBLIC UTILITIES-"), (r"\bREHAB\.", "REHAB"), (r"\bREGIONAL WASA AUTHORITY WELL$", "REGIONAL WATER & SEWER AUTHORITY WELL"), (r"\bWASA$", "WATER & SEWER AUTHORITY"),
    (r"\bWTR&SEWER\b", "WATER & SEWER"), (r"\bW/S$", "WATER SYSTEM"), (r"\bWS$", "WATER SYSTEM"), (r"\bWS(?= - FAY)", "WATER SYSTEM"), (r"\bRO WATER SYSTEM$", "REVERSE OSMOSIS WATER SYSTEM"),
    (r"\bMH S/D\b", "MOBILE HOME SUBDIVISION"), (r"\bS/D\(", "S/D ("), (r"\bS/D\b", "SUBDIVISION"), (r"(?<=[A-Z]) SD(?=$| - )", " SUBDIVISION"), (r"\bMH(?= (?:VILLAGE|COURT|LIVING))", "MOBILE HOME"), (r" TP(?=$| NO)", " TRAILER PARK"),
    (r"\bNO\.? (?=\d)", "NO. "), (r"\bWTP\b", "WATER TREATMENT PLANT"), (r"\bST EXT$", "STREET EXTENSION"), (r"\bLANES EXT\b", "LANES EXTENSION"), (r"\bHENRY ST$", "HENRY STREET"), (r"-HOLIDAY LN SEC$", " - HOLIDAY LANE SECTION"), (r"\bCRK SEC$", "CREEK SECTION"),
    (r"-SW CHATHAM$", " - SOUTHWEST CHATHAM"), (r"WATER SYSTEM-SE$", "WATER SYSTEM - SOUTHEAST"), (r" - N GASTON$", " - NORTH GASTON"), (r" - W JACKSON$", " - WEST JACKSON"), (r"\bPFEIFFER-N STANLY\b", "PFEIFFER-NORTH STANLY"),
    (r"^LEA ACRES WATER CO ", "LEA ACRES WATER COMPANY "), (r"/ROBESON CO$", " - ROBESON COUNTY"), (r"(?<=[A-Z]) CO\.?(?=$| |-)", " COUNTY"), (r"\bCOUNTY-(?=[A-Z])", "COUNTY - "),
]
WORDS = {"WTR": "WATER", "SWR": "SEWER", "DIST": "DISTRICT", "ASSOC": "ASSOCIATION", "SYST": "SYSTEM", "SYS": "SYSTEM", "AUTH": "AUTHORITY", "CORP": "CORPORATION", "UNIV": "UNIVERSITY", "RD": "ROAD", "DR": "DRIVE", "AVE": "AVENUE",
         "BLVD": "BOULEVARD", "CTR": "CENTER", "CRK": "CREEK", "MTN": "MOUNTAIN", "MNR": "MANOR", "SECT": "SECTION", "REG": "REGIONAL", "APTS": "APARTMENTS", "DEV": "DEVELOPMENT", "MHP": "MOBILE HOME PARK", "MHC": "MOBILE HOME COMMUNITY",
         "POA": "PROPERTY OWNERS ASSOCIATION"}


def spelled(name):
    n = re.sub(r"\s+", " ", name.strip())
    m = re.fullmatch(r"([A-Z .'`-]+?),? (TOWN|CITY|VILLAGE) OF(?: \((.+)\))?", n)          # "MICRO, TOWN OF (COUNTY LINE)"
    if m:
        n = f"{m[2]} OF {m[1]}" + (f" ({m[3]})" if m[3] else "")
    for a, b in FIRST:
        n = re.sub(a, b, n)
    n = re.sub(r"[A-Z]+", lambda m: WORDS.get(m[0], m[0]), n)
    return re.sub(r" - -? ?", " - ", re.sub(r"\s+", " ", n)).strip()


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
