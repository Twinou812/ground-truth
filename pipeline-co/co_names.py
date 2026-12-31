"""Writes out the short words in Colorado's water system names, in the app's copy only (site-data/CO keeps EPA's names, and check.py compares those).

usage: .venv/bin/python -B -I pipeline-co/co_names.py <public/data/CO folder> [--write]

EPA's file has "WIDEFIELD WSD" and "WALSENBURG CITY OF". The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing.
In Colorado's file WSD is a water and sanitation district, MD a metropolitan district, WD a water district and WC a water company. Letters nobody could prove (WA, MHC, WCA, WIA, RHP, WJ, KV, JCMHP) stay letters.
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"^PINON PINES PROPERTY  LLC$", "PINON PINES PROPERTY LLC"), (r"\s+", " "), (r", (?=LLC$|INC\b)", " "), (r"\bINC\.$", "INC"), (r"\bCO[- ]OP\b", "COOPERATIVE"), (r"^RIVER-DALE\b", "RIVERDALE"),
    (r"^(.+?),? (CITY|TOWN) OF$", r"\2 OF \1"), (r"^(.+) THE$", r"THE \1"),
    (r"^ARAPAHOE CNTY WWWA$", "ARAPAHOE COUNTY WATER AND WASTEWATER AUTHORITY"), (r"^STERLING RANCH CAB$", "STERLING RANCH COMMUNITY AUTHORITY BOARD"),
    (r"\bNO (?=\d)", "NO. "), (r"\bMT (?=[A-Z])", "MT. "), (r"\bFT (?=[A-Z])", "FORT "), (r"\bST (?=[A-Z])", "ST. "),
    (r"\bASSN\b", "ASSOCIATION"), (r"\bTP\b", "TRAILER PARK"), (r"\bADAMS CO\b", "ADAMS COUNTY"),
]
WORDS = {"WSD": "WATER AND SANITATION DISTRICT", "MD": "METROPOLITAN DISTRICT", "WD": "WATER DISTRICT", "WC": "WATER COMPANY", "WS": "WATER SYSTEM", "WCD": "WATER CONSERVANCY DISTRICT",
         "HOA": "HOMEOWNERS ASSOCIATION", "POA": "PROPERTY OWNERS ASSOCIATION", "WUA": "WATER USERS ASSOCIATION", "MHP": "MOBILE HOME PARK", "SUBD": "SUBDIVISION", "ASSOC": "ASSOCIATION", "DIST": "DISTRICT",
         "MTN": "MOUNTAIN", "CNTY": "COUNTY", "CORP": "CORPORATION", "COOP": "COOPERATIVE", "CG": "CAMPGROUND", "MFCTD": "MANUFACTURED"}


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
        done += new != r["name"]
        r["name"] = new
    if write:
        p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(f"{done:,} names written out{'' if write else ' (nothing written)'}")


if __name__ == "__main__":
    main(sys.argv[1], "--write" in sys.argv)
