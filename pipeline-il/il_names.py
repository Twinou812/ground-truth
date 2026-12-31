"""Writes out the short words in Illinois' water system names, in the app's copy only (site-data/IL keeps EPA's names, and check.py compares those).

usage: .venv/bin/python -B -I pipeline-il/il_names.py <public/data/IL folder> [--write]

content/water-names.json can't do this, because a line there may not touch a name in any other state. The number stays the same, and with it the link to EPA's own record. A second run changes nothing.
Letters nobody could prove (ABS, BLM GW, EJ, FCI, ICF, ILCV, ILDU, ILOG, ILUR, JAWA, LSRC, MCWC, M C L W, SMG, DST) stay letters.
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"\bLCPW\b", "LAKE COUNTY PUBLIC WORKS"), (r"\bLAKE (?:CO\.?|COUNTY) PW\b", "LAKE COUNTY PUBLIC WORKS"), (r"\bIL(?= (?:AMERICAN|VETERANS|YOUTH|UNIVERSITY)\b)", "ILLINOIS"), (r"^U OF I-", "UNIVERSITY OF ILLINOIS - "),
    (r"^IL AMERICAN", "ILLINOIS AMERICAN"), (r"\bCO-OP\b", "COOPERATIVE"), (r"\bCOOP\b", "COOPERATIVE"), (r"\bWATER SY$", "WATER SYSTEM"), (r"\bWATER CO(?:\.(?!-)|(?=,|$))", "WATER COMPANY"), (r"\(JEFFERSON CO\)", "(JEFFERSON COUNTY)"),
    (r"\bSTICKNY\b", "STICKNEY"), (r"\bTRANSMISSIOIN\b", "TRANSMISSION"), (r"\bCOMMSSION\b", "COMMISSION"), (r"\bOPER AND\b", "OPERATIONS AND"), (r"\bMC COOK\b", "MCCOOK"), (r"\bFSHG CL$", "FISHING CLUB"), (r"\bUNIV DVL\b", "UNIVERSITY DEVELOPMENT"),
    (r"\bWATER COMM\.", "WATER COMMISSION"), (r"\bHOME COMM\.", "HOME COMMUNITY"), (r"\bWTR BRD\b", "WATER BOARD"), (r"\bMH COMMUNITY\b", "MOBILE HOME COMMUNITY"), (r"\bASSOC\.", "ASSOCIATION"), (r"\bASSN\.", "ASSOCIATION"),
    (r"\bST (?=(?:ANNE|AUGUSTINE|CHARLES|DAVID|ELMO|FRANCISVILLE|JACOB|JOSEPH|LIBORY|LOUIS|PETER|ROSE)\b)", "ST. "), (r"#0*(?=\d)", "NO. "),
    (r"\s*--\s*|\s+-\s*|\s*-\s+", " - "), (r"(?<=AMERICAN)-", " - "), (r"(?<=^AQUA ILLINOIS)-", " - "), (r"^EJ WATER-", "EJ WATER - "), (r"(?<=PORTFOLIO 5)-S(?=URBANA)", " - "),
]
WORDS = {"DIST": "DISTRICT", "ASSN": "ASSOCIATION", "PWD": "PUBLIC WATER DISTRICT", "RWD": "RURAL WATER DISTRICT", "RWC": "RURAL WATER COMPANY", "SD": "SANITARY DISTRICT", "SNDST": "SANITARY DISTRICT", "MHP": "MOBILE HOME PARK", "PWS": "PUBLIC WATER SUPPLY",
         "TWSP": "TOWNSHIP", "SBDV": "SUBDIVISION", "ESTS": "ESTATES", "WTR": "WATER", "DVN": "DIVISION", "CNTY": "COUNTY", "HOA": "HOMEOWNERS ASSOCIATION"}


def spelled(name):
    n = name.strip()
    for a, b in FIRST:
        n = re.sub(a, b, n)
    n = re.sub(r"\b([A-Z]+)\b", lambda m: WORDS.get(m[1], m[0]), n)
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
