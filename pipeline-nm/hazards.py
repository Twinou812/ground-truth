"""Step D2: zcta-hazards.json - PM2.5, days over the daily PM2.5 level, FEMA NRI heat/flood/wildfire, housing age, per ZCTA."""
import zipfile
import pandas as pd, geopandas as gpd
from common import *

NRI_HAZ = {"heat_wave": "HWAV", "riverine_flooding": "IFLD", "wildfire": "WFIR"}   # no coast, no hurricanes
RATING_ORDER = ["Very Low", "Relatively Low", "Relatively Moderate", "Relatively High", "Very High"]


def main():
    zc = gpd.read_file(WORK / "zcta_st.gpkg")
    zc["zarea"] = zc.area
    tr_p, tr_row = raw(f"cb_2024_{ST_FIPS}_tract_500k")
    pm_p, pm_row = raw(f"pm25_tract_annual_{ST}")
    nri_p, nri_row = raw("NRI_Table_CensusTracts.zip")
    acs_p, acs_row = raw("acsdt5y2024-b25034")

    tr = gpd.read_file(f"zip://{tr_p}").to_crs(ALBERS)[["GEOID", "geometry"]]
    ov = gpd.overlay(zc[["zcta", "zarea", "geometry"]], tr, how="intersection", keep_geom_type=True)
    ov["w"] = ov.area
    ov = ov[ov.w / ov.zarea >= 0.001]

    def weighted(df, val):
        d = df.dropna(subset=[val])
        g = d.groupby("zcta")
        return (g.apply(lambda x: (x[val] * x.w).sum() / x.w.sum(), include_groups=False), g.w.sum())

    # PM2.5
    pm = pd.read_csv(pm_p, dtype={"ctfips": str})
    pmw = pm.pivot_table(index="ctfips", columns="year", values="pm25_mean")
    o = ov.join(pmw, on="GEOID")
    pm_out = {y: weighted(o.rename(columns={y: "v"}), "v")[0] for y in pmw.columns}
    pm_cov = o.dropna(subset=[pmw.columns[0]]).groupby("zcta").w.sum() / zc.set_index("zcta").zarea

    # days above 35 ug/m3 (the federal 24-hour level): a count can't be averaged, so take the tract covering most of the ZIP area
    dys = pm.pivot_table(index="ctfips", columns="year", values="days_over_35")
    od = ov.join(dys, on="GEOID").dropna(subset=list(dys.columns)).sort_values("w").groupby("zcta").tail(1).set_index("zcta")

    # NRI tracts
    nri = zread(nri_p, "NRI_Table_CensusTracts.csv", dtype={"TRACTFIPS": str, "STATEFIPS": str}, low_memory=False,
                usecols=lambda c: c in {"TRACTFIPS", "STATEFIPS", "NRI_VER"} or any(c.startswith(h + "_RISK") for h in NRI_HAZ.values()))
    nri = nri[nri.STATEFIPS.str.zfill(2) == ST_FIPS].set_index("TRACTFIPS")
    nri_ver = nri.NRI_VER.iloc[0]
    o2 = ov.join(nri, on="GEOID")
    o2["share"] = o2.w / o2.zarea
    haz = {}
    for k, h in NRI_HAZ.items():
        s, _ = weighted(o2.rename(columns={f"{h}_RISKS": "v"}), "v")
        dom = o2.dropna(subset=[f"{h}_RISKR"]).sort_values("w").groupby("zcta").tail(1).set_index("zcta")[f"{h}_RISKR"]
        haz[k] = (s, dom)

    # housing age: ACS 2020-2024 5-year B25034 by ZCTA (no-key bulk summary file)
    a = pd.read_csv(acs_p, sep="|", dtype=str)
    a = a[a.GEO_ID.str.startswith("860Z200US")]
    a["zcta"] = a.GEO_ID.str[-5:]
    e = {i: pd.to_numeric(a[f"B25034_E{i:03d}"], errors="coerce") for i in range(1, 12)}
    a["units"] = e[1]
    a["pre1950"] = (e[10] + e[11]) / e[1]
    a["pre1980"] = (e[7] + e[8] + e[9] + e[10] + e[11]) / e[1]
    a = a.set_index("zcta")

    out = {}
    for z in sorted(zc.zcta):
        rec = {"pm25": {str(y): r(pm_out[y].get(z), 2) for y in pm_out},
               "pm25_days_over_35": {str(y): (int(od.at[z, y]) if z in od.index else None) for y in dys.columns},
               "pm25_coverage": r(pm_cov.get(z), 2)}
        for k, (s, dom) in haz.items():
            rating = dom.get(z)
            rec[k] = {"score": r(s.get(z), 1), "rating": None if rating in (None, "Insufficient Data", "Not Applicable") or pd.isna(rating) else rating,
                      "raw_rating": None if rating is None or pd.isna(rating) else rating}
        if z in a.index and a.loc[z, "units"] > 0:
            x = a.loc[z]
            rec["housing_age"] = {"units": int(x.units), "share_pre1950": r(x.pre1950, 3), "share_pre1980": r(x.pre1980, 3)}
        else:
            rec["housing_age"] = None
        out[z] = rec

    m = meta(f"Air, heat, flood, wildfire and housing age by {ST_NAME} ZCTA",
             [source_entry(pm_row, f"CDC Daily Census Tract-Level PM2.5 Concentrations 2021-2022 (annual means of daily predictions, {ST_NAME})"),
              source_entry(nri_row, f"FEMA National Risk Index census tract table ({nri_ver})"),
              source_entry(acs_row, "Census ACS 2020-2024 5-year summary file, table B25034 (year structure built)"),
              source_entry(tr_row, f"Census 2024 cartographic boundary tracts, {ST_NAME} (for tract-to-ZCTA weights)")],
             ["Tract values are converted to ZCTAs by AREA weighting (share of the ZCTA's area in each tract, EPSG:5070). Not population-weighted, because no population-by-block file was used.",
              "pm25: annual mean PM2.5 (ug/m3) of CDC/EPA downscaler daily estimates; EPA annual standard is 9.0 ug/m3 (since 2024). pm25_coverage = share of ZCTA area with tract data.",
              f"NRI: FEMA National Risk Index {nri_ver}. FEMA retired the NRI web application; these data are frozen and will not be updated. score = area-weighted tract risk score (0-100, national percentile); rating = rating of the tract covering the most ZCTA area (FEMA ratings cannot be averaged).",
              "pm25_days_over_35: days in the year when the estimate for the tract covering most of the ZIP area was above 35 ug/m3. Smoke and blowing dust are common causes, but the data doesn't say why.",
              "riverine_flooding = NRI 'Inland Flooding' (IFLD); wildfire = NRI WFIR (FEMA's rating words as written); rating null where FEMA gives Insufficient Data / Not Applicable (raw_rating keeps FEMA's text).",
              "housing_age: share of housing units built before 1950 and before 1980 (ACS 5-year estimates, have margins of error; small ZCTAs are noisy). Homes built before 1978 may contain lead paint; before 1986 may have lead solder/pipes."],
             nri_version=nri_ver, weighting="area", count=len(out))
    write_json("zcta-hazards.json", {"meta": m, "zctas": out})


if __name__ == "__main__":
    main()
