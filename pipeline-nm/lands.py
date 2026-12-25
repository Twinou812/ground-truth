"""Tribal land and Navajo Nation chapters: which ZIP areas they cover, and outlines for a map pin.

Outputs site/lands.json (names per ZIP area) and site/lands-shapes.json (TopoJSON, objects "land" and "chapter"),
and data/work/NM/community_links.json: water systems EPA's service map leaves out -> the ZIP areas of the
communities EPA's record names (tribal_places.csv).
"""
import csv, json, zipfile
from pathlib import Path
import pandas as pd, geopandas as gpd
from common import *

HERE = Path(__file__).resolve().parent
NAVAJO = "2430"
# Census name (start of it) -> the name in the New Mexico Indian Affairs Department's tribal directory
SHOWN = [("Acoma", "Pueblo of Acoma"), ("Cochiti", "Pueblo of Cochiti"), ("Fort Sill", "Fort Sill Chiricahua Warm Springs Apache Tribe"), ("Isleta", "Pueblo of Isleta"),
         ("Jemez", "Pueblo of Jemez"), ("Jicarilla", "Jicarilla Apache Nation"), ("Laguna", "Pueblo of Laguna"), ("Mescalero", "Mescalero Apache Tribe"),
         ("Nambe", "Pueblo of Nambe"), ("Nambé", "Pueblo of Nambe"), ("Navajo", "Navajo Nation"), ("Ohkay", "Ohkay Owingeh"), ("Picuris", "Pueblo of Picuris"),
         ("Pojoaque", "Pueblo of Pojoaque"), ("Pueblo of Pojoaque", "Pueblo of Pojoaque"), ("San Felipe", "Pueblo of San Felipe"), ("San Ildefonso", "Pueblo de San Ildefonso"),
         ("Sandia", "Pueblo of Sandia"), ("Santa Ana", "Santa Ana Pueblo"), ("Santa Clara", "Santa Clara Pueblo"), ("Santo Domingo", "Santo Domingo Pueblo"),
         ("Kewa", "Santo Domingo Pueblo"), ("Taos", "Pueblo of Taos"), ("Tesuque", "Pueblo of Tesuque"), ("Ute Mountain", "Ute Mountain Ute Tribe"),
         ("Zia", "Zia Pueblo"), ("Zuni", "Pueblo of Zuni")]


def shown(name):
    for a, b in SHOWN:
        if name.startswith(a):
            return b
    return None


def main():
    site = OUT / "site"
    site.mkdir(parents=True, exist_ok=True)
    zc = gpd.read_file(WORK / "zcta_st.gpkg")[["zcta", "geometry"]]
    zc["zarea"] = zc.area
    co_p, _ = raw("cb_2024_us_county_500k")
    cty = gpd.read_file(f"zip://{co_p}")
    st = cty[cty.STATEFP == ST_FIPS].to_crs(ALBERS).union_all()
    la_p, la_row = raw("us_aiannh_500k", source="nm_census_geo")
    ch_p, ch_row = raw("us_aitsn_500k", source="nm_census_geo")
    qa = {}

    land = gpd.read_file(f"zip://{la_p}").to_crs(ALBERS)
    land["geometry"] = land.make_valid().intersection(st)
    land = land[land.area > 2e5].copy()              # 0.2 km2: drops slivers from the two files' outlines
    land["shown"] = land.NAME.map(shown)
    qa["census_names_without_a_shown_name"] = sorted(land[land.shown.isna()].NAME)
    land["shown"] = land.shown.fillna(land.NAME)
    qa["lands"] = land.groupby("shown").NAME.apply(lambda s: sorted(set(s))).to_dict()
    land = land.dissolve("shown").reset_index()[["shown", "geometry"]]

    ch = gpd.read_file(f"zip://{ch_p}").to_crs(ALBERS)
    ch["cid"] = ch.GEOID.str[-7:]
    ch = ch[ch.cid.str.startswith(NAVAJO)][["cid", "NAME", "geometry"]].copy()
    ch["geometry"] = ch.make_valid()
    ch = ch.dissolve("cid", aggfunc="first").reset_index()   # reservation and trust parts of one chapter together
    ch["area"] = ch.area
    chn = ch[ch.intersection(st).area > 2e5].copy()
    qa["chapters_touching_state"] = len(chn)

    land[["shown", "geometry"]].to_file(WORK / "tribal_land.gpkg")    # water.py checks tribal systems' maps against it

    # land and chapters per ZIP area
    ov = gpd.overlay(zc, land, how="intersection", keep_geom_type=True)
    ov["share"] = ov.area / ov.zarea
    oc = gpd.overlay(zc, chn, how="intersection", keep_geom_type=True)
    oc["zshare"], oc["cshare"] = oc.area / oc.zarea, oc.area / oc["area"]
    rows = []
    for z in sorted(set(zc.zcta)):
        ls = [{"name": x.shown, "share": r(x.share, 2)} for x in ov[(ov.zcta == z) & (ov.share >= 0.01)].sort_values("share", ascending=False).itertuples()]
        if ls:
            rows.append({"zcta": z, "lands": ls})
    src = [source_entry(la_row, "Census cartographic boundary file: American Indian areas (reservations and off-reservation trust land)"),
           source_entry(ch_row, "Census cartographic boundary file: tribal subdivisions (Navajo Nation chapters)")]
    sm = lambda notes: {"sources": [{"name": s["name"], "url": s["page_url"], "pulled": s["date_pulled"]} for s in src], "built": BUILT, "notes": notes}
    note = ("Names follow the New Mexico Indian Affairs Department's tribal directory. Outlines are the Census Bureau's, for statistics and maps, not legal boundaries. "
            "Shares are of the ZIP area's land and water; lands under 1% are left out.")
    (site / "lands.json").write_text(json.dumps({"meta": sm(note), "rows": rows}, ensure_ascii=False, separators=(",", ":"), allow_nan=False))

    from export_site import topo
    L = land.rename(columns={"shown": "name"}).to_crs(WGS84)
    K = chn[["cid", "NAME", "geometry"]].copy()
    K["geometry"] = K.intersection(st)
    K = K[~K.geometry.is_empty].rename(columns={"NAME": "name"}).to_crs(WGS84)
    polys = lambda g: g.set_geometry(g.geometry.make_valid().buffer(0))
    import shapely
    def shape(g, obj):
        g = polys(g)
        g["geometry"] = shapely.orient_polygons(g.geometry.values, exterior_cw=True)
        return topo(g, obj, 0.002, {})
    a, b = shape(L, "land"), shape(K[["cid", "name", "geometry"]], "chapter")
    out = {"meta": sm(note + " Simplified to about 200 m, for finding which land or chapter a map pin falls in."), "land": a, "chapter": b}
    (site / "lands-shapes.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":"), allow_nan=False))

    # systems without a service area -> ZIP areas of their communities
    with open(HERE / "tribal_places.csv", encoding="utf-8") as f:
        places = list(csv.DictReader(f))
    gn = None
    try:
        gp, _ = raw("DomesticNames_NM_Text", source="nm_usgs_gnis")
        with zipfile.ZipFile(gp) as zf:
            nm = [n for n in zf.namelist() if n.lower().endswith(".txt") and "nm" in n.lower()][0]
            gn = pd.read_csv(zf.open(nm), sep="|", dtype=str, encoding="utf-8-sig")
        gn.columns = gn.columns.str.lower()
    except Exception as e:  # noqa: BLE001
        qa["gnis"] = f"not available: {e}"
    links, unplaced, points, by_land = {}, [], {}, {}
    for p in places:
        k, zs = p["kind"], set()
        if k == "chapter":
            hit = oc[oc.cid == p["census_id"]]
            if hit.empty:
                unplaced.append([p["pwsid"], p["name"], "chapter not in the Census file"]); continue
            # a ZIP area counts when it holds a real part of the chapter, or the chapter a real part of it
            zs = set(hit[(hit.cshare >= 0.10) | (hit.zshare >= 0.10)].zcta) or {hit.sort_values("cshare").zcta.iloc[-1]}
        elif k == "land":
            hit = ov[ov.shown.str.contains(p["name"].split()[0])]
            # ZIP areas where at least a twentieth is this land, and always the one that holds most of it (a small pueblo can sit in a big ZIP area)
            zs = set(hit[hit.share >= 0.05].zcta) | set(hit.assign(a=hit.area).sort_values("a").zcta.tail(1))
            by_land[p["pwsid"]] = sorted(zs)
        elif k in ("place_name", "landmark") and gn is not None:
            cls = ["Populated Place"] if k == "place_name" else ["Summit", "Pillar"]
            g = gn[(gn.feature_name.str.lower() == p["name"].lower()) & gn.feature_class.isin(cls) & gn.county_name.isin(["McKinley", "San Juan"])]
            if len(g) == 1:
                pt = gpd.GeoSeries(gpd.points_from_xy([float(g.prim_long_dec.iloc[0])], [float(g.prim_lat_dec.iloc[0])]), crs="EPSG:4269").to_crs(ALBERS).iloc[0]
                zs = set(zc[zc.contains(pt)].zcta)
                points[p["pwsid"]] = [g.county_name.iloc[0], g.prim_lat_dec.iloc[0], g.prim_long_dec.iloc[0]]
            else:
                unplaced.append([p["pwsid"], p["name"], f"{len(g)} matching place names"]); continue
        if not zs:
            unplaced.append([p["pwsid"], p["name"], p["basis"]]); continue
        e = links.setdefault(p["pwsid"], {"zctas": set(), "places": [], "chapters": []})
        e["zctas"] |= zs
        if k != "land":
            e["places"].append(p["name"])
        if k == "chapter":
            e["chapters"].append(p["census_id"])
    qa["placed_by_community"] = len(links); qa["not_placed"] = unplaced; qa["place_name_points"] = points; qa["placed_by_land"] = by_land
    (WORK / "community_links.json").write_text(json.dumps({k: {**v, "zctas": sorted(v["zctas"])} for k, v in links.items()}, ensure_ascii=False))
    (WORK / "lands_qa.json").write_text(json.dumps(qa, indent=1, ensure_ascii=False))
    print("  lands QA:", json.dumps(qa, ensure_ascii=False)[:3000])


if __name__ == "__main__":
    main()
