"""Pull raw Ground Truth datasets (Texas first). Run: .venv/bin/python -I scripts/pull.py [names...]

Each step records results (or failures) in data/raw/MANIFEST.csv via fetch.py.
"""
import json, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import requests
from fetch import fetch, outdir, record_file, record_failure, UA

PD = "U.S. Government work, public domain (17 U.S.C. 105)"
BROWSER_HDRS = {  # fema.gov's CDN rejects requests without normal Accept headers
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}
EPA_AGOL = "https://services.arcgis.com/cJ9YHowT8TU7DUyn/ArcGIS/rest/services"


def arcgis_geojson(source, page_url, service, where, filename, license_note,
                   page=2000):
    """Page through an ArcGIS FeatureServer layer 0 query and save GeoJSON."""
    url = f"{EPA_AGOL}/{service}/FeatureServer/0/query"
    feats, offset = [], 0
    try:
        while True:
            for attempt in range(4):
                try:
                    r = requests.get(url, timeout=(30, 300), headers={"User-Agent": UA},
                                     params=dict(where=where, outFields="*", f="geojson",
                                                 outSR=4326, resultOffset=offset,
                                                 resultRecordCount=page, orderByFields="OBJECTID"))
                    r.raise_for_status()
                    d = r.json()
                    if "error" in d:
                        raise RuntimeError(d["error"])
                    break
                except Exception:
                    if attempt == 3:
                        raise
                    time.sleep(5 * (attempt + 1))
            feats += d["features"]
            if len(d["features"]) < page and not d.get("exceededTransferLimit"):
                break
            offset += len(d["features"])
        dest = outdir(source) / filename
        dest.write_text(json.dumps({"type": "FeatureCollection", "features": feats}))
        record_file(source, page_url, f"{url}?where={where}", dest, license_note,
                    note=f"{len(feats)} features, ArcGIS REST query")
        print(f"OK {source}: {filename} {len(feats)} features", flush=True)
    except Exception as e:  # noqa: BLE001
        record_failure(source, page_url, url, license_note, f"{type(e).__name__}: {e}")
        print(f"FAILED {source}: {service} {e}", flush=True)


def echo():
    p = "https://echo.epa.gov/tools/data-downloads"
    fetch("epa_echo_sdwa", p, "https://echo.epa.gov/files/echodownloads/SDWA_latest_downloads.zip",
          PD + "; ECHO data, national only (no state file offered)")


def cws():
    p = "https://www.epa.gov/ground-water-and-drinking-water/community-water-system-service-area-boundaries"
    lic = "EPA; GitHub repo USEPA/ORD_SAB_Model is MIT licensed; FeatureServer copyright 'US EPA'. Modeled boundaries, not legal boundaries."
    arcgis_geojson("epa_cws_boundaries", p, "Water_System_Boundaries", "PWSID LIKE 'TX%'",
                   "water_system_boundaries_TX.geojson", lic)


def tri():
    p = "https://www.epa.gov/toxics-release-inventory-tri-program/tri-basic-data-files-calendar-years-1987-present"
    for y in (2025, 2024):
        if fetch("epa_tri", p, f"https://data.epa.gov/efservice/downloads/tri/mv_tri_basic_download/{y}_TX/csv",
                 PD, filename=f"tri_basic_{y}_TX.csv"):
            break


def frs():
    p = "https://www.epa.gov/frs/geospatial-data-download-service"
    for f in ("state_single_tx.zip", "state_combined_tx.zip"):
        fetch("epa_frs", p, f"https://ordsext.epa.gov/FLA/www3/state_files/{f}", PD)
    arcgis_geojson("epa_frs", p, "Superfund_National_Priorities_List_(NPL)_Sites_with_Status_Information",
                   "State='Texas'", "npl_sites_status_TX.geojson", PD)
    arcgis_geojson("epa_frs", p, "FRS_INTERESTS_SEMS_NPL", "STATE_CODE='TX'",
                   "frs_interests_sems_npl_TX.geojson", PD)


def nri():
    p = "https://www.fema.gov/about/openfema/data-sets/national-risk-index-data"
    lic = ("FEMA NRI v1.20 (Dec 2025); public domain per data.gov; FEMA asks for citation, "
           "terms at https://fema.maps.arcgis.com/home/item.html?id=9da4eeb936544335a6db0cd7a8448a51. "
           "No Texas-only file offered; national zip.")
    for f in ("NRI_Table_Counties.zip", "NRI_Table_CensusTracts.zip"):
        fetch("fema_nri", p, f"https://www.fema.gov/about/reports-and-data/openfema/nri/v120/{f}", lic,
              headers=BROWSER_HDRS)


def census():
    p = "https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html"
    pc = "https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html"
    fetch("census_geo", p, "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_Gaz_zcta_national.zip", PD)
    fetch("census_geo", pc, "https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_us_county_500k.zip", PD,
          note="national only for counties; filter STATEFP=48")
    fetch("census_geo", pc, "https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_zcta520_500k.zip", PD,
          note="ZCTA CB files exist only nationally and only for 2020")
    fetch("census_geo", pc, "https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_48_tract_500k.zip", PD,
          note="Texas tracts, extra: for joining NRI/PM2.5 tract data")


def usgs_arsenic():
    p = "https://doi.org/10.5066/P90RBJXS"
    base = "https://www.sciencebase.gov/catalog/file/get/5f2d4ce382ceae4cb3c2e1d6?f=__disk__"
    lic = "USGS data release, CC0 / public domain (Lombard et al. 2021)"
    fetch("usgs_arsenic", p, base + "36%2F2a%2F46%2F362a4609ac7f0a93eb6e2bf552cb8c9124e97715", lic,
          filename="Map_Output_Data.zip", timeout=(30, 900))
    fetch("usgs_arsenic", p, base + "30%2Fe3%2F07%2F30e30710448e7be965ca4b7df04b7590538b8cfa", lic,
          filename="As_Models_Metadata.xml")


def twdb():
    p = "https://www.twdb.texas.gov/groundwater/data/data-well-reports.asp"
    lic = "Texas Water Development Board public data; see TWDB site policies"
    for f in ("GWDBDownload.zip", "WellDataDownload_DataDictionary.xlsx"):
        fetch("twdb_gwdb", p, f"https://www.twdb.texas.gov/groundwater/data/{f}", lic)


def cdc_pm25():
    p = "https://data.cdc.gov/Environmental-Health-Toxicology/Daily-Census-Tract-Level-PM2-5-Concentrations-2021/vpk8-vfhm"
    q = ("SELECT ctfips, year, countyfips, avg(ds_pm_pred) AS pm25_mean, max(ds_pm_pred) AS pm25_max_day, "
         "count(*) AS n_days, max(latitude) AS lat_field, max(longitude) AS lon_field "
         "WHERE statefips = '48' GROUP BY ctfips, year, countyfips ORDER BY ctfips, year LIMIT 50000")
    fetch("cdc_pm25", p, "https://data.cdc.gov/resource/vpk8-vfhm.csv", PD + "; CDC EPHT downscaler",
          filename="pm25_tract_annual_TX_2021_2022.csv", params={"$query": q}, timeout=(30, 900),
          note="Socrata aggregate: annual mean of daily ds_pm_pred per TX tract. NB source latitude/longitude fields are swapped.")


def osm():
    p = "https://download.geofabrik.de/north-america/us/texas.html"
    lic = "OpenStreetMap contributors, ODbL 1.0 (attribution + share-alike on derived databases)"
    pbf = fetch("osm_datacenters", p, "https://download.geofabrik.de/north-america/us/texas-latest.osm.pbf",
                lic, timeout=(30, 1800), note="full extract; deleted after data-center filter (re-downloadable)")
    if not pbf:
        return
    import geopandas as gpd, pandas as pd, pyogrio
    parts = []
    for layer in ("points", "multipolygons"):
        cond = "other_tags LIKE '%\"telecom\"=>\"data_center\"%' OR other_tags LIKE '%\"building\"=>\"data_center\"%'"
        if layer == "multipolygons":
            cond += " OR building = 'data_center'"
        g = pyogrio.read_dataframe(pbf, layer=layer, where=cond)
        g["osm_layer"] = layer
        parts.append(g)
    dc = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=parts[0].crs)
    out = pbf.with_name("texas_data_centers_osm.geojson")
    dc.to_file(out, driver="GeoJSON")
    record_file("osm_datacenters", p, "derived from texas-latest.osm.pbf", out, lic,
                note=f"{len(dc)} features with telecom=data_center or building=data_center")
    pbf.unlink()
    print(f"OK osm: {len(dc)} data center features", flush=True)


def places():
    fetch("census_geo", "https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html",
          "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_gaz_place_48.txt", PD)
    fetch("census_pep", "https://www.census.gov/data/datasets/time-series/demo/popest/2020s-total-cities-and-towns.html",
          "https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/cities/totals/sub-est2025_48.csv", PD,
          note="Vintage 2025 population estimates, Texas places")


def acs_b25034():
    fetch("census_acs", "https://www.census.gov/programs-surveys/acs/data/summary-file.html",
          "https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b25034.dat",
          PD, note="ACS 2020-2024 5-year table-based summary file, B25034 year structure built, all geographies (no API key)")


STEPS = dict(echo=echo, cws=cws, tri=tri, frs=frs, nri=nri, census=census,
             usgs_arsenic=usgs_arsenic, twdb=twdb, cdc_pm25=cdc_pm25, osm=osm,
             places=places, acs_b25034=acs_b25034)

if __name__ == "__main__":
    for name in sys.argv[1:] or STEPS:
        print(f"== {name}", flush=True)
        try:
            STEPS[name]()
        except Exception as e:  # noqa: BLE001
            print(f"STEP ERROR {name}: {type(e).__name__}: {e}", flush=True)
