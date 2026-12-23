"""Step G (Louisiana): the files Texas got in later jobs, built the same way, plus LDH water grades.

- water-systems.json: v4 fields (phone, violation status/fixed, history), logic ported from pipeline-v4/scripts/build_v4.py
- water-limits.json: empty (no statewide Louisiana list of restrictions/outages found)
- pfas.json: EPA UCMR 5 (national file already downloaded for Texas v4)
- flood-claims.json: FEMA NFIP claims, state eq 'LA'
- water-grades.json: LDH 2025 community water system grades, read from LDH's statewide PDF
- counties.json: parish outlines from the us-atlas package the site already uses
- towns.json: Census Gazetteer places (make_towns.py)
Run after export_site.py. Reads only; writes into site-data/LA/site/.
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
        {"name": "Louisiana Department of Health, drinking water pages checked (no statewide list of water restrictions or outages found)",
         "url": "https://ldh.la.gov/watergrade", "pulled": BUILT}],
         "notes": "No statewide list found: Louisiana has no statewide list of water restrictions or outages like Texas's TCEQ list. "
                  "The LDH page checked is listed in sources. rows is empty on purpose."}, "rows": []})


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
         "url": "https://www.epa.gov/dwucmr/occurrence-data-unregulated-contaminant-monitoring-rule", "pulled": "2026-12-23"}],
         "notes": f"{ST_NAME} PWSIDs, the 29 UCMR 5 PFAS only (lithium excluded). Results converted from ug/L to ppt (x1000). "
                  "Only results with sign '=' count as found; '<' (below the reporting level) leaves the max null. "
                  "samples = distinct sample events (facility, sample point, collection date, event code). "
                  f"last_sample = latest collection date. Includes every {ST_NAME} system EPA lists, not only community systems."}, "rows": rows})
    over = lambda r: max(r["pfoa_max_ppt"] or 0, r["pfos_max_ppt"] or 0) > 4
    QA["pfas"] = dict(rows=len(rows), any_found=sum(r["any_found"] for r in rows), over_4ppt=sum(map(over, rows)),
                      in_water_systems=sum(r["pwsid"] in IDS for r in rows))


def flood_claims(zips):
    p, row = raw("la_claims.json")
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


GRADE_ROW = re.compile(r"^\s*(\d+)\s+([A-Z][A-Z .'-]+?)\s{2,}(LA\d{7})\s+(.+?)\s{2,}(\d{1,3})\s+([A-F])\s*$")


def water_grades(IDS):
    """Statewide LDH listing, PDF only. Accepted only if every numbered row parses and numbers run 1..N."""
    p, row = raw("2025_GradeListing_byParish.pdf")
    txt = subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, text=True, check=True).stdout
    rows, unparsed = [], []
    for line in txt.splitlines():
        m = GRADE_ROW.match(line)
        if m:
            rows.append((int(m.group(1)), m.group(2).strip(), m.group(3), m.group(4).strip(), int(m.group(5)), m.group(6)))
        elif re.search(r"LA\d{7}", line):
            unparsed.append(line.strip())
    nums = [r[0] for r in rows]
    ok = not unparsed and nums == list(range(1, len(nums) + 1)) and len({r[2] for r in rows}) == len(rows)
    QA["water_grades"] = dict(rows=len(rows), unparsed_lines=unparsed[:10], numbering_ok=nums == list(range(1, len(nums) + 1)),
                              duplicate_pwsids=len(rows) - len({r[2] for r in rows}), in_water_systems=sum(r[2] in IDS for r in rows),
                              grades=dict(collections.Counter(r[5] for r in rows)), written=ok)
    if not ok:
        print("  water-grades.json NOT written: PDF did not parse cleanly", QA["water_grades"])
        return
    save("water-grades.json", {"meta": {"built": BUILT, "sources": [{"name": "Louisiana Department of Health, 2025 Community Public Water System Grades (statewide listing by parish, PDF)",
         "url": "https://ldh.la.gov/watergrade", "pulled": row["date_pulled"]}],
         "notes": f"Read from LDH's PDF with pdftotext; all {len(rows)} numbered rows parsed and the numbering runs 1-{len(rows)} with no gaps. "
                  "LDH grades every community water system A-F each year under Act 98 (2021); score is LDH's points total (can exceed 100 with extra credit). "
                  "LDH posts the grades as a PDF only, not a spreadsheet."},
         "rows": [{"pwsid": r[2], "year": 2025, "grade": r[5], "score": r[4]} for r in sorted(rows, key=lambda r: r[2])]})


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


def main():
    IDS = water_systems_v4()
    zips = {r["zcta"] for r in json.loads((SITE / "zcta.json").read_text())["rows"]}
    water_limits(); pfas(IDS); flood_claims(zips); water_grades(IDS); counties(); towns()
    (WORK / "extras_qa.json").write_text(json.dumps(QA, indent=1, default=str))
    print("  extras QA:", json.dumps(QA, default=str)[:1500])


if __name__ == "__main__":
    main()
