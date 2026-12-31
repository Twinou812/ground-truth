"""Nevada's military and weapons-test records in EPA's release data: where does each one's single point stand? Only reads and prints.
In Yuma, Arizona, EPA's point for a whole range was an office in town, and a report named 16,122 pounds there. Nevada's Navy ranges could go wrong the same way: they lie
in the desert around Fallon, and the Navy's office is by the town.
Main posts: the point must be within 4 miles of the post (general map knowledge). Ranges: it must be over 3 miles from every town and within reach of the post that runs it.

usage: .venv/bin/python -I pipeline-nv/military.py [folder]      reads site-data/NV/site/facilities.json and towns.json, or the ones in the folder
Ends with "LOOK: none", or names what a person has to look at.
"""
import json, math, re, sys
from pathlib import Path

NELLIS, CREECH, FALLON, HAWTHORNE = (36.2407, -115.0398), (36.5872, -115.6734), (39.4170, -118.7010), (38.5389, -118.6617)
# id: (name, kind, the post, miles from it at most)
AT = {
    "89191NLLSF4551D": ("Nellis Air Force Base", "post", NELLIS, 4), "89191SRFRC99CES": ("Nevada Test and Training Range", "range", (37.25, -116.0), 60),
    "8901WCRCHREASTH": ("Creech Air Force Base", "post", CREECH, 4), "8919WCRCHF4349D": ("Creech Air Force Base", "post", CREECH, 4),
    "8940WSNVLR4755P": ("Naval Air Station Fallon", "post", FALLON, 4), "8940WNVLRSSHEEL": ("Navy range Bravo 17", "range", FALLON, 60),
    "8949WSNVLRLNETR": ("Navy range Bravo 16", "range", FALLON, 60), "8949WSNVLRNRTHU": ("Navy range Bravo 20", "range", FALLON, 60),
    "89496SNVYNLNETR": ("Navy range Bravo 20", "range", FALLON, 60), "8949WSNVLRUSHWY": ("Navy range Bravo 19", "range", FALLON, 60),
    "89415SRMYHUSRTE": ("Hawthorne Army Depot", "post", HAWTHORNE, 4), "89415HWTHRSEQTR": ("Hawthorne, New Bomb", "range", HAWTHORNE, 25),
    "89415SRMYHSEC30": ("Hawthorne, Old Bomb", "range", HAWTHORNE, 25),
    "89049SDSND1TONO": ("Tonopah Test Range", "range", (37.7386, -116.7883), 25), "89049SNDCR1TONO": ("Tonopah Test Range", "range", (37.7386, -116.7883), 25),
    "89049TNPHTTNPAH": ("Tonopah Test Range", "range", (37.7386, -116.7883), 25),
    # The Energy Department's own land. The app doesn't call it a base, so only the place is checked.
    "89023SDNVDUSHWY": ("Nevada National Security Site, Mercury", "post", (36.6625, -116.0125), 15), "89023SDYCCFIELD": ("Yucca Mountain", "range", (36.85, -116.43), 25),
}
NAMES = re.compile(r"\b(ARMY|AIR FORCE|USAF|ANG|AFB|DOD|MARINE CORPS|NAVY|NAVAL|NAVFAC|NAS|NATIONAL GUARD|PROVING GROUND|GUNNERY|BORDER PATROL|FIRING RANGE|TEST RANGE|US DOE|USDOE|DEPARTMENT OF ENERGY)\b")


def miles(a, b, c, d):
    h = math.sin(math.radians(c - a) / 2) ** 2 + math.cos(math.radians(a)) * math.cos(math.radians(c)) * math.sin(math.radians(d - b) / 2) ** 2
    return 2 * 3958.8 * math.asin(math.sqrt(h))


def main(folder=None):
    d = Path(folder) if folder else Path(__file__).resolve().parents[1] / "site-data" / "NV" / "site"
    tri = json.loads((d / "facilities.json").read_text(encoding="utf-8"))["tri"]
    towns = json.loads((d / "towns.json").read_text(encoding="utf-8"))["rows"]
    look, seen = [], set()
    for f in sorted(tri, key=lambda f: -(f["total_onsite_lbs"] or 0)):
        known = AT.get(f["id"])
        if not known and not NAMES.search(f["name"].upper()):
            continue
        seen.add(f["id"])
        t = min(towns, key=lambda t: miles(f["lat"], f["lon"], t["lat"], t["lon"]))
        off = miles(f["lat"], f["lon"], t["lat"], t["lon"])
        line = f'{f["id"]} | {f["name"]} | {f["total_onsite_lbs"] or 0:,.0f} pounds in {f["year"]} | {f["lat"]}, {f["lon"]} | {off:.1f} miles from {t["name"]}'
        why = ""
        if not known:
            why = "nobody has looked at this one" if f["total_onsite_lbs"] else ""
        elif (far := miles(f["lat"], f["lon"], *known[2])) > known[3]:
            why = f"{far:.0f} miles from where {known[0]} is"
        elif known[1] == "range" and off < 3:
            why = "a range's point in or beside a town"
        print(line, "|", known[0] if known else "not in our table", "|", why + ": LOOK" if why else "fine")
        if why:
            look.append(f["id"])
    print(f"{len(seen)} military and test site records in Nevada. In our table and not in the file: {sorted(set(AT) - seen) or 'none'}")
    print("LOOK:", ", ".join(look) or "none")


if __name__ == "__main__":
    main(*sys.argv[1:2])
