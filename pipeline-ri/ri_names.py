"""Writes out the short words in Rhode Island's water system names, in the app's copy only (site-data/RI keeps EPA's names, and check.py compares those).

usage: .venv/bin/python -B -I pipeline-ri/ri_names.py <public/data/RI folder> [--write]

EPA's file has "PROVIDENCE-CITY OF" and "ASSN". The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing.
"CNE" (two entry points in Coventry) stays letters: nobody has confirmed what it stands for.
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"\s+", " "), (r"^SCITUATE HIGH SCHOOL & MIDDLE SCHOOL$", "SCITUATE HIGH SCHOOL AND MIDDLE SCHOOL"), (r"^UNITED STATES NAVY -FORT ADAMS$", "UNITED STATES NAVY - FORT ADAMS"),
    (r"^NAVAL STATION, NEWPORT$", "NAVAL STATION NEWPORT"), (r"^([A-Z ]+?)(?:-|, | )(CITY|TOWN) OF\b", r"\2 OF \1"), (r"^(.+), THE$", r"THE \1"), (r", TOWN HALL$", ""),
    (r"\bWATER DEPT-NORTH END$", "WATER DEPARTMENT - NORTH END"), (r"\bWATER SYSTEM-POINT JUDITH$", "WATER SYSTEM - POINT JUDITH"), (r"^SOUTH KINGSTOWN-", "SOUTH KINGSTOWN - "), (r"^WARWICK-P", "WARWICK - P"),
    (r"^(PAWTUCKET WATER SUPPLY BOARD) VEOLIA-NA$", r"\1"), (r"\bASSOCIATI$", "ASSOCIATION"), (r"\bCOOPERATIVE CO$", "COOPERATIVE CO."), (r"\bASSN\b\.?", "ASSOCIATION"), (r"\bMHP\b", "MOBILE HOME PARK"),
    (r"\bALR$", "ASSISTED LIVING RESIDENCE"), (r"\bREHAB\b", "REHABILITATION"),
]


def spelled(name):
    n = name.strip()
    for a, b in FIRST:
        n = re.sub(a, lambda m, b=b: m.expand(b), n)
    return n.strip()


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
