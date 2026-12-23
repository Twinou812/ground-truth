"""Step G (Texas): the files Texas got in later jobs (JOB6 / pipeline-v4/scripts/build_v4.py), now part of the pipeline
so a monthly refresh rebuilds them. Same code as pipeline-la/extras.py except where Texas differs:

- water-systems.json: phone, violation status/fixed, history (quarters in violation, formal actions, serious violator)
- water-limits.json: TCEQ's list of systems limiting water use (page saved in pipeline-v4/raw/tceq/droughtw.html)
- pfas.json: EPA UCMR 5
- flood-claims.json: FEMA NFIP claims, state eq 'TX' (pipeline-v4/raw/fema/tx_claims.json)
- counties.json: county outlines from the us-atlas package (same meta as the app's scripts/make-counties.mjs)
- towns.json: Census Gazetteer places (make_towns.py)
Every per-system count is keyed on PWSID: EPA reuses VIOLATION_IDs and ENFORCEMENT_IDs between systems.
Run after export_site.py. Reads only; writes into site-data/TX/site/.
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


def file_date(p):
    """Date our copy of a file not listed in MANIFEST.csv was downloaded (its file date)."""
    return dt.date.fromtimestamp(Path(p).stat().st_mtime).isoformat()


def save(name, obj):
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    assert '"sample":true' not in s
    (SITE / name).write_text(s)
    print(f"  wrote {(SITE / name).relative_to(ROOT)} ({len(s.encode())/1e6:.2f} MB)")


def echo_rows(z, member):
    for r in csv.DictReader(io.TextIOWrapper(z.open(member), encoding="latin-1")):
        if r["PWSID"].startswith(ST):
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
                                  "url": "https://echo.epa.gov/files/echodownloads/SDWA_system_search_download.zip", "pulled": file_date(ss_zip)})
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


STAGE = {"V": "Voluntary (V)", "M1": "Mandatory, limited watering schedule (M1)",
         "M2": "Mandatory, hand-held hose only (M2)", "M3": "Mandatory, no outside watering (M3)"}


def water_limits(IDS):
    import html
    page = V4RAW / "tceq/droughtw.html"
    t = page.read_text(encoding="utf-8", errors="replace")
    gen = re.search(r"Report generated ([A-Z][a-z]+ \d+, \d{4})", t)
    tbl = t[t.find("<table"):t.find("</table>")]
    cell = lambda c: html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", c))).strip()
    lim, all_rows = {}, 0
    for tr in re.findall(r"<tr.*?</tr>", tbl, flags=re.S):
        c = [cell(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, flags=re.S)]
        if len(c) < 6 or not re.fullmatch(r"TX\d{7}", c[0]):
            continue
        all_rows += 1
        rep = d(c[3])
        if not rep:
            continue
        row = {"pwsid": c[0], "stage": STAGE.get(c[4], c[4] or None), "priority": c[5] or None, "reported": rep.isoformat()}
        if c[0] not in lim or row["reported"] > lim[c[0]]["reported"]:
            lim[c[0]] = row
    kept = sorted((r for p, r in lim.items() if p in IDS), key=lambda r: (r["reported"], r["pwsid"]), reverse=True)
    save("water-limits.json", {"meta": {"built": BUILT, "sources": [{"name": "TCEQ: Texas public water systems limiting water use to avoid shortages",
         "url": "https://www.tceq.texas.gov/drinkingwater/trot/droughtw.html", "pulled": file_date(page)}],
         "notes": f"TCEQ report generated {gen.group(1) if gen else 'unknown'}; systems self-report since 2025-01-01. One row per system (latest Date Notified). "
                  "stage = TCEQ stage code in words (V voluntary; M1 limited watering schedule; M2 hand-held hose only; M3 no outside watering). "
                  "priority = TCEQ's priority words (e.g. Outage, <45-day supply, Greater than 180-day supply). "
                  "Only systems in water-systems.json (active community systems) are kept."}, "rows": kept})
    QA["water_limits"] = dict(page_rows=all_rows, page_systems=len(lim), rows=len(kept),
                              outages=sum(1 for r in kept if "outage" in (r["priority"] or "").lower()))


def pfas(IDS):
    agg, names = {}, set()
    with zipfile.ZipFile(V4RAW / "ucmr5/ucmr5-occurrence-data.zip") as z:
        f = io.TextIOWrapper(z.open("UCMR5_All.txt"), encoding="latin-1")
        h = f.readline().rstrip("\n").split("\t")
        ix = {k: h.index(k) for k in h}
        for line in f:
            c = line.rstrip("\n").split("\t")
            if not c[ix["PWSID"]].startswith(ST):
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
         "url": "https://www.epa.gov/dwucmr/occurrence-data-unregulated-contaminant-monitoring-rule", "pulled": file_date(V4RAW / "ucmr5/ucmr5-occurrence-data.zip")}],
         "notes": f"{ST_NAME} PWSIDs, the 29 UCMR 5 PFAS only (lithium excluded). Results converted from ug/L to ppt (x1000). "
                  "Only results with sign '=' count as found; '<' (below the reporting level) leaves the max null. "
                  "samples = distinct sample events (facility, sample point, collection date, event code). "
                  f"last_sample = latest collection date. Includes every {ST_NAME} system EPA lists, not only community systems."}, "rows": rows})
    over = lambda r: max(r["pfoa_max_ppt"] or 0, r["pfos_max_ppt"] or 0) > 4
    QA["pfas"] = dict(rows=len(rows), any_found=sum(r["any_found"] for r in rows), over_4ppt=sum(map(over, rows)),
                      in_water_systems=sum(r["pwsid"] in IDS for r in rows))


def flood_claims(zips):
    p = V4RAW / "fema/tx_claims.json"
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
    js = ROOT / "pipeline" / "make_counties.mjs"
    subprocess.run(["node", str(js), ST_FIPS, str(out)], check=True)
    n = len(json.loads(out.read_text())["features"])
    QA["counties"] = n
    print(f"  wrote {out.relative_to(ROOT)} ({n} counties or parishes)")


def towns():
    p, row = raw(f"2026_gaz_place_{ST_FIPS}")
    out = SITE / "towns.json"
    subprocess.run(["python3", "-I", str(ROOT / "pipeline" / "make_towns.py"), str(p), str(out), row["file_url"], ST_NAME], check=True)
    QA["towns"] = len(json.loads(out.read_text())["rows"])


def main():
    IDS = water_systems_v4()
    zips = {r["zcta"] for r in json.loads((SITE / "zcta.json").read_text())["rows"]}
    water_limits(IDS); pfas(IDS); flood_claims(zips); counties(); towns()
    (WORK / "extras_qa.json").write_text(json.dumps(QA, indent=1, default=str))
    print("  extras QA:", json.dumps(QA, default=str)[:1500])


if __name__ == "__main__":
    main()
