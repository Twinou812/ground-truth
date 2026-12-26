"""Downloads. National files once, then state by state, one request at a time to each server.

usage: .venv/bin/python -I pipeline-us/pull.py national            files that cover the whole country
       .venv/bin/python -I pipeline-us/pull.py states OK AK AZ     what those states need (after split.py)
       .venv/bin/python -I pipeline-us/pull.py states ALL          every state not on the site yet, in states.ORDER
       add  --only cws,wells  to run some steps, and  --again  to fetch a file that is already here

Steps for different servers run side by side; each server only ever gets one request at a time. A file already on this machine is
skipped, so a stopped run can be started again. One that fails is listed at the end, and the build says what is missing.
"""
import concurrent.futures as cf, csv, json, shutil, sys, time, urllib.parse, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import requests
from fetch import ROOT, UA, fetch, find, outdir, record_failure, record_file
from states import INFO, LIVE, LOWER48, ORDER

PD = "U.S. Government work, public domain (17 U.S.C. 105)"
EPA_AGOL = "https://services.arcgis.com/cJ9YHowT8TU7DUyn/ArcGIS/rest/services"
CWS = f"{EPA_AGOL}/Water_System_Boundaries/FeatureServer/0"
CWS_PAGE = "https://www.epa.gov/ground-water-and-drinking-water/community-water-system-service-area-boundaries"
CWS_LIC = "EPA; FeatureServer copyright 'US EPA'. Modeled boundaries, not legal boundaries."
MIN_FREE = 40e9
AGAIN = False


def have(name, source=None):
    r = None if AGAIN else find(name, source)
    if r:
        print(f"have {r['file_path']} ({r['date_pulled']})", flush=True)
    return r


def room():
    free = shutil.disk_usage(ROOT).free
    if free < MIN_FREE:
        raise SystemExit(f"only {free / 1e9:.0f} GB free: downloads stopped so the disk doesn't fill")


def ask(url, params, tries=6, post=False):
    for a in range(tries):
        try:
            kw = dict(timeout=(30, 300), headers={"User-Agent": UA})
            r = requests.post(url, data=params, **kw) if post else requests.get(url, params=params, **kw)
            r.raise_for_status()
            d = r.json()
            if "error" in d:
                raise RuntimeError(d["error"])
            return d
        except Exception:  # noqa: BLE001
            if a == tries - 1:
                raise
            time.sleep(10 * (a + 1))


def arcgis(source, page_url, layer_url, where, filename, lic, st="_national", page=500, fields="*", oid="OBJECTID", pause=0.3, empty_ok=False):
    """Every record of an ArcGIS layer, written page by page. The server's own count must match what arrived. A page the server can't send is asked for in halves."""
    if have(filename):
        return True
    room()
    q = layer_url + "/query"
    try:
        want = ask(q, dict(where=where, returnCountOnly="true", f="json"), post=True)["count"]
        if not want and not empty_ok:
            raise RuntimeError("the server lists no records")
        dest = outdir(source, st) / filename
        part = dest.with_suffix(".part")
        got, size, ids = 0, page, set()
        with open(part, "w") as f:
            f.write('{"type":"FeatureCollection","features":[')
            while got < want:
                try:
                    d = ask(q, dict(where=where, outFields=fields, f="geojson", outSR=4326, resultOffset=got, resultRecordCount=size, orderByFields=oid), tries=3 if size > 20 else 6, post=True)
                except Exception:  # noqa: BLE001
                    if size <= 20:
                        raise
                    size = max(20, size // 4)
                    print(f"  {st} {filename}: smaller pages ({size})", flush=True)
                    continue
                if not d["features"]:
                    break
                for x in d["features"]:
                    f.write(("," if got else "") + json.dumps(x, separators=(",", ":")))
                    got += 1
                    ids.add(x["properties"].get(oid))
                time.sleep(pause)
            f.write("]}")
        if got != want:
            raise RuntimeError(f"server says {want} records, got {got}")
        if len(ids) != got:              # pages that overlap can add up to the right count and still miss records
            raise RuntimeError(f"{got} records but only {len(ids)} different {oid} values")
        part.replace(dest)
        record_file(source, page_url, q, dest, lic, note=f"{got} features, matches the server's count; where: {where[:200]}")
        print(f"OK {st} {source}: {filename} {got} features, {dest.stat().st_size / 1e6:.1f} MB", flush=True)
        return True
    except Exception as e:  # noqa: BLE001
        record_failure(source, page_url, q, lic, f"{type(e).__name__}: {e}")
        print(f"FAILED {st} {source}: {filename}: {e}", flush=True)
        return False


def is_zip(p):
    with zipfile.ZipFile(p) as z:
        if z.testzip():
            raise RuntimeError("damaged zip")


def is_csv(p):
    head = open(p, "rb").read(300).lstrip().lower()
    if not head or head.startswith((b"<", b"{")):
        raise RuntimeError(f"not a table: {head[:80]!r}")


# ---------------------------------------------------------------- national files

def n_shared():
    """What the live builds already downloaded. This build reads those copies; it doesn't fetch them."""
    need = {"SDWA_latest_downloads.zip": "EPA water systems, violations, lead", "NRI_Table_CensusTracts.zip": "FEMA risk index", "cb_2024_us_county_500k": "Census counties",
            "cb_2020_us_zcta520_500k": "Census ZIP areas", "2026_Gaz_zcta_national": "Census ZIP points", "acsdt5y2024-b25034": "Census home age", "Map_Output_Data.zip": "USGS arsenic model",
            "us_aiannh_500k": "Census tribal land", "us_aitsn_500k": "Census tribal subdivisions"}
    bad = [f"{k} ({v})" for k, v in need.items() if not have(k)]
    for p in ("pipeline-v4/raw/echo/SDWA_system_search_download.zip", "pipeline-v4/raw/ucmr5/ucmr5-occurrence-data.zip"):
        if not (ROOT / p).exists():
            bad.append(p)
    if bad:
        raise SystemExit("not on this machine: " + "; ".join(bad))


def n_census():
    pg = "https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html"
    pc = "https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html"
    gz = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/"
    cb = "https://www2.census.gov/geo/tiger/GENZ2024/shp/"
    for src, page, url, note in (
            ("us_census_geo", pg, gz + "2026_Gaz_place_national.zip", "every place"),
            ("us_census_geo", pg, gz + "2026_Gaz_cousubs_national.zip", "county subdivisions: New England towns, townships"),
            ("us_census_geo", pc, cb + "cb_2024_us_tract_500k.zip", "every tract"),
            ("us_census_geo", pc, cb + "cb_2024_us_place_500k.zip", "place outlines, for the islands the Gazetteer leaves out")):
        if not have(url.rsplit("/", 1)[1]):
            fetch(src, page, url, PD, note=note, check=is_zip)
        time.sleep(1)
    if not have("sub-est2025.csv"):
        fetch("us_census_pep", "https://www.census.gov/data/datasets/time-series/demo/popest/2020s-total-cities-and-towns.html",
              "https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/cities/totals/sub-est2025.csv", PD, check=is_csv, note="2025 population estimates, every incorporated place")
    if not have("acsdt5y2024-b01003.dat"):
        fetch("us_census_acs", "https://www.census.gov/programs-surveys/acs/data/summary-file.html",
              "https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b01003.dat", PD, check=is_csv,
              note="people per place, places the estimates leave out included")


def n_tri():
    p = "https://www.epa.gov/toxics-release-inventory-tri-program/tri-basic-data-files-calendar-years-1987-present"
    for y in (2025, 2024):
        n = f"tri_basic_{y}_US.csv"
        if have(n) or fetch("us_epa_tri", p, f"https://data.epa.gov/efservice/downloads/tri/mv_tri_basic_download/{y}_US/csv", PD, filename=n, timeout=(30, 1800), check=is_csv):
            return


def n_superfund():
    p = "https://www.epa.gov/frs/geospatial-data-download-service"
    arcgis("us_epa_frs", p, f"{EPA_AGOL}/Superfund_National_Priorities_List_(NPL)_Sites_with_Status_Information/FeatureServer/0", "1=1", "npl_sites_status_US.geojson", PD, page=1000, oid="ObjectId2")      # its OBJECTID column isn't the record number
    arcgis("us_epa_frs", p, f"{EPA_AGOL}/FRS_INTERESTS_SEMS_NPL/FeatureServer/0", "1=1", "frs_interests_sems_npl_US.geojson", PD, page=1000)


def n_tribal_maps():
    """EPA's service areas for systems numbered without a state's letters: evidence for which state each one is in, and their maps."""
    arcgis("us_epa_cws_boundaries", CWS_PAGE, CWS, "PWSID LIKE '0%' OR PWSID LIKE '1%' OR PWSID LIKE 'NN%'", "water_system_boundaries_tribal_US.geojson", CWS_LIC, page=200)


OSM_LIC = "OpenStreetMap contributors, ODbL 1.0 (attribution + share-alike on derived databases)"
BOXES = {"lower48": (24.3, -125.0, 49.5, -66.8), "alaska": (51.0, -180.0, 71.6, -129.0), "hawaii": (18.7, -160.6, 22.4, -154.6), "caribbean": (17.6, -67.4, 18.6, -64.5),
         "marianas": (13.1, 144.5, 20.6, 146.2), "samoa": (-14.7, -171.2, -11.0, -168.1)}


def n_osm():
    """Data centers, asked of OpenStreetMap's query service in six boxes. Whole-state extracts would be about 11 GB to find a few thousand buildings."""
    name = "us_dc_osm.geojson"
    if have(name):
        return
    url, page = "https://overpass-api.de/api/interpreter", "https://www.openstreetmap.org/copyright"
    feats, seen, ts = [], set(), None
    try:
        for box, b in BOXES.items():
            q = f"[out:json][timeout:600][bbox:{','.join(map(str, b))}];(nwr[\"telecom\"=\"data_center\"];nwr[\"building\"=\"data_center\"];);out body geom;"
            for a in range(5):
                r = requests.post(url, data={"data": q}, timeout=(30, 900), headers={"User-Agent": UA})
                if r.status_code in (429, 504):
                    time.sleep(60 * (a + 1))
                    continue
                r.raise_for_status()
                break
            d = r.json()
            if d.get("remark"):
                raise RuntimeError(d["remark"])
            ts = d["osm3s"].get("timestamp_osm_base")
            n0 = len(feats)
            for e in d["elements"]:
                if (e["type"], e["id"]) in seen:
                    continue
                seen.add((e["type"], e["id"]))
                pts = lambda g: [[p["lon"], p["lat"]] for p in g if p]
                if e["type"] == "node":
                    g = {"type": "Point", "coordinates": [e["lon"], e["lat"]]}
                elif e["type"] == "way":
                    c = pts(e.get("geometry") or [])
                    if len(c) < 2:
                        continue
                    g = {"type": "Polygon", "coordinates": [c]} if len(c) > 3 and c[0] == c[-1] else {"type": "LineString", "coordinates": c}
                else:
                    lines = [pts(m["geometry"]) for m in e.get("members", []) if m.get("geometry") and m.get("role") != "inner"]
                    lines = [x for x in lines if len(x) > 1]
                    if not lines:
                        continue
                    g = {"type": "MultiLineString", "coordinates": lines}
                feats.append({"type": "Feature", "properties": {"osm_type": e["type"], "osm_id": str(e["id"]), "tags": json.dumps(e.get("tags", {}), ensure_ascii=False)}, "geometry": g})
            print(f"  osm {box}: {len(feats) - n0}", flush=True)
            time.sleep(20)
        if len(feats) < 500:
            raise RuntimeError(f"only {len(feats)} data centers came back, which can't be right")
        out = outdir("us_osm_datacenters") / name
        out.write_text(json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False))
        record_file("us_osm_datacenters", page, url, out, OSM_LIC, note=f"{len(feats)} features tagged telecom=data_center or building=data_center; OpenStreetMap as of {ts}")
        print(f"OK osm: {len(feats)} data centers", flush=True)
    except Exception as e:  # noqa: BLE001
        record_failure("us_osm_datacenters", page, url, OSM_LIC, e)
        print(f"FAILED osm: {e}", flush=True)


NATIONAL = [[n_census], [n_tri], [n_superfund, n_tribal_maps], [n_osm]]


# ---------------------------------------------------------------- one state

def tribal_ids(st):
    with open(ROOT / "data/work/US/_split/tribal-assign.csv", encoding="utf-8", newline="") as f:
        return sorted(r["pwsid"] for r in csv.DictReader(f) if r["state"] == st)


def s_cws(st):
    """Service areas with the state's letters. Systems on tribal land come from the national tribal file."""
    arcgis("us_epa_cws_boundaries", CWS_PAGE, CWS, f"PWSID LIKE '{st}%'", f"water_system_boundaries_{st}.geojson", CWS_LIC, st=st, page=300, empty_ok=True)


def s_fires(st):
    arcgis("us_nifc_fires", "https://data-nifc.opendata.arcgis.com/", "https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/WFIGS_Interagency_Perimeters/FeatureServer/0",
           f"attr_POOState='US-{st}' AND attr_IncidentTypeCategory='WF' AND poly_GISAcres>=300 AND attr_FireDiscoveryDateTime>=timestamp '2021-01-01 00:00:00'",
           f"wfigs_perimeters_{st}.geojson", "National Interagency Fire Center, WFIGS interagency fire perimeters; not legal documents", st=st, page=100,
           fields="OBJECTID,attr_IncidentName,attr_FireDiscoveryDateTime,poly_GISAcres,attr_UniqueFireIdentifier", empty_ok=True)


def s_pm25(st):
    name = f"pm25_tract_annual_{st}_2021_2022.csv"
    if st not in LOWER48:
        print(f"skip {st} fine particles: CDC's estimates cover only the lower 48 states and DC", flush=True)
        return
    if have(name):
        return
    q = ("SELECT ctfips, year, countyfips, avg(ds_pm_pred) AS pm25_mean, max(ds_pm_pred) AS pm25_max_day, sum(case(ds_pm_pred > 35, 1, true, 0)) AS days_over_35, count(*) AS n_days "
         f"WHERE statefips = '{INFO[st]['fips']}' GROUP BY ctfips, year, countyfips ORDER BY ctfips, year LIMIT 50000")
    fetch("us_cdc_pm25", "https://data.cdc.gov/Environmental-Health-Toxicology/Daily-Census-Tract-Level-PM2-5-Concentrations-2021/vpk8-vfhm", "https://data.cdc.gov/resource/vpk8-vfhm.csv",
          PD + "; CDC EPHT downscaler", st=st, filename=name, params={"$query": q}, timeout=(30, 1200), check=is_csv, note="per tract and year: mean, highest day, days above 35 ug/m3")
    time.sleep(5)


def s_claims(st):
    name, page, base = f"nfip_claims_{st}.json", "https://www.fema.gov/openfema-data-page/nfip-redacted-claims-v3", "https://www.fema.gov/api/open/v3/NfipClaims"
    if have(name):
        return
    lic = "FEMA OpenFEMA; public, FEMA asks for citation (https://www.fema.gov/about/openfema/terms-conditions)"
    try:
        got, total = [], None
        while total is None or len(got) < total:
            q = {"$filter": f"state eq '{st}'", "$select": "reportedZipCode,yearOfLoss", "$top": 10000, "$skip": len(got), "$orderby": "id", "$count": "true"}
            d = ask(base + "?" + urllib.parse.urlencode(q, safe="$',"), None, tries=8)
            total = d["metadata"]["count"]
            if not d["NfipClaims"]:
                break
            got += d["NfipClaims"]
            time.sleep(1)
        if len(got) != total:
            raise RuntimeError(f"FEMA says {total} claims, got {len(got)}")
        out = outdir("us_fema_nfip", st) / name
        out.write_text(json.dumps({"count": total, "pulled": time.strftime("%Y-%m-%d"), "rows": got}))
        record_file("us_fema_nfip", page, base + f"?$filter=state eq '{st}'", out, lic, note=f"{total} claims, ZIP code and year only")
        print(f"OK {st} flood claims {total}", flush=True)
    except Exception as e:  # noqa: BLE001
        record_failure("us_fema_nfip", page, base, lic, e)
        print(f"FAILED {st} flood claims: {e}", flush=True)


CHARS = ["Arsenic", "Fluoride", "Nitrate", "Nitrate + Nitrite", "Inorganic nitrogen (nitrate and nitrite)", "Sulfate", "Uranium"]


def s_wells(st):
    """Water Quality Portal, wells, all years. A state too big for one answer is asked for one substance at a time."""
    p = "https://www.waterqualitydata.us"
    lic = "Water Quality Portal (USGS, EPA, NWQMC): public data; cite the WQP and the providing organizations"
    base = [("statecode", f"US:{INFO[st]['fips']}"), ("siteType", "Well"), ("mimeType", "csv"), ("zip", "yes")]
    res = base + [("dataProfile", "resultPhysChem"), ("providers", "NWIS"), ("providers", "STORET")]
    every = [("characteristicName", c) for c in CHARS]
    if not have(f"wqp_stations_{st}_wells.zip"):
        fetch("us_wqp", p, f"{p}/data/Station/search?" + urllib.parse.urlencode(base + every), lic, st=st, filename=f"wqp_stations_{st}_wells.zip", timeout=(60, 1800), check=is_zip)
        time.sleep(3)
    if have(f"wqp_results_{st}_wells.zip"):
        return
    if fetch("us_wqp", p, f"{p}/data/Result/search?" + urllib.parse.urlencode(res + every), lic, st=st, filename=f"wqp_results_{st}_wells.zip", timeout=(60, 2400), retries=2, check=is_zip):
        time.sleep(3)
        return
    print(f"  {st} wells: one substance at a time", flush=True)
    for i, c in enumerate(CHARS):
        n = f"wqp_results_{st}_part{i}.zip"
        if not have(n):
            fetch("us_wqp", p, f"{p}/data/Result/search?" + urllib.parse.urlencode(res + [("characteristicName", c)]), lic, st=st, filename=n, timeout=(60, 3600), retries=3, check=is_zip, note=c)
            time.sleep(5)


STATE = {"cws": s_cws, "wells": s_wells, "claims": s_claims, "pm25": s_pm25, "fires": s_fires}


def main(argv):
    global AGAIN
    AGAIN = "--again" in argv
    only = next((a.split("=", 1)[1].split(",") for a in argv if a.startswith("--only=")), list(STATE))
    if "--only" in argv:
        only = argv[argv.index("--only") + 1].split(",")
        argv = [a for i, a in enumerate(argv) if i not in (argv.index("--only"), argv.index("--only") + 1)]
    argv = [a for a in argv if not a.startswith("--")]
    room()
    t = time.time()
    if argv[:1] == ["national"]:
        n_shared()
        with cf.ThreadPoolExecutor(len(NATIONAL)) as ex:
            list(ex.map(lambda steps: [s() for s in steps], NATIONAL))
    elif argv[:1] == ["states"] and len(argv) > 1:
        sts = [s for s in ORDER] if argv[1] == "ALL" else argv[1:]
        assert all(s in INFO for s in sts), sts
        def run(step):
            for st in sts:
                room()
                try:
                    STATE[step](st)
                except Exception as e:  # noqa: BLE001
                    print(f"STEP ERROR {st} {step}: {type(e).__name__}: {e}", flush=True)
        with cf.ThreadPoolExecutor(len(only)) as ex:
            list(ex.map(run, only))
        need = {"cws": "water_system_boundaries_{}.geojson", "claims": "nfip_claims_{}.json", "fires": "wfigs_perimeters_{}.geojson", "pm25": "pm25_tract_annual_{}_"}
        miss = [f"{st} {k}" for st in sts for k in only if k in need and not (k == "pm25" and st not in LOWER48) and not find(need[k].format(st))]
        miss += [f"{st} wells" for st in sts if "wells" in only and not (find(f"wqp_stations_{st}_wells.zip") and (find(f"wqp_results_{st}_wells.zip") or all(find(f"wqp_results_{st}_part{i}.zip") for i in range(len(CHARS)))))]
        print("STILL MISSING: " + (", ".join(miss) or "nothing"), flush=True)
    else:
        sys.exit(__doc__)
    print(f"done in {(time.time() - t) / 60:.0f} minutes; {shutil.disk_usage(ROOT).free / 1e9:.0f} GB free", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
