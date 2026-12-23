"""Step C: groundwater quality on a 10 km square grid (EPSG:5070), plus USGS arsenic model on the same grid.

Outputs wells-grid.json, arsenic-model-grid.json and data/work/wells_qa.json (problems found).
No individual well locations are written; only cells with 3+ sampled wells.
"""
import json, zipfile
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
UNITS = {"arsenic": "ug/L", "fluoride": "mg/L", "nitrate": "mg/L as N", "sulfate": "mg/L"}
YARD = {"arsenic": [10], "fluoride": [4, 2], "nitrate": [10], "sulfate": [250, 500]}
YARD_NOTE = {"arsenic 10": "EPA limit (MCL) for public water", "fluoride 4": "EPA limit (MCL)",
             "fluoride 2": "EPA secondary (cosmetic) standard", "nitrate 10": "EPA limit (MCL), as N",
             "sulfate 250": "EPA secondary (taste) standard", "sulfate 500": "level EPA advises can cause laxative effects"}


def cell_id(x, y):
    return f"{int(np.floor(x / CELL))}_{int(np.floor(y / CELL))}"


def cell_center(cid):
    i, j = map(int, cid.split("_"))
    return (i + 0.5) * CELL, (j + 0.5) * CELL


def main():
    zp, zrow = raw("GWDBDownload.zip")
    ar_p, ar_row = raw("BRT10_prob_TX.tif")
    co_p, _ = raw("cb_2024_us_county_500k")
    qa = {}
    z = zipfile.ZipFile(zp)
    rd = lambda n, **k: pd.read_csv(z.open(f"GWDBDownload/{n}"), sep="|", dtype=str, encoding="latin-1", on_bad_lines="skip", **k)

    wells = rd("WellMain.txt", usecols=["StateWellNumber", "Aquifer", "LatitudeDD", "LongitudeDD", "WellUse"])
    qa["wellmain_duplicate_ids"] = int(wells.StateWellNumber.duplicated().sum())
    wells = wells.drop_duplicates("StateWellNumber")
    wells["lat"] = pd.to_numeric(wells.LatitudeDD, errors="coerce"); wells["lon"] = pd.to_numeric(wells.LongitudeDD, errors="coerce")
    g = gpd.GeoDataFrame(wells, geometry=gpd.points_from_xy(wells.lon, wells.lat), crs="EPSG:4269").to_crs(ALBERS)
    cty = gpd.read_file(f"zip://{co_p}"); tx = cty[cty.STATEFP == TX_FIPS].to_crs(ALBERS).union_all()
    inside = g.within(tx.buffer(1000))  # 1 km tolerance for border wells
    qa["wells_missing_coords"] = int(wells.lat.isna().sum())
    qa["wells_outside_tx"] = int((~inside & wells.lat.notna()).sum())
    g = g[inside]
    g["cell"] = [cell_id(p.x, p.y) for p in g.geometry]
    wmap = g.set_index("StateWellNumber")[["cell", "Aquifer"]]

    cols = ["StateWellNumber", "SampleDate", "SampleYear", "ParameterCode", "ParameterFlag", "ParameterValue",
            "ParameterUnitOfMeasure", "Reliability"]
    parts = []
    for f in ["WaterQualityMajor.txt", "WaterQualityMinor.txt", "WaterQualityOtherUnassigned.txt", "WaterQualityCombination.txt"]:
        for ch in rd(f, usecols=cols, chunksize=500_000):
            parts.append(ch[ch.ParameterCode.isin(CODES)])
    wq = pd.concat(parts, ignore_index=True)
    qa["results_raw"] = len(wq)
    qa["exact_duplicate_rows_dropped"] = int(wq.duplicated().sum())
    wq = wq.drop_duplicates()
    bad_rel = wq.Reliability.str.startswith("Not indicative of aquifer", na=False)
    qa["dropped_not_indicative_of_aquifer"] = int(bad_rel.sum())
    wq = wq[~bad_rel]
    qa["units_by_code"] = wq.groupby("ParameterCode").ParameterUnitOfMeasure.unique().apply(list).to_dict()
    wq["analyte"] = wq.ParameterCode.map(lambda c: CODES[c][0])
    wq["prio"] = wq.ParameterCode.map(lambda c: CODES[c][2])
    wq["v"] = pd.to_numeric(wq.ParameterValue, errors="coerce") * wq.ParameterCode.map(lambda c: CODES[c][1])
    wq["flag"] = wq.ParameterFlag.fillna("").str.strip().str.lower()
    wq["nd"] = wq.flag.isin(["<", "not detected"])
    qa["flags"] = wq.groupby(["analyte", "flag"]).size().rename(lambda x: x, level=1).unstack(fill_value=0).to_dict("index")
    qa["unparseable_values"] = int(wq.v.isna().sum())
    qa["negative_values"] = int((wq.v < 0).sum())
    wq = wq[wq.v.notna() & (wq.v >= 0)]
    wq["date"] = pd.to_datetime(wq.SampleDate, errors="coerce")
    qa["results_missing_date"] = int(wq.date.isna().sum())
    wq["year"] = wq.date.dt.year.fillna(pd.to_numeric(wq.SampleYear, errors="coerce"))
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

    cells_wells = samples.groupby("cell").StateWellNumber.nunique()
    keep = cells_wells[cells_wells >= 3].index
    to_ll = gpd.GeoSeries(gpd.points_from_xy(*zip(*[cell_center(c) for c in keep])), crs=ALBERS).to_crs(WGS84)
    centers = dict(zip(keep, to_ll))
    out = []
    for cid in keep:
        c = {"id": cid, "lat": r(centers[cid].y, 4), "lon": r(centers[cid].x, 4), "wells": int(cells_wells[cid])}
        aq = samples[samples.cell == cid].drop_duplicates("StateWellNumber").Aquifer.dropna().value_counts()
        c["aquifers"] = list(aq.index[:3])
        for a in UNITS:
            L = latest[(latest.cell == cid) & (latest.analyte == a)]
            if L.empty:
                c[a] = None; continue
            S = samples[(samples.cell == cid) & (samples.analyte == a)]
            det = L[~L.nd].v
            d = {"wells": len(L), "samples": len(S), "median_latest": r(det.median(), 3) if len(det) else None,
                 "nondetect_latest": int(L.nd.sum()), "newest_year": int(S.year.max()) if S.year.notna().any() else None}
            for y in YARD[a]:
                d[f"share_over_{y}"] = r(((~L.nd) & (L.v > y)).mean(), 2)
            c[a] = d
        out.append(c)

    m = meta("Groundwater quality from TWDB wells, 10 km grid",
             [source_entry(zrow, "Texas Water Development Board Groundwater Database (GWDB) full download")],
             ["Grid: 10 km x 10 km squares in EPSG:5070 (NAD83 Conus Albers); id = column_row of the square, lat/lon = square center.",
              "Only squares with 3 or more sampled wells are published; individual well locations are never included.",
              "Wells of all uses are included (public supply, domestic, stock, irrigation...): this describes the aquifer under the area, not any one home's water.",
              "median_latest = median of each well's most recent result; non-detects ('<' or 'not detected') are left out of the median and counted below every yardstick.",
              "share_over_X = share of wells whose latest result is above X.",
              f"Nitrate reported 'as NO3' converted to 'as N' by x{NO3_TO_N:.4f}; nitrite+nitrate (as N) used when nitrate alone is missing.",
              "Sulfate reported 'as S' converted to SO4 by x2.996.",
              "Samples TWDB marks 'Not indicative of aquifer quality' are excluded.",
              "Yardsticks: " + "; ".join(f"{k}: {v}" for k, v in YARD_NOTE.items()) + ". EPA limits apply to public systems; private wells are unregulated.",
              "Many samples are decades old; check newest_year."],
             units=UNITS, grid={"crs": "EPSG:5070", "cell_m": CELL}, cells=len(out))
    write_json("wells-grid.json", {"meta": m, "cells": out})

    # USGS modeled probability of arsenic > 10 ug/L, averaged per grid cell (all cells in Texas)
    import rasterio
    from pyproj import Transformer
    with rasterio.open(ar_p) as src:
        a = src.read(1).astype(float)
        nod = src.nodata
        rows, cols_ = np.where(~np.isnan(a) & (a != nod if nod is not None else True) & (a >= 0))
        xs, ys = rasterio.transform.xy(src.transform, rows, cols_)
        tr = Transformer.from_crs(src.crs, ALBERS, always_xy=True)
        X, Y = tr.transform(np.array(xs), np.array(ys))
        df = pd.DataFrame({"cell": [cell_id(x, y) for x, y in zip(X, Y)], "p": a[rows, cols_]})
    agg = df.groupby("cell").p.agg(["mean", "size"])
    ll = gpd.GeoSeries(gpd.points_from_xy(*zip(*[cell_center(c) for c in agg.index])), crs=ALBERS).to_crs(WGS84)
    cells = [{"id": cid, "lat": r(p.y, 4), "lon": r(p.x, 4), "p_over_10": r(row["mean"], 2)}
             for (cid, row), p in zip(agg.iterrows(), ll)]
    m = meta("USGS modeled probability that a private well has arsenic above 10 ug/L, 10 km grid",
             [source_entry(ar_row, "USGS (Lombard et al. 2021) BRT model, probability of arsenic > 10 ug/L, clipped to Texas",
                           {"doi": "10.5066/P90RBJXS"})],
             ["THIS IS A MODEL ESTIMATE, NOT A MEASUREMENT. It predicts the chance that a private domestic well in the area exceeds 10 ug/L, based on samples from 1970-2013 and geology/climate predictors.",
              "Value = mean of the model's 1 km cells whose centers fall in the 10 km square (same grid ids as wells-grid.json), rounded to 2 decimals.",
              "Only a lab test of a specific well tells you its arsenic level."],
             grid={"crs": "EPSG:5070", "cell_m": CELL}, cells=len(cells))
    write_json("arsenic-model-grid.json", {"meta": m, "cells": cells})

    qa["cells_published"] = len(out); qa["cells_dropped_under_3_wells"] = int((cells_wells < 3).sum())
    qa["wells_used"] = int(samples.StateWellNumber.nunique())
    (WORK / "wells_qa.json").write_text(json.dumps(qa, indent=1, default=str))
    print("  QA:", json.dumps(qa, default=str)[:1500])


if __name__ == "__main__":
    main()
