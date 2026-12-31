"""Oregon's and California's military records in EPA's release data: is each one's point still where we read it on December 26, 2026? Only reads and prints.

EPA has one point for all of a base. In Yuma, Arizona, that point was an office in town, 16,122 pounds of copper and lead from it. facility_check.py can't
see this, because EPA's own address agrees with the point. So each of these was looked at.
The points come from EPA's own release records for 2025. That a point is "on the base" is from general map knowledge, not from a survey. The three "moved" ones rest on
papers, named in places/facility_points.csv.

usage: .venv/bin/python -I pipeline-coast/military.py CA            reads site-data/CA/site/facilities.json and towns.json
       .venv/bin/python -I pipeline-coast/military.py CA <folder>   reads them there
Ends with "LOOK: none", or names what a person has to look at. LOOK means: another point than the one read, or a military name that isn't in the table.
"""
import json, math, re, sys
from pathlib import Path

# id: (name, the point the report must use, what we know of it). "moved": facility_points.csv puts it there, because EPA's release file has another town.
AT = {
    "OR": {
        "9714WCMPRL9124R": ("Camp Rilea ranges", 46.1223, -123.9340, "on the camp, 3 miles from Warrenton"),
        "97218SRFRC681NE": ("Portland Air National Guard base", 45.5737, -122.5936, "at Portland's airport, where the base is"),
        "9783WMTLLT78798": ("Rees Training Center ranges", 45.8008, -119.4286, "on the training center, about 7 miles west of Hermiston"),
        "9733WCMPDR39432": ("Camp Adair range", 44.7152, -123.2641, "last reported for 2013"),
        "9775WCTSBK2899H": ("Central Oregon ranges", 44.2621, -121.1480, "last reported for 2013"),
    },
    "CA": {
        "92135SNVYN55NMS": ("San Clemente Island", 32.8842, -118.4722, "moved: EPA's release file has it in Compton, 70 miles away"),
        "92311SDDSMB505B": ("Barstow, Nebo range", 34.8761, -116.9528, "moved: EPA's release file has it in the town of Barstow"),
        "9231WMRNCRENVIR": ("Barstow, Yermo Annex", 34.8904, -116.8648, "moved: EPA's release file has it in the town of Barstow"),
        "92257SMRNCNAVYS": ("Chocolate Mountain gunnery range", 33.2494, -115.4933, "the office near Niland. The range has 458,267 acres, so the app's words for bases are needed here most"),
        "92278SMRNCBLDG1": ("Twentynine Palms", 34.2340, -116.0599, "on the main post, 7 miles north of the town"),
        "92310SDDNTDIREC": ("Fort Irwin", 35.2644, -116.6828, "on the main post"),
        "92055MRNCRPOBOX": ("Camp Pendleton", 33.3001, -117.3472, "on the camp"),
        "93555SNVYN1ADMI": ("China Lake", 35.6525, -117.6604, "on the main post, 2 miles from Ridgecrest"),
        "93928SNVYFAFRCF": ("Fort Hunter Liggett ranges", 35.9680, -121.1757, "on the fort"),
        "93451SRMYCHWY11": ("Camp Roberts ranges", 35.7704, -120.7051, "at the camp's edge, beside San Miguel"),
        "93405SRMYC1SNMA": ("Camp San Luis Obispo ranges", 35.3241, -120.7270, "on the camp"),
        "92145SMRNC45249": ("Miramar", 32.8819, -117.1205, "on the base"),
        "9211WNBCSLBLDG9": ("Silver Strand", 32.6727, -117.1611, "at the Navy base in Coronado, north of the training beaches"),
        "9190WLPSTTLAPST": ("La Posta ranges", 32.6833, -116.4318, "6 miles north of Campo"),
        "93524RFRCF1SROS": ("Edwards Air Force Base", 34.9964, -117.8815, "at the north end of the base"),
        "93437SDDSF747NE": ("Vandenberg", 34.7169, -120.5377, "on the base"),
        "93246SNVYN7AVEN": ("Lemoore", 36.2578, -119.9043, "at the south end of the base"),
        "93042SNVYN311MA": ("Point Mugu", 34.1206, -119.0948, "on the base"),
        "95903SDDSFENDOF": ("Beale", 39.1249, -121.3857, "on the base"),
        "94535SDDSR420AI": ("Travis", 38.2686, -121.9321, "on the base"),
        "9251WMRCHR452MS": ("March", 33.9028, -117.2612, "on the base"),
        "92135SNVYNSTAFF": ("North Island", 32.7019, -117.1927, "on the base"),
        "92106SNVYN140SY": ("Submarine base, San Diego", 32.6837, -117.2392, "on the base"),
        "92136SDDSN3455S": ("Naval Base San Diego", 32.6844, -117.1295, "on the base"),
        "96113SRRRMSIERR": ("Sierra Army Depot", 40.1460, -120.1260, "at the depot, beside Herlong"),
    },
}
# Factories, fuel depots and a shipyard: the point is the place. They aren't bases with much land.
PLACES = {"90650SDFNS15306", "90731SDFNS3171G", "94035SDFNSBLDG5", "94553SDFNS700CA", "93550SRFRC1500E", "95367SRMYR5300C", "95367NNDST5300C", "90822SDDSN300SK", "94607SRMYR24ENG"}
NAMES = re.compile(r"\b(ARMY|AIR FORCE|USAF|ANG|AFB|DOD|MARINE CORPS|NAVY|NAVAL|NAVFAC|COAST GUARD|NATIONAL GUARD|PROVING GROUND|GUNNERY|BORDER PATROL|FIRING RANGE)\b")


def miles(a, b, c, d):
    h = math.sin(math.radians(c - a) / 2) ** 2 + math.cos(math.radians(a)) * math.cos(math.radians(c)) * math.sin(math.radians(d - b) / 2) ** 2
    return 2 * 3958.8 * math.asin(math.sqrt(h))


def main(st, folder=None):
    d = Path(folder) if folder else Path(__file__).resolve().parents[1] / "site-data" / st / "site"
    tri = json.loads((d / "facilities.json").read_text(encoding="utf-8"))["tri"]
    towns = json.loads((d / "towns.json").read_text(encoding="utf-8"))["rows"]
    look, seen = [], set()
    for f in sorted(tri, key=lambda f: -f["total_onsite_lbs"]):
        known = AT[st].get(f["id"])
        if not known and not NAMES.search(f["name"].upper()):
            continue
        seen.add(f["id"])
        t = min(towns, key=lambda t: miles(f["lat"], f["lon"], t["lat"], t["lon"]))
        line = f'{f["id"]} | {f["name"]} | {f["total_onsite_lbs"]:,.0f} pounds in {f["year"]} | {f["lat"]}, {f["lon"]} | {miles(f["lat"], f["lon"], t["lat"], t["lon"]):.1f} miles from {t["name"]}'
        if known:
            off = miles(f["lat"], f["lon"], known[1], known[2])
            print(line, "|", known[3], f"| {off:.1f} miles from where it should be: LOOK" if off > 1 else "| as read")
            if off > 1:
                look.append(f["id"])
        elif f["id"] in PLACES:
            print(line, "| a plant, a depot or a yard: the point is the place")
        else:
            print(line, "| nobody has looked at this one: LOOK" if f["total_onsite_lbs"] else "| no releases, so no line says how far they are")
            if f["total_onsite_lbs"]:
                look.append(f["id"])
    print(f"{len(seen)} military records in {st}. In our table and not in the file: {sorted(set(AT[st]) - seen) or 'none'}")
    print("LOOK:", ", ".join(look) or "none")


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in AT:
        sys.exit(__doc__)
    main(*sys.argv[1:3])
