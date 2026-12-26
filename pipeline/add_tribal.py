"""Adds the water systems on tribal land that EPA numbers without the state's letters (pipeline/tribal_systems.csv).

usage: .venv/bin/python -I pipeline/add_tribal.py <TX|LA> [site dir]     (default site dir: site-data/<state>/site)

Why: Texas's and Louisiana's lists are made from numbers that start with TX or LA. EPA oversees tribal systems itself and
numbers them 06..., so the lists left them out. build_all.py runs this after publish.py; it can also be run on files that
are already published.

What it keeps the same: every row already in the files. New rows go at the end, and nothing else is rewritten. The build
date isn't moved: the 5-year window, the 12 quarters and "ended by" dates are read from the published file's own meta
(built, window_start), so the new rows cover exactly the same time as the old ones.

How it checks itself: it works out every system in the published file again with the same code and compares. A few
differences are printed; more than 1 in 100 stops the script before anything is written.
No area map is added. The systems are matched to ZIP codes by the tribe's land or address (the csv's basis column).
"""
import collections, csv, datetime as dt, io, json, re, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from water import NOT_WATER, PLAIN, SOURCE as SOURCE_WORDS

ROOT = HERE.parent
V4RAW = ROOT / "pipeline-v4" / "raw"
csv.field_size_limit(10**9)
SOURCE = {"GW": "ground", "GU": "ground", "SW": "surface", "SWP": "purchased", "GWP": "purchased", "GUP": "purchased"}
ISSUE = {"fluoride": {"1025"}, "arsenic": {"1005"}, "nitrate": {"1040", "1041", "1038"}}
NOTE = " Also included: active community water systems on tribal land that EPA numbers without the state's letters ({ids}); EPA oversees them, not the state."
ZNOTE = (" match=community: a system on tribal land, tied to the ZIP code of the tribe's land or address (pipeline/tribal_systems.csv), not by a map of its pipes; "
         "places says who it serves.")
assert set(SOURCE) == set(SOURCE_WORDS)


def day(s):
    try:
        return dt.datetime.strptime((s or "").strip(), "%m/%d/%Y").date()
    except ValueError:
        return None


def number(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def years_before(d, n):
    try:
        return d.replace(year=d.year - n)
    except ValueError:
        return d.replace(year=d.year - n, day=28)


def sdwa_zip():
    with open(ROOT / "data/raw/MANIFEST.csv") as f:
        rows = [r for r in csv.DictReader(f) if r["status"] == "ok" and "SDWA_latest_downloads.zip" in r["file_path"]]
    return ROOT / sorted(rows, key=lambda r: r["date_pulled"])[-1]["file_path"]


def quarters(built):
    """The last 12 complete calendar quarters before the build date, oldest first."""
    qs, y, q = [], built.year, (built.month - 1) // 3
    for _ in range(12):
        q -= 1
        if q < 0:
            q, y = 3, y - 1
        qs.append((dt.date(y, 3 * q + 1, 1), dt.date(y + (q == 3), (3 * q + 3) % 12 + 1, 1) - dt.timedelta(days=1)))
    return qs[::-1]


def work_out(z, ss_zip, ids, built, window):
    """Rows for these systems, in the published shape and by the rules of water.py, export_site.py, extras.py and publish.py."""
    read = lambda m: (r for r in csv.DictReader(io.TextIOWrapper(z.open(m), encoding="latin-1")))
    cname, rname = {}, {}
    for r in read("SDWA_REF_CODE_VALUES.csv"):
        {"CONTAMINANT_CODE": cname, "RULE_CODE": rname}.get(r["VALUE_TYPE"], {})[r["VALUE_CODE"]] = r["VALUE_DESCRIPTION"]

    def contaminant(code, viol):
        if code == "8000" and viol == "1A":
            return "E. coli bacteria (total coliform rule)"
        if (code, viol) in NOT_WATER:
            return NOT_WATER[code, viol]
        if code in PLAIN:
            return PLAIN[code]
        n = (cname.get(code) or code or "").strip()
        return n.capitalize() if n.isupper() else n

    pws = {}
    for r in read("SDWA_PUB_WATER_SYSTEMS.csv"):
        if r["PWSID"] in ids and (r["PWSID"] not in pws or r["SUBMISSIONYEARQUARTER"] > pws[r["PWSID"]]["SUBMISSIONYEARQUARTER"]):
            pws[r["PWSID"]] = r
    qs = quarters(built)
    viol, seen_h, seen, vq = collections.defaultdict(list), set(), set(), collections.defaultdict(set)
    codes, enf = set(), []
    for r in read("SDWA_VIOLATIONS_ENFORCEMENT.csv"):
        p, vid = r["PWSID"], r["VIOLATION_ID"]
        if p not in ids:
            continue
        if r["ENF_ACTION_CATEGORY"] == "Formal":
            codes.add(r["ENFORCEMENT_ACTION_TYPE_CODE"])
        if r["ENFORCEMENT_ID"]:
            enf.append((p, r["ENFORCEMENT_ID"], r["ENFORCEMENT_ACTION_TYPE_CODE"], r["ENF_ACTION_CATEGORY"], day(r["ENFORCEMENT_DATE"])))
        if r["IS_HEALTH_BASED_IND"] == "Y" and (p, vid) not in seen_h:
            seen_h.add((p, vid))
            b = day(r["NON_COMPL_PER_BEGIN_DATE"])
            if b and b >= window:
                rtc = r["VIOLATION_STATUS"] in ("Resolved", "Archived")
                e, f = day(r["NON_COMPL_PER_END_DATE"]), day(r["CALCULATED_RTC_DATE"])
                viol[p].append(((b, vid), r["CONTAMINANT_CODE"], {
                    "contaminant": contaminant(r["CONTAMINANT_CODE"], r["VIOLATION_CODE"]), "rule": rname.get(r["RULE_CODE"], r["RULE_CODE"]), "begin": b.isoformat(),
                    "end": (e.isoformat() if e else None) if rtc else "open", "returned_to_compliance": rtc,
                    "status": r["VIOLATION_STATUS"] or None, "fixed": f.isoformat() if rtc and f else None}))
        if (p, vid) in seen:
            continue
        seen.add((p, vid))
        b = day(r["COMPL_PER_BEGIN_DATE"])
        if not b:
            continue
        e = day(r["COMPL_PER_END_DATE"]) or (built if r["VIOLATION_STATUS"] in ("Unaddressed", "Addressed") else (day(r["CALCULATED_RTC_DATE"]) or b))
        for i, (qa, qb) in enumerate(qs):
            if b <= qb and e >= qa:
                vq[p].add(i)
    # Which action codes count as formal is learned from every system in the file being checked, as extras.py does.
    formal = collections.defaultdict(set)
    for p, eid, code, cat, d in enf:
        if d and years_before(built, 5) <= d <= built and (cat == "Formal" or (not cat and code in codes)):
            formal[p].add(eid)
    best = {}
    for r in read("SDWA_LCR_SAMPLES.csv"):
        e = day(r["SAMPLING_END_DATE"])
        if r["PWSID"] in ids and r["CONTAMINANT_CODE"] in ("PB90", "CU90") and e and e <= built:
            sar = number(r["SAR_ID"])
            key = (e, day(r["SAMPLING_START_DATE"]) or dt.date.min, sar if sar is not None else float("-inf"))
            k = (r["PWSID"], r["CONTAMINANT_CODE"])
            if k not in best or key >= best[k][0]:
                best[k] = (key, number(r["SAMPLE_MEASURE"]))
    serious = {}
    with zipfile.ZipFile(ss_zip) as sz:
        for r in csv.DictReader(io.TextIOWrapper(sz.open("SDWA_SYSTEM_SEARCH.csv"), encoding="latin-1")):
            if r["PWSID"] in ids:
                serious[r["PWSID"]] = r["SERIOUS_VIOLATOR"].strip() == "Yes"

    def phone(s):
        n = re.sub(r"\D", "", s or "")
        n = n[1:] if len(n) == 11 and n.startswith("1") else n
        return None if len(n) != 10 or n[0] in "01" or len(set(n)) == 1 else n

    out = {}
    for p, r in pws.items():
        if r["PWS_TYPE_CODE"] != "CWS" or r["PWS_ACTIVITY_CODE"] != "A":
            continue
        row = {"pwsid": p, "name": (r["PWS_NAME"] or "").strip(), "population": int(r["POPULATION_SERVED_COUNT"] or 0)}
        if r["PRIMARY_SOURCE_CODE"] in SOURCE:
            row["source"] = SOURCE[r["PRIMARY_SOURCE_CODE"]]
        vs = sorted(viol[p], key=lambda v: v[0], reverse=True)
        row["violations_5y"] = [v[2] for v in vs]
        if (p, "PB90") in best:
            (e, *_), v = best[(p, "PB90")]
            row["lead_copper"] = {"lead_90th_ppb": None if v is None else round(v * 1000, 1), "period_end": e.isoformat(), "lead_above_action": v is not None and v * 1000 > 15}
            if (p, "CU90") in best and best[(p, "CU90")][0][0] == e:
                c = best[(p, "CU90")][1]
                row["lead_copper"].update(copper_90th_mgl=None if c is None else round(c, 3), copper_above_action=c is not None and c > 1.3)
        got = {v[1] for v in vs}
        for k in ("fluoride", "arsenic", "nitrate"):
            row[f"has_{k}_issue"] = bool(got & ISSUE[k])
        row["phone"] = phone(r["PHONE_NUMBER"]) if row["population"] > 500 else None
        row["history"] = {"quarters_with_violations_3y": len(vq[p]), "formal_actions_5y": len(formal[p])}
        if p in serious:
            row["history"]["serious_violator"] = serious[p]
        out[p] = row
    return out


def pfas_rows(ids):
    """EPA's UCMR 5 results for these systems, by extras.py's rules (29 PFAS, lithium left out, ug/L to ppt)."""
    agg = {}
    with zipfile.ZipFile(V4RAW / "ucmr5/ucmr5-occurrence-data.zip") as z:
        f = io.TextIOWrapper(z.open("UCMR5_All.txt"), encoding="latin-1")
        h = f.readline().rstrip("\n").split("\t")
        ix = {k: h.index(k) for k in h}
        for line in f:
            c = line.rstrip("\n").split("\t")
            p = c[ix["PWSID"]]
            if p not in ids or c[ix["Contaminant"]].lower() == "lithium":
                continue
            a = agg.setdefault(p, {"ev": set(), "PFOA": None, "PFOS": None, "found": False, "last": None})
            d = day(c[ix["CollectionDate"]])
            a["ev"].add((c[ix["FacilityID"]], c[ix["SamplePointID"]], c[ix["CollectionDate"]], c[ix["SampleEventCode"]]))
            if d and (a["last"] is None or d > a["last"]):
                a["last"] = d
            if c[ix["AnalyticalResultsSign"]] == "=" and c[ix["AnalyticalResultValue"]]:
                a["found"] = True
                k, v = c[ix["Contaminant"]], float(c[ix["AnalyticalResultValue"]]) * 1000
                if k in ("PFOA", "PFOS") and (a[k] is None or v > a[k]):
                    a[k] = v
    r2 = lambda x: None if x is None else round(x, 2)
    return {p: {"pwsid": p, "samples": len(a["ev"]), "pfoa_max_ppt": r2(a["PFOA"]), "pfos_max_ppt": r2(a["PFOS"]), "any_found": a["found"],
                "last_sample": a["last"].isoformat() if a["last"] else None} for p, a in agg.items()}


def compare(what, published, mine, skip=()):
    """Every published row against the same row worked out again. Stops when more than 1 in 100 differ."""
    diffs = []
    for r in published:
        a, b = ({k: v for k, v in (x or {}).items() if k not in skip} for x in (r, mine.get(r["pwsid"])))
        if a != b:
            diffs.append((r["pwsid"], {k: (a.get(k), b.get(k)) for k in a.keys() | b.keys() if a.get(k) != b.get(k)}))
    print(f"  {what}: {len(published) - len(diffs)} of {len(published)} published rows come out the same when worked out again")
    for p, d in diffs[:10]:
        print(f"    differs: {p} {json.dumps(d, ensure_ascii=False)[:400]}")
    if len(diffs) > max(1, len(published) // 100):
        sys.exit(f"add_tribal: {len(diffs)} {what} rows differ, so the new rows can't be trusted. Nothing was written.")


def dump(o):
    return json.dumps(o, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def main(argv):
    st = argv[0].upper()
    site = Path(argv[1]) if len(argv) > 1 else ROOT / "site-data" / st / "site"
    with open(HERE / "tribal_systems.csv", encoding="utf-8") as f:
        add = {r["pwsid"]: r for r in csv.DictReader(f) if r["state"] == st}
    load = lambda n: json.loads((site / n).read_text(encoding="utf-8"))
    ws, zw, pf, zc = load("water-systems.json"), load("zcta-water.json"), load("pfas.json"), load("zcta.json")
    for n, o in (("water-systems.json", ws), ("zcta-water.json", zw), ("pfas.json", pf)):
        if (site / n).read_text(encoding="utf-8") != dump(o):
            sys.exit(f"add_tribal {st}: {n} isn't written the way the pipeline writes it, so old rows can't be kept exactly. Nothing was written.")
    have = {r["pwsid"] for r in ws["rows"]}
    if add.keys() & have:
        sys.exit(f"add_tribal {st}: already in the file: {sorted(add.keys() & have)}. Nothing was written.")
    built, window = (dt.date.fromisoformat(ws["meta"][k]) for k in ("built", "window_start"))
    print(f"add_tribal {st}: published {built}, 5-year window from {window}; both stay as they are")
    with open(HERE / "name_overrides.csv", encoding="utf-8") as f:
        names = {r["pwsid"].strip(): r["name"].strip() for r in csv.DictReader(f)}

    z = zipfile.ZipFile(sdwa_zip())
    rows = work_out(z, V4RAW / "echo/SDWA_system_search_download.zip", have | add.keys(), built, window)
    for p, r in rows.items():
        r["name"] = names.get(p, r["name"])
    compare("water system", ws["rows"], rows, skip=("boundary_type",))
    missing = sorted(add.keys() - rows.keys())
    if missing:
        sys.exit(f"add_tribal {st}: not an active community system in EPA's file any more: {missing}. Nothing was written.")
    pr = pfas_rows({r["pwsid"] for r in pf["rows"]} | add.keys())
    compare("PFAS", pf["rows"], pr)

    before = {n: dump(o["rows"]) for n, o in (("ws", ws), ("pf", pf))}
    links = {r["zcta"]: dump(r) for r in zw["rows"]}
    ids = ", ".join(sorted(add))
    ws["rows"] += [rows[p] for p in sorted(add)]
    ws["meta"]["notes"] += NOTE.format(ids=ids)
    pf["rows"] += [pr[p] for p in sorted(add) if p in pr]
    if add.keys() & pr.keys():
        pf["meta"]["notes"] += NOTE.format(ids=", ".join(sorted(add.keys() & pr.keys())))
    zips = {r["zcta"] for r in zc["rows"]}
    byzip = {r["zcta"]: r for r in zw["rows"]}
    changed = set()
    for p in sorted(add):
        for q in add[p]["zips"].split():
            if q not in zips:
                sys.exit(f"add_tribal {st}: ZIP {q} for {p} isn't in zcta.json. Nothing was written.")
            if q not in byzip:
                byzip[q] = {"zcta": q, "systems": []}
                zw["rows"].append(byzip[q])
            byzip[q]["systems"].append({"pwsid": p, "match": "community", "places": [add[p]["serves_en"]], "places_es": [add[p]["serves_es"]]})
            changed.add(q)
    zw["meta"]["notes"] += ZNOTE

    # Proof that the old rows didn't move, on the exact text that will be written.
    out = {"water-systems.json": dump(ws), "zcta-water.json": dump(zw), "pfas.json": dump(pf)}
    assert before["ws"][:-1] in out["water-systems.json"] and before["pf"][:-1] in out["pfas.json"]
    assert all(dump(r) == links[r["zcta"]] for r in zw["rows"] if r["zcta"] not in changed)
    assert all(dump(byzip[q]).startswith(links[q][:-2]) for q in changed if q in links)
    for n, s in out.items():
        (site / n).write_text(s, encoding="utf-8")
    for p in sorted(add):
        print("  added", dump(rows[p]))
        print("        PFAS tests:", dump(pr[p]) if p in pr else "none in EPA's UCMR 5 file", "| ZIP", add[p]["zips"])
    print(f"  ZIP rows with a new system: {sorted(changed)}; every other row is unchanged")


if __name__ == "__main__":
    main(sys.argv[1:])
