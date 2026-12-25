"""Step A: state ZCTAs (zcta.json) and a light basemap (basemap.geojson).

Also writes data/work/zcta_st.gpkg (ZCTA polygons in EPSG:5070) for later steps.
"""
import pandas as pd, geopandas as gpd, shapely
from common import *

def main():
    gz_p, gz_row = raw("2026_Gaz_zcta_national")
    co_p, co_row = raw("cb_2024_us_county_500k")
    zc_p, zc_row = raw("cb_2020_us_zcta520_500k")
    pl_p, pl_row = raw("2026_gaz_place_35")
    pep_p, pep_row = raw("sub-est2025_35")

    counties = gpd.read_file(f"zip://{co_p}").to_crs(ALBERS)
    st_cty = counties[counties.STATEFP == ST_FIPS]
    zc = gpd.read_file(f"zip://{zc_p}").to_crs(ALBERS)
    # candidate ZCTAs touching the state, then overlay with ALL counties so border ZCTAs pick the true largest county
    zc = zc[zc.intersects(st_cty.union_all())][["GEOID20", "geometry"]].rename(columns={"GEOID20": "zcta"})
    ov = gpd.overlay(zc, counties[["GEOID", "NAME", "STATEFP", "geometry"]], how="intersection", keep_geom_type=True)
    ov["a"] = ov.area
    best = ov.sort_values("a").groupby("zcta").tail(1).set_index("zcta")
    keep = best[best.STATEFP == ST_FIPS].index
    dropped = sorted(set(zc.zcta) - set(keep))
    zc = zc[zc.zcta.isin(keep)].copy()
    zc.to_file(WORK / "zcta_st.gpkg")

    gz = zread(gz_p, gz_p.name.replace(".zip", ".txt"), sep="|", dtype={"GEOID": str})
    gz.columns = gz.columns.str.strip()
    gz = gz.set_index("GEOID")
    # The Census point can fall just outside the simplified outline; then a point inside the outline is used instead.
    ins = zc.to_crs(WGS84).set_index("zcta").geometry
    moved = []
    rows = []
    for z in sorted(zc.zcta):
        g = gz.loc[z] if z in gz.index else None
        b = best.loc[z]
        rows.append({"zcta": z,
                     "lat": r(g.INTPTLAT, 5) if g is not None else None,
                     "lon": r(g.INTPTLONG, 5) if g is not None else None,
                     "county_fips": b.GEOID, "county": b.NAME,
                     "land_sq_mi": r(g.ALAND_SQMI, 2) if g is not None else None})
        pt = shapely.Point(rows[-1]["lon"], rows[-1]["lat"]) if g is not None else None
        if pt is None or not ins[z].contains(pt):
            q = ins[z].representative_point()
            moved.append(z)
            rows[-1].update(lat=r(q.y, 5), lon=r(q.x, 5))
    print("  ZIP areas whose Census point is outside their outline, so a point inside is used:", moved)
    m = meta(f"{ST_NAME} ZIP code areas (ZCTAs)",
             [source_entry(gz_row, "Census 2026 Gazetteer, ZCTA national file"),
              source_entry(zc_row, "Census 2020 cartographic boundary ZCTAs (500k)"),
              source_entry(co_row, "Census 2024 cartographic boundary counties (500k)")],
             ["A ZCTA is the Census Bureau's area approximation of a USPS ZIP code; some ZIPs (PO boxes, single buildings) have no ZCTA.",
              f"Included: ZCTAs whose largest overlap (EPSG:5070 area) is with a {ST_NAME} county; county = that largest-overlap county.",
              "lat/lon is the Census internal point (INTPTLAT/INTPTLONG), not a centroid of homes; where that point falls outside the outline (" + (", ".join(moved) or "none") + "), a point inside it is used.",
              f"{len(dropped)} ZCTAs touch {ST_NAME} but lie mostly in another state and are excluded: {', '.join(dropped)}"],
             count=len(rows))
    write_json("zcta.json", {"meta": m, "zctas": rows})

    # basemap: simplified county outlines + 100 largest places (points)
    cty = st_cty[["GEOID", "NAME", "geometry"]].rename(columns={"GEOID": "fips", "NAME": "name"}).to_crs(WGS84)
    cty["geometry"] = cty.simplify(0.01, preserve_topology=True).make_valid()
    cty["kind"] = "county"
    pl = pd.read_csv(pl_p, sep="|", dtype={"GEOID": str}); pl.columns = pl.columns.str.strip()
    pep = pd.read_csv(pep_p, dtype=str, encoding="latin-1")
    pep = pep[(pep.SUMLEV == "162")]  # incorporated places
    pep["geoid"] = pep.STATE + pep.PLACE
    pep["pop"] = pep.POPESTIMATE2025.astype(int)
    pl = pl.merge(pep[["geoid", "pop"]], left_on="GEOID", right_on="geoid").nlargest(100, "pop")
    pts = gpd.GeoDataFrame({"name": pl.NAME.str.replace(r" (city|town|village|CDP)$", "", regex=True),
                            "population_2025": pl["pop"].values, "kind": "place"},
                           geometry=gpd.points_from_xy(pl.INTPTLONG, pl.INTPTLAT), crs=WGS84)
    bm = pd.concat([cty, pts], ignore_index=True)
    m = meta(f"{ST_NAME} basemap: county outlines and 100 largest places",
             [source_entry(co_row, "Census 2024 cartographic boundary counties (500k)"),
              source_entry(pl_row, f"Census 2026 Gazetteer, {ST_NAME} places (internal points)"),
              source_entry(pep_row, f"Census Vintage 2025 population estimates, {ST_NAME} places")],
             ["County outlines simplified to ~0.01 degree (~1 km); for display only.",
              "Places are incorporated places ranked by 2025 population estimate; points are Census internal points.",
              "No roads or other layers."],
             counties=len(cty), places=len(pts))
    write_json("basemap.geojson", geojson_fc(bm, m, precision=4))


if __name__ == "__main__":
    main()
