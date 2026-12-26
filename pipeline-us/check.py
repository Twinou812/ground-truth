"""Counts everything again straight from EPA's national file and compares it with the built files. Any difference is a FAIL.

usage: .venv/bin/python -I pipeline-us/check.py [states...]       (default: every state that is built)

Written apart from the build: csv module only, no pandas, one pass over EPA's raw zip, and only the list of which state a tribal system is in is shared.
For each state: the list of active community systems; every system's health-based violations of the last five years and how many are still open;
every lead 90th percentile; every system's formal actions. For the country: every active community system is in exactly one state.
"""
import collections, csv, datetime as dt, io, json, os, re, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("GT_ROOT") or HERE.parent)
sys.path.insert(0, str(HERE))
from states import INFO, LIVE
csv.field_size_limit(10**9)


def day(s):
    try:
        return dt.datetime.strptime((s or "").strip(), "%m/%d/%Y").date()
    except ValueError:
        return None


def back(d, n):
    try:
        return d.replace(year=d.year - n)
    except ValueError:
        return d.replace(year=d.year - n, day=28)


def site(st):
    return ROOT / ("us-compare" if st in LIVE else "site-data") / st / "site"


def main(argv):
    sts = argv or [s for s in INFO if (site(s) / "water-systems.json").exists()]
    pub = {s: json.loads((site(s) / "water-systems.json").read_text(encoding="utf-8")) for s in sts}
    built = {s: dt.date.fromisoformat(pub[s]["meta"]["built"]) for s in sts}
    with open(ROOT / "data/work/US/_split/tribal-assign.csv", encoding="utf-8", newline="") as f:
        lst = list(csv.DictReader(f))
    assert len({r["pwsid"] for r in lst}) == len(lst), "a system is listed twice"
    given = {r["pwsid"]: r["state"] for r in lst}
    where = lambda p: p[:2] if p[:2] in INFO else given.get(p, "?")
    with open(ROOT / "data/raw/MANIFEST.csv", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["status"] == "ok" and "SDWA_latest_downloads.zip" in r["file_path"]]
    z = zipfile.ZipFile(ROOT / max(rows, key=lambda r: r["date_pulled"])["file_path"])

    def read(m):
        rd = csv.reader(io.TextIOWrapper(z.open(m), encoding="latin-1", newline=""))
        return {c: i for i, c in enumerate(next(rd))}, rd

    ix, rd = read("SDWA_PUB_WATER_SYSTEMS.csv")
    scope = collections.defaultdict(dict)
    for r in rd:
        if r[ix["PWS_TYPE_CODE"]] == "CWS" and r[ix["PWS_ACTIVITY_CODE"]] == "A":
            scope[where(r[ix["PWSID"]])][r[ix["PWSID"]]] = int(float(r[ix["POPULATION_SERVED_COUNT"]] or 0))
    total = sum(map(len, scope.values()))
    print(f"EPA's file: {total:,} active community systems. In no state: {len(scope.get('?', {})) + len(scope.get('', {}))} {sorted({**scope.get('?', {}), **scope.get('', {})})[:20]}")

    ix, rd = read("SDWA_VIOLATIONS_ENFORCEMENT.csv")
    c = [ix[k] for k in ("PWSID", "VIOLATION_ID", "IS_HEALTH_BASED_IND", "NON_COMPL_PER_BEGIN_DATE", "VIOLATION_STATUS", "ENFORCEMENT_ID", "ENFORCEMENT_ACTION_TYPE_CODE", "ENF_ACTION_CATEGORY", "ENFORCEMENT_DATE")]
    inside = {p: s for s in sts for p in scope[s]}
    seen, n, opn, codes, enf = set(), collections.Counter(), collections.Counter(), collections.defaultdict(set), collections.defaultdict(set)
    for r in rd:
        p = r[c[0]]
        st = inside.get(p)
        if not st:
            continue
        if r[c[7]] == "Formal":
            codes[st].add(r[c[6]])
        if r[c[5]]:
            d = day(r[c[8]])
            if d and back(built[st], 5) <= d <= built[st]:
                enf[p].add((r[c[5]], r[c[6]], r[c[7]]))
        if r[c[2]] == "Y" and (p, r[c[1]]) not in seen:
            b = day(r[c[3]])
            if b and b >= back(built[st], 5):
                seen.add((p, r[c[1]]))
                n[p] += 1
                opn[p] += r[c[4]] in ("Unaddressed", "Addressed")

    ix, rd = read("SDWA_LCR_SAMPLES.csv")
    c = [ix[k] for k in ("PWSID", "CONTAMINANT_CODE", "SAMPLING_END_DATE", "SAMPLING_START_DATE", "SAR_ID", "SAMPLE_MEASURE")]
    lead = {}
    for r in rd:
        st = inside.get(r[c[0]])
        if st and r[c[1]] == "PB90":
            e = day(r[c[2]])
            if e and e <= built[st]:
                try:
                    v = round(float(r[c[5]]) * 1000, 1)
                except ValueError:
                    v = None
                k = (e, day(r[c[3]]) or dt.date.min, float(r[c[4]]) if r[c[4]] else float("-inf"))
                if r[c[0]] not in lead or k >= lead[r[c[0]]][0]:
                    lead[r[c[0]]] = (k, v)

    fails = 0
    for st in sts:
        got = {r["pwsid"]: r for r in pub[st]["rows"]}
        bad = [f"missing {p}" for p in sorted(scope[st].keys() - got.keys())] + [f"not in EPA's list {p}" for p in sorted(got.keys() - scope[st].keys())]
        if len(got) != len(pub[st]["rows"]):
            bad.append("a system is listed twice")
        if pub[st]["meta"].get("window_start") != str(back(built[st], 5)):
            bad.append(f"window_start {pub[st]['meta'].get('window_start')}")
        for p in sorted(scope[st].keys() & got.keys()):
            r = got[p]
            mine = (scope[st][p], n[p], opn[p], len({e for e, code, cat in enf[p] if cat == "Formal" or (not cat and code in codes[st])}))
            theirs = (r["population"], len(r["violations_5y"]), sum(v["end"] == "open" for v in r["violations_5y"]), r["history"]["formal_actions_5y"])
            if mine != theirs:
                bad.append(f"{p}: EPA {mine}, built {theirs} (people, violations, open, formal actions)")
            lc = r.get("lead_copper")
            a = (lead[p][1], lead[p][0][0].isoformat()) if p in lead else None
            b = (lc["lead_90th_ppb"], lc["period_end"]) if lc else None
            if a != b and not (a and a[0] is None):
                bad.append(f"{p} lead: EPA {a}, built {b}")
        zw = json.loads((site(st) / "zcta-water.json").read_text(encoding="utf-8"))["rows"]
        links = {s["pwsid"] for r in zw for s in r["systems"]}
        if links - got.keys():
            bad.append(f"{len(links - got.keys())} systems in zcta-water.json aren't in water-systems.json")
        with open(site(st).parent / "unplaced.csv", encoding="utf-8", newline="") as f:
            left = {r["pwsid"] for r in csv.DictReader(f)}
        if got.keys() - links != left:
            bad.append(f"systems in no ZIP area and not in unplaced.csv: {sorted((got.keys() - links) ^ left)[:10]}")
        fails += bool(bad)
        t = sum(p[:2] not in INFO for p in got)
        # A report can only name these for the whole state. In Texas and Louisiana the system's number holds its county, and the app goes by that.
        numbered = {"TX": r"TX\d{7}$", "LA": r"LA1\d{6}$"}.get(st, r"(?!)")
        bare = sorted(p for p in left if got[p]["population"] and not got[p].get("counties_served") and not re.match(numbered, p))
        print(f"{st} {'FAIL' if bad else 'PASS'}: {len(got):,} systems ({t} tribal), {sum(scope[st].values()):,} people, {sum(n[p] for p in got):,} violations, {sum(opn[p] for p in got):,} open, {sum(p in lead for p in got):,} lead results, {len(left)} in no ZIP area ({sum(got[p]['population'] for p in left):,} people; {len(bare)} of them with no county to name them in: {', '.join(bare[:12]) or 'none'})")
        for x in bad[:20]:
            print("    " + x)
    print("EVERY STATE PASSES" if not fails else f"{fails} STATES FAIL")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
