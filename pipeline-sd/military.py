"""South Dakota's military records in EPA's release data: is each one's point still where we read it on December 28, 2026? Only reads and prints.
EPA has one point for all of a base, so the app's words for bases (src/lib/bases.ts) are needed. Points are from EPA's own release records. That a point is
"on the post" is from general map knowledge, not from a survey. The code is pipeline-ky/military.py's, with South Dakota's own table.
EPA's list of facilities had one military record for the state that day: Ellsworth.
Ellsworth's point is the one in EPA's release file for 2025 (44.150137, -103.072326), read again on December 29, 2026. It lies on the base by the Census Bureau's map of
military land. The point first written here, 1.3 miles south, lies on the base too; which file it came from wasn't noted.

usage: .venv/bin/python -I pipeline-sd/military.py            reads site-data/SD/site/facilities.json and towns.json
       .venv/bin/python -I pipeline-sd/military.py <folder>   reads them there
Ends with "LOOK: none", or names what a person has to look at. LOOK means: another point than the one read, or a military name that isn't in the table.
"""
import json, math, re, sys
from pathlib import Path

# id: (name, the point the report must use, what we know of it)
AT = {"SD": {
    "57706SDDSR1161T": ("Ellsworth Air Force Base", 44.1501, -103.0723, "on the base"),
}}
PLACES = set()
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
    main("SD", *sys.argv[1:2])
