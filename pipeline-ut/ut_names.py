"""Writes out the short words in Utah's water system names, in the app's copy only (site-data/UT keeps EPA's names, and ut.py compares those).

usage: .venv/bin/python -B -I pipeline-ut/ut_names.py <public/data/UT folder> [--write]

EPA's file has "SKYLINE MTN SSD" and "TRIDELL LAPOINT WID". The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing.
SSD is a special service district, WID a water improvement district, ID an improvement district and WCD a water conservancy district: the kinds of local district Utah law names.
NTUA is the Navajo Tribal Utility Authority. Letters nobody proved (PUD, KWU, USCF) stay letters.
"""
import json, re, sys
from pathlib import Path

FIRST = [(r"\s+", " "), (r"\bWCD- ?", "WCD - "), (r"\bBEAR RIVER WCD-", "BEAR RIVER WCD - "), (r"- SO WILLARD$", "- SOUTH WILLARD"), (r"\bW W CO$", "WATERWORKS COMPANY"), (r"\bCO (?=WCD\b)", "COUNTY "), (r"\bSL COUNTY\b", "SALT LAKE COUNTY"),
         (r"^ST (?=GEORGE\b)", "ST. "), (r"\bWATER SSD\b", "WATER SPECIAL SERVICE DISTRICT"), (r"\bCO( INC)?$", r"COMPANY\1"), (r"\bCO\. LLC$", "COMPANY LLC"), (r"\bBIA$", "(BUREAU OF INDIAN AFFAIRS)"), (r"\bCENTER SLC$", "CENTER SALT LAKE CITY"), (r" $", "")]
WORDS = {"SSD": "SPECIAL SERVICE DISTRICT", "WID": "WATER IMPROVEMENT DISTRICT", "ID": "IMPROVEMENT DISTRICT", "WCD": "WATER CONSERVANCY DISTRICT", "ASSN": "ASSOCIATION", "HOA": "HOMEOWNERS ASSOCIATION",
         "DIST": "DISTRICT", "MTN": "MOUNTAIN", "CYN": "CANYON", "NRA": "NATIONAL RECREATION AREA", "NTUA": "Navajo Tribal Utility Authority", "HQ": "HEADQUARTERS", "SUB": "SUBDIVISION"}


def spelled(name):
    n = name.strip()
    for a, b in FIRST:
        n = re.sub(a, b, n)
    return re.sub(r"\b[A-Z]+\b", lambda m: WORDS.get(m[0], m[0]), n).strip()


def main(folder, write=False):
    done = 0
    p = Path(folder) / "water-systems.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    for r in d["rows"]:
        new = spelled(r["name"])
        assert spelled(new) == new, (r["name"], new, spelled(new))
        if new != r["name"] and not write:
            print(r["pwsid"], r["name"], "->", new)
        done += new != r["name"]
        r["name"] = new
    if write:
        p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(f"{done:,} names written out{'' if write else ' (nothing written)'}")


if __name__ == "__main__":
    main(sys.argv[1], "--write" in sys.argv)
