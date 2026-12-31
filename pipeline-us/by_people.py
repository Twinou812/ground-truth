"""Where a ZIP code area's people are, not only its land. geography.py asks this for every state but the ones in its BY_LAND.

usage: .venv/bin/python -I pipeline-us/by_people.py TX LA NM OK AZ      (prints and lists what it would change; changes no state's files; no downloads)

The Census Bureau's ZIP areas can hold a piece of land far from their town. 99503 is midtown Anchorage, 13,550 people, and also empty land north of Red Devil,
about 280 miles west, with most of the land. By land, its county was Bethel Census Area and its point stood out there, so its report gave that place's air and hazards.
99701, downtown Fairbanks, has such a piece in the Brooks Range. Three things follow the people now:
- The county is the one where most of its people live, when that one is ahead by LEAD or more. Otherwise it stays the one with most of the land.
- The point stays where the Census Bureau put it, unless the people are at least CLOSER miles closer, on average, to a spot in one of its towns. The report
  looks for factories, wells and air monitors around this point.
- Where pieces FAR miles or more from most of the people hold more land than the rest, and fewer than FEW of the people, and put it in the wrong county, only the rest (its home part) is weighed for hazards, fires and how
  much of the ZIP area a water system covers. Those are shares of land, and by that land downtown Fairbanks would get the Brooks Range's.
Nothing is ever cut out of an outline and no water system loses a ZIP area by this: in Alaska such a piece can be a village. JOB48 cut the ones with few of
the ZIP area's people, and lost Kongiganak, Mertarvik, Diomede, Golovin, Nelson Lagoon and Chenega.
People are the Census survey's count for each town and tract, shared out by land (zip_state.py). That is an estimate, good enough to tell a town from an empty
valley. Which state a ZIP area goes to isn't decided here but in zip_state.py.
Where the survey gives some tracts no count at all (NO_SURVEY), theirs is the 2020 Census's, as FEMA's table by tract has it.
"""
import csv, json, os, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import geopandas as gpd, numpy as np, pandas as pd, shapely

MILE = 1609.344
FAR, FEW = 25, .05
LEAD = .10
CLOSER = 3
SAY = 10             # points that move less than this many miles are only counted when the list is printed; the csv has them all
FEWEST = 50          # with fewer people than this in the whole ZIP area, nothing changes
# Towns on the Census Bureau's map that its survey gives no count of their own. Their people are in the count of each tract, so they are placed with the rest of the
# tract. Any other town without a count stops the build by name: counted as 0, it emptied old Louisville on December 27, 2026, and six reports there said
# "Hardly anyone lives in this ZIP code".
NO_COUNT = {"2148000": "Louisville, Kentucky, inside its old city limits. The survey counts it with most of Jefferson County, as 2148006",
            "3608026": "Brentwood, New York. No count of the town, its tracts or its ZIP area (NO_SURVEY)",
            "3683294": "Wyandanch, New York. The same"}
# Counties where the survey left out whole tracts. Their people are the 2020 Census's count instead. A tract without a count anywhere else is only named.
NO_SURVEY = {"36103": "Suffolk County, New York. The Census Bureau found a fault in how it collected 2020's answers in Brentwood and Wyandanch, and left both towns and the "
                      "areas inside them out of the 2019-2023 and 2020-2024 surveys (its errata note 148). Read as 0, that took about 74,000 people off the map"}


def groups(geom, reach):
    """The polygons of one shape, put together where they lie within reach of each other."""
    parts = [p for p in (geom.geoms if hasattr(geom, "geoms") else [geom]) if p.geom_type == "Polygon" and p.area]
    left, out = set(range(len(parts))), []
    tree = shapely.STRtree(parts)
    while left:
        todo, got = [min(left)], set()
        while todo:
            i = todo.pop()
            if i in got:
                continue
            got.add(i)
            todo += [int(j) for j in tree.query(parts[i], predicate="dwithin", distance=reach) if int(j) not in got]
        left -= got
        out.append(shapely.MultiPolygon([parts[i] for i in sorted(got)]))
    return out


def placed(tr, parts, pop):
    """The people of the pieces must add up to the tracts' own counts. A few are always left over where a tract is all town and the town's count is a little lower."""
    got, want = parts.groupby("tract").people.sum(), {t: pop.get(t, 0) for t in tr.GEOID}
    all_, here = sum(want.values()), float(got.sum())
    empty = [f"{t} ({n:,} people, {got.get(t, 0):,.0f} placed)" for t, n in want.items() if n >= 1000 and got.get(t, 0) < n / 10]
    print(f"    people by the survey in these {len(want):,} tracts: {all_:,}, placed on the map: {here:,.0f} ({here / all_ if all_ else 1:.1%})")
    if empty or here < .9 * all_:
        sys.exit(f"STOP: people are missing from the map. Tracts that lost nearly all of theirs: {', '.join(empty[:20]) or 'none'}")


def fill(tracts, pop, census):
    """Tracts the survey has no count for. In the counties of NO_SURVEY they get the 2020 Census's. census: a function that reads {tract: people}, asked only when needed."""
    none = [t for t in tracts if t not in pop and t[5:7] != "99"]         # 99: a tract that is all water
    if not none:
        return pop
    c = census()
    mine = [t for t in none if t[:5] in NO_SURVEY]
    if lost := [t for t in mine if t not in c]:
        sys.exit(f"STOP: neither the survey nor FEMA's table has a count for {', '.join(lost)}")
    for f in sorted({t[:5] for t in mine}):
        ts = [t for t in mine if t[:5] == f]
        print(f"    {len(ts)} tracts in county {f} have no count in the survey, so the 2020 Census's is used, {sum(c[t] for t in ts):,} people: {', '.join(ts)}")
    if rest := [f"{t} ({c[t]:,} in 2020)" for t in none if t not in mine and c.get(t, 0) >= FEWEST]:
        print(f"    LOOK: {len(rest)} more tracts have no count in the survey, and nobody is placed there: {', '.join(rest[:20])}")
    return {**pop, **{t: c[t] for t in mine}}


def census_2020():
    """People by tract in 2020, from FEMA's table. It is on this machine for the ratings."""
    from common import raw, zread
    t = zread(raw("NRI_Table_CensusTracts.zip")[0], "NRI_Table_CensusTracts.csv", dtype={"TRACTFIPS": str}, low_memory=False, usecols=["TRACTFIPS", "POPULATION"])
    return {g.zfill(11): int(n) for g, n in zip(t.TRACTFIPS, t.POPULATION) if n == n}


def pieces(zc, tr, pl, pop):
    """The people of each ZIP area by piece: every town in every tract, and the rest of each tract. All frames in one projection in meters."""
    from zip_state import share_out
    tr = tr[tr.GEOID.isin(gpd.sjoin(tr, zc[["geometry"]], predicate="intersects").GEOID)].reset_index(drop=True)
    pl = pl[pl.GEOID.isin(gpd.sjoin(pl, tr[["geometry"]], predicate="intersects").GEOID)].reset_index(drop=True)
    counted = pl.GEOID.isin(pop)
    lost = [f"{g} {n}" for g, n in zip(pl.GEOID[~counted], pl["NAME"][~counted] if "NAME" in pl else [""] * len(pl)) if g not in NO_COUNT]
    if lost:
        sys.exit(f"STOP: the survey has no count for {', '.join(lost)}. Find out where it counts their people, then add them to NO_COUNT in by_people.py")
    parts = share_out(tr, pl[counted].reset_index(drop=True), pop)
    placed(tr, parts, pop)
    hit = gpd.overlay(zc[["zcta", "geometry"]], parts, how="intersection", keep_geom_type=True)
    hit["n"] = hit.people * hit.area / hit.whole
    hit["spot"] = hit.representative_point()
    at = gpd.sjoin(gpd.GeoDataFrame(geometry=hit.spot.values, index=hit.index, crs=hit.crs), pl[["GEOID", "geometry"]], predicate="within")
    hit["town"] = pd.Series(at.GEOID[~at.index.duplicated()]).reindex(hit.index)
    return hit


def settle(zc, cty, tr, pl, pop, point):
    """zc: ZIP areas (zcta, geometry). cty: counties (GEOID, NAME, STATEFP). point: {zcta: the Census Bureau's point, same projection}, may lack some.
    Returns {zcta: home part}, {zcta: county GEOID}, {zcta: point} and a row for each ZIP area something is said about. zc itself is never changed."""
    hit = pieces(zc, tr, pl, pop)
    # The county is in the tract's number, but for Connecticut: its tracts carry its planning regions' numbers, and its counties here are the old eight. There it goes by place.
    hit["cty"] = hit.tract.str[:5].where(hit.tract.str[:5].isin(cty.GEOID))
    lost = hit[hit.cty.isna()]
    if len(lost):
        at = gpd.sjoin(gpd.GeoDataFrame(geometry=lost.spot.values, index=lost.index, crs=hit.crs), cty[["GEOID", "geometry"]].rename(columns={"GEOID": "at"}), predicate="within")
        hit.loc[lost.index, "cty"] = at["at"][~at.index.duplicated()].reindex(lost.index)
    by = dict(tuple(hit.groupby("zcta")))
    land = gpd.overlay(zc[["zcta", "geometry"]], cty[["GEOID", "geometry"]], how="intersection", keep_geom_type=True)
    land["a"] = land.area
    shape, names = dict(zip(zc.zcta, zc.geometry)), dict(zip(cty.GEOID, cty.NAME))
    homes, county, moved, rows = {}, {}, {}, []
    for q, g in shape.items():
        d = by.get(q)
        tot = 0 if d is None else float(d.n.sum())
        if tot < FEWEST:
            continue
        row = {"zcta": q, "people": round(tot)}
        # 1. more land far from most of the people than near them
        gs = groups(g, 1000)
        if len(gs) > 1:
            n = [float(d.n[shapely.within(d.spot.values, x)].sum()) for x in gs]
            main_ = gs[int(np.argmax(n))]
            mi = [shapely.distance(x, main_) / MILE for x in gs]
            off = [(x.area, m, y) for x, m, y in zip(gs, n, mi) if y >= FAR]
            home = shapely.union_all([p for x, y in zip(gs, mi) if y < FAR for p in x.geoms])
            if sum(x[0] for x in off) > home.area and sum(x[1] for x in off) < FEW * tot:
                homes[q] = home
                row["far_land"] = "; ".join(f"{x / MILE ** 2:.1f} sq mi {y:.0f} miles off, about {m:.0f} people by the survey" for x, m, y in off)
        # 2. the county
        l = land[land.zcta == q]
        now = was = l.groupby("GEOID").a.sum().idxmax() if len(l) else None
        ppl = d.groupby("cty").n.sum() / d.n.sum()
        if len(ppl) and now:
            top = ppl.idxmax()
            if top != now and top[:2] == now[:2] and ppl[top] - ppl.get(now, 0) >= LEAD:
                now = top
            row.update(county_by_land=names.get(was, was), county=names.get(now, now), people_there=round(float(ppl.get(now, 0)), 2))
            if now != was:
                county[q] = now
        if q in homes and q not in county:           # far land in the same county, like a second village's: nothing is wrong with it
            del homes[q], row["far_land"]
        # 3. the point
        t = d[d.town.notna() & (d.tract.str[:2] == (now or "")[:2]) & (d.n > 0)]
        if len(t):
            xy, w = shapely.get_coordinates(d.spot.values), d.n.values
            mean = lambda p: float((np.hypot(xy[:, 0] - p[0], xy[:, 1] - p[1]) * w).sum() / w.sum() / MILE)
            best = min(shapely.get_coordinates(t.spot.values).tolist(), key=mean)
            old = point.get(q)
            if old is not None and mean((old.x, old.y)) - mean(best) >= CLOSER:
                moved[q] = shapely.Point(best)
                row["miles"] = round(old.distance(moved[q]) / MILE, 1)
        if len(row) > 5 or row.get("county") != row.get("county_by_land"):
            rows.append(row)
    return homes, county, moved, sorted(rows, key=lambda r_: -r_["people"])


def home_part(zc, homes):
    """The ZIP areas with their home part where they have one, for what is weighed by land. homes: {zcta: geometry}."""
    out = zc.copy()
    out["geometry"] = gpd.GeoSeries([homes.get(q, g) for q, g in zip(zc.zcta, zc.geometry)], index=zc.index, crs=zc.crs)
    return out


def shares(ov, homes):
    """How much of its ZIP area each water system covers. ov: their overlaps, with zcta, geometry and zarea. Where the ZIP area has a home part, a system in it
    covers that much of the home part. One that is only in a far piece keeps its share of the whole, so it stays on the list."""
    share = ov.area / ov.zarea
    for i, q in ov.zcta[ov.zcta.isin(homes)].items():
        near = ov.geometry[i].intersection(homes[q]).area
        if near:
            share[i] = near / homes[q].area
    return share


def sources(zc, cty, crs):
    """Tracts, towns and people for these ZIP areas, from the national files that are here already. Tracts across a state line come too."""
    from common import raw
    near = sorted(set(gpd.sjoin(cty[["STATEFP", "geometry"]], zc[["geometry"]], predicate="intersects").STATEFP))
    only = "STATEFP IN (" + ",".join(f"'{f}'" for f in near) + ")"
    def layer(name):
        g = gpd.read_file(f"zip://{raw(name)[0]}", where=only).to_crs(crs)[["GEOID", "NAME", "geometry"]]
        g["geometry"] = g.make_valid()
        return g
    pop = {}
    with open(raw("acsdt5y2024-b01003.dat")[0], encoding="utf-8", newline="") as f:
        for r_ in csv.DictReader(f, delimiter="|"):
            if r_["GEO_ID"][:9] in ("1400000US", "1600000US") or r_["GEO_ID"].startswith("860Z200US"):       # tracts, towns, and the ZIP areas' own counts
                n = float(r_["B01003_E001"] or -1)
                if n >= 0 or r_["GEO_ID"][:9] != "1400000US":        # a tract whose count is blank, or one of the survey's codes below 0 for "no count", has none
                    pop[r_["GEO_ID"][9:]] = max(0, int(n))
    assert any(len(k) == 11 for k in pop) and any(len(k) == 7 for k in pop), "the survey file has no tracts or no towns"
    tr = layer("cb_2024_us_tract_500k")
    return tr, layer("cb_2024_us_place_500k"), fill(tr.GEOID, pop, census_2020)


def tell(rows):
    few = 0
    for x in rows:
        if x.get("county") == x.get("county_by_land") and "far_land" not in x and x.get("miles", 0) < SAY:
            few += 1
            continue
        bits = [f"county {x['county_by_land']} -> {x['county']} ({x['people_there']:.0%} of the people)" if x.get("county") != x.get("county_by_land") else "",
                f"point moved {x['miles']} miles" if "miles" in x else "", f"not weighed: {x['far_land']}" if "far_land" in x else ""]
        print(f"    {x['zcta']}, about {x['people']:,} people: " + "; ".join(b for b in bits if b))
    print(f"    and {few} whose point only moves, by less than {SAY} miles")


def one(st, files):
    """What this would change in a state's files as they are: its ZIP areas, points and counties come from there."""
    from common import ALBERS, ROOT, WGS84, counties, raw
    rows = {r_["zcta"]: r_ for r_ in json.loads((files / "zcta.json").read_text(encoding="utf-8"))["rows"]}
    z = gpd.read_file(f"zip://{raw('cb_2020_us_zcta520_500k')[0]}")
    z = z[z.GEOID20.isin(rows)].to_crs(ALBERS)[["GEOID20", "geometry"]].rename(columns={"GEOID20": "zcta"}).reset_index(drop=True)
    z["geometry"] = z.make_valid()
    cty, _ = counties()
    at = gpd.GeoSeries(gpd.points_from_xy([rows[q]["lon"] for q in z.zcta], [rows[q]["lat"] for q in z.zcta]), crs=WGS84).to_crs(ALBERS)
    homes, county, moved, said = settle(z, cty, *sources(z, cty, ALBERS), dict(zip(z.zcta, at)))
    spot = {q: p for q, p in zip(moved, gpd.GeoSeries(list(moved.values()), crs=ALBERS).to_crs(WGS84))} if moved else {}
    name = dict(zip(cty.GEOID, cty.NAME))
    print(f"  {st}: {len(rows):,} ZIP areas; {len(homes)} with most land far from the people, {len(county)} whose people live in another county than most of their land, {len(moved)} whose point is far from its people")
    tell(said)
    out = []
    for x in said:
        q = x["zcta"]
        out.append({"state": st, "zcta": q, "people": x["people"], "county_now": rows[q]["county_name"], "county": name[county[q]] if q in county else x.get("county", ""), "county_fips": county.get(q, rows[q]["county_fips"]),
                    "people_there": x.get("people_there", ""), "lat_now": rows[q]["lat"], "lon_now": rows[q]["lon"], "lat": round(spot[q].y, 4) if q in spot else "", "lon": round(spot[q].x, 4) if q in spot else "",
                    "miles_moved": x.get("miles", ""), "far_land": x.get("far_land", "")})
    return out


def main(argv):
    if argv[:1] == ["--one"]:
        out = one(argv[1], Path(argv[2]))
        Path(argv[3]).write_text(json.dumps(out))
        return 0
    from fetch import ROOT
    from states import INFO, LIVE
    sts = argv
    assert sts and all(s in INFO for s in sts), __doc__
    got, tmp = [], ROOT / "data" / "work" / "US" / "by-people.json"
    for s in sts:
        live = ROOT / "release" / "public" / "data" / s
        files = live if (live / "zcta.json").exists() else ROOT / "site-data" / s / "site"
        rc = subprocess.run([sys.executable, "-I", str(Path(__file__).resolve()), "--one", s, str(files), str(tmp)], env={**os.environ, "GT_STATE": s}).returncode
        if rc:
            print(f"FAILED: {s}")
            return 1
        got += json.loads(tmp.read_text())
    tmp.unlink()
    p = ROOT / "us-results" / "zip-places-by-people.csv"
    p.parent.mkdir(exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(got[0]) if got else ["zcta"])
        w.writeheader()
        w.writerows(got)
    print(f"  wrote us-results/{p.name}: {len(got)} ZIP areas in {len(sts)} states")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
