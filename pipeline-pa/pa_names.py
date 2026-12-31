"""Writes out the short words in Pennsylvania's water system names, in the app's copy only (site-data/PA keeps EPA's names, and check.py compares those).

usage: .venv/bin/python -B -I pipeline-pa/pa_names.py <public/data/PA folder> [--write]

EPA's file cuts names at 30 letters and shortens nearly every word: "PAW CEASETOWN", "MUN WATER AUTH OF ALIQUIPPA". content/water-names.json can't do this, because a line there may not
touch a name in any other state, and AUTH, BORO and TWP are in many. The number stays the same, and with it the link to EPA's own record. A second run changes nothing.
"""
import json, re, sys
from pathlib import Path

PAW = "PENNSYLVANIA AMERICAN WATER - "
AQ = "AQUA PENNSYLVANIA - "
OWNERS = [                       # letters or short words at the front, for who owns it
    (r"^PA[- ]AMER(?:ICAN)?(?: WATER)?(?: CO)?$", "PENNSYLVANIA AMERICAN WATER"),
    (r"^PA[- ]AMER(?:ICAN)?(?: WATER)?(?: CO(?:MPANY)?\b)?[- ]*", PAW),
    (r"^PAWC? ", PAW),
    (r"^AQUA PA(?: WATER CO| INC)? ", AQ),
    (r"^VEOLIA WATER PA(?: INC)? ", "VEOLIA WATER - "),
    (r"^MAWC ", "MUNICIPAL AUTHORITY OF WESTMORELAND COUNTY - "),
    (r"^LCA WLSA ", "LEHIGH COUNTY AUTHORITY - WESTERN LEHIGH, "),
    (r"^LCA ", "LEHIGH COUNTY AUTHORITY - "),
    (r"^HCA ", "HAZLETON CITY AUTHORITY - "),
    (r"^BCWSA ", "BUCKS COUNTY WATER & SEWER AUTHORITY - "),
    (r"^NWWA ", "NORTH WALES WATER AUTHORITY - "),
    (r"^ICMSA +", "INDIANA COUNTY MUNICIPAL SERVICES AUTHORITY - "),
    (r"^SCMA[- ]", "SCHUYLKILL COUNTY MUNICIPAL AUTHORITY - "),
    (r"^LCWSA ", "LYCOMING COUNTY WATER & SEWER AUTHORITY - "),
    (r"^DTMA ", "DOYLESTOWN TOWNSHIP MUNICIPAL AUTHORITY - "),
    (r"^CTMA ", "COWANSHANNOCK TOWNSHIP MUNICIPAL AUTHORITY - "),
    (r"^BCRA ", "BRODHEAD CREEK REGIONAL AUTHORITY - "),
    (r"^SBWJA ", "SPRING-BENNER-WALKER JOINT AUTHORITY - "),
    (r"^RAWA ", "READING AREA WATER AUTHORITY - "),
    (r"^SWT ", "SOUTH WHITEHALL TOWNSHIP - "),
    (r"^SCI ", "STATE CORRECTIONAL INSTITUTION - "),
    (r"^ST(?:ATE)? CORR(?:ECT)? INST ", "STATE CORRECTIONAL INSTITUTION - "),
    (r"^FEDERAL CORR INSTITUTE ", "FEDERAL CORRECTIONAL INSTITUTION - "),
    (r"^ZULLINGER WATER SYSTEM WTMA$", "ZULLINGER WATER SYSTEM (WASHINGTON TOWNSHIP MUNICIPAL AUTHORITY)"),
    (r"^VA HEALTHCARE SYSTEM HEINZ$", "VA PITTSBURGH HEALTHCARE SYSTEM - H.J. HEINZ III"),
]
CUT = [                          # words EPA's file cut off at the end
    (r"\bMUN A$", "MUNICIPAL AUTHORITY"), (r"\bA A$", "AREA AUTHORITY"), (r"\bM A\b", "MUNICIPAL AUTHORITY"), (r"\bJMA$", "JOINT MUNICIPAL AUTHORITY"), (r"(?<=TWP )MA\b|\bMA$", "MUNICIPAL AUTHORITY"), (r" - SCI ", " - STATE CORRECTIONAL INSTITUTION "), (r"\bS&W\b|\bS & W\b", "SEWER & WATER"), (r"\bJOINT PWD$", "JOINT PUBLIC WORKS DEPARTMENT"), (r"\bJM AUTH", "JOINT MUNICIPAL AUTH"), (r"^MCMA ", "MIFFLIN COUNTY MUNICIPAL AUTHORITY - "),
    (r"\bAUTHORIT$|\bAUT$|\bAU$", "AUTHORITY"), (r"\bCONNELLSV$", "CONNELLSVILLE"), (r"\bINDIANA D$", "INDIANA"), (r"\bSUPPL$", "SUPPLY"), (r"\bOAKRIDG$", "OAKRIDGE"), (r"\bMUNCI\b", "MUNICIPAL"),
    (r"\bDEPTARTMENT$|\bDEPART$", "DEPARTMENT"), (r"\bWATR\b|\bWAT(?= AUTH)", "WATER"), (r"\bPUNXSY$", "PUNXSUTAWNEY"), (r"\bBOR(?= WATER)", "BOROUGH"),
    (r"\bWA(?= SYS)", "WATER"), (r"\bRWA$", "REGIONAL WATER AUTHORITY"), (r"\bWA(?= [A-Z])", "WATER AUTHORITY -"), (r"\bWA$", "WATER AUTHORITY"), (r"\bJMUN\b", "JOINT MUNICIPAL"), (r"\bVETERANS ADM HOSP$", "VETERANS ADMINISTRATION HOSPITAL"),
]
WORDS = {"AUTH": "AUTHORITY", "MUNI": "MUNICIPAL", "MUN": "MUNICIPAL", "MUNIC": "MUNICIPAL", "BORO": "BOROUGH", "TWP": "TOWNSHIP", "CNTY": "COUNTY", "JT": "JOINT", "JNT": "JOINT", "DEPT": "DEPARTMENT", "SYS": "SYSTEM",
         "ASSN": "ASSOCIATION", "ASSOC": "ASSOCIATION", "APTS": "APARTMENTS", "APT": "APARTMENTS", "DIV": "DIVISION", "DIST": "DISTRICT", "DISTR": "DISTRICT", "REG": "REGIONAL", "WKS": "WORKS", "CTY": "CITY", "UNIV": "UNIVERSITY", "TRMT": "TREATMENT", "PLT": "PLANT",
         "WTP": "WATER TREATMENT PLANT", "EST": "ESTATES", "CTR": "CENTER", "INST": "INSTITUTION", "CORR": "CORRECTIONAL", "FAC": "FACILITY", "PRESBY": "PRESBYTERIAN", "RET": "RETIREMENT", "CONS": "CONSECUTIVE", "GEN": "GENERAL", "SECT": "SECTION",
         "COOP": "COOPERATIVE", "POA": "PROPERTY OWNERS ASSOCIATION", "HOA": "HOMEOWNERS ASSOCIATION", "MHC": "MOBILE HOME COMMUNITY", "MHP": "MOBILE HOME PARK", "PCH": "PERSONAL CARE HOME", "SUPPLYS": "SUPPLY"}


def spelled(name):
    n = re.sub(r"\s+", " ", name.strip()).replace("WATER&SEWER", "WATER & SEWER")
    for a, b in OWNERS:
        n, k = re.subn(a, b, n)
        if k:
            break
    n = re.sub(r" PA LLC$", " LLC", n)
    for a, b in CUT:
        n = re.sub(a, b, n)
    # CO is a county before the words of an authority, and a company after WATER.
    n = re.sub(r"\bCO(?= (?:MUN|JOINT|JT|AUTH|WATER AUTH|CORR|SEWER))", "COUNTY", n)
    n = re.sub(r"(?<=WATER )CO\b", "COMPANY", n)
    n = re.sub(r"[A-Z]+", lambda m: WORDS.get(m[0], m[0]), n)
    n = re.sub(r"^([NSEW]) (?=[A-Z]{4})", lambda m: {"N": "NORTH ", "S": "SOUTH ", "E": "EAST ", "W": "WEST "}[m[1]], n)
    return re.sub(r" - -? ?", " - ", n).strip()


def main(folder, write=False):
    done = 0
    for f, key in (("water-systems.json", "rows"),):
        p = Path(folder) / f
        d = json.loads(p.read_text(encoding="utf-8"))
        for r in d[key]:
            new = spelled(r["name"])
            assert spelled(new) == new, (r["name"], new, spelled(new))
            done += new != r["name"]
            r["name"] = new
        if write:
            p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(f"{done:,} names written out{'' if write else ' (nothing written)'}")


if __name__ == "__main__":
    main(sys.argv[1], "--write" in sys.argv)
