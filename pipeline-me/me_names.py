"""Writes out the short words in Maine's water system names, in the app's copy only (site-data/ME keeps EPA's names).

usage: .venv/bin/python -B -I pipeline-me/me_names.py <public/data/ME folder> [--write]

EPA's file has "SUNRISE SERENITY TP" and "FORT KENT W & W DEPARTMENT". The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing.
What each short word stands for was taken from the state's own list of drinking water alerts and its PFAS list where the system is there (Sunrise Serenity TP is a trailer park).
"W & W" stays as it is: nobody has read whether that is water and wastewater.
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"\s+", " "), (r"# ?(?=\d)", ""), (r"(?<=[A-Z])- ", " - "), (r"\bFOUR WINDS HOMEOWNERS ASSN\b", "FOUR WINDS HOMEOWNERS ASSOCIATION"), (r"\bM H COMMUNITY\b", "MOBILE HOME COMMUNITY"), (r"\bMOBILE HOME PK$", "MOBILE HOME PARK"),
    (r"\bMH PARK\b", "MOBILE HOME PARK"), (r"\bWHIPPOORWILL HILL MOBILE HOME$", "WHIPPOORWILL HILL MOBILE HOME PARK"), (r"\bREDEVELOP AUTHORITY\b", "REDEVELOPMENT AUTHORITY"), (r"\bWATER DIST -SEAL$", "WATER DISTRICT - SEAL HARBOR"), (r"\bWATER DIST NORTH$", "WATER DISTRICT - NORTHEAST HARBOR"),
    (r"\bVILLAGE CORP\b", "VILLAGE CORPORATION"), (r"\bBROWNVILLE JCT\b", "BROWNVILLE JUNCTION"), (r"\bBIDDEFORD SACO DIV$", "BIDDEFORD SACO DIVISION"), (r"\bDISTRICT-GREATER$", "DISTRICT - GREATER PORTLAND"), (r"\bWATER DIVISION$", "WATER DIVISION"),
]
WORDS = {"MHP": "MOBILE HOME PARK", "MHC": "MOBILE HOME COMMUNITY", "TP": "TRAILER PARK", "WD": "WATER DISTRICT", "DEPT": "DEPARTMENT", "DIST": "DISTRICT", "STD": "STANDARD", "APTS": "APARTMENTS", "CONDO": "CONDOMINIUM", "CONDOS": "CONDOMINIUMS", "BLDG": "BUILDING"}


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
