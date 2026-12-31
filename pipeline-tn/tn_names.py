"""Writes out the short words in Tennessee's water system names, in the app's copy only (site-data/TN keeps EPA's names, and check.py compares those).

usage: .venv/bin/python -B -I pipeline-tn/tn_names.py <public/data/TN folder> [--write]

The state cuts words short ("U.D.", "B.P.U.", "W&S"). content/water-names.json can't do this, because a line there may not touch a name in any other state.
The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing. Letters that nobody could prove (H.B.& T.S., JEA, KUB, NSA) stay letters.
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"\s+", " "), (r"^NORTH U\.DEP\. OF DECATUR/BENTON CO$", "NORTH UTILITY DISTRICT OF DECATUR/BENTON COUNTY"), (r"^WATER AUTH OF ", "WATER AUTHORITY OF "), (r"^OLD HICKORY WAT CO-UNION COUNTY$", "OLD HICKORY WATER CO. - UNION COUNTY"),
    (r"^TN AMERICAN SEQUATCHIE VALLEY$", "TENNESSEE AMERICAN WATER - SEQUATCHIE VALLEY"), (r"\bC\.U\.D\.", "CONSOLIDATED UTILITY DISTRICT"), (r"\bU\.D\.", "UTILITY DISTRICT"), (r"\bB\.P\.U\.", "BOARD OF PUBLIC UTILITIES"),
    (r"\bW\.A\.", "WATER AUTHORITY"), (r"\bW\.S\.", "WATER SYSTEM"), (r"\bW\.D\.", "WATER DEPARTMENT"), (r"\bP\.O\.A\.", "PROPERTY OWNERS ASSOCIATION"), (r"\bN\.H\.", "NURSING HOME"),
    (r"\bW&S COMM$", "WATER & SEWER COMMISSION"), (r"\bW&S\b", "WATER & SEWER"), (r"\bGIBSON CO MUNI WATER DIST\b", "GIBSON COUNTY MUNICIPAL WATER DISTRICT"), (r"\bREG WATER AUTH$", "REGIONAL WATER AUTHORITY"),
    (r"\bRESTORATION SOC USA$", "RESTORATION SOCIETY USA"), (r"\bEAST-MONTG WTP$", "EAST-MONTGOMERY WATER TREATMENT PLANT"), (r"\bRIVER RD\b", "RIVER ROAD"), (r"\bDOCK RD\b", "DOCK ROAD"), (r"\bKNOXVILLE HWY\b", "KNOXVILLE HIGHWAY"),
    (r"\bMTN\b", "MOUNTAIN"), (r"\bWATER SYS\b", "WATER SYSTEM"), (r"\bCO(\.)?(?= (UTILITY|BOARD|WATER|#)|$)", "COUNTY"), (r"^WAYNE CO\. ", "WAYNE COUNTY "), (r"#(\d)", r"NO. \1"), (r"(?<=AUTHORITY)NO", " NO"), (r"^ST ", "ST. "),
]
WORDS = {"DIST": "DISTRICT", "DEPT": "DEPARTMENT", "MHP": "MOBILE HOME PARK", "ASSOC": "ASSOCIATION", "MGMT": "MANAGEMENT", "CORP": "CORPORATION", "TN": "TENNESSEE"}


def spelled(name):
    n = name.strip()
    for a, b in FIRST:
        n = re.sub(a, lambda m, b=b: m.expand(b), n)
    n = re.sub(r"\b([A-Z]+)\b", lambda m: WORDS.get(m[1], m[0]), n)
    return re.sub(r"\s+", " ", n).strip().replace("ASSOCIATION.", "ASSOCIATION")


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
