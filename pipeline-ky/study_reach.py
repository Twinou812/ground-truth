"""Which ZIP code areas see each study, by the app's own rule: a study shows when one of its places is within its miles of the area's middle, or its
also_zips names the area. Only reads and prints.
usage: .venv/bin/python -I pipeline-ky/study_reach.py <studies.json> <zcta.json> <towns.json>
Ends with ALL REACH SOMEONE, or names the studies no ZIP code would show."""
import json, math, sys
rows, zips, towns = (json.load(open(p, encoding="utf-8"))["rows"] for p in sys.argv[1:4])


def miles(a, b, c, d):
    h = math.sin(math.radians(c - a) / 2) ** 2 + math.cos(math.radians(a)) * math.cos(math.radians(c)) * math.sin(math.radians(d - b) / 2) ** 2
    return 2 * 3958.8 * math.asin(math.sqrt(h))


# Looked up on December 27, 2026: right, though the town's own middle is over 3 miles away or the name is a town's elsewhere too.
FINE = {("Georgetown, Scott County", 38.2098, -84.5588): "downtown, at Royal Spring; the city's land stretches north",
        ("Covington, Kenton County", 39.0837, -84.5086): "downtown, at the river; the city's land stretches south",
        ("Beechmont, Oakdale and nearby, south Louisville", 38.188, -85.773): "the Louisville neighborhood, not the town of Beechmont"}
none = []
for s in rows:
    see = [z for z in zips if z["zcta"] in s.get("also_zips", []) or any(miles(z["lat"], z["lon"], p["lat"], p["lon"]) <= p.get("radius_miles", 0) for p in s["places"])]
    print(f'{s["id"]}: {len(see)} ZIP code areas' + (" (" + ", ".join(sorted(z["zcta"] for z in see)[:6]) + ")" if see else ""))
    if not see:
        none.append(s["id"])
    for p in s["places"]:       # a point that has slipped: named for a town and far from it
        t = [t for t in towns if t["name"].lower() == p.get("name", "").split(",")[0].lower()]
        if t and min(miles(p["lat"], p["lon"], q["lat"], q["lon"]) for q in t) > 3:
            why = FINE.get((p["name"], p["lat"], p["lon"]))
            print(f"  fine: {p['name']} is {why}" if why else f"  LOOK: {p['name']} is over 3 miles from the town of that name")
print("ALL REACH SOMEONE" if not none else "NO ZIP CODE SHOWS: " + ", ".join(none))
