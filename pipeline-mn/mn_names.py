"""Writes out the short words in Minnesota's water system names, in the app's copy only (site-data/MN keeps EPA's names).

usage: .venv/bin/python -B -I pipeline-mn/mn_names.py <public/data/MN folder> [--write]

EPA's file has "Warroad MHP Community" and "MN Correctional Facility - Lino Lakes". The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing.
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"\s+", " "), (r"\bAssoc\.$", "Association"), (r"\(Apt\.\)$", "(Apartments)"), (r"\(NWTP\)|\(SWTP\)", ""), (r", Subds\. ", ", Subdivisions "), (r"^MN ", "Minnesota "),
    (r"^NE Corcoran$", "Northeast Corcoran"), (r", Incorporated$", ", Inc."), (r"\bMHP$", "Mobile Home Park"), (r"\bMHP Community$", "Mobile Home Park Community"),
]
WORDS = {"MHP": "Mobile Home Park", "MHC": "Manufactured Home Community"}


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
