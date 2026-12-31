"""Puts a town's own water system in its ZIP codes where EPA's service map leaves the town out, and takes a system off the map where it is drawn miles from its own wells.

usage: .venv/bin/python -I pipeline-us/own_towns.py wells <new folder>                                  reads the state's list of public supply wells into <new folder>/wells.json
       .venv/bin/python -I pipeline-us/own_towns.py rows <data folder> <wells.json> <out.csv> <day>      the rows it would add to places/by_hand.csv; changes no state's files

For Mississippi, EPA's map takes 488 outlines from the state's map of utility permit areas (Public Service Commission). A city needs no permit inside its own limits, so
its outline is only the land around the city that it also serves, or a spot beside it: Hattiesburg's was 1.5 square miles, Meridian's 1.1, both outside the
towns' middles, and their own ZIP codes didn't name them. The outlines EPA drew by computer often sit at the town of a system's mailing address.
1. places/own_town-MS.csv: every system that is a town's own, with its town, read by a person. In each ZIP area where SOME of the town's people live (or SOME of the ZIP
   area's people live in the town), the outline must hold MOST of them. If not, the tie by the outline goes and one by the town comes, with the share of the ZIP area's
   people who live in the town: the app puts it in order by that. The outline stays, unless it lies FAR miles from the town and from the system's wells.
2. Any other system with wells on the state's list whose outline lies more than FAR miles from all of them comes off the map, and is tied to the ZIP areas that hold at
   least a FIFTH of its wells. An outline from the state itself is a permit area with that system's name, so there it takes DRAWN miles: then it is another one's of that name. At least half of the wells must be in the county that its number gives, or it is only named.
3. A piece of an outline can be another utility's, too: EPA went by the name across the whole state, and gave South Central Water Association, south of Jackson, the land of
   Central Water Association around Philadelphia. A piece (parts less than TOGETHER miles from one another) that lies DRAWN miles from all of the system's wells, or outside
   its county by as much when none of its wells are on the list, while another piece is nearer, is held against places/far_piece-MS.csv, where a person has written
   whose land it is. "cut" takes it off, "keep" leaves it, and one that isn't in the table is only named.
   Last, any tie by an outline to a ZIP area more than STRAY miles from all of a system's wells and more than DRAWN miles outside its county goes, too, unless the table keeps that system.
4. A system that has no outline and is in no ZIP area, with wells on the state's list, is tied to the ZIP areas of its wells.
A town's own system that the map does have gets the share of the people, too, where that says more than its share of the land. The app puts the list in order by the larger one.
People are the Census survey's count for each town and tract, shared out by land (by_people.py). A system that by_hand.csv has already is left alone.
"""
import collections, csv, datetime, json, os, sys, time, urllib.parse, urllib.request
from pathlib import Path
os.environ.setdefault("GT_STATE", "MS")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import geopandas as gpd, shapely
from shapely.geometry import MultiPolygon, Polygon

MILE = 1609.344
SOME, MOST, FAR, DRAWN, FIFTH, FEWEST, TOGETHER, STRAY = .05, .5, 3, 10, .2, 20, 8, 20
WELLS = "https://gis.mississippi.edu/server/rest/services/Hydrology/MS_WaterWells_Nov2024/MapServer/0/query"
FIELDS = ["state", "pwsid", "do", "zip", "places_en", "places_es", "basis", "people"]
AT_WELLS = ("where the state maps its wells, in this ZIP code", "donde el mapa de pozos del estado muestra los suyos, en este código postal")


def get_wells(folder):
    """Only the system's number and the place: the list also has the names of owners and drillers, which nobody needs here."""
    folder.mkdir(parents=True)
    got = []
    for a in range(0, 85, 5):
        where = f"DOH_ID>='{a:03d}' AND DOH_ID<'{a + 5:03d}'"
        url = WELLS + "?" + urllib.parse.urlencode({"where": where, "outFields": "DOH_ID,Latitude,Longitude", "returnGeometry": "false", "f": "json"})
        for tries in range(3):
            try:
                with urllib.request.urlopen(url, timeout=120) as r:
                    o = json.load(r)
                break
            except OSError as e:
                if tries == 2:
                    sys.exit(f"STOP: the state's well list doesn't answer: {e}")
                time.sleep(20)
        if "features" not in o or o.get("exceededTransferLimit"):
            sys.exit(f"STOP: {where}: {str(o)[:200]}")
        got += [(x["attributes"]["DOH_ID"], x["attributes"]["Latitude"], x["attributes"]["Longitude"]) for x in o["features"]]
        time.sleep(1)
    rows = sorted({("MS" + i[:7], round(y, 5), round(x, 5)) for i, y, x in got if i and i[:7].isdigit() and y and x})
    (folder / "wells.json").write_text(json.dumps({"source": WELLS, "read": datetime.date.today().isoformat(), "rows": rows}))
    print(f"{len(got):,} rows in the state's list, {len(rows):,} wells with a place, {len({r[0] for r in rows})} systems")


def outlines(topo):
    """{system: shape} from water-boundaries.json."""
    (sx, sy), (tx, ty) = topo["transform"]["scale"], topo["transform"]["translate"]
    arcs = []
    for a in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy, *_ in a:
            x += dx
            y += dy
            pts.append((x * sx + tx, y * sy + ty))
        arcs.append(pts)

    def ring(ids):
        out = []
        for k in ids:
            p = arcs[k] if k >= 0 else arcs[~k][::-1]
            out += p[1:] if out else p
        return out

    def poly(rings):
        rs = [r for r in map(ring, rings) if len(r) > 3]
        return Polygon(rs[0], rs[1:]) if rs else Polygon()
    got = {}
    for g in topo["objects"]["water"]["geometries"]:
        a = g.get("arcs", [])
        s = poly(a) if g["type"] == "Polygon" else MultiPolygon([p for p in map(poly, a) if not p.is_empty])
        if not s.is_empty:
            got[g["properties"]["pwsid"]] = shapely.make_valid(s)
    return got


def county_of(pwsid):
    """MS0240003 is in the state's 24th county by the alphabet. The Census Bureau numbers them 1, 3, 5 and so on."""
    return f"28{int(pwsid[2:5]) * 2 - 1:03d}"


def pieces_of(line):
    """An outline's parts, in groups that lie less than TOGETHER miles from one another."""
    groups = []
    for g in getattr(line, "geoms", [line]):
        if g.geom_type not in ("Polygon", "MultiPolygon") or g.is_empty:
            continue
        near = [k for k in groups if any(g.distance(h) < TOGETHER * MILE for h in k)]
        groups = [k for k in groups if not any(k is m for m in near)] + [[g] + [h for k in near for h in k]]
    return sorted(groups, key=lambda k: -sum(g.area for g in k))


def far_pieces(lines, wells, zips, ties, skip, day, cty, table, latlon):
    """Rule 3. table: [(system, point, do, whose land it is)], the points in the same projection. latlon: a point as "32.75,-89.11".
    Returns the rows, what to say, and the outlines without the pieces that go."""
    rows, said, left = [], [], dict(lines)
    row = lambda p, do, q="", en="", basis="": rows.append(dict(zip(FIELDS, ("MS", p, do, q, en, "", basis, ""))))
    used = set()
    for p, line in sorted(lines.items()):
        groups = pieces_of(line) if p.startswith("MS0") else []
        if len(groups) < 2:
            continue
        home = [cty[county_of(p)]] if county_of(p) in cty else []
        gap = [min((g.distance(o) for g in k for o in (wells.get(p) or home)), default=0) / MILE for k in groups]
        far = [k for k, m in zip(groups, gap) if m > DRAWN and m > min(gap)]
        gone = []
        for k in far:
            m = gap[next(i for i, x in enumerate(groups) if x is k)]
            at, size = max(k, key=lambda g: g.area).representative_point(), sum(g.area for g in k) / MILE ** 2
            here = [t for t in table if t[0] == p and min(g.distance(t[1]) for g in k) < 3 * MILE]
            known = here[0] if here else None
            where = " ".join(zips.zcta[zips.intersects(shapely.union_all(k))])
            if known:
                used.update(here)
            if not known or known[2] != "cut" or p in skip:
                said.append(f"{'left, as the table says' if known and known[2] == 'keep' else 'LOOK a piece far away, only named'}: {p}, {size:,.0f} square miles at {latlon(at)}, {m:.0f} miles from its {'wells' if wells.get(p) else 'county'}, in {where or 'no ZIP area'}" + (f": {known[3]}" if known else ""))
                continue
            for g in k:
                row(p, "cut", en=latlon(g.representative_point()), basis=f"this piece of EPA's outline, {m:.0f} miles from the system's own {'wells on the state' + chr(39) + 's list' if wells.get(p) else 'county'}, is {known[3]} (worked out {day})")
            gone += k
            said.append(f"piece cut: {p}, {size:,.0f} square miles in {len(k)} parts at {latlon(at)}, {m:.0f} miles from its {'wells' if wells.get(p) else 'county'}, in {where or 'no ZIP area'}: {known[3]}")
        if not gone:
            continue
        left[p] = shapely.union_all([g for k in groups for g in k if not any(g is h for h in gone)])
        lost = shapely.union_all(gone)
        for q, z in zip(zips.zcta, zips.geometry):
            have = ties.get(q, {}).get(p)
            if not have or have.get("match") != "overlap" or not z.intersects(lost):
                continue
            if z.intersection(left[p]).area >= .005 * z.area:
                said.append(f"LOOK {p} keeps its place in {q}: another piece of its outline is there, too")
                continue
            row(p, "untie", q, basis=f"only the piece of EPA's outline that isn't its own land reaches this ZIP area (worked out {day})")
            said.append(f"out of {q}: {p}, share was {have.get('share')}")
    said += [f"LOOK in the table, but no such piece was found: {t[0]}, {latlon(t[1])}, {t[3]}" for t in table if t not in used and t[2] == "cut" and t[0] not in skip]
    return rows, said, left


def rows_for(table, hit, zips, towns, lines, wells, ties, skip, day, cty, modeled, names=(), keep=()):
    """table: {system: (town's id, name)}. hit: pieces of land with zcta, town, n (people) and geometry. zips: ZIP areas (zcta, geometry). towns: {id: shape}.
    lines: {system: outline}. wells: {system: [points]}. ties: {zcta: {system: its tie}}. cty: {county id: shape}. modeled: the systems whose outline EPA's computer drew. names: every system of the state. keep: those that far_piece-MS.csv says are right where they are. All shapes in one projection in meters.
    Returns the rows, and what to say."""
    rows, said = [], []
    people = hit.groupby("zcta").n.sum().to_dict()
    row = lambda p, do, q="", en="", es="", basis="", n="": rows.append(dict(zip(FIELDS, ("MS", p, do, q, en, es, basis, n))))
    away = lambda s, others: min((s.distance(o) for o in others), default=0) / MILE
    tree = shapely.STRtree(list(zips.geometry))
    spot = lambda pt: next((zips.zcta.iloc[int(i)] for i in tree.query(pt, predicate="within")), None)
    by = dict(tuple(hit[hit.town.notna()].groupby("town")))
    for p, (t, name) in sorted(table.items()):
        if p in skip:
            said.append(f"left alone, by_hand.csv has it: {p} {name}")
            continue
        if t not in by:
            said.append(f"LOOK no piece of land is in {name} ({p})")
            continue
        d, line = by[t], lines.get(p)
        n = d.groupby("zcta").n.sum()
        off = line is not None and away(line, [towns[t]]) > FAR and away(line, [towns[t], *wells.get(p, [])]) > FAR
        inside = collections.Counter()
        if line is not None and not off:
            for q, m, g in zip(d.zcta, d.n, d.geometry):
                if g.area:
                    inside[q] += m * g.intersection(line).area / g.area
        want = [q for q, m in n.items() if m >= FEWEST and (m >= SOME * n.sum() or m >= SOME * people[q])] or [n.idxmax()]
        if off:
            row(p, "unmap", basis=f"EPA's outline lies {away(line, [towns[t]]):.0f} miles from {name}, the town whose system this is (Census map)" + (", and isn't near its wells on the state's list" if wells.get(p) else "") + f" (worked out {day})")
            said.append(f"off the map: {p} {name}, {away(line, [towns[t]]):.1f} miles from the town")
        for q in sorted(want):
            have, part = ties.get(q, {}).get(p), inside[q] / n[q] if n[q] else 0
            if not off and have and have.get("match") == "overlap" and part >= MOST:
                share = round(float(n[q] / people[q]), 3) if people[q] else 0
                if share > (have.get("share") or 0):
                    row(p, "tie", q, f"in {name}", f"en {name}", f"EPA's outline has the town. About {share:.0%} of this ZIP area's people live in {name}, by the Census survey: only for the order of the list (worked out {day})", share)
                    said.append(f"order in {q}: {p} {name}, {share:.0%} of the ZIP area's people, {have.get('share')} of its land")
                continue
            if have and have.get("match") == "overlap" and not off:
                row(p, "untie", q, basis=f"EPA's outline holds about {part:.0%} of the people of {name} here, so its share of the land says too little; the town's own row takes its place (worked out {day})")
            share = max(.001, round(float(n[q] / people[q]), 3)) if people[q] else .001
            row(p, "tie", q, f"in {name}", f"en {name}", f"the town's own system. About {share:.0%} of this ZIP area's people live in {name}, by the Census survey, and EPA's outline "
                + ("isn't at the town" if off or line is None else f"holds about {part:.0%} of them") + f" (worked out {day})", share)
            said.append(f"in {q}: {p} {name}, {n[q]:,.0f} people of the town, {share:.0%} of the ZIP area's; the outline holds {part:.0%}; before: {'none' if not have else have.get('share', have.get('match'))}")
    for p, line in sorted(lines.items()):
        if p in table or p in skip or not wells.get(p) or not p.startswith("MS0"):
            continue
        gap = away(line, wells[p])
        if gap <= FAR:
            continue
        if p not in modeled and gap <= DRAWN:
            said.append(f"LOOK left alone, the state drew it: {p}, {gap:.1f} miles from its {len(wells[p])} wells")
            continue
        home = cty.get(county_of(p))
        if home is None or 2 * sum(home.distance(w) <= MILE for w in wells[p]) < len(wells[p]):
            said.append(f"LOOK only named: {p}, {gap:.1f} miles from its wells, but most of them aren't in its county")
            continue
        at = collections.Counter(q for q in map(spot, wells[p]) if q)
        zs = sorted(q for q, k in at.items() if k >= FIFTH * len(wells[p]))
        if not zs:
            said.append(f"LOOK only named: {p}, {gap:.1f} miles from its wells, and they are in no ZIP area here")
            continue
        row(p, "unmap", basis=f"EPA's outline lies {gap:.0f} miles from the nearest of its {len(wells[p])} wells on the state's list, which are in its own county (worked out {day})")
        for q in zs:
            row(p, "tie", q, *AT_WELLS, f"the state's list of public supply wells puts {at[q]} of its {len(wells[p])} wells in this ZIP area (worked out {day})")
        said.append(f"off the map: {p}, {gap:.1f} miles from its {len(wells[p])} wells; now in {' '.join(zs)}; before in {' '.join(sorted(q for q, s in ties.items() if p in s)) or 'none'}")
    tied = {p for s in ties.values() for p in s}
    for p in sorted(set(names) - set(lines) - set(table) - set(skip) - tied):
        home = cty.get(county_of(p)) if p.startswith("MS0") and wells.get(p) else None
        if home is None:
            continue
        at = collections.Counter(q for q in map(spot, wells[p]) if q)
        zs = sorted(q for q, k in at.items() if k >= FIFTH * len(wells[p]))
        if not zs or 2 * sum(home.distance(w) <= MILE for w in wells[p]) < len(wells[p]):
            said.append(f"LOOK only named: {p} has no outline and is in no ZIP area, and its wells don't settle it")
            continue
        for q in zs:
            row(p, "tie", q, *AT_WELLS, f"EPA's map has no outline of it; the state's list of public supply wells puts {at[q]} of its {len(wells[p])} wells in this ZIP area (worked out {day})")
        said.append(f"no outline, by its wells: {p}, now in {' '.join(zs)}")
    gone = {(r["pwsid"], r["zip"]) for r in rows if r["do"] == "untie"} | {(r["pwsid"], "") for r in rows if r["do"] == "unmap"}
    for q, z in zip(zips.zcta, zips.geometry):
        for p, t in sorted(ties.get(q, {}).items()):
            home = cty.get(county_of(p)) if p.startswith("MS0") else None
            if home is None or p in skip or p in keep or (p, q) in gone or (p, "") in gone or z.distance(home) <= DRAWN * MILE:
                continue
            m = away(z, wells[p]) if wells.get(p) else None
            if m is not None and m <= STRAY:
                continue
            how = f"{z.distance(home) / MILE:.0f} miles outside its county and " + ("with no well on the list" if m is None else f"{m:.0f} miles from its nearest well")
            if t.get("match") == "overlap":
                row(p, "untie", q, basis=f"this ZIP area is {how} (worked out {day})")
                said.append(f"out of {q}, too far away: {p}, {how}; share was {t.get('share')}")
            else:
                said.append(f"LOOK far away, and not by its outline ({t.get('match')}): {p} in {q}, {how}")
    return rows, said


def main(argv):
    if len(argv) == 2 and argv[0] == "wells":
        return get_wells(Path(argv[1]))
    if len(argv) != 5 or argv[0] != "rows":
        sys.exit(__doc__)
    from by_people import pieces, sources
    from common import ALBERS, HERE, WGS84, counties, raw
    folder, day = Path(argv[1]), argv[4]
    read = lambda n: json.loads((folder / n).read_text(encoding="utf-8"))
    ws_ = read("water-systems.json")["rows"]
    names, modeled = {r["pwsid"]: r["name"] for r in ws_}, {r["pwsid"] for r in ws_ if r.get("boundary_type") == "modeled"}
    known = {r["zcta"] for r in read("zcta.json")["rows"]}
    z = gpd.read_file(f"zip://{raw('cb_2020_us_zcta520_500k')[0]}")
    z = z[z.GEOID20.isin(known)].to_crs(ALBERS)[["GEOID20", "geometry"]].rename(columns={"GEOID20": "zcta"}).reset_index(drop=True)
    z["geometry"] = z.make_valid()
    cty, _ = counties()
    tr, pl, pop = sources(z, cty, ALBERS)
    hit = pieces(z, tr, pl, pop)
    mine = pl[pl.GEOID.str[:2] == "28"]
    ids, table = collections.defaultdict(list), {}
    for g, n in zip(mine.GEOID, mine.NAME):
        ids[n].append(g)
    with open(HERE / "places" / "own_town-MS.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["pwsid"] not in names:
                print(f"LOOK {r['pwsid']} {r['town']} isn't among this state's systems")
            elif len(ids[r["town"]]) != 1:
                sys.exit(f"STOP: {len(ids[r['town']])} towns on the Census map are named {r['town']}")
            else:
                table[r["pwsid"]] = (ids[r["town"]][0], r["town"])
    points = collections.defaultdict(list)
    ws = json.loads(Path(argv[2]).read_text())["rows"]
    for (p, _, _), pt in zip(ws, gpd.GeoSeries(gpd.points_from_xy([w[2] for w in ws], [w[1] for w in ws]), crs=WGS84).to_crs(ALBERS)):
        if p in names:
            points[p].append(pt)
    flat = outlines(read("water-boundaries.json"))
    lines = dict(zip(flat, gpd.GeoSeries(list(flat.values()), crs=WGS84).to_crs(ALBERS).make_valid()))
    ties = {r["zcta"]: {s["pwsid"]: s for s in r["systems"]} for r in read("zcta-water.json")["rows"]}
    with open(HERE / "places" / "by_hand.csv", encoding="utf-8", newline="") as f:
        skip = {r["pwsid"] for r in csv.DictReader(f) if r["state"] == "MS"}
    home = dict(zip(cty.GEOID, cty.to_crs(ALBERS).geometry))
    with open(HERE / "places" / "far_piece-MS.csv", encoding="utf-8", newline="") as f:
        far = list(csv.DictReader(f))
    for p in sorted({r["pwsid"] for r in far} - set(names)):
        print(f"LOOK {p} of far_piece-MS.csv isn't among this state's systems")
    far = [r for r in far if r["pwsid"] in names]
    at = gpd.GeoSeries(gpd.points_from_xy([float(r["lon"]) for r in far], [float(r["lat"]) for r in far]), crs=WGS84).to_crs(ALBERS)

    def latlon(pt):
        x = gpd.GeoSeries([pt], crs=ALBERS).to_crs(WGS84).iloc[0]
        return f"{x.y:.4f},{x.x:.4f}"
    cuts, told, lines = far_pieces(lines, points, z, ties, skip, day, home, [(r["pwsid"], pt, r["do"], r["whose"]) for r, pt in zip(far, at)], latlon)
    out = {(r["pwsid"], r["zip"]) for r in cuts if r["do"] == "untie"}
    rows, said = rows_for(table, hit, z, dict(zip(pl.GEOID, pl.geometry)), lines, points, {q: {p: t for p, t in s.items() if (p, q) not in out} for q, s in ties.items()}, skip, day, home, modeled, names,
                          {r["pwsid"] for r in far if r["do"] == "keep"})
    rows, said = cuts + rows, told + said
    for x in said:
        i = next((w for w in x.replace(",", " ").split() if w.startswith("MS0")), "")
        print("  " + (x.replace(i, f"{i} {names.get(i, '')}", 1) if i else x))
    with open(argv[3], "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    do = collections.Counter(r["do"] for r in rows)
    town = {r["pwsid"] for r in rows if r["pwsid"] in table}
    print(f"MS: {len(rows)} rows: {do['tie']} ties, {do['untie']} unties, {do['unmap']} off the map, {do['cut']} pieces cut. {len(town)} of {len(table)} towns' own systems, {len({r['pwsid'] for r in rows} - town)} others. "
          f"{sum(1 for p in lines if p not in points and p not in table)} outlines of other systems have no well on the list, so they weren't checked by it")


if __name__ == "__main__":
    main(sys.argv[1:])
