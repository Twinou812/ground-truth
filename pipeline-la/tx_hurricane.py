"""JOB18 side file: FEMA NRI hurricane rating per Texas ZCTA, as a SEPARATE file
site-data/TX/site/zcta-hazards-hurricane.json, so every existing Texas file stays unchanged.

Same method as zcta-hazards.json: tract -> ZCTA area weights (EPSG:5070), score = area-weighted HRCN_RISKS,
rating = HRCN_RISKR of the tract covering the most ZCTA area, FEMA's words ('Not Applicable' shown as 'No Rating').
Reads (never writes) data/work/zcta_tx.gpkg and the Texas raw files. Run: .venv/bin/python -I pipeline-la/tx_hurricane.py
"""
import json, sys, zipfile
from pathlib import Path
import pandas as pd, geopandas as gpd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline-la"))
from common import raw, r, ALBERS, BUILT   # noqa: E402  (raw() only reads MANIFEST.csv)

FEMA = {"Very High", "Relatively High", "Relatively Moderate", "Relatively Low", "Very Low", "No Rating", "Insufficient Data"}
OUT = ROOT / "site-data" / "TX" / "site" / "zcta-hazards-hurricane.json"


def main():
    zc = gpd.read_file(ROOT / "data" / "work" / "zcta_tx.gpkg")
    zc["zarea"] = zc.area
    tr_p, tr_row = raw("cb_2024_48_tract_500k")
    nri_p, nri_row = raw("NRI_Table_CensusTracts.zip")
    tr = gpd.read_file(f"zip://{tr_p}").to_crs(ALBERS)[["GEOID", "geometry"]]
    ov = gpd.overlay(zc[["zcta", "zarea", "geometry"]], tr, how="intersection", keep_geom_type=True)
    ov["w"] = ov.area
    ov = ov[ov.w / ov.zarea >= 0.001]
    with zipfile.ZipFile(nri_p) as z:
        nri = pd.read_csv(z.open("NRI_Table_CensusTracts.csv"), dtype={"TRACTFIPS": str, "STATEFIPS": str}, low_memory=False,
                          usecols=["TRACTFIPS", "STATEFIPS", "NRI_VER", "HRCN_RISKS", "HRCN_RISKR"])
    nri = nri[nri.STATEFIPS.str.zfill(2) == "48"].set_index("TRACTFIPS")
    ver = nri.NRI_VER.iloc[0]
    o = ov.join(nri, on="GEOID")
    d = o.dropna(subset=["HRCN_RISKS"])
    score = d.groupby("zcta").apply(lambda x: (x.HRCN_RISKS * x.w).sum() / x.w.sum(), include_groups=False)
    dom = o.dropna(subset=["HRCN_RISKR"]).sort_values("w").groupby("zcta").tail(1).set_index("zcta").HRCN_RISKR
    rows, na = [], 0
    for z in sorted(zc.zcta):
        rt = dom.get(z)
        rt = None if rt is None or pd.isna(rt) else rt
        if rt == "Not Applicable":
            rt, na = "No Rating", na + 1
        rows.append({"zcta": z, "hurricane": {"rating": rt if rt in FEMA else None, "score": r(score.get(z), 1)}})
    meta = {"sources": [{"name": f"FEMA National Risk Index census tract table ({ver})", "url": nri_row["page_url"], "pulled": nri_row["date_pulled"]},
                        {"name": "Census 2024 cartographic boundary tracts, Texas (for tract-to-ZCTA weights)", "url": tr_row["page_url"], "pulled": tr_row["date_pulled"]}],
            "built": BUILT,
            "notes": (f"FEMA National Risk Index {ver} hurricane (HRCN) risk by Texas ZCTA; same ZCTAs as zcta.json. A separate file so zcta-hazards.json stays unchanged; "
                      "the site can merge rows by zcta into nri.hurricane. score = area-weighted tract risk score (0-100, national percentile); rating = FEMA's rating "
                      "of the tract covering the most ZCTA area, in FEMA's words (ratings cannot be averaged). FEMA's 'Not Applicable' is shown as 'No Rating'. "
                      "FEMA retired the NRI application; these data are frozen.")}
    s = json.dumps({"meta": meta, "rows": rows}, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    assert not OUT.exists() or "zcta-hazards-hurricane" in OUT.name
    OUT.write_text(s)
    from collections import Counter
    print(f"wrote {OUT.relative_to(ROOT)} ({len(s)/1e6:.2f} MB, {len(rows)} ZCTAs, not-applicable->No Rating {na})", Counter(x["hurricane"]["rating"] for x in rows))


if __name__ == "__main__":
    main()
