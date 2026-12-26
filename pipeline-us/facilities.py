"""Step D1: facilities.json - factories that report toxic releases (EPA TRI), Superfund sites, data centers (OpenStreetMap).

A state's own lists (old mines, oil and gas wells) are added by that state's local work, not here."""
import collections, re
import pandas as pd, geopandas as gpd
from common import *

LB_PER_G = 1 / 453.59237


def main():
    tri_p, tri_row = raw("tri_basic_", source="us_epa_tri")
    npl_p, npl_row = raw("npl_sites_status_US.geojson")
    sn_p, sn_row = raw("frs_interests_sems_npl_US.geojson")
    osm_p, osm_row = raw_or_none("us_dc_osm.geojson")
    qa = {}

    t = pd.read_csv(tri_p, low_memory=False)
    t.columns = [c.split(". ", 1)[1] if ". " in c else c for c in t.columns]
    year = int(t.YEAR.max())
    t = t[(t.YEAR == year) & (t.ST == ST)]
    grams = t["UNIT OF MEASURE"].astype(str).str.lower().str.startswith("gram")
    t = t.assign(lb=t["ON-SITE RELEASE TOTAL"].fillna(0) * grams.map({True: LB_PER_G, False: 1}))
    tri, lost = [], []
    for fid, g in t.groupby("TRIFD"):
        f = g.iloc[0]
        chem = g.groupby("CHEMICAL").agg(lb=("lb", "sum"), carc=("CARCINOGEN", lambda s: (s == "YES").any())).sort_values("lb", ascending=False)
        if r(f.LATITUDE) is None or r(f.LONGITUDE) is None:
            lost.append(f"{f['FACILITY NAME']}, {f.CITY}")
            continue
        tri.append({"id": fid, "name": f["FACILITY NAME"], "lat": r(f.LATITUDE, 5), "lon": r(f.LONGITUDE, 5), "city": str(f.CITY).title(), "county": str(f.COUNTY).title(), "industry": f["INDUSTRY SECTOR"],
                    "year": year, "onsite_release_lb": r(chem.lb.sum(), 1),
                    "top_chemicals": [{"chemical": c, "lb": r(x.lb, 1), "carcinogen": bool(x.carc)} for c, x in chem.head(5).iterrows()],
                    "any_carcinogen_released": bool(chem[chem.lb > 0].carc.any())})
    qa["tri"], qa["tri_without_location"] = len(tri), lost

    npl, sn = gpd.read_file(npl_p), gpd.read_file(sn_p)
    by_epa = npl.drop_duplicates("Site_EPA_ID").set_index("Site_EPA_ID")
    sites, no_place = [], []
    for x in sn[sn.STATE_CODE == ST].itertuples():
        epa = by_epa.loc[x.PGM_SYS_ID] if x.PGM_SYS_ID in by_epa.index else None
        m_ = re.search(r'href="([^"]+)"', (epa.Site_Progress_Profile or "") if epa is not None and isinstance(epa.Site_Progress_Profile, str) else "")
        s = {"name": x.PRIMARY_NAME, "lat": r(x.LATITUDE83, 5), "lon": r(x.LONGITUDE83, 5), "city": (x.CITY_NAME if isinstance(x.CITY_NAME, str) else "").title(),
             "site_id": x.PGM_SYS_ID, "frs_registry_id": x.REGISTRY_ID, "npl_status": epa.Status if epa is not None else None, "page_url": m_.group(1) if m_ else x.FAC_URL}
        (sites if s["lat"] is not None and s["lon"] is not None else no_place).append(s)
    # sites on EPA's Superfund list that its location file leaves out, so a reader isn't told there are none
    have = {s["site_id"] for s in sites}
    mine = npl[npl.State.astype(str).str.lower().isin({ST_NAME.lower(), ST_NAME.lower().replace("u.s. ", "")})]
    for x in mine.itertuples():
        if x.Site_EPA_ID not in have and x.geometry is not None and not x.geometry.is_empty:
            m_ = re.search(r'href="([^"]+)"', x.Site_Progress_Profile if isinstance(x.Site_Progress_Profile, str) else "")
            q = x.geometry.representative_point()
            if m_:
                sites.append({"name": getattr(x, "Site_Name", None) or x.Site_EPA_ID, "lat": r(q.y, 5), "lon": r(q.x, 5), "city": str(getattr(x, "City", "") or "").title(), "site_id": x.Site_EPA_ID, "frs_registry_id": None, "npl_status": x.Status, "page_url": m_.group(1)})
                have.add(x.Site_EPA_ID)
    qa["superfund"], qa["superfund_without_location"] = len(sites), [s["name"] for s in no_place if s["site_id"] not in have]
    qa["superfund_only_on_status_list"] = len(sites) - int((sn.STATE_CODE == ST).sum()) + len(no_place)

    dcs = []
    if osm_p:
        o = gpd.read_file(osm_p).to_crs(ALBERS) if ALBERS == CONUS else near_state(gpd.read_file(osm_p), (-180, 51, 180, 72) if ST == "AK" else gpd.GeoSeries([state_shape()], crs=ALBERS).to_crs(WGS84).total_bounds, 0.2).to_crs(ALBERS)
        o["c"] = o.geometry.map(lambda g: g.centroid)
        o = o.set_geometry("c", crs=ALBERS)
        o = o[o.within(state_shape())]
        for x, c in zip(o.itertuples(), o.geometry.to_crs(WGS84)):
            tags = x.tags if isinstance(x.tags, dict) else json.loads(x.tags)      # the reader may already have unpacked it
            dcs.append({"name": tags.get("name"), "lat": r(c.y, 5), "lon": r(c.x, 5), "operator": tags.get("operator"), "osm_id": f"{x.osm_type}/{x.osm_id}",
                        "source_flag": [f"{k}=data_center" for k in ("telecom", "building") if tags.get(k) == "data_center"]})
        dcs.sort(key=lambda x: x["osm_id"])
    else:
        print(f"  MISSING LAYER {ST} data centers: OpenStreetMap's answer isn't on this machine")
    qa["data_centers"] = len(dcs)

    m = meta(f"{ST_NAME} facilities: toxic releases, Superfund sites, data centers",
             [source_entry(tri_row, f"EPA Toxics Release Inventory basic data file, {year}, {ST_NAME} rows"),
              source_entry(sn_row, f"EPA FRS interests: SEMS NPL (Superfund National Priorities List), {ST_NAME} rows"),
              source_entry(npl_row, f"EPA Superfund NPL sites with status information, {ST_NAME} rows"),
              *([source_entry(osm_row, "OpenStreetMap (data center features only), through the Overpass API")] if osm_p else [])],
             [f"TRI: newest reporting year {year}. Releases are self-reported by facilities above TRI thresholds; legal releases are included. Pounds are total on-site releases (air, water, land).",
              f"TRI dioxin-type chemicals are reported in grams; converted to pounds ({int(grams.sum())} rows).",
              "carcinogen = EPA TRI carcinogen flag (OSHA carcinogen list). any_carcinogen_released counts only chemicals with release > 0.",
              "Superfund: sites from FRS SEMS NPL interests, and any on EPA's NPL status layer that the first file leaves out; npl_status from the status layer (NPL Site, Deleted NPL Site = cleanup complete and removed, Proposed). page_url = EPA site progress profile, else the FRS facility page.",
              "TRI does not include oil and gas wells or most oil and gas sites, farms, or places too small to report.",
              *([f"{len(lost)} TRI facilities and {len(qa['superfund_without_location'])} Superfund sites have no location in EPA's files and are left out."] if lost or qa["superfund_without_location"] else []),
              "Data centers: OpenStreetMap features tagged telecom=data_center or building=data_center. Coverage is incomplete and volunteer-mapped; location is the feature centroid.",
              "Data center data (c) OpenStreetMap contributors, available under the Open Database License (ODbL 1.0): https://www.openstreetmap.org/copyright"],
             attribution={"osm": "(c) OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright"}, counts={"tri": len(tri), "superfund_npl": len(sites), "data_centers": len(dcs)})
    write_json("facilities.json", {"meta": m, "tri": tri, "superfund_npl": sites, "data_centers": dcs})
    (WORK / "facilities_qa.json").write_text(json.dumps(qa, indent=1, ensure_ascii=False))
    print("  facilities QA:", json.dumps({k: (v if not isinstance(v, list) else len(v)) for k, v in qa.items()}))


if __name__ == "__main__":
    main()
