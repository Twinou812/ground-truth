"""Writes out the short words in Wisconsin's water system names, in the app's copy only (site-data/WI keeps EPA's names, and check.py compares those).

usage: .venv/bin/python -B -I pipeline-wi/wi_names.py <public/data/WI folder> [--write]

The state cuts words short ("SAN DIST", "MHP", "INST") and puts some names back to front ("OAKS THE"). content/water-names.json can't do this, because a line there may not touch a name in any other state.
The number stays the same in the data, and with it the link to EPA's own record. A second run changes nothing. Letters that nobody could prove (BV and GV after Coulee Creek Estates, HL in ARBOR HL, 2YK, COM in OAK RIDGE
MOBILE COM) stay letters. WW is waterworks: Menomonee Falls has the same two systems, one for surface water and one for groundwater, on its own page.
"""
import json, re, sys
from pathlib import Path

FIRST = [
    (r"\s+", " "), (r"^BELOIT CITY OF$", "CITY OF BELOIT"), (r"^(.+) THE$", r"THE \1"), (r"^BRISTOL WATERWORKS VILLAGE OF$", "VILLAGE OF BRISTOL WATERWORKS"), (r"^BRISTOL VILLAGE OF EAST$", "VILLAGE OF BRISTOL EAST"),
    (r"^BLOOMFIELD, VILLAGE OF$", "VILLAGE OF BLOOMFIELD"), (r"^(CHASEBURG|LAKE HALLIE) WATERWORKS VILLAGE OF$", r"VILLAGE OF \1 WATERWORKS"), (r"^CALEDONIA WATER UTILITY - VILLAGE OF$", "VILLAGE OF CALEDONIA WATER UTILITY"),
    (r"^GREENVILLE UTILITIES VIL OF", "VILLAGE OF GREENVILLE UTILITIES"), (r"(?<=UTILITIES)/(?=CRESTVIEW)", " - "), (r"^SHELBY TN OF SD 2 (SKYLINE|ARBOR HL)$", r"TOWN OF SHELBY SANITARY DISTRICT 2 \1"), (r"^SHELBY TN OF WEDGEWOOD VLY$", "TOWN OF SHELBY WEDGEWOOD VALLEY"),
    (r"^LINCOLN TN OF SD 1$", "TOWN OF LINCOLN SANITARY DISTRICT 1"), (r"^EDMUND TN OF LINDEN SAN DIST 1$", "EDMUND, TOWN OF LINDEN SANITARY DISTRICT 1"),
    (r"^ST ", "ST. "), (r"^MT ", "MOUNT "), (r"^(ALGOMA|FOND DU LAC|GRAND CHUTE|HOLLAND|LEDGEVIEW|SHEBOYGAN) TN\b", r"\1 TOWN"), (r"^LAND O LAKES", "LAND O' LAKES"),
    (r"^WIS RAPIDS WATER WORKS & LIGHTING COMM$", "WISCONSIN RAPIDS WATER WORKS & LIGHTING COMMISSION"), (r"^CEDARBURG L & W ", "CEDARBURG LIGHT & WATER "), (r"^WI AIR NATIONAL", "WISCONSIN AIR NATIONAL"), (r"\bCONSVTN CTR$", "CONSERVATION CENTER"),
    (r"-FKA WAVERLY SD$", " (ONCE WAVERLY SANITARY DISTRICT)"), (r"\bBROWN CO WATER", "BROWN COUNTY WATER"), (r"^PW (?=LAKE VIEW)", "PORT WASHINGTON "), (r"\bEAST TROY S D 3$", "EAST TROY SANITARY DISTRICT 3"),
    (r"\bS ?A (?=\d)", "SERVICE AREA "), (r"\bWW - ", "WATERWORKS - "), (r"\bSD (?=NO|\d)", "SANITARY DISTRICT "), (r"\bSAN DIST\b", "SANITARY DISTRICT"), (r"\bUTIL(ITY)? DIST\b", "UTILITY DISTRICT"),
    (r"\bMOBILE PK\b", "MOBILE PARK"), (r"\bMOBILE HOME CT\b", "MOBILE HOME COURT"), (r"\bMHP CT 2$", "MOBILE HOME PARK COURT 2"), (r"\bMFD HOME\b", "MANUFACTURED HOME"), (r"\bMH ESTATES CLBHSE$", "MOBILE HOME ESTATES CLUBHOUSE"), (r"\bMH (?=ESTATES|VILLAGE)", "MOBILE HOME "),
    (r"\bMOBILE HMS$", "MOBILE HOMES"), (r"\bHM OWNERS\b", "HOMEOWNERS"), (r"\bEST MHP\b", "ESTATES MOBILE HOME PARK"), (r"^MAIZEFIELD MHC \(", "MAIZEFIELD ("), (r"\bWATER UTIL$", "WATER UTILITY"), (r"\bPUB UTIL$", "PUBLIC UTILITY"),
    (r"(?<=SANITARY DISTRICT) NO (?=\d)", " "), (r"\bNO (?=\d)", "NO. "), (r"\b(HEALTH CARE) FAC$", r"\1 FACILITY"), (r"\bWELLS ST STATION", "WELLS STREET STATION"), (r"^52ND AVE\b", "52ND AVENUE"), (r"^GRAND AVE\b", "GRAND AVENUE"), (r"^HEIDEL RD\b", "HEIDEL ROAD"),
    (r"^SHAWANO LK\b", "SHAWANO LAKE"), (r" DIST$", " DISTRICT"),
]
WORDS = {"DIST": "DISTRICT", "DEPT": "DEPARTMENT", "INST": "INSTITUTION", "MHP": "MOBILE HOME PARK", "MHC": "MANUFACTURED HOME COMMUNITY", "APTS": "APARTMENTS", "ASSOC": "ASSOCIATION", "ASSN": "ASSOCIATION", "CONDO": "CONDOMINIUM",
         "CONDOS": "CONDOMINIUMS", "COOP": "COOPERATIVE", "SUBD": "SUBDIVISION", "ELEC": "ELECTRIC"}
KEEP = {"MENDOTA MENTAL HEALTH INST": "MENDOTA MENTAL HEALTH INSTITUTE"}        # its own name


def spelled(name):
    n = KEEP.get(name.strip(), name.strip())
    for a, b in FIRST:
        n = re.sub(a, lambda m, b=b: m.expand(b), n)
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
