"""Writes out the short words in Vermont's water system names, in the app's copy only (site-data/VT keeps EPA's names).

usage: .venv/bin/python -B -I pipeline-vt/vt_names.py <public/data/VT folder> [--write]

EPA's file has "WHEELOCK FIRE DISTRICT 1", "CANAAN FD #2" and "ST JOHNSBURY CENTER F D 1". The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing.
In Vermont a "fire district" is a small local government that often runs a water system. The state's own list writes these names out the same way. "RMC MOBILE HOME PARK" keeps its letters: nobody has read what they stand for.
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"\s+", " "), (r"# ?(?=\d)", ""), (r"\bF D\b", "FIRE DISTRICT"), (r"^READSBORO TOWN OF$", "TOWN OF READSBORO"), (r"^BURLINGTON DEPT PUBLIC WORKS WATER DIV$", "BURLINGTON DEPARTMENT OF PUBLIC WORKS WATER DIVISION"),
    (r"\bWATER CO INC$", "WATER COMPANY INC"), (r"\bWATER CO$", "WATER COMPANY"), (r"\bWATER COOP\b", "WATER COOPERATIVE"), (r"\bCOOP WATER\b", "COOPERATIVE WATER"), (r"\bCOA INC$", "CONDOMINIUM OWNERS ASSOCIATION INC"),
    (r"^ST (?=[A-Z])", "ST. "), (r"\bMT\b", "MOUNT"), (r", LLC\.$", " LLC"),
]
WORDS = {"MHP": "MOBILE HOME PARK", "FD": "FIRE DISTRICT", "DEPT": "DEPARTMENT", "CORP": "CORPORATION", "ASSN": "ASSOCIATION", "ASSOC": "ASSOCIATION", "HOA": "HOMEOWNERS ASSOCIATION", "CONDO": "CONDOMINIUM", "CONDOS": "CONDOMINIUMS", "JCT": "JUNCTION", "AVE": "AVENUE"}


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
