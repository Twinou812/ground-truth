"""Writes out the short words in Florida's water system names, in the app's copy only (site-data/FL keeps EPA's names, and check.py compares those).

usage: .venv/bin/python -B -I pipeline-fl/fl_names.py <public/data/FL folder> [--write]

EPA's file has "OCALA, CITY OF (2 WTPS)" and "OAKWOOD MANOR(CONSEC.TO MIMS)". The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing.
- How many water plants a system has is left out: it is not part of its name. A water plant with a number in its name keeps it.
- "Consecutive" is the rule's word for a system that buys its water, so the name says that.
- Letters nobody could prove (EREC, FIMC, RPUMA, HCWRC, H & H) stay letters.
"""
import json, re, sys
from pathlib import Path

PLANTS = r"\(?\b\d ?(?:WPS?|WTPS)(?:/1POE)?\)?$"
CITY = r"^([A-Z' .()-]+?),? ?-? ?(CITY|TOWN|VILLAGE) OF(?: ?-)? ?(WATER SYSTEM|W/S|WATER SYS\.|WATER DEPT\.|UTILITIES DEPT\.|WATER PLANT)?$"
FIRST = [
    (r"\s+", " "), (r" ; ", " & "), (PLANTS, ""), (r" - WPS 1,2,3$", ""), (r"\s+$", ""), (r"\(CITY OF\)$", ""),
    (r" ?\(CONSEC\.TO MIMS\)?$", " (BUYS WATER FROM MIMS)"), (r" ?-?\(?\bCONSEC(?:UTIVE)?\b\.?\)", " (BUYS ITS WATER)"), (r" CONSEC\.WTR SYSTEM", " WATER SYSTEM (BUYS ITS WATER)"), (r" -MSBU(?= )", ""),
    (r"^(ARCADIA) WATER DEPT, CITY OF$", r"CITY OF \1 WATER DEPARTMENT"), (r"^(DEFUNIAK SPRINGS) W/S, CITY OF$", r"CITY OF \1 WATER SYSTEM"), (r"^(PORT RICHEY|SAN ANTONIO|CENTER HILL|VENICE) WATER DEPT[ -]+CITY OF$", r"CITY OF \1 WATER DEPARTMENT"),
    (r"^(RIVIERA BEACH) (UTILITY DISTRICT), CITY OF$", r"CITY OF \1 \2"), (r"^(TEQUESTA) PWS, VILLAGE OF$", r"VILLAGE OF \1 PUBLIC WATER SYSTEM"), (r"^(JUPITER) (PUBLIC WATER SYSTEM),TOWN OF$", r"TOWN OF \1 \2"), (r"^TAMARAC \((EAST|WEST)\), CITY OF$", r"CITY OF TAMARAC (\1)"),
    (r"^DAVIE, TOWN OF, #3 & #5$", "TOWN OF DAVIE, PLANTS 3 AND 5"), (r"^CHARLIE CREEK-THE VILLAGE OF$", "THE VILLAGE OF CHARLIE CREEK"),
    (CITY, lambda m: f"{m[2]} OF {m[1]}" + (f" {m[3]}" if m[3] else "")), (r"^(CITY OF POMPANO)$", r"\1 BEACH"),
    (r"^VC/", "VOLUSIA COUNTY - "), (r"^OCUD/", "ORANGE COUNTY UTILITIES - "), (r"^SJCU ?- ?", "ST. JOHNS COUNTY UTILITIES - "), (r"^BCWWS ", "BROWARD COUNTY WATER - DISTRICT "), (r"^MDWASA ?[-/] ?", "MIAMI-DADE WATER AND SEWER - "),
    (r"^FKAA J\. ROBERT DEAN W\.T\.P\.$", "FLORIDA KEYS AQUEDUCT AUTHORITY - J. ROBERT DEAN WATER TREATMENT PLANT"), (r"^FKAA - FLORIDA KEYS R\.O\. PLANTS$", "FLORIDA KEYS AQUEDUCT AUTHORITY - REVERSE OSMOSIS PLANTS"),
    (r"^PCUD-", "PASCO COUNTY UTILITIES - "), (r"^HCWRD/", "HILLSBOROUGH COUNTY WATER RESOURCES - "), (r"^TWA ", "TOHO WATER AUTHORITY "), (r"^GRU - ", "GAINESVILLE REGIONAL UTILITIES - "),
    (r"^(CITRUS|HERNANDO) CO UTL[-/]", r"\1 COUNTY UTILITIES - "), (r"\bNAS (?=PENS|SAUF|WHIT)", "NAVAL AIR STATION "), (r"^N\.S\. MAYPORT", "NAVAL STATION MAYPORT"),
    (r"\bS/D(?=\()", "SUBDIVISION "), (r"\bS/D\b|\bSD\b", "SUBDIVISION"), (r"\bW/S\b", "WATER SYSTEM"), (r"\bM\. ?H\. ?P\.|\bM H P\b", "MOBILE HOME PARK"), (r"\bM\.H\./", "MOBILE HOME "), (r"\bM\.H\. ", "MOBILE HOME "), (r"\bR\. ?V\.(?=R)", "RV "), (r"\bR\.V\.", "RV"), (r"\bRVP\b", "RV PARK"), (r"\bTP\b", "TRAILER PARK"), (r"\bTR PK\b", "TRAILER PARK"), (r"\bPK\b", "PARK"),
    (r"\bCO\.WTR\.", "COUNTY WATER"), (r"\bDOGWOOD EST\b", "DOGWOOD ESTATES"), (r"\bAIRE EST\.", "AIRE ESTATES"), (r"\bMOB EST\b", "MOBILE ESTATES"), (r"\b(GADSDEN|MARTIN|LEON|SARASOTA|BREVARD) CO\b\.?", r"\1 COUNTY"), (r"\bC\.C\.", "COUNTRY CLUB"), (r"\bSPRINGS CC\b", "SPRINGS COUNTRY CLUB"),
    (r"\bW\.T\.P\.", "WATER TREATMENT PLANT"), (r"\bFT\b\.?(?= )", "FORT"), (r"\bST (?=LUCIE|PETERSBURG)", "ST. "), (r"\bCOMMUNITY DEL\. DIST\.", "COMMUNITY DEVELOPMENT DISTRICT"), (r"\bDISTIRCT\b", "DISTRICT"), (r"\bHOME COMM$", "HOME COMMUNITY"), (r"\bCORRECTIONAL INST\b\.?", "CORRECTIONAL INSTITUTION"), (r"\bSPECIAL UTIL\b", "SPECIAL UTILITY"),
    (r"\(?\bFKA\b", lambda m: m[0].replace("FKA", "FORMERLY")), (r"\bAKA\b", "ALSO CALLED"), (r"\bDBA\b", "DOING BUSINESS AS"), (r"\bWTR\b", "WATER"), (r"\(WS#9\)", "(SYSTEM 9)"), (r"-WS#7$", " (SYSTEM 7)"), (r"C\.PASLAY", "C. PASLAY"), (r"# ?(?=\d)", ""), (r"\( ", "("), (r" ,", ","),
]
WORDS = {"MHP": "MOBILE HOME PARK", "MHC": "MOBILE HOME COMMUNITY", "MH": "MOBILE HOME", "HOA": "HOMEOWNERS ASSOCIATION", "PWS": "PUBLIC WATER SYSTEM", "WS": "WATER SYSTEM", "WTP": "WATER TREATMENT PLANT", "WTPS": "WATER TREATMENT PLANTS", "WPS": "WATER PLANTS", "CDD": "COMMUNITY DEVELOPMENT DISTRICT",
         "ASSN": "ASSOCIATION", "ASSOC": "ASSOCIATION", "DEPT": "DEPARTMENT", "DIST": "DISTRICT", "UTIL": "UTILITY", "SYS": "SYSTEM", "APTS": "APARTMENTS", "CMNTY": "COMMUNITY", "MGMT": "MANAGEMENT", "LN": "LANE", "CT": "COURT"}


def spelled(name):
    n = name.strip()
    for a, b in FIRST:
        n = re.sub(a, b, n)
    n = re.sub(r"\b(" + "|".join(WORDS) + r")\b\.?", lambda m: WORDS[m[1]], n)
    return re.sub(r"\s+", " ", re.sub(r" ,", ",", n)).strip(" -")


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
