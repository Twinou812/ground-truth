"""Writes out the short words in Washington's water system names, in the app's copy only (site-data/WA keeps EPA's names, and wa.py compares those).

usage: .venv/bin/python -B -I pipeline-wa/wa_names.py <public/data/WA folder> [--write]

EPA's file has "SPO CO WATER DIST 3 SYS 1" and "SNO PUD 1 - STORM LAKE RIDGE". The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing.
SNO, SPO and YAK are Snohomish, Spokane and Yakima: each of those systems is in that county in EPA's file (checked below). PUD stays PUD, because that is what people call it.
Letters nobody proved (LUD, LWWSD, KPN, KZH, CFP) stay letters, and so do the bare numbers at the end of a name.
PRIVATE: small systems whose name may be a private person's. They get the plain name the other states use.
"""
import json, re, sys
from pathlib import Path

PRIVATE = {"105311103", "WA5302011", "WA5319001", "WA5333924", "WA5324707", "WA5371605", "WA53AD731"}
FIRST = [(r"\s+", " "), (r"^SNO PUD 1 ?- ?", "SNOHOMISH COUNTY PUD 1 - "), (r"^SPO CO\b", "SPOKANE COUNTY"), (r"^YAK CO\b", "YAKIMA COUNTY"), (r"^PAC CO\b", "PACIFIC COUNTY"),
         (r"\bCO (?=(PUD|WATER DIST|WD)\b)", "COUNTY "), (r"\bWATER DEPARTMENT CITY$", "WATER DEPARTMENT"), (r"\bCO OP\b", "COOPERATIVE"), (r"^VETERANS AFFAIR MED CTR DEPT OF$", "VETERANS AFFAIRS MEDICAL CENTER"), (r"\bCOMM\.? (?=(CLUB|WATER|ASSN|ASSOC)\b)", "COMMUNITY "), (r"\bMAINTENANCE COMM$", "MAINTENANCE COMMISSION"), (r"\bIRRIG DIST\b", "IRRIGATION DISTRICT"),
         (r"\bWATER & WASTEWATER DISTR$", "WATER & WASTEWATER DISTRICT"), (r"\bLIGHT & WATER CO$|\bWATER CO(?= |$)", lambda m: m[0] + "MPANY"), (r"\bSUPPLY CO$", "SUPPLY COMPANY"), (r"\bCONF C(EN)?TE?R\b", "CONFERENCE CENTER"), (r" $", "")]
WORDS = {"DIST": "DISTRICT", "ASSN": "ASSOCIATION", "ASSOC": "ASSOCIATION", "DEPT": "DEPARTMENT", "SYS": "SYSTEM", "MHP": "MOBILE HOME PARK", "HOA": "HOMEOWNERS ASSOCIATION", "COOP": "COOPERATIVE", "WD": "WATER DISTRICT", "RES": "RESERVOIR"}


def spelled(name):
    n = name.strip()
    if re.search("[a-z]", n) and re.match(r"Mukilteo Water", n):
        return n.replace("Distr", "District") if n.endswith("Distr") else n
    if re.search("[a-z]", n):
        return re.sub(r"\s+", " ", n)
    for a, b in FIRST:
        n = re.sub(a, b, n)
    return re.sub(r"\b([A-Z]+)\b\.?", lambda m: WORDS.get(m[1], m[0]), n).strip()


def main(folder, write=False):
    done, seen = 0, set()
    p, base = Path(folder) / "water-systems.json", Path(folder)
    d = json.loads(p.read_text(encoding="utf-8"))
    for r in d["rows"]:
        if r["pwsid"] in PRIVATE:
            new = f"Small private water system ({r['pwsid']})"
            seen.add(r["pwsid"])
        else:
            new = spelled(r["name"])
            assert spelled(new) == new, (r["name"], new, spelled(new))
        done += new != r["name"]
        r["name"] = new
    assert seen == PRIVATE, PRIVATE - seen
    if write:
        p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(f"{done:,} names written out{'' if write else ' (nothing written)'}")


if __name__ == "__main__":
    main(sys.argv[1], "--write" in sys.argv)
