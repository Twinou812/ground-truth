"""Step G (New Mexico): the files Texas got in later jobs, built the same way, plus recent fires and oil and gas wells.

- water-systems.json: v4 fields (phone, violation status/fixed, history), logic ported from pipeline-v4/scripts/build_v4.py
- water-limits.json: empty (no statewide list of restrictions or outages found; the boil notice list is linked, not copied)
- pfas.json: EPA UCMR 5 (national file already downloaded for Texas v4)
- flood-claims.json: FEMA NFIP claims, state eq 'NM'
- fires.json: wildfires of 300 acres or more since 2021 (NIFC), with the ZIP areas they reached and simplified outlines
- oil-gas.json, oil-gas-points.json: active oil and gas wells, counted per ZIP area, and points for a map pin
- counties.json: county outlines from the us-atlas package the site already uses
- towns.json: Census Gazetteer places (make_towns.py)
Run after export_site.py. Reads only; writes into site-data/NM/site/.
"""
import collections, csv, datetime as dt, io, json, re, subprocess, zipfile
from common import *

SITE = OUT / "site"
TODAY = dt.date.fromisoformat(BUILT)
V4RAW = ROOT / "pipeline-v4" / "raw"     # national files downloaded for Texas v4 (re-used, not downloaded again)
csv.field_size_limit(10**9)
QA = {}


def d(s):
    try:
        return dt.datetime.strptime((s or "").strip(), "%m/%d/%Y").date()
    except ValueError:
        return None


def save(name, obj):
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    assert '"sample":true' not in s
    (SITE / name).write_text(s)
    print(f"  wrote {(SITE / name).relative_to(ROOT)} ({len(s.encode())/1e6:.2f} MB)")


def echo_rows(z, member):
    for r in csv.DictReader(io.TextIOWrapper(z.open(member), encoding="latin-1")):
        if in_state(r["PWSID"]):
            yield r


def water_systems_v4():
    ws = json.loads((SITE / "water-systems.json").read_text())
    full = {r["pwsid"]: r for r in json.loads((OUT / "water-systems.json").read_text())["systems"]}
    IDS = {r["pwsid"] for r in ws["rows"]}
    echo_p, echo_row = raw("SDWA_latest_downloads.zip")
    z = zipfile.ZipFile(echo_p)

    phone_raw = {}
    for r in echo_rows(z, "SDWA_PUB_WATER_SYSTEMS.csv"):
        if r["PWSID"] in IDS:
            k = r["SUBMISSIONYEARQUARTER"]
            if r["PWSID"] not in phone_raw or k > phone_raw[r["PWSID"]][0]:
                phone_raw[r["PWSID"]] = (k, r["PHONE_NUMBER"])

    def phone(s):
        dg = re.sub(r"\D", "", s or "")
        if len(dg) == 11 and dg.startswith("1"):
            dg = dg[1:]
        if len(dg) != 10 or dg[0] in "01" or len(set(dg)) == 1:
            return None
        return dg

    ss_zip = V4RAW / "echo/SDWA_system_search_download.zip"
    serious, echo_qtrs = {}, {}
    with zipfile.ZipFile(ss_zip) as sz:
        for r in csv.DictReader(io.TextIOWrapper(sz.open("SDWA_SYSTEM_SEARCH.csv"), encoding="latin-1")):
            if r["PWSID"] in IDS:
                serious[r["PWSID"]] = r["SERIOUS_VIOLATOR"].strip()
                echo_qtrs[r["PWSID"]] = r["QTRS_WITH_VIO"]

    qs = []
    y, q = TODAY.year, (TODAY.month - 1) // 3
    for _ in range(12):
        q -= 1
        if q < 0:
            q, y = 3, y - 1
        qs.append((dt.date(y, 3 * q + 1, 1), (dt.date(y + (q == 3), (3 * q + 3) % 12 + 1, 1) - dt.timedelta(days=1))))
    qs.reverse()
    Q_START, Q_END = qs[0][0], qs[-1][1]
    FIVE_Y = TODAY.replace(year=TODAY.year - 5)

    formal_codes, vq, formal, enf_rows, seen_v = set(), collections.defaultdict(set), collections.defaultdict(set), [], set()
    for r in echo_rows(z, "SDWA_VIOLATIONS_ENFORCEMENT.csv"):
        p = r["PWSID"]
        if p not in IDS:
            continue
        if r["ENF_ACTION_CATEGORY"] == "Formal":
            formal_codes.add(r["ENFORCEMENT_ACTION_TYPE_CODE"])
        if r["ENFORCEMENT_ID"]:
            enf_rows.append((p, r["ENFORCEMENT_ID"], r["ENFORCEMENT_ACTION_TYPE_CODE"], r["ENF_ACTION_CATEGORY"], d(r["ENFORCEMENT_DATE"])))
        vid = r["VIOLATION_ID"]
        if (p, vid) in seen_v:
            continue
        seen_v.add((p, vid))
        b = d(r["COMPL_PER_BEGIN_DATE"])
        if not b:
            continue
        e = d(r["COMPL_PER_END_DATE"])
        if not e:
            e = TODAY if r["VIOLATION_STATUS"] in ("Unaddressed", "Addressed") else (d(r["CALCULATED_RTC_DATE"]) or b)
        if e < Q_START or b > Q_END:
            continue
        for i, (qa, qb) in enumerate(qs):
            if b <= qb and e >= qa:
                vq[p].add(i)
    for p, eid, code, cat, ed in enf_rows:
        if ed and FIVE_Y <= ed <= TODAY and (cat == "Formal" or (not cat and code in formal_codes)):
            formal[p].add(eid)

    mism, status_ct, n_phone = 0, collections.Counter(), 0
    for r in ws["rows"]:
        p = r["pwsid"]
        r["phone"] = phone(phone_raw.get(p, (None, None))[1])
        n_phone += r["phone"] is not None
        fv = full[p]["violations_5y"]
        mism += len(fv) != len(r["violations_5y"])
        for v, f in zip(r["violations_5y"], fv):
            if v["begin"] != f["begin"] or v.get("returned_to_compliance") != f.get("returned_to_compliance"):
                mism += 1
                continue
            v["status"] = f.get("status") or None
            v["fixed"] = f.get("rtc_date") if f.get("returned_to_compliance") else None
            status_ct[v["status"]] += 1
        h = {"quarters_with_violations_3y": len(vq[p]), "formal_actions_5y": len(formal[p])}
        if p in serious:
            h["serious_violator"] = serious[p] == "Yes"
        r["history"] = h
    assert mism == 0, f"{mism} violation rows didn't line up"
    agree = sum(1 for r in ws["rows"] if echo_qtrs.get(r["pwsid"], "").isdigit() and int(echo_qtrs[r["pwsid"]]) == r["history"]["quarters_with_violations_3y"])
    ws["meta"]["sources"].append({"name": "EPA ECHO SDWA system search download (serious violator flag)",
                                  "url": "https://echo.epa.gov/files/echodownloads/SDWA_system_search_download.zip", "pulled": "2026-12-23"})
    ws["meta"]["notes"] += (
        " Added fields: phone = the system's PHONE_NUMBER from SDWA_PUB_WATER_SYSTEMS (latest submission), digits only, "
        "kept only when it is a valid 10-digit US number; no contact names are kept. "
        "violations_5y[].status = EPA VIOLATION_STATUS; fixed = CALCULATED_RTC_DATE when EPA counts it returned to compliance, else null. "
        f"history.quarters_with_violations_3y = distinct calendar quarters from {Q_START} to {Q_END} (the last 12 complete quarters) "
        "that overlap the compliance period of any violation (all violation types, not only health-based); a missing end date "
        "means today for Unaddressed/Addressed violations, otherwise the RTC date. "
        "history.serious_violator = SERIOUS_VIOLATOR == 'Yes' in ECHO's SDWA system search download (file dated 2026-10-23); "
        "left out when the system isn't in that file. "
        f"history.formal_actions_5y = distinct ENFORCEMENT_IDs dated {FIVE_Y} to {TODAY} that ECHO labels ENF_ACTION_CATEGORY 'Formal' "
        f"(codes {', '.join(sorted(formal_codes))}; for rows with no category, the same codes count as formal).")
    # Windows the app prints next to the counts: violations_5y includes noncompliance periods starting on or after
    # window_start (build date minus 5 years, 29 Feb -> 28 Feb like water.py); the 12 quarters end with quarters_end.
    try:
        win = TODAY.replace(year=TODAY.year - 5)
    except ValueError:
        win = TODAY.replace(year=TODAY.year - 5, day=28)
    ws["meta"]["window_start"] = win.isoformat()
    # "YYYY-MM" (month the last quarter ends); the app turns it into words in the reader's language.
    ws["meta"]["quarters_end"] = f"{Q_END.year:04d}-{Q_END.month:02d}"
    save("water-systems.json", ws)
    QA["water_systems_v4"] = dict(rows=len(ws["rows"]), with_phone=n_phone, status_counts=dict(status_ct),
                                  serious_violators=sum(1 for r in ws["rows"] if r["history"].get("serious_violator")),
                                  in_system_search=len(serious), quarters_agree_with_echo=agree,
                                  systems_with_formal_5y=sum(1 for r in ws["rows"] if r["history"]["formal_actions_5y"]))
    return IDS


def water_limits():
    save("water-limits.json", {"meta": {"built": BUILT, "sources": [
        {"name": "New Mexico Environment Department, boil water advisories page (checked; not copied)",
         "url": "https://www.env.nm.gov/drinking_water/boil-water-advisories/", "pulled": BUILT}],
         "notes": "No statewide list of water use limits or outages like Texas's was found. The state's boil water list mixes current and lifted notices, "
                  "so the report links to it instead of copying it. rows is empty on purpose."}, "rows": []})


def pfas(IDS):
    agg, names = {}, set()
    with zipfile.ZipFile(V4RAW / "ucmr5/ucmr5-occurrence-data.zip") as z:
        f = io.TextIOWrapper(z.open("UCMR5_All.txt"), encoding="latin-1")
        h = f.readline().rstrip("\n").split("\t")
        ix = {k: h.index(k) for k in h}
        for line in f:
            c = line.rstrip("\n").split("\t")
            if not in_state(c[ix["PWSID"]]):
                continue
            name = c[ix["Contaminant"]]
            if name.lower() == "lithium":
                continue
            names.add(name)
            a = agg.setdefault(c[ix["PWSID"]], {"ev": set(), "pfoa": None, "pfos": None, "found": False, "last": None})
            cd = d(c[ix["CollectionDate"]])
            a["ev"].add((c[ix["FacilityID"]], c[ix["SamplePointID"]], c[ix["CollectionDate"]], c[ix["SampleEventCode"]]))
            if cd and (a["last"] is None or cd > a["last"]):
                a["last"] = cd
            if c[ix["AnalyticalResultsSign"]] == "=" and c[ix["AnalyticalResultValue"]]:
                a["found"] = True
                ppt = float(c[ix["AnalyticalResultValue"]]) * 1000
                for k, nm in (("pfoa", "PFOA"), ("pfos", "PFOS")):
                    if name == nm and (a[k] is None or ppt > a[k]):
                        a[k] = ppt
    assert len(names) == 29, names
    rnd = lambda x: None if x is None else round(x, 2)
    rows = [{"pwsid": p, "samples": len(a["ev"]), "pfoa_max_ppt": rnd(a["pfoa"]), "pfos_max_ppt": rnd(a["pfos"]),
             "any_found": a["found"], "last_sample": a["last"].isoformat() if a["last"] else None} for p, a in sorted(agg.items())]
    save("pfas.json", {"meta": {"built": BUILT, "sources": [{"name": "EPA UCMR 5 occurrence data (UCMR5_All.txt, file dated 2026-10-15)",
         "url": "https://www.epa.gov/dwucmr/occurrence-data-unregulated-contaminant-monitoring-rule", "pulled": "2026-12-23"}],
         "notes": f"{ST_NAME} systems (tribal ones included), the 29 UCMR 5 PFAS only (lithium excluded). Results converted from ug/L to ppt (x1000). "
                  "Only results with sign '=' count as found; '<' (below the reporting level) leaves the max null. "
                  "samples = distinct sample events (facility, sample point, collection date, event code). "
                  f"last_sample = latest collection date. Includes every {ST_NAME} system EPA lists, not only community systems."}, "rows": rows})
    over = lambda r: max(r["pfoa_max_ppt"] or 0, r["pfos_max_ppt"] or 0) > 4
    QA["pfas"] = dict(rows=len(rows), any_found=sum(r["any_found"] for r in rows), over_4ppt=sum(map(over, rows)),
                      in_water_systems=sum(r["pwsid"] in IDS for r in rows))


def flood_claims(zips):
    p, row = raw("nm_claims.json")
    fc = json.loads(p.read_text())
    assert len(fc["rows"]) == fc["count"]
    by, bad = collections.defaultdict(list), 0
    for r in fc["rows"]:
        zc, yr = str(r.get("reportedZipCode") or "").strip()[:5], r.get("yearOfLoss")
        if not re.fullmatch(r"\d{5}", zc):
            bad += 1
            continue
        by[zc].append(yr)
    rows = []
    for zc in sorted(by):
        if zc not in zips:
            continue
        yrs = [y for y in by[zc] if isinstance(y, int)]
        rows.append({"zcta": zc, "claims": len(by[zc]), "first_year": min(yrs) if yrs else None,
                     "last_year": max(yrs) if yrs else None, "years_with_claims": len(set(yrs))})
    save("flood-claims.json", {"meta": {"built": BUILT, "sources": [{"name": "FEMA OpenFEMA FIMA NFIP Redacted Claims (v3; v2 has been retired)",
         "url": "https://www.fema.gov/openfema-data-page/nfip-redacted-claims-v3", "pulled": fc["pulled"]}],
         "notes": f"API filter state eq '{ST}', fields reportedZipCode and yearOfLoss. Counted per 5-digit reported ZIP and kept only "
                  "where the ZIP is in zcta.json (ZIP codes and ZCTAs are close but not identical). Only insured properties appear."}, "rows": rows})
    QA["flood_claims"] = dict(claims=len(fc["rows"]), bad_zip=bad, zips_in_data=len(by), rows=len(rows),
                              claims_kept=sum(r["claims"] for r in rows))


def counties():
    out = SITE / "counties.json"
    js = ROOT / "pipeline-la" / "make_counties.mjs"
    subprocess.run(["node", str(js), ST_FIPS, str(out)], check=True)
    n = len(json.loads(out.read_text())["features"])
    QA["counties"] = n
    print(f"  wrote {out.relative_to(ROOT)} ({n} counties or parishes)")


def towns():
    p, row = raw(f"2026_gaz_place_{ST_FIPS}")
    out = SITE / "towns.json"
    subprocess.run(["python3", "-I", str(ROOT / "pipeline-la" / "make_towns.py"), str(p), str(out), row["file_url"], ST_NAME], check=True)
    QA["towns"] = len(json.loads(out.read_text())["rows"])


# Fires the federal list keeps as two rows though they burned together and were counted as one. The kept row's acreage is the
# official total for both: the incident team reported 341,735 acres for "the Hermits Peak and Calf Canyon Fires ... managed as one fire".
MERGED_FIRES = {(2022, "Calf Canyon"): ("Hermits Peak", "Hermits Peak and Calf Canyon")}


# Two fires in one season that burned some of the same ground, each on its own dates: both rows are true, so both stay.
# Iron started May 4, 2025 on Iron Mesa and Turkeyfeather June 30, 2025; Turkeyfeather later burned around it (Gila National Forest, InciWeb).
SEPARATE_FIRES = {(2025, "Iron", "Turkeyfeather"): ("2025-05-04", "2025-06-30")}


def fires():
    """Wildfires of 300 acres or more that started since 2021. ZIP areas: at least 1% of the area or 640 acres burned. Outlines: about 100 m."""
    import geopandas as gpd, shapely
    p, row = raw("wfigs_perimeters_NM.geojson")
    g = gpd.read_file(p).to_crs(ALBERS)
    g["geometry"] = g.make_valid()
    g["name"] = g.attr_IncidentName.fillna("").str.strip().str.title()
    t = g.attr_FireDiscoveryDateTime
    import pandas as pd
    g["year"] = (pd.to_datetime(t, unit="ms", utc=True) if pd.api.types.is_numeric_dtype(t) else pd.to_datetime(t, utc=True, errors="coerce")).dt.tz_convert("America/Denver").dt.year
    g["day"] = (pd.to_datetime(t, unit="ms", utc=True) if pd.api.types.is_numeric_dtype(t) else pd.to_datetime(t, utc=True, errors="coerce")).dt.tz_convert("America/Denver").dt.strftime("%Y-%m-%d")
    n0 = len(g)
    g = g[(g.name != "") & g.year.ge(2021)].sort_values("poly_GISAcres", ascending=False).drop_duplicates(["name", "year"])
    for (yr, part), (main_, shown_) in MERGED_FIRES.items():
        a, b = g[(g.year == yr) & (g["name"] == main_)], g[(g.year == yr) & (g["name"] == part)]
        if len(a) == 1 and len(b) == 1:
            both, part_in = a.geometry.iloc[0].union(b.geometry.iloc[0]), a.geometry.iloc[0].intersection(b.geometry.iloc[0]).area / b.area.iloc[0]
            print(f"  fires: {part} {yr} joined to {main_}; {part_in:.0%} of its area was already inside, and the joined outline is {both.area / 4046.8564:,.0f} acres")
            g.loc[a.index, "geometry"] = gpd.GeoSeries([both], index=a.index, crs=g.crs)
            g.loc[a.index, "name"] = shown_
            g = g.drop(index=b.index)
        else:
            print(f"  fires: {main_} and {part} {yr} weren't both found, so nothing was joined")
    g = g.sort_values(["year", "name"]).reset_index(drop=True)
    g["id"] = g.index
    for yr, x in g.groupby("year"):   # two rows for the same burned area would be shown twice
        pairs = x.sindex.query(x.geometry, predicate="intersects").T
        for i, j in pairs:
            if i < j:
                p_, q_ = x.iloc[i], x.iloc[j]
                part_in = p_.geometry.intersection(q_.geometry).area / min(p_.geometry.area, q_.geometry.area)
                if part_in > 0.25:
                    both_ = f"{p_['name']} (started {p_['day']}, {p_['poly_GISAcres']:,.0f} acres) and {q_['name']} (started {q_['day']}, {q_['poly_GISAcres']:,.0f} acres)"
                    two = SEPARATE_FIRES.get((yr, p_["name"], q_["name"])) == (p_["day"], q_["day"])
                    print(f"  fires: {'two fires, both kept:' if two else 'CHECK'} {both_} overlap by {part_in:.0%} of the smaller one")
    zc = gpd.read_file(WORK / "zcta_st.gpkg")[["zcta", "geometry"]]
    zc["zarea"] = zc.area
    ov = gpd.overlay(zc, g[["id", "geometry"]], how="intersection", keep_geom_type=True)
    ov["acres"], ov["share"] = ov.area / 4046.8564, ov.area / ov.zarea
    ov = ov[(ov.share >= 0.01) | (ov.acres >= 640)]
    rows = [{"zcta": z, "fires": [int(i) for i in x.sort_values("acres", ascending=False).id]} for z, x in ov.groupby("zcta")]
    s_ = g.copy()
    s_["geometry"] = s_.simplify(100, preserve_topology=True).make_valid()
    s_ = s_.to_crs(WGS84)
    def rings(geom):
        """Outer rings only, [lon, lat] to 4 decimals: enough for 'inside or within a mile'."""
        ps = [q for q in (geom.geoms if hasattr(geom, "geoms") else [geom]) if q.geom_type == "Polygon"]
        return [[[round(x, 4), round(y, 4)] for x, y in q.exterior.coords] for q in ps if q.area > 1e-6]
    fr = [{"id": int(x.id), "name": x.name_, "year": int(x.year), "acres": int(round(x.acres)), "rings": rings(x.geom)}
          for x in s_.assign(name_=s_["name"], acres=s_.poly_GISAcres, geom=s_.geometry)[["id", "name_", "year", "acres", "geom"]].itertuples()]
    save("fires.json", {"meta": {"built": BUILT, "sources": [{"name": "National Interagency Fire Center, WFIGS interagency fire perimeters", "url": row["page_url"], "pulled": row["date_pulled"]}],
         "notes": "Wildfires of 300 acres or more that started in New Mexico since January 1, 2021 (prescribed burns left out; older records are incomplete). Hermits Peak and Calf Canyon (2022) burned together and are one entry, with the official total for both. "
                  "rows: ZIP areas where a fire burned at least 1% of the area or 640 acres. Outlines are simplified to about 100 m. "
                  "Being outside a burned area doesn't mean no flood risk: water and mud can run far past it. Fires that started in another state are not listed."},
         "fires": fr, "rows": rows})
    QA["fires"] = dict(records=n0, fires=len(fr), zips=len(rows), largest=[(f["name"], f["year"], f["acres"]) for f in sorted(fr, key=lambda f: -f["acres"])[:6]])


def oil_gas():
    import geopandas as gpd, numpy as np
    pts, src = [], None
    for k in ("oil", "gas"):
        p, src = raw(f"ocd_active_{k}_NM.geojson")
        for ft in json.loads(p.read_text())["features"]:
            a, gm = ft["properties"], ft.get("geometry")
            la, lo = (gm["coordinates"][1], gm["coordinates"][0]) if gm and gm.get("coordinates") else (a.get("latitude"), a.get("longitude"))
            if la and lo and 31 < la < 37.1 and -109.2 < lo < -102.9:
                pts.append((a.get("API"), round(la, 4), round(lo, 4)))
    n0 = len(pts)
    pts = list({x[0] or i: x for i, x in enumerate(pts)}.values())       # one well can be listed as both oil and gas
    g = gpd.GeoDataFrame({"i": range(len(pts))}, geometry=gpd.points_from_xy([x[2] for x in pts], [x[1] for x in pts]), crs=WGS84).to_crs(ALBERS)
    zc = gpd.read_file(WORK / "zcta_st.gpkg")[["zcta", "geometry"]]
    j = gpd.sjoin(g, zc, predicate="within")
    n = j.groupby("zcta").size()
    m = {"built": BUILT, "sources": [{"name": "New Mexico Oil Conservation Division wells (EMNRD), as served by the New Mexico Environment Department", "url": src["page_url"], "pulled": src["date_pulled"]}],
         "notes": "Oil and gas wells the state's list marks active. Permitted, new, plugged and temporarily closed wells are left out, and so are tanks, flares, pipelines and compressor stations. "
                  "Well spots are approximate. A count is not a measurement of air or water. Wells across the state line are not included."}
    save("oil-gas.json", {"meta": m, "total": len(pts), "rows": [{"zcta": z, "wells": int(c)} for z, c in n.items()]})
    # points as whole numbers (degrees x 10,000), sorted by latitude, for counting around a map pin on the phone
    q = sorted((int(round(x[1] * 1e4)), int(round(x[2] * 1e4))) for x in pts)
    save("oil-gas-points.json", {"meta": m, "lat": [a for a, _ in q], "lon": [b for _, b in q]})
    QA["oil_gas"] = dict(points=n0, wells=len(pts), zips=len(n), in_no_zip=len(pts) - len(j))


def main():
    IDS = water_systems_v4()
    zips = {r["zcta"] for r in json.loads((SITE / "zcta.json").read_text())["rows"]}
    water_limits(); pfas(IDS); flood_claims(zips); counties(); towns(); fires(); oil_gas()
    (WORK / "extras_qa.json").write_text(json.dumps(QA, indent=1, default=str))
    print("  extras QA:", json.dumps(QA, default=str)[:1500])


if __name__ == "__main__":
    main()
