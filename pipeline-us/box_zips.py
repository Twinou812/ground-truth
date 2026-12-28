"""The app's list of ZIP codes that have no area of their own, or one far from their town: content/box-zips.json. No state's data changes.

usage: .venv/bin/python -I pipeline-us/box_zips.py                              prints what it would keep and writes us-results/box-zips.csv
       .venv/bin/python -I pipeline-us/box_zips.py release/content/box-zips.json   writes the app's file too

post_towns.py (JOB81) found the towns in the addresses of EPA's files. It also found that a name alone sends some people to a town of the same name 200 miles
away. A wrong town is worse than none, so here every ZIP code has to pass all of this, and the app says only "it may be for post office boxes" about the rest:
- FEWEST addresses or more name the town, and at least two thirds of all addresses with that ZIP code. One address can be a typing mistake.
- Its first three digits are that state's (content/zip-state.json).
- Near the town, within NEAR3 miles, there is a ZIP area with the same first three digits. The Postal Service gives them out by region: 75447 can't be the Ivanhoe
  among the 759s. Where no area in the state has those three digits (772, Houston's boxes), this can't be asked.
- One Census place of that name passes. With two, the one that the addresses speak for.
- The addresses speak for the place: the counties those water systems serve and the points of those factories are within NEAR miles of the town, for half of them
  or more. A town with BIG people or more doesn't need this, since companies there run systems all over the state.
- A ZIP code that has a Census area keeps its own report, unless hardly anyone lives there (FEW, by the 2020 Census), the town has at least TIMES as many people,
  is no more than NEAR miles away, and lies in one ZIP area.
- It isn't in places/box_skip.csv (zip,why): those a person read and found wrong.
places/box_add.csv has the few that these rules miss, added by hand: they go in as they stand there. far=yes: it has an area, but not where the town is, and the
town has several, so the app names the town's and doesn't open that area.
A town in several areas gets buttons for them only when the list is whole: every area with SHARE or more of the town's land, and every area that lies mostly in
the town, however small, because the middle of a big city is made of small ones. Areas where hardly anyone lives (an airport) don't count. More than LIST of
them, or less than COVER of the town's land in them, and the app shows none: Phoenix would have offered only two in its far north.
Read from EPA's files: town, state, ZIP code, county served, a factory's point. No names, streets, phones or mail addresses.
"""
import collections, csv, io, json, re, sys, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from post_towns import FAR, FEWEST, MILE, SAME, WHOLE, key

NEAR3 = 10           # miles
NEAR = 30            # miles
HALF = .5
BIG = 50_000
FEW, TIMES = 100, 10
SHARE = .05          # a ZIP area is one of the town's own with this much of the town's land
LIST = 8             # more than this and the app doesn't list them
COVER = .8           # nor when they hold less than this much of the town's land
SPELL = {("LA", "Laplace"): "LaPlace"}      # the town's own spelling, where the Census has another
SKIP = Path(__file__).resolve().parent / "places" / "box_skip.csv"
ADD = Path(__file__).resolve().parent / "places" / "box_add.csv"


def judge(q, state, cities, zip3, places, area):
    """One ZIP code. cities: Counter of town keys in its addresses. zip3: {first three digits: state}. area: None, or its people in 2020.
    places: every place in the state with the town's name: {name, people, near3 (miles to an area with the same three digits, None when the state has none),
    speaks (how many of the addresses with a county or point are near), heard (how many have one), away (miles from this ZIP code's own area, None without one),
    zips [[share of the town's land, ZIP area, how much of that area is in the town, its people], ...] from the largest}. Returns (the app's row or None, why)."""
    n = sum(cities.values())
    top, k = cities.most_common(1)[0]
    if zip3.get(q[:3]) != state:
        return None, "its numbers are another state's"
    if k < FEWEST:
        return None, "one address"
    if k / n < SAME:
        return None, "its addresses name several towns"
    if not places:
        return None, "the town isn't a Census place"
    ok = [p for p in places if p["near3"] is None or p["near3"] <= NEAR3]
    if not ok:
        return None, "no ZIP code with these first three digits near the town"
    loud = lambda p: p["heard"] > 0 and p["speaks"] / p["heard"] >= HALF
    if len(ok) > 1:
        ok = [p for p in ok if loud(p)]
        if len(ok) != 1:
            return None, "two towns of that name"
    p = ok[0]
    if p["people"] < BIG and not loud(p):
        return None, "its addresses belong to places far from the town" if p["heard"] else "nothing shows where its addresses are"
    own, land = own_areas(p["zips"], q)
    whole = p["zips"][0][1] if p["zips"] and p["zips"][0][0] >= WHOLE else None
    if area is not None:
        if p["away"] <= FAR:
            return None, "fits"
        if whole and area <= FEW and p["people"] >= TIMES * max(area, 1) and p["away"] <= NEAR:
            return {"town": p["name"], "to": whole}, "its area is elsewhere, and nearly empty"
        return None, "it has an area where people live, or its town is far or in several"
    if whole:
        return {"town": p["name"], "to": whole}, "no area, one town area"
    return {"town": p["name"], **({"zips": own} if 0 < len(own) <= LIST and land >= COVER else {})}, "no area, several town areas"


def by_hand(rows):
    """{state: {zip: the app's row}} from places/box_add.csv."""
    out = collections.defaultdict(dict)
    for r in rows:
        out[r["state"]][r["zip"]] = {"town": r["town"], **({"to": r["to"]} if r["to"] else {}), **({"zips": r["zips"].split()} if r["zips"] else {}), **({"far": True} if r["far"] else {})}
    return out


def own_areas(zips, q=None):
    """The areas that are the town's own, and how much of its land they hold."""
    own = {z: s for s, z, inside, n in zips if (s >= SHARE or inside >= HALF) and n > FEW and z != q}
    return sorted(own), sum(own.values())


def read(raw, county_key):
    """What the addresses say. {(state, zip): {towns: Counter, counties: {town: Counter}, points: {town: [(lon, lat)]}}}"""
    got = collections.defaultdict(lambda: {"towns": collections.Counter(), "counties": collections.defaultdict(collections.Counter), "points": collections.defaultdict(list)})
    def put(st, z, c):
        st, z, t = (st or "").strip().upper(), (z or "").strip()[:5], key(c)
        if not re.fullmatch(r"\d{5}", z) or z == "00000" or not t:
            return None
        got[st, z]["towns"][t] += 1
        return st, z, t
    z = zipfile.ZipFile(raw("SDWA_latest_downloads.zip")[0])
    rows = lambda m: csv.DictReader(io.TextIOWrapper(z.open(m), encoding="latin-1", newline=""))
    at = {}
    for r in rows("SDWA_PUB_WATER_SYSTEMS.csv"):
        if a := put(r["STATE_CODE"], r["ZIP_CODE"], r["CITY_NAME"]):
            if r["PWSID"][:2] == a[0]:              # its county is then one of the same state
                at[r["PWSID"]] = a
    heard = set()
    for r in rows("SDWA_GEOGRAPHIC_AREAS.csv"):
        a, c = at.get(r["PWSID"]), county_key(r["COUNTY_SERVED"])
        if a and c and (r["PWSID"], c) not in heard:
            heard.add((r["PWSID"], c))
            got[a[0], a[1]]["counties"][a[2]][c] += 1
    with open(raw("tri_basic_", source="us_epa_tri")[0], encoding="latin-1", newline="") as f:
        rd = csv.DictReader(f)
        col = {re.sub(r"^\d+\. ", "", c): c for c in rd.fieldnames}
        for r in rd:
            a = put(r[col["ST"]], r[col["ZIP"]].zfill(5), r[col["CITY"]])
            try:
                x, y = float(r[col["LONGITUDE"]]), float(r[col["LATITUDE"]])
            except ValueError:
                continue
            if a and x and y:
                got[a[0], a[1]]["points"][a[2]].append((x, y))
    print(f"  {len(at):,} addresses of water systems with a state's own number, {len(heard):,} counties they serve, {sum(len(p) for g in got.values() for p in g['points'].values()):,} factory points")
    assert len(at) > 100_000 and len(heard) > 100_000, "too few: a column or a file has changed"
    return got


def main(out=None):
    from common import ROOT, county_key, raw
    from states import BY_FIPS, INFO
    import geopandas as gpd, shapely
    got = read(raw, county_key)
    pop, people = {}, collections.Counter()
    with open(raw("acsdt5y2024-b01003.dat")[0], encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="|"):
            if r["GEO_ID"][:9] == "1600000US":
                pop[r["GEO_ID"][9:]] = max(0, int(float(r["B01003_E001"] or 0)))
    with open(raw("zcta-by-state-2020.csv")[0], encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            people[r["zcta"]] += int(r["people"])
    zs = json.loads((ROOT / "release/content/zip-state.json").read_text(encoding="utf-8"))
    z0 = gpd.read_file(f"zip://{raw('cb_2020_us_zcta520_500k')[0]}")[["GEOID20", "geometry"]].rename(columns={"GEOID20": "zcta"})
    p0 = gpd.read_file(f"zip://{raw('cb_2024_us_place_500k')[0]}")[["GEOID", "STATEFP", "NAME", "geometry"]]
    c0 = gpd.read_file(f"zip://{raw('cb_2024_us_county_500k')[0]}")[["STATEFP", "NAMELSAD", "geometry"]]
    live = {d.name for d in (ROOT / "release/public/data").iterdir() if (d / "zcta.json").exists()}
    skip = {r["zip"] for r in csv.DictReader(open(SKIP, encoding="utf-8", newline=""))} if SKIP.exists() else set()
    app, table, tally, towns = {}, [], collections.defaultdict(collections.Counter), {}
    for st, info in INFO.items():
        mine = {q: g for (s, q), g in got.items() if s == st}
        p = p0[p0.STATEFP == info["fips"]].to_crs(info["crs"]).reset_index(drop=True)
        if not mine or not len(p):
            continue
        p["geometry"] = p.make_valid()
        names = collections.defaultdict(list)
        for i, n in enumerate(p.NAME):
            names[key(n)].append(i)
        c = c0[c0.STATEFP == info["fips"]].to_crs(info["crs"])
        cty = {county_key(n): g for n, g in zip(c.NAMELSAD, c.make_valid())}
        box = p0[p0.STATEFP == info["fips"]].total_bounds
        near = z0.cx[box[0]:box[2], box[1]:box[3]].index
        z = z0[z0.zcta.isin(set(mine)) | z0.index.isin(near)].to_crs(info["crs"]).reset_index(drop=True)
        z["geometry"] = z.make_valid()
        area = dict(zip(z.zcta, z.geometry))
        tree = shapely.STRtree(z.geometry.values)
        by3 = collections.defaultdict(list)
        for q, g in area.items():
            by3[q[:3]].append(g)
        by3 = {k: shapely.STRtree(v) for k, v in by3.items()}
        land = {}
        def zips_of(i):
            if i not in land:
                g = p.geometry[i]
                rows = []
                for k in tree.query(g, predicate="intersects"):
                    a, both = z.geometry.values[k], g.intersection(z.geometry.values[k]).area
                    rows.append((round(both / g.area, 3), z.zcta.values[k], round(both / a.area, 3), people.get(z.zcta.values[k], 10**9)))     # not in the count: never called empty
                land[i] = sorted(rows, reverse=True)
            return land[i]
        for q, g in sorted(mine.items()):
            t = g["towns"].most_common(1)[0][0]
            pts = gpd.GeoSeries(gpd.points_from_xy(*zip(*g["points"][t])), crs=4326).to_crs(info["crs"]).values if g["points"].get(t) else []
            spots = [(cty[k], n) for k, n in g["counties"].get(t, {}).items() if k in cty] + [(x, 1) for x in pts]
            places = []
            if zs["zip3"].get(q[:3]) == st and g["towns"][t] >= FEWEST:      # the rest are left out anyway
                for i in names.get(t, []):
                    town = p.geometry[i]
                    nearest = by3[q[:3]].geometries[by3[q[:3]].nearest(town)].distance(town) / MILE if q[:3] in by3 else None
                    places.append({"name": p.NAME[i], "people": pop.get(p.GEOID[i], 0), "near3": nearest, "heard": sum(n for _, n in spots), "speaks": sum(n for s, n in spots if s.distance(town) <= NEAR * MILE),
                                   "away": area[q].distance(town) / MILE if q in area else None, "zips": zips_of(i)})
            here = people.get(q, 10**9) if q in area else None      # an area that isn't in the count is never called empty
            row, why = judge(q, st, g["towns"], zs["zip3"], places, here)
            if row and q in skip:
                row, why = None, "read and found wrong"
            tally[st][why] += 1
            if row:
                if "to" not in row:
                    own, there = own_areas(max((x for x in places if x["name"] == row["town"]), key=lambda x: x["speaks"])["zips"], q)
                    towns.setdefault((st, row["town"]), [len(own), there, row.get("zips", []), []])[3].append(q)
                row["town"] = SPELL.get((st, row["town"]), row["town"])
                app.setdefault(st, {})[q] = row
            if why != "fits" and (row or q not in area or why.startswith("it has an area")):
                b = max(places, key=lambda x: x["speaks"], default={})
                table.append({"zip": q, "state": st, "live": "yes" if st in live else "", "town": row["town"] if row else b.get("name", ""), "to": (row or {}).get("to", ""), "zips": " ".join((row or {}).get("zips", [])), "why": why,
                              "addresses": sum(g["towns"].values()), "naming_the_town": g["towns"][t], "near_the_town": f"{b.get('speaks', 0)} of {b.get('heard', 0)}", "miles_to_same_digits": "" if b.get("near3") is None else round(b["near3"], 1),
                              "miles_from_own_area": "" if b.get("away") is None else round(b["away"], 1), "people_in_own_area": people.get(q, "?") if q in area else "", "people_in_town": b.get("people", ""), "kept": "yes" if row else ""})
    res = ROOT / "us-results/box-zips.csv"
    with open(res, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]))
        w.writeheader()
        w.writerows(table)
    whys = sorted({w for t in tally.values() for w in t})
    for st in INFO:
        if st in live:
            print(f"  {st}: " + "; ".join(f"{w} {tally[st][w]}" for w in whys if tally[st][w]))
    print(f"  all states: {sum(len(v) for v in app.values()):,} kept in {len(app)}, " + "; ".join(f"{w} {sum(t[w] for t in tally.values()):,}" for w in whys))
    show = lambda r: "    " + " | ".join(str(r[k]) for k in ("zip", "state", "town", "to", "zips", "naming_the_town", "addresses", "near_the_town", "miles_to_same_digits", "miles_from_own_area", "people_in_own_area", "people_in_town"))
    print("  zip | state | town | to | zips | naming | addresses | near the town | miles to same digits | miles from own area | people there | people in town")
    for a, b in (("Live states, sent to one area:", lambda r: r["kept"] and r["to"]), ("Live states, town with several areas:", lambda r: r["kept"] and not r["to"])):
        rows = [r for r in table if r["live"] and b(r)]
        print(f"  {a} {len(rows)}")
        for r in rows:
            print(show(r))
    print("  Live states, towns with several areas. Buttons only when the list is whole:")
    for (st, t), (n, there, zips, qs) in sorted(towns.items()):
        if st in live:
            print(f"    {st} | {t} | {n} areas of its own, {there:.0%} of its land | {' '.join(zips) or 'NO BUTTONS'} | typed: {' '.join(qs)}")
    if ADD.exists():
        with open(ADD, encoding="utf-8", newline="") as f:
            for st, mine in by_hand(csv.DictReader(f)).items():
                app.setdefault(st, {}).update(mine)
                print(f"  {st}: by hand (places/box_add.csv): {' '.join(sorted(mine))}")
    if out:
        text = ",\n".join(f'{json.dumps(st)}: {{\n' + ",\n".join(f"{json.dumps(q)}: {json.dumps(x, ensure_ascii=False)}" for q, x in sorted(app[st].items())) + "\n}" for st in sorted(app))
        note = "ZIP codes with no area on the Census map, or one far from their town, by state: the town, and the ZIP area it is in (to) or the few it is in (zips). Made by pipeline-us/box_zips.py from the addresses in EPA's files, and a few added by hand (places/box_add.csv). far: it has an area, somewhere else."
        Path(out).write_text(f'{{"note": {json.dumps(note)},\n"states": {{\n{text}\n}}}}\n', encoding="utf-8")
        json.loads(Path(out).read_text(encoding="utf-8"))
        print(f"  wrote {out}, {Path(out).stat().st_size / 1024:.0f} KB")
    print("  wrote", res.relative_to(ROOT))


if __name__ == "__main__":
    main(*sys.argv[1:2])
