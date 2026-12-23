"""Quick checks for NRI, CDC PM2.5, Census, FRS, CWS, TRI. Writes TX subsets to data/interim/."""
import zipfile, pandas as pd, geopandas as gpd
from pathlib import Path
R = Path("data/raw"); D = "2026-12-22"; I = Path("data/interim"); I.mkdir(exist_ok=True)
def hdr(t): print(f"\n===== {t}")

hdr("FEMA NRI")
for lvl in ["Counties", "CensusTracts"]:
    z = zipfile.ZipFile(R / f"fema_nri/{D}/NRI_Table_{lvl}.zip")
    df = pd.read_csv(z.open(f"NRI_Table_{lvl}.csv"), dtype={"STATEFIPS": str, "STCOFIPS": str, "TRACTFIPS": str, "NRI_ID": str}, low_memory=False)
    tx = df[df.STATEFIPS.astype(str).str.zfill(2) == "48"]
    print(lvl, "national", len(df), "TX", len(tx), "cols", df.shape[1])
    print("  key cols:", [c for c in ["NRI_ID", "STCOFIPS", "TRACTFIPS", "RISK_SCORE", "RISK_RATNG", "HWAV_RISKS", "RFLD_RISKS", "CFLD_RISKS", "HRCN_RISKS", "SOVI_SCORE", "RESL_SCORE", "NRI_VER"] if c in df.columns])
    if "NRI_VER" in df.columns: print("  NRI_VER:", df.NRI_VER.unique()[:3])
    print("  TX RISK_SCORE null:", tx.RISK_SCORE.isna().sum())
    tx.to_csv(I / f"nri_{lvl.lower()}_TX.csv", index=False)

hdr("CDC PM2.5 (Socrata aggregate)")
pm = pd.read_csv(R / f"cdc_pm25/{D}/pm25_tract_annual_TX_2021_2022.csv", dtype={"ctfips": str})
print(len(pm), "rows;", pm.ctfips.nunique(), "tracts; years", pm.year.value_counts().to_dict())
print("n_days range", pm.n_days.min(), pm.n_days.max(), "; pm25_mean range", round(pm.pm25_mean.min(), 2), round(pm.pm25_mean.max(), 2))
tr = gpd.read_file(f"zip://{R}/census_geo/{D}/cb_2024_48_tract_500k.zip")
print("tracts in 2024 CB TX:", len(tr), "PM tracts matched to 2024 GEOIDs:", pm.ctfips.isin(tr.GEOID).mean().round(3))

hdr("Census")
gz = pd.read_csv(zipfile.ZipFile(R / f"census_geo/{D}/2026_Gaz_zcta_national.zip").open("2026_Gaz_zcta_national.txt"), sep="\t", dtype={"GEOID": str})
gz.columns = gz.columns.str.strip()
print("Gazetteer ZCTA rows", len(gz), "cols", list(gz.columns))
co = gpd.read_file(f"zip://{R}/census_geo/{D}/cb_2024_us_county_500k.zip")
print("county CB national", len(co), "TX", (co.STATEFP == "48").sum())
co[co.STATEFP == "48"].to_file(I / "counties_TX_cb2024.gpkg")
zc = gpd.read_file(f"zip://{R}/census_geo/{D}/cb_2020_us_zcta520_500k.zip")
txz = zc[zc.intersects(co[co.STATEFP == "48"].to_crs(zc.crs).union_all())]
print("ZCTA CB national", len(zc), "intersecting TX", len(txz), "cols", list(zc.columns))
txz.to_file(I / "zcta_TX_cb2020.gpkg")

hdr("EPA FRS")
fs = pd.read_csv(zipfile.ZipFile(R / f"epa_frs/{D}/state_single_tx.zip").open("STATE_SINGLE_TX.CSV"), dtype=str, low_memory=False)
print("state_single rows", len(fs), "cols", fs.shape[1]); print("  cols:", list(fs.columns))
for c in fs.columns:
    if "DATE" in c.upper(): print("  newest", c, pd.to_datetime(fs[c], errors="coerce").max())
pg = pd.read_csv(zipfile.ZipFile(R / f"epa_frs/{D}/state_combined_tx.zip").open("TX_PROGRAM_FILE.CSV"), dtype=str, usecols=["REGISTRY_ID", "PGM_SYS_ACRNM"])
print("program records", len(pg), "SEMS facilities", pg[pg.PGM_SYS_ACRNM == "SEMS"].REGISTRY_ID.nunique(), "TRIS", pg[pg.PGM_SYS_ACRNM == "TRIS"].REGISTRY_ID.nunique())
npl = gpd.read_file(R / f"epa_frs/{D}/npl_sites_status_TX.geojson")
print("NPL status layer TX", len(npl), npl.Status.value_counts().to_dict(), "newest listing", pd.to_datetime(npl.Listing_Date, unit="ms", errors="coerce").max())
sn = gpd.read_file(R / f"epa_frs/{D}/frs_interests_sems_npl_TX.geojson")
print("FRS SEMS NPL interests TX", len(sn), "newest UPDATE_DATE", pd.to_datetime(sn.UPDATE_DATE, unit="ms", errors="coerce").max())

hdr("TRI")
t = pd.read_csv(R / f"epa_tri/{D}/tri_basic_2025_TX.csv", low_memory=False)
print(len(t), "rows,", t["2. TRIFD"].nunique(), "facilities,", t.shape[1], "cols; chemicals", t["37. CHEMICAL"].nunique() if "37. CHEMICAL" in t else [c for c in t.columns if "CHEMICAL" in c][:3])
