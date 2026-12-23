"""Pull the Louisiana raw datasets (JOB18). Run: .venv/bin/python -I pipeline-la/pull_la.py [names...]

Files land in data/raw/LA/<source>/<date>/ and get a row in data/raw/MANIFEST.csv.
Source names start with "la_" so the Texas pipeline's raw() lookups never match a Louisiana row.
National files already in data/raw/ (ECHO SDWA, NRI, ZCTA/county shapes, Gazetteer ZCTA, ACS B25034,
USGS arsenic zip) are reused, not downloaded again.
"""
import json, os, sys, time, urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import requests
from fetch import fetch, outdir, record_file, record_failure, UA, ROOT

PD = "U.S. Government work, public domain (17 U.S.C. 105)"
EPA_AGOL = "https://services.arcgis.com/cJ9YHowT8TU7DUyn/ArcGIS/rest/services"


def arcgis_geojson(source, page_url, service, where, filename, license_note, page=2000):
    url = f"{EPA_AGOL}/{service}/FeatureServer/0/query"
    feats, offset = [], 0
    try:
        while True:
            for attempt in range(4):
                try:
                    r = requests.get(url, timeout=(30, 300), headers={"User-Agent": UA},
                                     params=dict(where=where, outFields="*", f="geojson", outSR=4326,
                                                 resultOffset=offset, resultRecordCount=page, orderByFields="OBJECTID"))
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
        record_file(source, page_url, f"{url}?where={where}", dest, license_note, note=f"{len(feats)} features, ArcGIS REST query")
        print(f"OK {source}: {filename} {len(feats)} features", flush=True)
    except Exception as e:  # noqa: BLE001
        record_failure(source, page_url, url, license_note, f"{type(e).__name__}: {e}")
        print(f"FAILED {source}: {service} {e}", flush=True)


def cws():
    p = "https://www.epa.gov/ground-water-and-drinking-water/community-water-system-service-area-boundaries"
    lic = "EPA; GitHub repo USEPA/ORD_SAB_Model is MIT licensed; FeatureServer copyright 'US EPA'. Modeled boundaries, not legal boundaries."
    arcgis_geojson("la_epa_cws_boundaries", p, "Water_System_Boundaries", "PWSID LIKE 'LA%'", "water_system_boundaries_LA.geojson", lic)


def tri():
    p = "https://www.epa.gov/toxics-release-inventory-tri-program/tri-basic-data-files-calendar-years-1987-present"
    for y in (2025, 2024):
        if fetch("la_epa_tri", p, f"https://data.epa.gov/efservice/downloads/tri/mv_tri_basic_download/{y}_LA/csv", PD,
                 filename=f"tri_basic_{y}_LA.csv"):
            break


def frs():
    p = "https://www.epa.gov/frs/geospatial-data-download-service"
    arcgis_geojson("la_epa_frs", p, "Superfund_National_Priorities_List_(NPL)_Sites_with_Status_Information",
                   "State='Louisiana'", "npl_sites_status_LA.geojson", PD)
    arcgis_geojson("la_epa_frs", p, "FRS_INTERESTS_SEMS_NPL", "STATE_CODE='LA'", "frs_interests_sems_npl_LA.geojson", PD)


def census():
    pg = "https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html"
    pc = "https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html"
    fetch("la_census_geo", pc, "https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_22_tract_500k.zip", PD,
          note="Louisiana tracts: for joining NRI/PM2.5 tract data")
    fetch("la_census_geo", pg, "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_gaz_place_22.txt", PD)
    fetch("la_census_pep", "https://www.census.gov/data/datasets/time-series/demo/popest/2020s-total-cities-and-towns.html",
          "https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/cities/totals/sub-est2025_22.csv", PD,
          note="Vintage 2025 population estimates, Louisiana places")


def cdc_pm25():
    p = "https://data.cdc.gov/Environmental-Health-Toxicology/Daily-Census-Tract-Level-PM2-5-Concentrations-2021/vpk8-vfhm"
    q = ("SELECT ctfips, year, countyfips, avg(ds_pm_pred) AS pm25_mean, max(ds_pm_pred) AS pm25_max_day, "
         "count(*) AS n_days, max(latitude) AS lat_field, max(longitude) AS lon_field "
         "WHERE statefips = '22' GROUP BY ctfips, year, countyfips ORDER BY ctfips, year LIMIT 50000")
    fetch("la_cdc_pm25", p, "https://data.cdc.gov/resource/vpk8-vfhm.csv", PD + "; CDC EPHT downscaler",
          filename="pm25_tract_annual_LA_2021_2022.csv", params={"$query": q}, timeout=(30, 900),
          note="Socrata aggregate: annual mean of daily ds_pm_pred per LA tract. NB source latitude/longitude fields are swapped.")


def osm():
    p = "https://download.geofabrik.de/north-america/us/louisiana.html"
    lic = "OpenStreetMap contributors, ODbL 1.0 (attribution + share-alike on derived databases)"
    pbf = fetch("la_osm_datacenters", p, "https://download.geofabrik.de/north-america/us/louisiana-latest.osm.pbf",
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
    out = pbf.with_name("louisiana_data_centers_osm.geojson")
    dc.to_file(out, driver="GeoJSON")
    record_file("la_osm_datacenters", p, "derived from louisiana-latest.osm.pbf", out, lic,
                note=f"{len(dc)} features with telecom=data_center or building=data_center")
    pbf.unlink()
    print(f"OK osm: {len(dc)} data center features", flush=True)


def fema_claims():
    """NFIP claims for LA, reportedZipCode + yearOfLoss only, 10000 rows a page (resumable)."""
    p = "https://www.fema.gov/openfema-data-page/nfip-redacted-claims-v3"
    base = "https://www.fema.gov/api/open/v3/NfipClaims"
    d = outdir("la_fema_nfip") / "pages"
    d.mkdir(exist_ok=True)

    def get(skip, count=False):
        q = {"$filter": "state eq 'LA'", "$select": "reportedZipCode,yearOfLoss", "$top": 10000, "$skip": skip, "$orderby": "id"}
        if count:
            q["$count"] = "true"
        url = base + "?" + urllib.parse.urlencode(q, safe="$',")
        for attempt in range(10):
            try:
                r = requests.get(url, timeout=300, headers={"User-Agent": UA})
                r.raise_for_status()
                return r.json()
            except Exception as e:  # noqa: BLE001
                print("retry", skip, attempt, e, flush=True)
                time.sleep(min(300, 15 * 2 ** attempt))
        raise RuntimeError(f"failed at skip {skip}")

    try:
        total = get(0, True)["metadata"]["count"]
        from concurrent.futures import ThreadPoolExecutor

        def page(skip):
            f = d / f"page_{skip:07d}.json"
            if f.exists():
                return
            rows = get(skip)["NfipClaims"]
            if len(rows) != min(10000, total - skip):
                raise RuntimeError(f"short page {skip}: {len(rows)}")
            f.with_suffix(".tmp").write_text(json.dumps(rows)); os.replace(f.with_suffix(".tmp"), f)
            print("page", skip, len(rows), flush=True)
        with ThreadPoolExecutor(3) as ex:
            list(ex.map(page, range(0, total, 10000)))
        rows = []
        for skip in range(0, total, 10000):
            rows += json.loads((d / f"page_{skip:07d}.json").read_text())
        assert len(rows) == total
        out = d.parent / "la_claims.json"
        out.write_text(json.dumps({"count": total, "pulled": time.strftime("%Y-%m-%d"), "rows": rows}))
        record_file("la_fema_nfip", p, base + "?$filter=state eq 'LA'&$select=reportedZipCode,yearOfLoss", out,
                    "FEMA OpenFEMA; public, FEMA asks for citation (https://www.fema.gov/about/openfema/terms-conditions)",
                    note=f"{total} claims, OpenFEMA API v3")
        for f in d.glob("page_*.json"):
            f.unlink()
        d.rmdir()
        print(f"OK fema claims {total}", flush=True)
    except Exception as e:  # noqa: BLE001
        record_failure("la_fema_nfip", p, base, "FEMA OpenFEMA", f"{type(e).__name__}: {e}")
        print("FAILED fema claims", e, flush=True)


WQP_CHARS = ["Arsenic", "Fluoride", "Nitrate", "Nitrate + Nitrite", "Inorganic nitrogen (nitrate and nitrite)",
             "Sulfate"]


def wqp():
    """USGS/EPA Water Quality Portal: Louisiana wells, arsenic/fluoride/nitrate/sulfate, all years."""
    p = "https://www.waterqualitydata.us"
    lic = "Water Quality Portal (USGS, EPA, NWQMC): public data; cite the WQP and the providing organizations"
    common = [("statecode", "US:22"), ("siteType", "Well"), ("mimeType", "csv"), ("zip", "yes")]
    common += [("characteristicName", c) for c in WQP_CHARS]
    for kind, extra, fname in (("Result", [("dataProfile", "resultPhysChem"), ("providers", "NWIS"), ("providers", "STORET")],
                                "wqp_results_LA_wells.zip"),
                               ("Station", [], "wqp_stations_LA_wells.zip")):
        url = f"{p}/data/{kind}/search?" + urllib.parse.urlencode(common + extra)
        fetch("la_wqp", p, url, lic, filename=fname, timeout=(60, 3600))
    # USGS results after March 2024 are only in the WQX 3.0 profile
    url = f"{p}/wqx3/Result/search?" + urllib.parse.urlencode(
        [("statecode", "US:22"), ("siteType", "Well"), ("mimeType", "csv"), ("zip", "yes"), ("providers", "NWIS"),
         ("dataProfile", "basicPhysChem"), ("startDateLo", "01-01-2024")] + [("characteristicName", c) for c in WQP_CHARS])
    fetch("la_wqp", p, url, lic, filename="wqp_wqx3_results_LA_wells_2024on.zip", timeout=(60, 3600),
          note="WQX 3.0 beta endpoint: USGS (NWIS) results from 2024 on, which the legacy profile no longer carries")


def ldh_grades():
    """LDH annual community water system grades: the statewide listing PDF (no spreadsheet is posted)."""
    hdrs = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0",
            "Accept": "text/html,application/pdf,*/*;q=0.8"}   # ldh.la.gov returns 403 to non-browser user agents
    fetch("la_ldh_watergrade", "https://ldh.la.gov/watergrade",
          "https://ldh.la.gov/assets/oph/Center-EH/drinkingwater/Watergrade/WaterGrade-2025/2025_GradeListing_byParish.pdf",
          "Louisiana Department of Health public report (state government work)", headers=hdrs,
          note="2025 Community Public Water System Grades, statewide listing by parish (PDF, 28 pages)")


STEPS = dict(ldh_grades=ldh_grades, cws=cws, tri=tri, frs=frs, census=census, cdc_pm25=cdc_pm25, wqp=wqp, fema_claims=fema_claims, osm=osm)

if __name__ == "__main__":
    for name in sys.argv[1:] or STEPS:
        print(f"== {name}", flush=True)
        try:
            STEPS[name]()
        except Exception as e:  # noqa: BLE001
            print(f"STEP ERROR {name}: {type(e).__name__}: {e}", flush=True)
