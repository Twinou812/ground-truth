"""Pull the New Mexico raw datasets. Run: .venv/bin/python -I pipeline-nm/pull_nm.py [names...]

Files land in data/raw/NM/<source>/<date>/ with a row in data/raw/MANIFEST.csv. Source names start with "nm_".
National files already on disk are reused, not downloaded again: ECHO SDWA, UCMR 5, NRI, Census ZCTA and county
shapes, Gazetteer ZCTAs, ACS B25034 and the USGS arsenic zip.
"""
import json, sys, time, urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import requests
from fetch import fetch, outdir, record_file, record_failure, UA

PD = "U.S. Government work, public domain (17 U.S.C. 105)"
EPA_AGOL = "https://services.arcgis.com/cJ9YHowT8TU7DUyn/ArcGIS/rest/services"
NMED = "https://mercator.env.nm.gov/server/rest/services"


def getj(url, params, tries=5):
    for a in range(tries):
        try:
            r = requests.get(url, params=params, timeout=(30, 300), headers={"User-Agent": UA})
            r.raise_for_status()
            d = r.json()
            if "error" in d:
                raise RuntimeError(d["error"])
            return d
        except Exception:  # noqa: BLE001
            if a == tries - 1:
                raise
            time.sleep(5 * (a + 1))


def arcgis(source, page_url, layer_url, where, filename, lic, page=2000, fields="*", oid="OBJECTID", pause=0.2):
    """Every record of an ArcGIS layer as GeoJSON. The server's own count must match what arrived."""
    q = layer_url + "/query"
    try:
        want = getj(q, dict(where=where, returnCountOnly="true", f="json"))["count"]
        feats, off = [], 0
        while len(feats) < want:
            d = getj(q, dict(where=where, outFields=fields, f="geojson", outSR=4326, resultOffset=off,
                             resultRecordCount=page, orderByFields=oid))
            if not d["features"]:
                break
            feats += d["features"]
            off += len(d["features"])
            time.sleep(pause)
        if len(feats) != want:
            raise RuntimeError(f"server says {want} records, got {len(feats)}")
        dest = outdir(source) / filename
        dest.write_text(json.dumps({"type": "FeatureCollection", "features": feats}))
        record_file(source, page_url, f"{q}?where={where}", dest, lic, note=f"{len(feats)} features, ArcGIS REST query, matches the server's count")
        print(f"OK {source}: {filename} {len(feats)} features", flush=True)
        return len(feats)
    except Exception as e:  # noqa: BLE001
        record_failure(source, page_url, q, lic, f"{type(e).__name__}: {e}")
        print(f"FAILED {source}: {layer_url} {e}", flush=True)
        return None


def cws():
    """Service areas. Tribal systems have their own number forms; Navajo Nation ones are asked for too, so the job notices if EPA adds them."""
    p = "https://www.epa.gov/ground-water-and-drinking-water/community-water-system-service-area-boundaries"
    arcgis("nm_epa_cws_boundaries", p, f"{EPA_AGOL}/Water_System_Boundaries/FeatureServer/0",
           "PWSID LIKE 'NM%' OR PWSID LIKE '0635%' OR PWSID LIKE 'NN%' OR PWSID LIKE '0935%'", "water_system_boundaries_NM.geojson",
           "EPA; FeatureServer copyright 'US EPA'. Modeled boundaries, not legal boundaries.", page=500)


def tri():
    p = "https://www.epa.gov/toxics-release-inventory-tri-program/tri-basic-data-files-calendar-years-1987-present"
    for y in (2025, 2024):
        if fetch("nm_epa_tri", p, f"https://data.epa.gov/efservice/downloads/tri/mv_tri_basic_download/{y}_NM/csv", PD, filename=f"tri_basic_{y}_NM.csv"):
            break


def frs():
    p = "https://www.epa.gov/frs/geospatial-data-download-service"
    arcgis("nm_epa_frs", p, f"{EPA_AGOL}/Superfund_National_Priorities_List_(NPL)_Sites_with_Status_Information/FeatureServer/0",
           "State='New Mexico'", "npl_sites_status_NM.geojson", PD)
    arcgis("nm_epa_frs", p, f"{EPA_AGOL}/FRS_INTERESTS_SEMS_NPL/FeatureServer/0", "STATE_CODE='NM'", "frs_interests_sems_npl_NM.geojson", PD)


def census():
    pg = "https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html"
    pc = "https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html"
    base = "https://www2.census.gov/geo/tiger/GENZ2024/shp/"
    fetch("nm_census_geo", pc, base + "cb_2024_35_tract_500k.zip", PD)
    fetch("nm_census_geo", pc, base + "cb_2024_us_aiannh_500k.zip", PD, note="American Indian areas: reservations and off-reservation trust land")
    if not fetch("nm_census_geo", pc, base + "cb_2024_us_aitsn_500k.zip", PD, note="Tribal subdivisions, including Navajo Nation chapters"):
        fetch("nm_census_geo", pc, "https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_aitsn_500k.zip", PD, note="2023 file, used because the 2024 one failed")
    fetch("nm_census_geo", pg, "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_gaz_place_35.txt", PD)
    fetch("nm_census_pep", "https://www.census.gov/data/datasets/time-series/demo/popest/2020s-total-cities-and-towns.html",
          "https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/cities/totals/sub-est2025_35.csv", PD)


def gnis():
    fetch("nm_usgs_gnis", "https://www.usgs.gov/us-board-on-geographic-names/download-gnis-data",
          "https://prd-tnm.s3.amazonaws.com/StagedProducts/GeographicNames/DomesticNames/DomesticNames_NM_Text.zip", PD,
          note="place names, used only to place a few Navajo communities that aren't chapters")


def cdc_pm25():
    p = "https://data.cdc.gov/Environmental-Health-Toxicology/Daily-Census-Tract-Level-PM2-5-Concentrations-2021/vpk8-vfhm"
    q = ("SELECT ctfips, year, countyfips, avg(ds_pm_pred) AS pm25_mean, max(ds_pm_pred) AS pm25_max_day, "
         "sum(case(ds_pm_pred > 35, 1, true, 0)) AS days_over_35, count(*) AS n_days "
         "WHERE statefips = '35' GROUP BY ctfips, year, countyfips ORDER BY ctfips, year LIMIT 50000")
    fetch("nm_cdc_pm25", p, "https://data.cdc.gov/resource/vpk8-vfhm.csv", PD + "; CDC EPHT downscaler",
          filename="pm25_tract_annual_NM_2021_2022.csv", params={"$query": q}, timeout=(30, 900),
          note="Socrata aggregate per tract and year: mean, highest day, days above 35 ug/m3 (the federal 24-hour level)")


def wells():
    """Water Quality Portal: New Mexico wells, all years. Uranium is added to Louisiana's list."""
    p = "https://www.waterqualitydata.us"
    lic = "Water Quality Portal (USGS, EPA, NWQMC): public data; cite the WQP and the providing organizations"
    chars = ["Arsenic", "Fluoride", "Nitrate", "Nitrate + Nitrite", "Inorganic nitrogen (nitrate and nitrite)", "Sulfate", "Uranium"]
    common = [("statecode", "US:35"), ("siteType", "Well"), ("mimeType", "csv"), ("zip", "yes")] + [("characteristicName", c) for c in chars]
    for kind, extra, fname in (("Result", [("dataProfile", "resultPhysChem"), ("providers", "NWIS"), ("providers", "STORET")], "wqp_results_NM_wells.zip"),
                               ("Station", [], "wqp_stations_NM_wells.zip")):
        fetch("nm_wqp", p, f"{p}/data/{kind}/search?" + urllib.parse.urlencode(common + extra), lic, filename=fname, timeout=(60, 3600))


def uranium():
    p = "https://www.emnrd.nm.gov/mmd/"
    lic = "New Mexico Energy, Minerals and Natural Resources Department, served by the New Mexico Environment Department; no license stated, credit given"
    arcgis("nm_uranium_mines", p, f"{NMED}/gwqb/aum/MapServer/0", "1=1", "uranium_mines_NM.geojson", lic)
    arcgis("nm_uranium_mines", p, f"{NMED}/gwqb/aum/MapServer/1", "1=1", "uranium_mills_NM.geojson", lic)


def oilgas():
    """Active oil and gas wells (points only). The Environment Department's copy of the Oil Conservation Division's list.
    The Division's own count is asked for too, for comparison; its server may not answer."""
    p = "https://ocd-hub-nm-emnrd.hub.arcgis.com/"
    lic = "Oil Conservation Division, New Mexico Energy, Minerals and Natural Resources Department; for general reference, no license stated"
    for i, k in ((0, "oil"), (1, "gas")):
        arcgis("nm_ocd_wells", p, f"{NMED}/emnrd/ocd_wells/MapServer/{i}", "status='Acti'", f"ocd_active_{k}_NM.geojson", lic, fields="API,status,latitude,longitude")
    try:
        u = "https://gis.emnrd.nm.gov/arcgis/rest/services/OCDView/Wells_Public/FeatureServer/0"
        d = getj(u, dict(f="json"), tries=2)
        print("OCD's own layer fields:", [f["name"] for f in d.get("fields", [])], flush=True)
        print("OCD's own count, all wells:", getj(u + "/query", dict(where="1=1", returnCountOnly="true", f="json"), tries=2)["count"], flush=True)
    except Exception as e:  # noqa: BLE001
        print("OCD's own server didn't answer:", e, flush=True)


def fires():
    p = "https://data-nifc.opendata.arcgis.com/"
    arcgis("nm_nifc_fires", p, "https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/WFIGS_Interagency_Perimeters/FeatureServer/0",
           "attr_POOState='US-NM' AND attr_IncidentTypeCategory='WF' AND poly_GISAcres>=300 AND attr_FireDiscoveryDateTime>=timestamp '2021-01-01 00:00:00'",
           "wfigs_perimeters_NM.geojson", "National Interagency Fire Center, WFIGS interagency fire perimeters; not legal documents", page=200,
           fields="OBJECTID,attr_IncidentName,attr_FireDiscoveryDateTime,poly_GISAcres,attr_UniqueFireIdentifier")


def osm():
    import geopandas as gpd, pandas as pd, pyogrio
    p = "https://download.geofabrik.de/north-america/us/new-mexico.html"
    lic = "OpenStreetMap contributors, ODbL 1.0 (attribution + share-alike on derived databases)"
    pbf = fetch("nm_osm_datacenters", p, "https://download.geofabrik.de/north-america/us/new-mexico-latest.osm.pbf", lic, timeout=(30, 1800),
                note="full extract; deleted after data-center filter (re-downloadable)")
    if not pbf:
        return
    parts = []
    for layer in ("points", "multipolygons"):
        cond = "other_tags LIKE '%\"telecom\"=>\"data_center\"%' OR other_tags LIKE '%\"building\"=>\"data_center\"%'"
        if layer == "multipolygons":
            cond += " OR building = 'data_center'"
        g = pyogrio.read_dataframe(pbf, layer=layer, where=cond)
        g["osm_layer"] = layer
        parts.append(g)
    dc = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=parts[0].crs)
    out = pbf.with_name("new_mexico_dc_osm.geojson")
    dc.to_file(out, driver="GeoJSON")
    record_file("nm_osm_datacenters", p, "derived from new-mexico-latest.osm.pbf", out, lic, note=f"{len(dc)} features with telecom=data_center or building=data_center")
    pbf.unlink()
    print(f"OK osm: {len(dc)} data center features", flush=True)


def fema_claims():
    """NFIP claims for New Mexico: ZIP and year only."""
    p = "https://www.fema.gov/openfema-data-page/nfip-redacted-claims-v3"
    base = "https://www.fema.gov/api/open/v3/NfipClaims"
    lic = "FEMA OpenFEMA; public, FEMA asks for citation (https://www.fema.gov/about/openfema/terms-conditions)"
    try:
        rows, total = [], None
        while total is None or len(rows) < total:
            q = {"$filter": "state eq 'NM'", "$select": "reportedZipCode,yearOfLoss", "$top": 10000, "$skip": len(rows), "$orderby": "id", "$count": "true"}
            d = getj(base + "?" + urllib.parse.urlencode(q, safe="$',"), None, tries=8)
            total = d["metadata"]["count"]
            if not d["NfipClaims"]:
                break
            rows += d["NfipClaims"]
        if len(rows) != total:
            raise RuntimeError(f"FEMA says {total} claims, got {len(rows)}")
        out = outdir("nm_fema_nfip") / "nm_claims.json"
        out.write_text(json.dumps({"count": total, "pulled": time.strftime("%Y-%m-%d"), "rows": rows}))
        record_file("nm_fema_nfip", p, base + "?$filter=state eq 'NM'&$select=reportedZipCode,yearOfLoss", out, lic, note=f"{total} claims, OpenFEMA API v3")
        print(f"OK fema claims {total}", flush=True)
    except Exception as e:  # noqa: BLE001
        record_failure("nm_fema_nfip", p, base, lic, f"{type(e).__name__}: {e}")
        print("FAILED fema claims", e, flush=True)


STEPS = dict(cws=cws, tri=tri, frs=frs, census=census, gnis=gnis, cdc_pm25=cdc_pm25, wells=wells, uranium=uranium, oilgas=oilgas,
             fires=fires, fema_claims=fema_claims, osm=osm)

if __name__ == "__main__":
    for name in sys.argv[1:] or STEPS:
        print(f"== {name}", flush=True)
        try:
            STEPS[name]()
        except Exception as e:  # noqa: BLE001
            print(f"STEP ERROR {name}: {type(e).__name__}: {e}", flush=True)
