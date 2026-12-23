"""Step D1: facilities.json - TRI reporting facilities, Superfund NPL sites, OSM data centers."""
import re
import pandas as pd, geopandas as gpd
from common import *

LB_PER_G = 1 / 453.59237


def tag(other, key):
    m = re.search(rf'"{key}"=>"([^"]*)"', other or "")
    return m.group(1) if m else None


def main():
    tri_p, tri_row = raw("tri_basic_", source="la_epa_tri")
    npl_p, npl_row = raw(f"npl_sites_status_{ST}.geojson")
    sn_p, sn_row = raw(f"frs_interests_sems_npl_{ST}.geojson")
    osm_p, osm_row = raw("louisiana_data_centers_osm.geojson")

    t = pd.read_csv(tri_p, low_memory=False)
    t.columns = [c.split(". ", 1)[1] for c in t.columns]
    year = int(t.YEAR.max())
    t = t[t.YEAR == year]
    grams = t["UNIT OF MEASURE"].str.lower().str.startswith("gram")
    t["lb"] = t["ON-SITE RELEASE TOTAL"].fillna(0) * t["UNIT OF MEASURE"].map(lambda u: LB_PER_G if str(u).lower().startswith("gram") else 1)
    tri = []
    for fid, g in t.groupby("TRIFD"):
        f = g.iloc[0]
        chem = g.groupby("CHEMICAL").agg(lb=("lb", "sum"), carc=("CARCINOGEN", lambda s: (s == "YES").any())).sort_values("lb", ascending=False)
        tri.append({"id": fid, "name": f["FACILITY NAME"], "lat": r(f.LATITUDE, 5), "lon": r(f.LONGITUDE, 5),
                    "city": str(f.CITY).title(), "county": str(f.COUNTY).title(), "industry": f["INDUSTRY SECTOR"],
                    "year": year, "onsite_release_lb": r(chem.lb.sum(), 1),
                    "top_chemicals": [{"chemical": c, "lb": r(x.lb, 1), "carcinogen": bool(x.carc)} for c, x in chem.head(5).iterrows()],
                    "any_carcinogen_released": bool(chem[chem.lb > 0].carc.any())})

    npl = gpd.read_file(npl_p)
    sn = gpd.read_file(sn_p)
    by_epa = npl.set_index("Site_EPA_ID")
    sites = []
    for x in sn.itertuples():
        epa = by_epa.loc[x.PGM_SYS_ID] if x.PGM_SYS_ID in by_epa.index else None
        st = epa.Status if epa is not None else None
        m_ = re.search(r'href="([^"]+)"', (epa.Site_Progress_Profile or "") if epa is not None else "")
        url = m_.group(1) if m_ else x.FAC_URL
        sites.append({"name": x.PRIMARY_NAME, "lat": r(x.LATITUDE83, 5), "lon": r(x.LONGITUDE83, 5),
                      "city": (x.CITY_NAME or "").title(), "county": (x.COUNTY_NAME or "").title().replace(" County", "").replace(" Parish", ""),
                      "site_id": x.PGM_SYS_ID, "frs_registry_id": x.REGISTRY_ID, "npl_status": st,
                      "page_url": url})

    o = gpd.read_file(osm_p).to_crs(ALBERS)
    o["c"] = o.geometry.centroid.to_crs(WGS84)
    dcs = []
    for x in o.itertuples():
        ot = x.other_tags
        osm_id = (f"way/{x.osm_way_id}" if getattr(x, "osm_way_id", None) else f"relation/{x.osm_id}") if x.osm_layer == "multipolygons" else f"node/{x.osm_id}"
        flags = [k for k, cond in (("telecom=data_center", tag(ot, "telecom") == "data_center"),
                                   ("building=data_center", (getattr(x, "building", None) == "data_center") or tag(ot, "building") == "data_center")) if cond]
        dcs.append({"name": x.name, "lat": r(x.c.y, 5), "lon": r(x.c.x, 5), "operator": tag(ot, "operator"),
                    "osm_id": osm_id, "source_flag": flags})

    m = meta(f"{ST_NAME} facilities: toxic releases, Superfund sites, data centers",
             [source_entry(tri_row, f"EPA Toxics Release Inventory basic data file, {ST_NAME}, {year}"),
              source_entry(sn_row, f"EPA FRS interests: SEMS NPL (Superfund National Priorities List), {ST_NAME}"),
              source_entry(npl_row, f"EPA Superfund NPL sites with status information, {ST_NAME}"),
              source_entry(osm_row, f"OpenStreetMap via Geofabrik {ST_NAME} extract (data center features only)")],
             [f"TRI: newest reporting year {year}. Releases are self-reported by facilities above TRI thresholds; legal releases are included. Pounds are total on-site releases (air, water, land).",
              f"TRI dioxin-type chemicals are reported in grams; converted to pounds ({int(grams.sum())} rows).",
              "carcinogen = EPA TRI carcinogen flag (OSHA carcinogen list). any_carcinogen_released counts only chemicals with release > 0.",
              "Superfund: sites from FRS SEMS NPL interests; npl_status from EPA's NPL status layer (NPL Site, Deleted NPL Site = cleanup complete and removed, Proposed). page_url = EPA site progress profile, else the FRS facility page.",
              "Data centers: OpenStreetMap features tagged telecom=data_center or building=data_center. Coverage is incomplete and volunteer-mapped; location is the feature centroid.",
              "Data center data (c) OpenStreetMap contributors, available under the Open Database License (ODbL 1.0): https://www.openstreetmap.org/copyright"],
             attribution={"osm": "(c) OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright"},
             counts={"tri": len(tri), "superfund_npl": len(sites), "data_centers": len(dcs)})
    write_json("facilities.json", {"meta": m, "tri": tri, "superfund_npl": sites, "data_centers": dcs})


if __name__ == "__main__":
    main()
