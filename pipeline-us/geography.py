"""Step A: the state's ZIP code areas (zcta.json), towns (towns.json) and county outlines (counties.json).

Also writes data/work/US/<state>/zcta_st.gpkg (outlines in the state's projection) for later steps.
"""
import re, subprocess
import geopandas as gpd, pandas as pd, shapely
from common import *
from states import BY_FIPS

KIND = {"25": "city", "43": "town", "47": "village", "57": "community", "21": "borough", "62": "urban area", "55": "community"}
TAIL = re.compile(r" (city and borough|city|town|village|CDP|borough|municipality|zona urbana|comunidad|unified government|metropolitan government|metro government|consolidated government|urban county|corporation)( \(balance\))?$")
# The live files of these were made by land, so they are built again by land. Not the same list as zip_state.py's HELD: Alaska and Arizona join the app
# too, but made by people, and by land 99503 (Anchorage) would go back to the Bethel area.
BY_LAND = {*LIVE, "OK"}
LIKE_CITY = {"city", "city and borough", "municipality"}


def zctas():
    gz_p, gz_row = raw("2026_Gaz_zcta_national")
    zc_p, zc_row = raw("cb_2020_us_zcta520_500k")
    cty, co_row = counties()
    st = state_shape(cty)
    z = gpd.read_file(f"zip://{zc_p}")
    box = gpd.GeoSeries([st], crs=ALBERS).to_crs(z.crs).total_bounds if ST != "AK" else (-180, 51, 180, 72)
    z = near_state(z, box).to_crs(ALBERS)
    # candidate ZIP areas touching the state, then overlay with ALL counties so a border one goes to the state with most of it
    zc = z[z.intersects(st)][["GEOID20", "geometry"]].rename(columns={"GEOID20": "zcta"})
    if zc.empty:
        raise SystemExit(f"{ST}: the Census ZIP area file has none in this state, so there is nothing to build on")
    gz = zread(gz_p, gz_p.name.replace(".zip", ".txt"), sep="|", dtype={"GEOID": str})
    gz.columns = gz.columns.str.strip()
    gz = gz.set_index("GEOID")
    # The county and the point can follow the people, and what is weighed by land can leave out empty land far from them (by_people.py). Outlines stay whole.
    homes, ppl_county, ppl_point, said = {}, {}, {}, []
    if ST not in BY_LAND:
        import by_people
        zc = zc.reset_index(drop=True)
        zc["geometry"] = zc.make_valid()
        known = [q for q in zc.zcta if q in gz.index]
        spots = gpd.GeoSeries(gpd.points_from_xy(gz.INTPTLONG[known], gz.INTPTLAT[known]), crs=WGS84).to_crs(ALBERS)
        homes, ppl_county, ppl_point, said = by_people.settle(zc, cty, *by_people.sources(zc, cty, ALBERS), dict(zip(known, spots)))
        ppl_point = dict(zip(ppl_point, gpd.GeoSeries(list(ppl_point.values()), crs=ALBERS).to_crs(WGS84))) if ppl_point else {}
    ov = gpd.overlay(zc, cty[["GEOID", "NAME", "STATEFP", "geometry"]], how="intersection", keep_geom_type=True)
    ov["a"] = ov.area
    # A ZIP area at a state line can go to the state its mail goes to, though most of its land is in the other (zip_state.py). The live states' own builds go by land.
    mv = SPLIT / "zip-moves.json"
    moved_to = {q: v for q, v in json.loads(mv.read_text()).items() if q in set(ov.zcta)} if mv.exists() else {}
    home = [q not in moved_to or BY_FIPS.get(f) == moved_to[q]["to"] for q, f in zip(ov.zcta, ov.STATEFP)]
    best = ov[home].sort_values("a").groupby("zcta").tail(1).set_index("zcta")
    keep = best[best.STATEFP == ST_FIPS].index
    # Every county with the ZIP areas that cover some of it, for by_town.py. one: the ZIP area that is as good as the whole county (some of Puerto Rico's
    # municipios, small Virginia cities). A system that serves such a county is in that ZIP area.
    cz, size = {}, zc.set_index("zcta").area
    whole = cty[cty.STATEFP == ST_FIPS].set_index("GEOID")
    for g_, d in ov[ov.STATEFP == ST_FIPS].groupby("GEOID"):
        by = d.groupby("zcta").a.sum().sort_values(ascending=False)
        zs = [q for q in by.index if q in keep and (by[q] >= .02 * size[q] or by[q] >= .02 * by.sum())]
        full = by.iloc[0] >= .97 * by.sum() and by.sum() >= .5 * whole.geometry[g_].area
        cz[g_] = {"name": whole.NAME[g_], "zips": zs, "one": zs[0] if zs and full and zs[0] == by.index[0] else None}
    (WORK / "county_zips.json").write_text(json.dumps(cz))
    dropped = sorted(set(zc.zcta) - set(keep))
    # ZIP areas that touch the state but belong to a neighbor, for the water systems that reach across the line (water.py)
    nb = zc[zc.zcta.isin(dropped)].copy()
    nb["state"] = [BY_FIPS.get(best.STATEFP.get(q), "") for q in nb.zcta]
    if (WORK / "zcta_next.gpkg").exists():
        (WORK / "zcta_next.gpkg").unlink()
    if len(nb):
        nb.to_file(WORK / "zcta_next.gpkg")
    zc = zc[zc.zcta.isin(keep)].copy()
    zc.to_file(WORK / "zcta_st.gpkg")
    if (WORK / "zcta_home.gpkg").exists():
        (WORK / "zcta_home.gpkg").unlink()
    homes = {q: g for q, g in homes.items() if q in keep}
    if homes:
        gpd.GeoDataFrame({"zcta": list(homes)}, geometry=list(homes.values()), crs=zc.crs).to_file(WORK / "zcta_home.gpkg")

    ins = one_side(zc.to_crs(WGS84)).set_index("zcta").geometry
    moved, rows = [], []
    for q in sorted(zc.zcta):
        g = gz.loc[q] if q in gz.index else None
        b = best.loc[q]
        if q in ppl_county and q not in moved_to and ppl_county[q][:2] == ST_FIPS:
            b = cty.set_index("GEOID", drop=False).loc[ppl_county[q]]
        rows.append({"zcta": q, "lat": r(g.INTPTLAT, 5) if g is not None else None, "lon": r(g.INTPTLONG, 5) if g is not None else None,
                     "county_fips": b.GEOID, "county": b.NAME, "land_sq_mi": r(g.ALAND_SQMI, 2) if g is not None else None})
        pt = shapely.Point(rows[-1]["lon"], rows[-1]["lat"]) if g is not None else None
        if q in moved_to:                        # the Census point is on the empty side
            rows[-1].update(lat=moved_to[q]["lat"], lon=moved_to[q]["lon"])
        elif q in ppl_point and ins[q].contains(ppl_point[q]):
            rows[-1].update(lat=r(ppl_point[q].y, 5), lon=r(ppl_point[q].x, 5))
        elif pt is None or not ins[q].contains(pt):
            i = ins[q].representative_point()
            moved.append(q)
            rows[-1].update(lat=r(i.y, 5), lon=r(i.x, 5))
    if ST in BY_LAND:                            # made by land, but for the ones where a reader would notice (live_places.py)
        import live_places
        tab = live_places.table(ST)
        for x in rows:
            if x["zcta"] in tab and x["zcta"] not in moved_to:
                v = tab[x["zcta"]]
                x.update(lat=float(v["lat"]), lon=float(v["lon"]), county_fips=v["county_fips"], county=v["county"])
    print(f"  {len(rows)} ZIP areas; {len(moved)} whose Census point is missing or outside the outline, so a point inside is used: {moved[:20]}")
    mine = {x["zcta"] for x in rows}
    said = [x for x in said if x["zcta"] in mine and x["zcta"] not in moved_to]
    if said:
        print(f"  {len(said)} ZIP areas whose people aren't where most of their land is:")
        by_people.tell(said)
    lst = lambda f: ", ".join(sorted(x["zcta"] for x in said if f(x))) or "none"
    gone = [q for q in dropped if q in moved_to]
    by_land = [q for q in dropped if q not in moved_to]
    m = meta(f"{ST_NAME} ZIP code areas (ZCTAs)",
             [source_entry(gz_row, "Census 2026 Gazetteer, ZCTA national file"), source_entry(zc_row, "Census 2020 cartographic boundary ZCTAs (500k)"),
              source_entry(co_row, "Census 2024 cartographic boundary counties (500k)")],
             ["A ZCTA is the Census Bureau's area approximation of a USPS ZIP code; some ZIPs (PO boxes, single buildings) have no ZCTA.",
              f"Included: ZCTAs whose largest overlap (equal-area) is with a county in {ST_NAME}; county = that largest-overlap county." + (f" Not by land but by where their mail goes and their people live (pipeline-us/zip_state.py): {', '.join(sorted(q for q in moved_to if q in keep)) or 'none here'}." if moved_to else ""),
              *([f"By people, not land, as the Census survey's counts by town and tract place them (pipeline-us/by_people.py): the county of {lst(lambda x: x.get('county') != x.get('county_by_land'))}; the point of {lst(lambda x: 'miles' in x)}. "
                 f"Most of the land of {lst(lambda x: 'far_land' in x)} is {by_people.FAR} miles or more from most of the people. It is in the outline, but hazards, fires and the share a water system covers go by the rest."] if said else []),
              *(["Connecticut's eight counties are used, not the planning regions that replaced them in Census files in 2022."] if ST == "CT" else []),
              f"lat/lon is the Census internal point (INTPTLAT/INTPTLONG), not a centroid of homes; where that point is missing or falls outside the outline ({', '.join(moved) or 'none'}), a point inside it is used.",
              f"{len(by_land)} ZCTAs touch {ST_NAME} but lie mostly in another state and are excluded: {', '.join(by_land) or 'none'}"
              + (f". By their people and mail, not their land (pipeline-us/zip_state.py): {', '.join(gone)} excluded." if gone else "")], count=len(rows))
    write_json("zcta.json", {"meta": m, "zctas": rows})


def split_name(name):
    """'Hartford city' -> ('Hartford', 'city'). Only the Census Bureau's own lower-case ending comes off, so 'Carson City' stays whole."""
    m = TAIL.search(name)
    return (name[:m.start()], m.group(1)) if m else (name, "")


def towns():
    """Every Census place, and where most people live in towns or townships that aren't places, those too."""
    rows, srcs = [], []
    p, row = raw("2026_Gaz_place_national.zip")
    g = zread(p, [n for n in zipfile.ZipFile(p).namelist() if n.endswith(".txt")][0], sep="|", dtype=str)
    g.columns = g.columns.str.strip()
    g = g[g.USPS == ST]
    for x in g.itertuples():
        n, tail = split_name(x.NAME.strip())
        rows.append({"name": n, "kind": KIND.get(x.LSAD, "city"), "lat": round(float(x.INTPTLAT), 4), "lon": round(float(x.INTPTLONG), 4), "id": x.GEOID})
    if len(g):
        srcs.append((row, f"U.S. Census Bureau Gazetteer Files (places, {ST_NAME})"))
    else:                                            # the Gazetteer leaves out the island territories
        p, row = raw("cb_2024_us_place_500k")
        pl = gpd.read_file(f"zip://{p}")
        pl = pl[pl.STATEFP == ST_FIPS]
        for x, q in zip(pl.itertuples(), pl.geometry.representative_point()):
            rows.append({"name": split_name(x.NAMELSAD.strip())[0], "kind": KIND.get(x.LSAD, "community"), "lat": round(q.y, 4), "lon": round(q.x, 4), "id": x.GEOID})
        srcs.append((row, f"U.S. Census Bureau cartographic boundary file (places, {ST_NAME}); points are inside each outline"))
    n0 = len(rows)
    if ST in TOWNSHIPS:
        p, row = raw("2026_Gaz_cousubs_national.zip")
        g = zread(p, [n for n in zipfile.ZipFile(p).namelist() if n.endswith(".txt")][0], sep="|", dtype=str)
        g.columns = g.columns.str.strip()
        g = g[g.USPS == ST]
        near = {}
        for t in rows:
            near.setdefault(t["name"].lower(), []).append(t)
        for x in g.itertuples():
            full = x.NAME.strip()
            m = re.search(r" (town|township|charter township|plantation|gore|grant|location|purchase)$", full)
            if not m:                                # cities and boroughs are places already; undefined areas are water
                continue
            n, la, lo = full[:m.start()], float(x.INTPTLAT), float(x.INTPTLONG)
            if any(abs(t["lat"] - la) < 0.09 and abs(t["lon"] - lo) < 0.12 for t in near.get(n.lower(), ())):
                continue                             # the town's own village or center, within about 6 miles, is already listed under this name
            rows.append({"name": n, "kind": "town" if m.group(1) == "town" else "township" if "township" in m.group(1) else "community", "lat": round(la, 4), "lon": round(lo, 4), "id": x.GEOID})
        srcs.append((row, f"U.S. Census Bureau Gazetteer Files (county subdivisions, {ST_NAME})"))
    rows.sort(key=lambda t: t["name"])
    (WORK / "town_ids.json").write_text(json.dumps([[t["id"], t["name"]] for t in rows]))
    # Towns whose own outline is as good as all in one ZIP area: a system that serves one of them is there, however big the town is (by_town.py)
    pl = gpd.read_file(f"zip://{raw('cb_2024_us_place_500k')[0]}")
    pl = pl[pl.STATEFP == ST_FIPS][["GEOID", "geometry"]].to_crs(ALBERS)
    pl["geometry"] = pl.make_valid()
    pl["parea"] = pl.area
    hit = gpd.overlay(pl, gpd.read_file(WORK / "zcta_st.gpkg"), how="intersection", keep_geom_type=True) if len(pl) else pl
    one = {}
    if len(hit):
        hit["share"] = hit.area / hit.parea
        top = hit.sort_values("share").groupby("GEOID").tail(1)
        one = {x.GEOID: x.zcta for x in top.itertuples() if x.share >= 0.9}
    (WORK / "town_one_zip.json").write_text(json.dumps(one))
    out = {"meta": {"built": BUILT, "sources": [{"name": n, "url": s["page_url"], "pulled": s["date_pulled"]} for s, n in srcs]},
           "rows": [{k: v for k, v in t.items() if k != "id"} for t in rows]}
    (SITE / "towns.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  {n0} places and {len(rows) - n0} towns or townships that aren't places; {len(one)} places are all in one ZIP area")


def barrios():
    """Puerto Rico's barrios: the parts of a municipio that its smaller water systems are named after. Only for placing systems; the site doesn't list them."""
    p, _ = raw("2026_Gaz_cousubs_national.zip")
    g = zread(p, [n for n in zipfile.ZipFile(p).namelist() if n.endswith(".txt")][0], sep="|", dtype=str)
    g.columns = g.columns.str.strip()
    rows = [{"name": m.group(1), "county": x.GEOID[:5], "lat": float(x.INTPTLAT), "lon": float(x.INTPTLONG)} for x in g[g.USPS == ST].itertuples() if (m := re.match(r"(.+) barrio$", x.NAME.strip()))]
    (WORK / "barrios.json").write_text(json.dumps(rows))
    print(f"  {len(rows)} barrios" + ("" if rows else ". CHECK: the Census file has none"))


def county_file():
    """Outlines for the map. The site's own package (us-atlas) where its counties match today's; else the Census file, simplified the same way."""
    out = SITE / "counties.json"
    subprocess.run(["node", str(HERE / "atlas_counties.mjs"), ST_FIPS, str(out)], check=True, env={**os.environ, "GT_ROOT": str(ROOT)})
    have = {f["id"] for f in json.loads(out.read_text())["features"]}
    c, row = counties()
    c = c[c.STATEFP == ST_FIPS]
    if have == set(c.GEOID):
        o, name = json.loads(out.read_text(encoding="utf-8")), dict(zip(c.GEOID, c.NAME))
        for f in o["features"]:                       # the same names as in zcta.json
            f["properties"]["name"] = name[f["id"]]
        out.write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"  {len(have)} county outlines from us-atlas")
        return
    print(f"  us-atlas has {len(have)} counties here and the Census file {len(c)} (only there: {sorted(set(c.GEOID) - have)}, only in us-atlas: {sorted(have - set(c.GEOID))}): the Census file is used")
    c = c.copy()
    c["geometry"] = c.simplify(300, preserve_topology=True).make_valid()
    c = one_side(c.to_crs(WGS84))
    polys = lambda g: shapely.MultiPolygon([q for q in (g.geoms if hasattr(g, "geoms") else [g]) if q.geom_type == "Polygon"] + [s for q in (g.geoms if hasattr(g, "geoms") else []) if q.geom_type == "MultiPolygon" for s in q.geoms])
    rnd = lambda x: [rnd(y) for y in x] if isinstance(x[0], (list, tuple)) else [round(x[0], 4), round(x[1], 4)]
    feats = []
    for x in c.itertuples():
        g = shapely.orient_polygons(polys(x.geometry), exterior_cw=True)
        feats.append({"type": "Feature", "id": x.GEOID, "properties": {"fips": x.GEOID, "name": x.NAME}, "geometry": {"type": "MultiPolygon", "coordinates": rnd(shapely.geometry.mapping(g)["coordinates"])}})
    out.write_text(json.dumps({"type": "FeatureCollection", "meta": {"sources": [{"name": "U.S. Census Bureau cartographic boundary file, 2024 counties (1:500,000), simplified", "url": row["page_url"], "pulled": row["date_pulled"]}],
                                                                      "note": "Simplified outlines for the map only. Not for legal boundary use."}, "features": feats}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main():
    zctas(); towns(); county_file()
    if ST == "PR":
        barrios()


if __name__ == "__main__":
    main()
