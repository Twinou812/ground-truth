"""Step C: groundwater quality from the Water Quality Portal on a 10 km square grid, plus the USGS arsenic model on the same grid (lower 48 only).

Outputs wells-grid.json, arsenic-model-grid.json and data/work/US/<state>/wells_qa.json (problems found).
No individual well locations are written; only cells with 3+ sampled wells.
"""
import numpy as np, pandas as pd, geopandas as gpd
from common import *

CELL = 10_000  # metres
NO3_TO_N = 14.0067 / 62.0049   # 0.2259: mg/L nitrate-as-NO3 -> mg/L as N
S_TO_SO4 = 96.06 / 32.06        # 2.996: mg/L sulfate-as-S -> as SO4
# parameter code -> (analyte, multiplier to target unit, priority; lower wins when one sample has several)
CODES = {"01000": ("arsenic", 1, 0), "01002": ("arsenic", 1, 1),
         "00950": ("fluoride", 1, 0), "00951": ("fluoride", 1, 1),
         "00618": ("nitrate", 1, 0), "00620": ("nitrate", 1, 1), "71851": ("nitrate", NO3_TO_N, 2),
         "71850": ("nitrate", NO3_TO_N, 3), "71852": ("nitrate", NO3_TO_N, 4),
         "00631": ("nitrate", 1, 5), "00630": ("nitrate", 1, 6),
         "00946": ("sulfate", 1, 0), "00945": ("sulfate", 1, 1), "00154": ("sulfate", S_TO_SO4, 2)}
UNITS = {"arsenic": "ug/L", "fluoride": "mg/L", "nitrate": "mg/L as N", "sulfate": "mg/L", "uranium": "ug/L"}
YARD = {"arsenic": [10], "fluoride": [4, 2], "nitrate": [10], "sulfate": [250, 500], "uranium": [30]}
YARD_NOTE = {"arsenic 10": "EPA limit (MCL) for public water", "fluoride 4": "EPA limit (MCL)",
             "fluoride 2": "EPA secondary (cosmetic) standard", "nitrate 10": "EPA limit (MCL), as N",
             "uranium 30": "EPA limit (MCL) for public water",
             "sulfate 250": "EPA secondary (taste) standard", "sulfate 500": "level EPA advises can cause laxative effects"}


def cell_id(x, y):
    return f"{int(np.floor(x / CELL))}_{int(np.floor(y / CELL))}"


def cell_center(cid):
    i, j = map(int, cid.split("_"))
    return (i + 0.5) * CELL, (j + 0.5) * CELL


# Water Quality Portal rows without a USGS parameter code (state agency results): (characteristic, unit in lower case) -> code above
NOCODE = {("Arsenic", "ug/l"): "01002", ("Arsenic", "ppb"): "01002", ("Arsenic", "mg/l"): "X_AS_MG", ("Arsenic", "ppm"): "X_AS_MG",
          ("Nitrate + Nitrite", "ppm"): "00630", ("Nitrate + Nitrite", "mg/l"): "00630", ("Nitrate + Nitrite", "mg/l as n"): "00630",
          ("Inorganic nitrogen (nitrate and nitrite)", "mg/l"): "00630", ("Inorganic nitrogen (nitrate and nitrite)", "ppm"): "00630", ("Inorganic nitrogen (nitrate and nitrite)", "mg/l as n"): "00630",
          ("Sulfate", "ppm"): "00945", ("Sulfate", "mg/l"): "00945", ("Sulfate", "ug/l"): "91005", ("Fluoride", "mg/l"): "00951", ("Fluoride", "ppm"): "00951", ("Fluoride", "ug/l"): "X_F_UG"}
CODES.update({"91003": ("nitrate", 0.001, 7),   # nitrate as N, ug/L
              "91005": ("sulfate", 0.001, 3),   # sulfate, ug/L
              "X_NN_NO3": ("nitrate", NO3_TO_N, 8),   # nitrate + nitrite the Portal says is counted as NO3
              "X_F_UG": ("fluoride", 0.001, 2),
              "X_AS_MG": ("arsenic", 1000, 2),   # arsenic reported in mg/L
              "X_U_UG": ("uranium", 1, 0), "X_U_MG": ("uranium", 1000, 1)})   # uranium by weight; results in pCi/L measure radioactivity and are left out
ND = {"Not Detected", "*Non-detect"}


def main():
    zr, zrow = raw_or_none(f"wqp_results_{ST}_wells.zip")
    parts = [zr] if zr else [p for p in (raw_or_none(f"wqp_results_{ST}_part{i}.zip")[0] for i in range(7)) if p]
    zs, srow = raw_or_none(f"wqp_stations_{ST}_wells.zip")
    if not parts or not zs:
        print(f"  MISSING LAYER {ST} wells: no Water Quality Portal files on this machine")
        write_json("wells-grid.json", {"meta": meta(f"Groundwater quality from {ST_NAME} wells: not downloaded", [], ["No well tests were downloaded."], cells=0), "cells": []})
        (WORK / "wells_qa.json").write_text(json.dumps({"missing": True}))
        return arsenic_model()
    zrow = zrow or raw(f"wqp_results_{ST}_part")[1]
    qa = {"result_files": len(parts)}
    rz = lambda p, **k: pd.read_csv(zipfile.ZipFile(p).open(zipfile.ZipFile(p).namelist()[0]), dtype=str, low_memory=False, **k)

    st = rz(zs).drop_duplicates("MonitoringLocationIdentifier")
    st["lat"] = pd.to_numeric(st.LatitudeMeasure, errors="coerce"); st["lon"] = pd.to_numeric(st.LongitudeMeasure, errors="coerce")
    qa["station_datums"] = st.HorizontalCoordinateReferenceSystemDatumName.value_counts(dropna=False).to_dict()
    st["Aquifer"] = st.FormationTypeText.fillna(st.AquiferName)
    g = gpd.GeoDataFrame(st, geometry=gpd.points_from_xy(st.lon, st.lat), crs="EPSG:4269").to_crs(ALBERS)
    stshape = state_shape()
    inside = g.within(stshape.buffer(1000))  # 1 km tolerance for border wells
    qa["wells_missing_coords"] = int(st.lat.isna().sum())
    qa["wells_outside_state"] = int((~inside & st.lat.notna()).sum())
    g = g[inside]
    g["cell"] = [cell_id(p.x, p.y) for p in g.geometry]
    wmap = g.set_index("MonitoringLocationIdentifier")[["cell", "Aquifer"]]

    use = {"OrganizationIdentifier", "ActivityTypeCode", "ResultIdentifier", "ResultMeasure/MeasureUnitCode", "DetectionQuantitationLimitMeasure/MeasureUnitCode", "CharacteristicName", "ActivityMediaName",
           "USGSPCode", "MethodSpeciationName", "ResultDetectionConditionText", "ResultMeasureValue", "DetectionQuantitationLimitMeasure/MeasureValue", "ActivityStartDate", "MonitoringLocationIdentifier"}
    wq = pd.concat([rz(p, usecols=lambda c: c in use) for p in parts], ignore_index=True)
    qa["results_raw"] = len(wq)
    qa["results_by_org"] = wq.OrganizationIdentifier.value_counts().to_dict()
    qc = wq.ActivityTypeCode.str.startswith("Quality Control", na=False)
    qa["quality_control_rows_dropped"] = int(qc.sum())
    wq = wq[~qc]
    qa["exact_duplicate_rows_dropped"] = int(wq.ResultIdentifier.duplicated().sum())
    wq = wq.drop_duplicates("ResultIdentifier")
    unit = wq["ResultMeasure/MeasureUnitCode"].fillna(wq["DetectionQuantitationLimitMeasure/MeasureUnitCode"]).str.strip()
    low = unit.str.lower()
    isu = wq.CharacteristicName.eq("Uranium")
    media = wq.ActivityMediaName.fillna("Water").str.startswith("Water")   # not sediment or rock
    qa["non_water_rows_dropped"] = int((~media).sum())
    wq["ParameterCode"] = wq.USGSPCode.fillna(pd.Series([NOCODE.get((c, u)) for c, u in zip(wq.CharacteristicName, low)], index=wq.index))
    qa["uranium_units"] = low[isu].value_counts(dropna=False).to_dict()
    # nitrate with no USGS code: the Portal's speciation column says whether it is counted as N or as NO3; without it, left out
    spec = wq.get("MethodSpeciationName", pd.Series(index=wq.index, dtype=str)).fillna("").str.lower().str.strip()
    isn = wq.CharacteristicName.eq("Nitrate") & wq.USGSPCode.isna()
    asn = (spec.isin(["as n"]) & low.isin(["mg/l", "ppm"])) | low.eq("mg/l as n")
    asno3 = (spec.isin(["as no3"]) & low.isin(["mg/l", "ppm"])) | low.eq("mg/l as no3")
    wq.loc[isn & asn, "ParameterCode"] = "00620"
    wq.loc[isn & asno3, "ParameterCode"] = "71850"
    qa["nitrate_without_code"] = {"as N": int((isn & asn).sum()), "as NO3": int((isn & asno3).sum()), "left out": int((isn & ~asn & ~asno3).sum())}
    wq.loc[wq.CharacteristicName.isin(["Nitrate + Nitrite", "Inorganic nitrogen (nitrate and nitrite)"]) & wq.USGSPCode.isna() & (spec.eq("as no3") | low.eq("mg/l as no3")) & low.isin(["mg/l", "ppm", "mg/l as no3"]), "ParameterCode"] = "X_NN_NO3"
    # USGS codes for uranium by weight differ by method, so uranium goes by its unit
    wq.loc[isu, "ParameterCode"] = low[isu].map(lambda u: {"ug/l": "X_U_UG", "ppb": "X_U_UG", "mg/l": "X_U_MG", "ppm": "X_U_MG"}.get(u) if isinstance(u, str) else None)
    wq = wq[media]
    qa["rows_unknown_code_or_unit"] = {f"{c} | pcode {p}": int(n) for (c, p), n in wq[~wq.ParameterCode.isin(CODES)].groupby(["CharacteristicName", "USGSPCode"], dropna=False).size().items()}
    wq = wq[wq.ParameterCode.isin(CODES)]
    qa["units_by_code"] = {k: list(map(str, v)) for k, v in unit[wq.index].groupby(wq.ParameterCode).unique().to_dict().items()}
    wq["analyte"] = wq.ParameterCode.map(lambda c: CODES[c][0])
    wq["prio"] = wq.ParameterCode.map(lambda c: CODES[c][2])
    wq["flag"] = wq.ResultDetectionConditionText.fillna("").str.strip()
    wq["nd"] = wq.flag.isin(ND)
    val = pd.to_numeric(wq.ResultMeasureValue, errors="coerce")
    lim = pd.to_numeric(wq["DetectionQuantitationLimitMeasure/MeasureValue"], errors="coerce")
    wq["v"] = val.where(~wq.nd, lim) * wq.ParameterCode.map(lambda c: CODES[c][1])
    qa["flags"] = wq.groupby(["analyte", "flag"]).size().unstack(fill_value=0).to_dict("index")
    qa["unparseable_values"] = int(wq.v.isna().sum())
    qa["unparseable_by_flag"] = wq[wq.v.isna()].flag.value_counts().to_dict()
    qa["negative_values"] = int((wq.v < 0).sum())
    wq = wq[wq.v.notna() & (wq.v >= 0)]
    wq["date"] = pd.to_datetime(wq.ActivityStartDate, errors="coerce")
    qa["results_missing_date"] = int(wq.date.isna().sum())
    wq["year"] = wq.date.dt.year
    wq["StateWellNumber"] = wq.MonitoringLocationIdentifier
    qa["results_for_wells_outside_or_unlocated"] = int((~wq.StateWellNumber.isin(wmap.index)).sum())
    wq = wq[wq.StateWellNumber.isin(wmap.index)]
    # one result per well/analyte/sample date: preferred parameter code
    wq = wq.sort_values(["StateWellNumber", "analyte", "date", "prio"])
    samples = wq.drop_duplicates(["StateWellNumber", "analyte", "date"])
    qa["same_sample_alternate_codes_collapsed"] = len(wq) - len(samples)
    nd_high = {a: int(((s.nd) & (s.v > YARD[a][0])).sum()) for a, s in samples.groupby("analyte")}
    qa["nondetects_with_limit_above_yardstick"] = nd_high
    latest = samples.sort_values("date", na_position="first").groupby(["StateWellNumber", "analyte"]).tail(1)
    latest = latest.join(wmap, on="StateWellNumber")
    samples = samples.join(wmap, on="StateWellNumber")
    qa["wells_with_results_by_analyte"] = samples.groupby("analyte").StateWellNumber.nunique().astype(int).to_dict()
    qa["newest_year_by_analyte"] = samples.groupby("analyte").year.max().dropna().astype(int).to_dict()
    qa["results_by_decade"] = {int(k): int(v) for k, v in (samples.year.dropna() // 10 * 10).value_counts().sort_index().items()}

    cells_wells = samples.groupby("cell").StateWellNumber.nunique()
    keep = cells_wells[cells_wells >= 3].index
    to_ll = gpd.GeoSeries(gpd.points_from_xy(*zip(*[cell_center(c) for c in keep])), crs=ALBERS).to_crs(WGS84) if len(keep) else []
    centers = dict(zip(keep, to_ll))
    out = []
    smp = samples[samples.cell.isin(set(keep))]
    aqs = {k: list(g.drop_duplicates("StateWellNumber").Aquifer.dropna().value_counts().index[:3]) for k, g in smp.groupby("cell")}
    Lg = {k: g for k, g in latest.groupby(["cell", "analyte"])}
    Sg = {k: (len(g), g.year.max()) for k, g in smp.groupby(["cell", "analyte"])}
    for cid in keep:
        c = {"id": cid, "lat": r(centers[cid].y, 4), "lon": r(centers[cid].x, 4), "wells": int(cells_wells[cid]), "aquifers": aqs.get(cid, [])}
        for a in UNITS:
            L = Lg.get((cid, a))
            if L is None:
                c[a] = None; continue
            n_s, newest = Sg[(cid, a)]
            det = L[~L.nd].v
            d = {"wells": len(L), "samples": n_s, "median_latest": r(det.median(), 3) if len(det) else None,
                 "nondetect_latest": int(L.nd.sum()), "newest_year": int(newest) if newest == newest else None}
            for y in YARD[a]:
                d[f"share_over_{y}"] = r(((~L.nd) & (L.v > y)).mean(), 2)
            c[a] = d
        out.append(c)

    m = meta(f"Groundwater quality from {ST_NAME} wells in the Water Quality Portal, 10 km grid",
             [source_entry(zrow, f"USGS/EPA/NWQMC Water Quality Portal: results for {ST_NAME} wells (site type Well), arsenic, fluoride, nitrate, nitrate+nitrite, sulfate, uranium, all years"),
              source_entry(srow, f"Water Quality Portal: {ST_NAME} well locations (stations)")],
             [f"Grid: 10 km x 10 km squares in {CRS_NAME[ALBERS]}; id = column_row of the square, lat/lon = square center.",
              "Only squares with 3 or more sampled wells are published; individual well locations are never included.",
              "These results are a mix of agency sampling programs (USGS, state agencies, tribal nations and others; see BUILD-REPORT.md), not a survey of private wells. Wells of all uses are included (public supply, domestic, irrigation, industrial, observation, and some wells drilled to watch a cleanup site, which can read high): this describes the aquifer under the area, not any one home's water.",
              "aquifers = the local aquifer or formation the Portal gives for the well (FormationTypeText), else its regional aquifer system.",
              "Field quality-control replicates are excluded. Non-detects use the reported detection limit as their value, which only matters for the high-limit count; they are never counted as above a yardstick.",
              "median_latest = median of each well's most recent result; non-detects ('<' or 'not detected') are left out of the median and counted below every yardstick.",
              "share_over_X = share of wells whose latest result is above X.",
              f"Nitrate reported 'as NO3' converted to 'as N' by x{NO3_TO_N:.4f}; nitrite+nitrate (as N) used when nitrate alone is missing.",
              "Results reported in ug/L (nitrate pcode 91003, sulfate 91005) or arsenic in mg/L are converted to the units below. State results with no USGS parameter code are mapped by name and unit; their nitrate+nitrite (ppm) is taken as N unless the Portal says it is counted as NO3.",
              "Uranium is by weight (ug/L); results given as radioactivity (pCi/L) are left out.",
              "Yardsticks: " + "; ".join(f"{k}: {v}" for k, v in YARD_NOTE.items()) + ". EPA limits apply to public systems; private wells are unregulated.",
              "Many samples are decades old; check newest_year. USGS results the Portal added after March 2024 are only in its newer service, which this file doesn't use."],
             units=UNITS, grid={"crs": CRS_NAME[ALBERS], "cell_m": CELL}, cells=len(out))
    write_json("wells-grid.json", {"meta": m, "cells": out})

    qa["cells_published"] = len(out); qa["cells_dropped_under_3_wells"] = int((cells_wells < 3).sum())
    qa["wells_used"] = int(samples.StateWellNumber.nunique())
    (WORK / "wells_qa.json").write_text(json.dumps(qa, indent=1, default=str))
    print("  wells QA:", json.dumps({k: qa[k] for k in ("results_raw", "wells_used", "cells_published", "cells_dropped_under_3_wells", "wells_with_results_by_analyte", "newest_year_by_analyte", "unparseable_values")}, default=str))
    top = sorted(qa["rows_unknown_code_or_unit"].items(), key=lambda x: -x[1])[:8]
    print("  wells: rows left out, substance or unit not recognized:", sum(qa["rows_unknown_code_or_unit"].values()), top)
    arsenic_model()


def arsenic_model():
    # USGS modeled probability of arsenic > 10 ug/L, averaged per grid cell (all cells in the state)
    import rasterio, rasterio.mask
    from pyproj import Transformer
    zp, ar_row = raw("Map_Output_Data.zip")
    inner = [n for n in zipfile.ZipFile(zp).namelist() if n.endswith("BRT10_prob.tif")][0]
    if ALBERS != CONUS:
        write_json("arsenic-model-grid.json", {"meta": meta("USGS arsenic model: none here", [source_entry(ar_row, "USGS (Lombard et al. 2021) arsenic model")], [f"The USGS model covers only the lower 48 states, not {ST_NAME}."], cells=0), "cells": []})
        return
    with rasterio.open(f"zip+file://{zp}!{inner}") as src:
        cut, tf = rasterio.mask.mask(src, [gpd.GeoSeries([state_shape()], crs=ALBERS).to_crs(src.crs).iloc[0]], crop=True)
        a = cut[0].astype(float)
        nod = src.nodata
        rows, cols_ = np.where(~np.isnan(a) & (a != nod if nod is not None else True) & (a >= 0))
        xs, ys = rasterio.transform.xy(tf, rows, cols_)
        tr = Transformer.from_crs(src.crs, ALBERS, always_xy=True)
        X, Y = tr.transform(np.array(xs), np.array(ys))
        df = pd.DataFrame({"cell": [cell_id(x, y) for x, y in zip(X, Y)], "p": a[rows, cols_]})
    agg = df.groupby("cell").p.agg(["mean", "size"])
    ll = gpd.GeoSeries(gpd.points_from_xy(*zip(*[cell_center(c) for c in agg.index])), crs=ALBERS).to_crs(WGS84)
    cells = [{"id": cid, "lat": r(p.y, 4), "lon": r(p.x, 4), "p_over_10": r(row["mean"], 2)}
             for (cid, row), p in zip(agg.iterrows(), ll)]
    m = meta("USGS modeled probability that a private well has arsenic above 10 ug/L, 10 km grid",
             [source_entry(ar_row, f"USGS (Lombard et al. 2021) BRT model, probability of arsenic > 10 ug/L, clipped to {ST_NAME}",
                           {"doi": "10.5066/P90RBJXS"})],
             ["THIS IS A MODEL ESTIMATE, NOT A MEASUREMENT. It predicts the chance that a private domestic well in the area exceeds 10 ug/L, based on samples from 1970-2013 and geology/climate predictors.",
              "Value = mean of the model's 1 km cells whose centers fall in the 10 km square (same grid ids as wells-grid.json), rounded to 2 decimals.",
              "Only a lab test of a specific well tells you its arsenic level."],
             grid={"crs": CRS_NAME[ALBERS], "cell_m": CELL}, cells=len(cells))
    write_json("arsenic-model-grid.json", {"meta": m, "cells": cells})


if __name__ == "__main__":
    main()
