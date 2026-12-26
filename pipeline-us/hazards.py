"""Step D2: zcta-hazards.json - fine particles, FEMA hazard ratings and home age, per ZIP area.

Fine particles: CDC's estimates cover only the lower 48 states and DC. Home age: the Census survey file has no ZIP areas for the smaller island territories.
Where a source leaves the state out, the field is empty and the summary says so; nothing is filled in."""
import pandas as pd, geopandas as gpd
from by_people import home_part
from common import *

NRI_HAZ = {"heat_wave": "HWAV", "riverine_flooding": "IFLD", "coastal_flooding": "CFLD", "hurricane": "HRCN", "wildfire": "WFIR"}


def main():
    zc = home_part(gpd.read_file(WORK / "zcta_st.gpkg"), homes())
    zc["zarea"] = zc.area
    tr_p, tr_row = raw("cb_2024_us_tract_500k")
    pm_p, pm_row = raw_or_none(f"pm25_tract_annual_{ST}_")
    nri_p, nri_row = raw("NRI_Table_CensusTracts.zip")
    acs_p, acs_row = raw("acsdt5y2024-b25034")
    qa = {}

    tr = gpd.read_file(f"zip://{tr_p}", where=f"STATEFP = '{ST_FIPS}'").to_crs(ALBERS)[["GEOID", "geometry"]]
    if tr.empty:
        raise SystemExit(f"{ST}: the Census tract file has none in this state")
    qa["tracts"] = len(tr)
    ov = gpd.overlay(zc[["zcta", "zarea", "geometry"]], tr, how="intersection", keep_geom_type=True)
    ov["w"] = ov.area
    ov = ov[ov.w / ov.zarea >= 0.001]

    def by_tract(df, what):
        """The table keyed by today's tract numbers. Connecticut's tracts got new county digits in 2022 and kept their last six, so older tables are matched on those."""
        hit = tr.GEOID.isin(df.index).mean()
        if hit < 0.5 and len(df):
            tail = df.index.str[-6:]
            now = tr.GEOID[~tr.GEOID.str[-6:].duplicated(keep=False)]
            ok = ~tail.duplicated(keep=False)
            m = dict(zip(now.str[-6:], now))
            df = df[ok]
            df.index = [m.get(x, "") for x in tail[ok]]
            df = df[df.index != ""]
            print(f"  {what}: only {hit:.0%} of tract numbers matched, so tracts were matched on their last six digits: {tr.GEOID.isin(df.index).mean():.0%}")
        qa[f"{what}: share of tracts matched"] = round(float(tr.GEOID.isin(df.index).mean()), 3) if len(df) else 0
        return df

    def weighted(df, val):
        d = df.dropna(subset=[val])
        num, den = (d[val] * d.w).groupby(d.zcta).sum(), d.w.groupby(d.zcta).sum()
        return num / den

    pm_out, days, cov = {}, {}, {}
    if pm_p:
        pm = pd.read_csv(pm_p, dtype={"ctfips": str})
        pm["ctfips"] = pm.ctfips.str.zfill(11)
        pmw = by_tract(pm.pivot_table(index="ctfips", columns="year", values="pm25_mean"), "fine particles")
        o = ov.join(pmw, on="GEOID")
        pm_out = {y: weighted(o.rename(columns={y: "v"}), "v") for y in pmw.columns}
        cov = (o.dropna(subset=[pmw.columns[0]]).groupby("zcta").w.sum() / zc.set_index("zcta").zarea).to_dict()
        if "days_over_35" in pm:       # a count can't be averaged, so take the tract covering most of the ZIP area
            dys = by_tract(pm.pivot_table(index="ctfips", columns="year", values="days_over_35"), "fine particles")
            od = ov.join(dys, on="GEOID").dropna(subset=list(dys.columns)).sort_values("w").groupby("zcta").tail(1).set_index("zcta")
            days = {y: od[y].to_dict() for y in dys.columns}
    elif ALBERS == CONUS:
        print(f"  MISSING LAYER {ST} fine particles: CDC's file isn't on this machine")

    nri = zread(nri_p, "NRI_Table_CensusTracts.csv", dtype={"TRACTFIPS": str, "STATEFIPS": str}, low_memory=False,
                usecols=lambda c: c in {"TRACTFIPS", "STATEFIPS", "NRI_VER"} or any(c.startswith(h + "_RISK") for h in NRI_HAZ.values()))
    nri_ver = nri.NRI_VER.iloc[0]
    nri = nri[nri.STATEFIPS.str.zfill(2) == ST_FIPS]
    nri = by_tract(nri.assign(TRACTFIPS=nri.TRACTFIPS.str.zfill(11)).set_index("TRACTFIPS"), "FEMA ratings")
    if nri.empty:
        print(f"  NOT COVERED {ST}: FEMA's risk index has no tracts here")
    o2 = ov.join(nri, on="GEOID")
    haz = {}
    for k, h in NRI_HAZ.items():
        if f"{h}_RISKR" not in o2:
            continue
        s = weighted(o2.rename(columns={f"{h}_RISKS": "v"}), "v").to_dict()
        dom = o2.dropna(subset=[f"{h}_RISKR"]).sort_values("w").groupby("zcta").tail(1).set_index("zcta")[f"{h}_RISKR"].to_dict()
        haz[k] = (s, dom)
        qa[f"{k} ratings"] = pd.Series(dom, dtype=object).value_counts().to_dict()

    a = pd.read_csv(acs_p, sep="|", dtype=str)
    a = a[a.GEO_ID.str.startswith("860Z200US")]
    a["zcta"] = a.GEO_ID.str[-5:]
    a = a[a.zcta.isin(set(zc.zcta))].copy()
    e = {i: pd.to_numeric(a[f"B25034_E{i:03d}"], errors="coerce") for i in range(1, 12)}
    a["units"], a["pre1950"], a["pre1980"] = e[1], (e[10] + e[11]) / e[1], (e[7] + e[8] + e[9] + e[10] + e[11]) / e[1]
    a = a.set_index("zcta")[["units", "pre1950", "pre1980"]].to_dict("index")
    qa["ZIP areas with home age"] = sum(1 for v in a.values() if v["units"] > 0)
    if not a:
        print(f"  NOT COVERED {ST}: the Census survey file has no ZIP areas here, so home age is empty")

    out = {}
    for z in sorted(zc.zcta):
        rec = {"pm25": {str(y): r(pm_out[y].get(z), 2) for y in pm_out}, "pm25_days_over_35": {str(y): (int(days[y][z]) if z in days[y] else None) for y in days}, "pm25_coverage": r(cov.get(z), 2)}
        for k, (s, dom) in haz.items():
            rating = dom.get(z)
            rec[k] = {"score": r(s.get(z), 1), "raw_rating": None if rating is None or pd.isna(rating) else rating}
        x = a.get(z)
        rec["housing_age"] = {"units": int(x["units"]), "share_pre1950": r(x["pre1950"], 3), "share_pre1980": r(x["pre1980"], 3)} if x and x["units"] > 0 else None
        out[z] = rec

    m = meta(f"Air, heat, flood, hurricane, wildfire and housing age by {ST_NAME} ZCTA",
             [*([source_entry(pm_row, f"CDC Daily Census Tract-Level PM2.5 Concentrations 2021-2022 (annual means of daily predictions, {ST_NAME})")] if pm_p else []),
              source_entry(nri_row, f"FEMA National Risk Index census tract table ({nri_ver})"), source_entry(acs_row, "Census ACS 2020-2024 5-year summary file, table B25034 (year structure built)"),
              source_entry(tr_row, "Census 2024 cartographic boundary tracts (for tract-to-ZCTA weights)")],
             ["Tract values are converted to ZCTAs by AREA weighting (share of the ZCTA's area in each tract, equal-area). Not population-weighted, because no population-by-block file was used.",
              ("pm25: annual mean PM2.5 (ug/m3) of CDC/EPA downscaler daily estimates; EPA annual standard is 9.0 ug/m3 (since 2024). pm25_coverage = share of ZCTA area with tract data." if pm_p else f"pm25: none. CDC's estimates cover only the lower 48 states and DC, not {ST_NAME}." if ALBERS != CONUS else "pm25: not downloaded."),
              "pm25_days_over_35: days in the year when the estimate for the tract covering most of the ZIP area was above 35 ug/m3. Smoke and blowing dust are common causes, but the data doesn't say why.",
              f"NRI: FEMA National Risk Index {nri_ver}. FEMA retired the NRI web application; these data are frozen and will not be updated. score = area-weighted tract risk score (0-100, national percentile); rating = rating of the tract covering the most ZCTA area (FEMA ratings cannot be averaged).",
              "riverine_flooding = NRI 'Inland Flooding' (IFLD); coastal_flooding = NRI CFLD; hurricane = NRI HRCN; wildfire = NRI WFIR (FEMA's rating words as written).",
              "housing_age: share of housing units built before 1950 and before 1980 (ACS 5-year estimates, have margins of error; small ZCTAs are noisy). Homes built before 1978 may contain lead paint; before 1986 may have lead solder/pipes."],
             nri_version=nri_ver, weighting="area", count=len(out))
    write_json("zcta-hazards.json", {"meta": m, "zctas": out})
    (WORK / "hazards_qa.json").write_text(json.dumps(qa, indent=1, default=str))
    print("  hazards QA:", json.dumps(qa, default=str))


if __name__ == "__main__":
    main()
