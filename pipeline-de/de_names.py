"""Writes out the short words in Delaware's water system names, in the app's copy only (site-data/DE keeps EPA's names).

usage: .venv/bin/python -B -I pipeline-de/de_names.py <public/data/DE folder> [--write]

EPA's file has "MT PLEASANT MHP, LLC", "TEAL POINT (TUI)" and "PONDS OF ODESSA (AWC)". (TUI) is Tidewater Utilities, Inc. and (AWC) is Artesian Water Company, the two companies that own them. The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing.
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"\s+", " "), (r"\(TUI\)", "(TIDEWATER UTILITIES)"), (r"\(AWC\)", "(ARTESIAN WATER COMPANY)"), (r"^DELMAR UTILITY COMM \(TN OF DELMAR\)$", "DELMAR UTILITY COMMISSION (TOWN OF DELMAR)"),
    (r"^HENLOPEN ACRES, TOWN OF$", "TOWN OF HENLOPEN ACRES"), (r"^BLADES, TOWN OF$", "TOWN OF BLADES"), (r"^MUNICIPAL SERVICES COMMISSION$", "MUNICIPAL SERVICES COMMISSION (CITY OF NEW CASTLE)"), (r"^SLAUGHTER BEACH PWS$", "SLAUGHTER BEACH WATER SYSTEM"),
    (r"\bLLC\.$", "LLC"), (r"^MT ", "MOUNT "), (r" SYS(\d)$", r" SYSTEM \1"), (r"SYSTEM #(\d)", r"SYSTEM \1"), (r"\bEAST NCC DISTRICT\b", "EAST NEW CASTLE COUNTY DISTRICT"),
]
WORDS = {"MHP": "MOBILE HOME PARK", "MHC": "MANUFACTURED HOME COMMUNITY", "ASSOC": "ASSOCIATION", "DEPT": "DEPARTMENT", "INC": "INC"}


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
