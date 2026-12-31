"""Writes out the short words in New Hampshire's water system names, in the app's copy only (site-data/NH keeps EPA's names).

usage: .venv/bin/python -B -I pipeline-nh/nh_names.py <public/data/NH folder> [--write]

EPA's file has "GRASMERE WATER PCT/MAIN", "NO HAVERHILL WATER AND LIGHT" and "VLG OF NORTHWOOD RDG WTR DIST". The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing.
In New Hampshire a "precinct" or "village district" is a small local government that often runs a water system. Letters nobody has read the meaning of stay as they are (LRMHV, VOA/NNE, W AND E, KOS, MHCC, LOV).
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"\s+", " "), (r"^NO HAVERHILL\b", "NORTH HAVERHILL"), (r"^N (?=SWANZEY|WALPOLE)", "NORTH "), (r"^W STEWARTSTOWN\b", "WEST STEWARTSTOWN"), (r"^ANTRIM DPW/UTILITIES DIV$", "ANTRIM DEPARTMENT OF PUBLIC WORKS UTILITIES DIVISION"),
    (r"^UNH/DURHAM WATER SYS$", "UNIVERSITY OF NEW HAMPSHIRE AND DURHAM WATER SYSTEM"), (r"^AQUARION WATER/NH$", "AQUARION WATER NEW HAMPSHIRE"), (r"^GRASMERE WP/LANDMARK$", "GRASMERE WATER PRECINCT/LANDMARK"), (r"^18 HUGHES LN/EFFINGHAM$", "18 HUGHES LANE/EFFINGHAM"),
    (r"^20 JAFFREY RD$", "20 JAFFREY ROAD"), (r"\bPROP OWNR ASSN\b", "PROPERTY OWNERS ASSOCIATION"), (r"\bWATER /", "WATER/"), (r"\bMT (?=LAUREL|JEFFERSON)", "MOUNT "), (r"\bAT CROTCHED MTN$", "AT CROTCHED MOUNTAIN"), (r"\bAT BLACK MTN$", "AT BLACK MOUNTAIN"),
    (r"\bCONDO ASSN\b", "CONDOMINIUM ASSOCIATION"), (r"\bRIDGE EST$", "RIDGE ESTATES"), (r"\bGREENVILLE EST\b", "GREENVILLE ESTATES"), (r"^FRANCOEUR APT/", "FRANCOEUR APARTMENT/"),
    (r"\bHARDWOOD HTS\b", "HARDWOOD HEIGHTS"),
]
WORDS = {"MHP": "MOBILE HOME PARK", "DEPT": "DEPARTMENT", "ASSN": "ASSOCIATION", "CONDOS": "CONDOMINIUMS", "DIST": "DISTRICT", "PCT": "PRECINCT", "PRCT": "PRECINCT", "VLG": "VILLAGE", "WTR": "WATER", "SYS": "SYSTEM", "COOP": "COOPERATIVE", "DEV": "DEVELOPMENT",
         "ESTS": "ESTATES", "APTS": "APARTMENTS", "CTR": "CENTER", "SR": "SENIOR", "HSNG": "HOUSING", "RDG": "RIDGE", "SCH": "SCHOOL", "CMNTY": "COMMUNITY", "MNTNC": "MAINTENANCE", "VILL": "VILLAGE", "COMM": "COMMUNITY", "CMPGRND": "CAMPGROUND", "RD": "ROAD", "LN": "LANE", "ST": "STREET"}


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
