"""Wyoming's towns' own water systems, and a look at EPA's service map. Changes no state's files.

usage: .venv/bin/python -I pipeline-wy/wy_towns.py rows <data folder> <out.csv> <day>     the rows it would add to pipeline-us/places/by_hand.csv
       .venv/bin/python -I pipeline-wy/wy_towns.py look <data folder>                      what a person should look at

Most outlines here are a town's own service area, a very small part of a ZIP area that can be 100 miles across. By land every system has 1 percent or less, so land can't say
which one serves the most homes. The rows give a town's own system the share of the ZIP area's PEOPLE who live in the town, and the app puts the list in order by that.
own_town-WY.csv, beside this file: every system that is a town's own, with its town, read by a person on December 29, 2026 from EPA's list and the Census Bureau's.
A place name that the Census Bureau has twice needs its number in the third column.
The work is done by pipeline-us/own_towns.py: its rule 1 for any state. South Dakota's sd_towns.py is where this file comes from.
"""
import collections, csv, json, os, sys
from pathlib import Path
os.environ["GT_STATE"] = "WY"
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pipeline-us"))
MILE = 1609.344
HOME = .5       # from this share of a ZIP area's people on, the app puts the town's own system first (src/lib/lookup.ts)


def table_of(names, ids):
    """{system: (the town's Census number, its name)} from own_town-WY.csv."""
    table = {}
    with open(HERE / "own_town-WY.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["pwsid"] not in names:
                print(f"LOOK {r['pwsid']} {r['town']} isn't among this state's systems")
            elif r.get("census"):
                table[r["pwsid"]] = (r["census"], r["town"])
            elif len(ids[r["town"]]) != 1:
                print(f"LOOK left out: {len(ids[r['town']])} places on the Census map are named {r['town']} ({r['pwsid']})")
            else:
                table[r["pwsid"]] = (ids[r["town"]][0], r["town"])
    return table


def load(folder):
    import geopandas as gpd
    from common import ALBERS, WGS84, counties, raw
    from by_people import pieces, sources
    from own_towns import outlines
    read = lambda n: json.loads((folder / n).read_text(encoding="utf-8"))
    ws = read("water-systems.json")["rows"]
    known = {r["zcta"] for r in read("zcta.json")["rows"]}
    z = gpd.read_file(f"zip://{raw('cb_2020_us_zcta520_500k')[0]}")
    z = z[z.GEOID20.isin(known)].to_crs(ALBERS)[["GEOID20", "geometry"]].rename(columns={"GEOID20": "zcta"}).reset_index(drop=True)
    z["geometry"] = z.make_valid()
    tr, pl, pop = sources(z, counties()[0], ALBERS)
    flat = outlines(read("water-boundaries.json"))
    lines = dict(zip(flat, gpd.GeoSeries(list(flat.values()), crs=WGS84).to_crs(ALBERS).make_valid()))
    ties = {r["zcta"]: {s["pwsid"]: s for s in r["systems"]} for r in read("zcta-water.json")["rows"]}
    return ws, z, pieces(z, tr, pl, pop), pl, lines, ties


def home_first(table, hit, ties, got, skip, day):
    """The rows that rows_for leaves out: EPA's outline has the town and covers more of the ZIP area's land than the town has of its people, but most of the people live in the town.
    Without a row the app can't tell, and a rural district that covers a bit more land than the town's outline would come first."""
    people = hit.groupby("zcta").n.sum().to_dict()
    in_town = hit[hit.town.notna()].groupby(["town", "zcta"]).n.sum().to_dict()
    done = {(r["pwsid"], r["zip"]) for r in got} | {(r["pwsid"], q) for r in got if r["do"] == "unmap" for q in ties}
    more = []
    for p, (t, name) in sorted(table.items()):
        for (town, q), n in sorted(in_town.items()):
            have = ties.get(q, {}).get(p)
            if town != t or p in skip or (p, q) in done or not have or have.get("match") != "overlap" or not people[q]:
                continue
            share = round(float(n / people[q]), 3)
            if share >= HOME:
                more.append({"state": "WY", "pwsid": p, "do": "tie", "zip": q, "places_en": f"in {name}", "places_es": f"en {name}", "people": share,
                             "basis": f"EPA's outline has the town. About {share:.0%} of this ZIP area's people live in {name}, by the Census survey: only for the order of the list (worked out {day})"})
    return more


def rows(folder, out, day):
    from common import HERE as US
    from own_towns import FIELDS, rows_for
    ws, z, hit, pl, lines, ties = load(folder)
    names = {r["pwsid"]: r["name"] for r in ws}
    ids = collections.defaultdict(list)
    for g, n in zip(pl.GEOID, pl.NAME):
        if g[:2] == "56":
            ids[n].append(g)
    table = table_of(names, ids)
    with open(US / "places" / "by_hand.csv", encoding="utf-8", newline="") as f:
        skip = {r["pwsid"] for r in csv.DictReader(f) if r["state"] == "WY"}
    got, said = rows_for(table, hit, z, dict(zip(pl.GEOID, pl.geometry)), lines, {}, ties, skip, day, {}, set())
    got += home_first(table, hit, ties, got, skip, day)
    got.sort(key=lambda r: (r["pwsid"], r["do"] != "unmap", r["zip"], r["do"] == "tie"))
    for r in got:
        r["state"] = "WY"
    for x in said:
        print("  " + x)
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(got)
    do = collections.Counter(r["do"] for r in got)
    print(f"WY: {len(got)} rows: {do['tie']} ties, {do['untie']} unties, {do['unmap']} off the map, for {len({r['pwsid'] for r in got})} of {len(table)} towns' own systems")
    # whose turn is it first, before and after? The app's rule: a town's own system goes first where most of the area's people live in the town
    people = {(r["zip"], r["pwsid"]): float(r["people"]) for r in got if r["do"] == "tie" and r["people"]}
    off = {(r["zip"], r["pwsid"]) for r in got if r["do"] == "untie"}
    gone = {r["pwsid"] for r in got if r["do"] == "unmap"}
    count = hit.groupby("zcta").n.sum().to_dict()
    changed = []
    for q in sorted(set(ties) | {k[0] for k in people}):
        old = ties.get(q, {})
        was = sorted(old, key=lambda p: -(old[p].get("share") or 0))
        now = {p for p in old if p not in gone and (q, p) not in off} | {p for z_, p in people if z_ == q}
        part = lambda p: (lambda n: 1 + n if n >= HOME else max(n, (old.get(p, {}).get("share") or 0) if (q, p) not in off else 0))(people.get((q, p), 0))
        first = sorted(now, key=lambda p: -part(p))
        if first and (not was or was[0] != first[0]):
            changed.append((count.get(q, 0), q, was[0] if was else "none", first[0]))
    print(f"{len(changed)} ZIP areas get another first system, {sum(c[0] for c in changed):,.0f} people live in them:")
    for n, q, a, b in sorted(changed, reverse=True):
        print(f"  first in {q} ({n:,.0f} people): {b} {names.get(b, '')}, before {a} {names.get(a, '')}")


def look(folder):
    import shapely
    ws, z, hit, pl, lines, ties = load(folder)
    who = {r["pwsid"]: r for r in ws}
    tree = shapely.STRtree(list(z.geometry))
    zip_at = lambda g: next((z.zcta.iloc[int(i)] for i in tree.query(g, predicate="within")), "no ZIP area")
    tied = collections.defaultdict(list)
    for q, s in ties.items():
        for p in s:
            tied[p].append(q)
    print(f"{len(who)} systems, {len(lines)} with an outline")
    for p in sorted(set(who) - set(lines)):
        print(f"no outline: {p} {who[p]['name']}, {who[p]['population']:,} people; named in {' '.join(sorted(tied[p])) or 'no ZIP area'}")
    print("the tribal systems, and where the report names them:")
    for p, w in sorted(who.items()):
        if p.startswith("08"):
            at_zips = " ".join("{} ({})".format(q, ties[q][p].get("share") or ties[q][p].get("match")) for q in sorted(tied[p])) or "NO ZIP AREA"
            print(f"  tribal {p} {w['name']}, {w['population']:,} people, {'with' if p in lines else 'no'} outline: {at_zips}")
    # a part of an outline a long way from the rest
    n = 0
    for p, g in sorted(lines.items()):
        parts = sorted((x for x in getattr(g, "geoms", [g]) if x.geom_type == "Polygon"), key=lambda x: -x.area)
        for x in parts[1:]:
            d = min(x.distance(y) for y in parts if y is not x) / MILE
            if d > 5:
                n += 1
                print(f"LOOK {p} {who.get(p, {}).get('name')}: a part of {x.area / MILE ** 2:,.1f} square miles lies {d:.0f} miles from the rest, in {zip_at(x.representative_point())}")
    print(f"{n} parts lie more than 5 miles from the rest of their outline")
    # people inside an outline in a ZIP area whose report doesn't name the system
    n = 0
    geo = shapely.STRtree(list(hit.geometry))
    for p, line in sorted(lines.items()):
        inside = collections.Counter()
        for i in geo.query(line, predicate="intersects"):
            g = hit.geometry.iloc[int(i)]
            if g.area:
                inside[hit.zcta.iloc[int(i)]] += hit.n.iloc[int(i)] * g.intersection(line).area / g.area
        for q, k in sorted(inside.items()):
            if k >= 25 and p not in ties.get(q, {}):
                n += 1
                print(f"LOOK {p} {who.get(p, {}).get('name')}: about {k:,.0f} people of {q} live inside its outline, and {q}'s report doesn't name it")
    print(f"{n} places where that is so")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 4 and a[0] == "rows":
        rows(Path(a[1]), a[2], a[3])
    elif len(a) == 2 and a[0] == "look":
        look(Path(a[1]))
    else:
        sys.exit(__doc__)
