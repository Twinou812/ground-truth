"""Adds the health violations that EPA files under rule code 500, "Not Regulated", to the files a state in the app already has.

usage, from the project's folder, after pipeline/older.py:
  .venv/bin/python -I pipeline/rule500.py fetch release/public/data NY [CA ...]     # downloads into data/raw/rule500/<today>/
  .venv/bin/python -I pipeline/rule500.py release/public/data NY [CA ...]           # says what it would do, writes nothing
  .venv/bin/python -I pipeline/rule500.py release/public/data NY [CA ...] --write

Why: water.py and older.py read EPA's big download (ECHO, SDWA_latest_downloads.zip). On December 27, 2026 rows that EPA's other public database,
Envirofacts, has under rule code 500 were missing from files built from it. These are mostly limits a state sets itself, like New York's for PFOA
and PFOS. EPA marks them health-based there. This takes them from Envirofacts, for every state at once, because a state's report also names systems
across its border.

What it adds, only for systems the files have:
- begun on or after the report's first day (meta.window_start): one entry in violations_5y for each violation, as water.py would;
- begun before it: into "older", worked out again by older.py's own code together with what EPA's big file has.
Nothing counts twice. A violation the big file has as health-based is left out here. So is one that stands beside a violation the big file has for the
same system, the same substance and the same first day: Arizona's AZ0408082 has each quarter over the radium limit once as radium-226 and -228 together,
under EPA's own rule, and once more as radium-228 alone, under rule code 500. It says how many of both there were, and how many rows with rule code 500
the big file has.

How Envirofacts' status letters are read (EPA's words: K "Known: for violations with populated compliance period end dates", O "Open: for violations
without compliance period end dates", R "Returned To Compliance", I "Inactivated: system was inactivated"):
  R  Resolved, ended with its period or on the day it returned to compliance, whichever came first
  K  Archived, ended with its period        O  Open        I  Archived
For an open one the big file says one word more: "Addressed" when a FORMAL enforcement action, like an order, stands against it, and "Unaddressed" when
none does (EPA's definitions, echo.epa.gov/tools/data-downloads/sdwa-download-summary). Envirofacts' violation table can't tell which. It has only the
number of the latest action of any kind, and that is mostly a reminder letter (LA1001001: SIE of December 27, 2024, and the big file rightly says
Unaddressed; LA1001025: an order, SFL, of March 17, 2026, and it says Addressed). So this says only Open, and the test below takes both words as open. No
report shows either word: the app looks at whether a violation is open, and whether it is Resolved.
The big file's words for the same violations are the test. For each state this reads every other health violation of the same years from Envirofacts,
too, and compares it with what the report lists. If fewer than 99 in 100 agree on system, first day, last day and status, it stops and writes
nothing. Then one of the two sources is newer, or this reading is wrong.
A violation with the same number, first day and last day in both sources counts as the same one even where the status differs (decided
December 29, 2026, as long as the difference is stated). Each of those, and each real difference, goes into the log, pipeline/status-differences.json, and
into "differs" of its system, so the report says it. `compare` writes the log for every state named and changes no data:
  .venv/bin/python -I pipeline/rule500.py compare release/public/data NC [TX ...]
EPA's dictionary (epa.gov, SDWIS federal reporting services data dictionary, read December 29, 2026) says K and O are both "still in noncompliance", so
"Addressed" in one and K in the other don't contradict each other: K only means the period has an end date.

The date it was read is kept with the rows and in the files (meta.rule500). A second run changes nothing. Run older.py again only on fresh files: it
would not know these rows, and stops.
"""
import collections, csv, datetime as dt, io, json, os, re, sys, time, urllib.request, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import older
from water import PLAIN

RAW = older.ROOT / "data/raw/rule500"
API = "https://data.epa.gov/efservice/VIOLATION"
SCOPE = "IS_HEALTH_BASED_IND/Y/PWS_TYPE_CODE/CWS/PWS_ACTIVITY_CODE/A"      # active community systems, as in the reports
KEEP = ("pwsid", "violation_id", "violation_code", "violation_category_code", "contaminant_code", "compliance_status_code", "compl_per_begin_date", "compl_per_end_date",
        "rtc_date", "latest_enforcement_id", "rule_code")
AGREE = 0.99
# Names for codes. 4109 is "Gross Alpha Particle Activity" in EPA's list of codes for this data (exchangenetwork.net, SDWA schema 2, "List Validations By
# Element"), read December 27, 2026. The others are that list's names in plain spelling. PFOA, PFOS and 1,4-dioxane aren't in it: EPA's rows show what they are.
NAMES = {"4109": PLAIN["4000"], "3000": PLAIN["3100"], "0100": "Turbidity", "1017": "Chloride", "1028": "Iron", "1030": "Lead", "1032": "Manganese", "1095": "Zinc", "1905": "Color", "1920": "Odor", "1930": "Total dissolved solids (TDS)",
         "2049": "1,4-Dioxane", "2210": "Chloromethane", "2214": "Bromomethane", "2216": "Chloroethane", "2251": "MTBE (a gasoline additive)", "2418": "1,2,4-Trimethylbenzene",
         "2650": "Dichloroethylene, total", "2805": "PFOS (a forever chemical)", "2806": "PFOA (a forever chemical)", "2997": "o-Xylene", "4002": "Gross alpha, incl. radon & U", "4100": "Gross beta particle activity"}
SAME = {"4020": PLAIN["4010"], "4030": PLAIN["4010"], "4002": PLAIN["4000"]}      # codes for a part of what EPA's own limit counts together
NO_CODE = "Treatment rule (EPA's record doesn't say which)"
RULE = "Not in EPA's national rules (rule code 500)"
NOTE = (" Health violations with EPA's rule code 500 (Not Regulated in EPA's national rules, such as a limit a state sets itself) come from EPA's Envirofacts database, "
        "table VIOLATION, read {read}: they weren't in the big download (pipeline/rule500.py).")


def get(url, tries=4):
    for a in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ground-truth-pipeline"}), timeout=300) as r:
                return json.loads(r.read())
        except Exception as e:  # noqa: BLE001
            if a == tries - 1:
                raise
            print(f"  trying again: {type(e).__name__}")
            time.sleep(10 * (a + 1))


def rows_of(path, page=1000):
    """Every row of one question, in pages. Stops unless the server's own count, and one row for each system and violation number, agree."""
    n = int(next(iter(get(f"{API}/{path}/COUNT/JSON")[0].values())))
    out = {}
    for a in range(0, n, page):
        for r in get(f"{API}/{path}/rows/{a}:{a + page - 1}/JSON"):
            r = {k.lower(): v for k, v in r.items()}
            out[r["pwsid"], str(r["violation_id"])] = {k: r.get(k) for k in KEEP}
    if len(out) != n:
        sys.exit(f"{path}: the server counts {n:,}, {len(out):,} different ones came. Nothing was saved")
    return list(out.values())


def first_day(data, st):
    return dt.date.fromisoformat(json.loads((data / st / "water-systems.json").read_text(encoding="utf-8"))["meta"]["window_start"])


def fetch(data, states):
    today = dt.date.today().isoformat()
    to = RAW / today
    to.mkdir(parents=True, exist_ok=True)
    jobs = {"rule500.json": f"RULE_CODE/500/{SCOPE}"}
    jobs |= {f"all-{st}.json": f"PRIMACY_AGENCY_CODE/{st}/{SCOPE}/COMPL_PER_BEGIN_DATE/%3E/{first_day(data, st) - dt.timedelta(days=1)}" for st in states}
    for name, path in jobs.items():
        if (to / name).exists():
            print(f"  {name}: already here"); continue
        rows = rows_of(path)
        tmp = to / (name + ".new")
        tmp.write_text(json.dumps({"read": today, "source": f"{API}/{path}", "rows": rows}, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, to / name)
        print(f"  {name}: {len(rows):,} rows")
    print("in", to)


def read(r):
    """One row of Envirofacts in the words of the big file: (begin, end or 'open' or None, status)."""
    day = lambda k: str(r[k])[:10] if r.get(k) else None
    b, e, c = day("compl_per_begin_date"), day("compl_per_end_date"), r["compliance_status_code"]
    if c == "O":
        return b, "open", "Open"
    if c == "R":
        return b, min((x for x in (e, day("rtc_date")) if x), default=None), "Resolved"
    if c in ("K", "I"):
        return b, e, "Archived"
    sys.exit(f"a status letter nobody has read the meaning of: {c!r} at {r['pwsid']}")


def name(r, cname):
    c = (r.get("contaminant_code") or "").strip()
    n = NAMES.get(c) or (older.name(c, r["violation_code"], cname) if c else NO_CODE)
    return f"A substance EPA's list gives no name for (code {c})" if re.fullmatch(r"[\dA-Z]{4}", n) else n


def big_file(path, wanted):
    """What the big file has: its names for codes, its health mark for each wanted (system, violation number), and how many rows with rule code 500, by state and mark."""
    with zipfile.ZipFile(path) as z:
        text = lambda m: io.TextIOWrapper(z.open(m), encoding="latin-1", newline="")
        cname = {r["VALUE_CODE"]: r["VALUE_DESCRIPTION"] for r in csv.DictReader(text("SDWA_REF_CODE_VALUES.csv")) if r["VALUE_TYPE"] == "CONTAMINANT_CODE"}
        rd = csv.reader(text("SDWA_VIOLATIONS_ENFORCEMENT.csv"))
        ix = {c: i for i, c in enumerate(next(rd))}
        p, v, h, rule = (ix[c] for c in ("PWSID", "VIOLATION_ID", "IS_HEALTH_BASED_IND", "RULE_CODE"))
        mark, seen = {}, {}
        for r in rd:
            k = (r[p], r[v])
            if k in wanted:
                mark[k] = r[h]
            if r[rule] == "500":
                seen[k] = r[h]
    return cname, mark, collections.Counter((k[0][:2], h) for k, h in seen.items())


def big_rows(path, wanted):
    """What the big file says of each wanted (system, violation number): first day, last day, status, contaminant code, violation code."""
    iso = lambda d: f"{d[6:]}-{d[:2]}-{d[3:5]}" if d else None
    out = {}
    with zipfile.ZipFile(path) as z:
        rd = csv.reader(io.TextIOWrapper(z.open("SDWA_VIOLATIONS_ENFORCEMENT.csv"), encoding="latin-1", newline=""))
        ix = {c: i for i, c in enumerate(next(rd))}
        p, v, *rest = (ix[c] for c in ("PWSID", "VIOLATION_ID", "NON_COMPL_PER_BEGIN_DATE", "NON_COMPL_PER_END_DATE", "VIOLATION_STATUS", "CONTAMINANT_CODE", "VIOLATION_CODE"))
        for r in rd:
            if (r[p], r[v]) in wanted:
                b, e, st, con, code = (r[i] for i in rest)
                out[r[p], r[v]] = (iso(b), iso(e), st, con, code)
    return out


def agree(st, rows, listed, big, cname):
    """The reading check: the other health violations of the same years, in both sources.
    (share of the report's found in Envirofacts, share the other way, the violations the two say something different about)"""
    word = lambda s: "Open" if s in older.OPEN else s
    a = collections.Counter((r["pwsid"], *read(r)) for r in rows if r["rule_code"] != "500" and r["pwsid"] in listed)
    b = collections.Counter((p, v["begin"], v["end"], word(v["status"])) for p, vs in listed.items() if p.startswith(st) for v in vs if v["rule"] != RULE)
    exact = sum((a & b).values())
    left_a, left_b, differs = a - b, b - a, []
    for r in rows:
        ka = (r["pwsid"], *read(r))
        x = big.get((r["pwsid"], str(r["violation_id"])))
        if r["rule_code"] == "500" or not x or not left_a[ka]:
            continue
        b1, e1, s1, con, code = x
        kb = (r["pwsid"], b1, "open" if s1 in older.OPEN else e1, word(s1))
        if not left_b[kb]:
            continue
        n = older.name(con, code, cname)
        if not any(v["contaminant"] == n and v["begin"] == b1 for v in listed[r["pwsid"]]):
            sys.exit(f"{r['pwsid']}: the report has no {n} from {b1}")
        left_a[ka] -= 1; left_b[kb] -= 1
        e2 = str(r["compl_per_end_date"])[:10] if r.get("compl_per_end_date") else None
        differs.append({"pwsid": r["pwsid"], "violation_id": str(r["violation_id"]), "contaminant": n, "begin": b1, "end": e1, "says": s1, "letter": r["compliance_status_code"], "their_begin": ka[1], "their_end": e2,
                        "kind": "status" if (b1, e1) == (ka[1], e2) else "real"})
    same = sum(d["kind"] == "status" for d in differs)
    both = exact + same
    print(f"{st}: the reading check: the report lists {sum(b.values()):,} other health violations, Envirofacts {sum(a.values()):,}. The same system, days and status: {exact:,}. The same number and days, but another status: {same:,}. Open: {sum(n for k, n in b.items() if k[2] == 'open'):,} and {sum(n for k, n in a.items() if k[2] == 'open'):,}")
    for what, left in (("only in the report", b - a), ("only in Envirofacts", a - b)):
        if left:
            print(f"  {what}: {sum(left.values()):,}, like {[' '.join(map(str, k)) for k in list(left)[:5]]}")
    for d in differs:
        print(f"  {'another status only' if d['kind'] == 'status' else 'REALLY DIFFERENT'}: {d['pwsid']} {d['violation_id']} {d['contaminant']}: the big file {d['begin']} to {d['end']} {d['says']}, Envirofacts {d['their_begin']} to {d['their_end']} {d['letter']}")
    return both / max(1, sum(b.values())), both / max(1, sum(a.values())), differs


def check(data, st, path, pulled):
    """The reading check for one state, from its newest download. Its line in the log is written again each time."""
    own = max(RAW.glob(f"20*/all-{st}.json"), default=None)
    if not own:
        return None
    got = json.loads(own.read_text(encoding="utf-8"))
    rows = json.loads((data / st / "water-systems.json").read_text(encoding="utf-8"))["rows"]
    with zipfile.ZipFile(path) as z:
        cname = {r["VALUE_CODE"]: r["VALUE_DESCRIPTION"] for r in csv.DictReader(io.TextIOWrapper(z.open("SDWA_REF_CODE_VALUES.csv"), encoding="latin-1", newline="")) if r["VALUE_TYPE"] == "CONTAMINANT_CODE"}
    x, y, differs = agree(st, got["rows"], {r["pwsid"]: r["violations_5y"] for r in rows}, big_rows(path, {(r["pwsid"], str(r["violation_id"])) for r in got["rows"]}), cname)
    log = data.parent.parent / "pipeline/status-differences.json"
    j = json.loads(log.read_text(encoding="utf-8")) if log.exists() else {}
    j[st] = {"envirofacts_read": got["read"], "big_file_pulled": str(pulled), "agree": round(min(x, y), 4), "differs": differs}
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(json.dumps(dict(sorted(j.items())), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return x, y, differs, got["read"]


def main(argv):
    write = "--write" in argv
    argv = [a for a in argv if a != "--write"]
    if argv[:1] == ["fetch"] and len(argv) > 2:
        return fetch(Path(argv[1]).resolve(), [s.upper() for s in argv[2:]])
    if argv[:1] == ["compare"] and len(argv) > 2:
        path, pulled = older.newest_zip()
        for st in argv[2:]:
            r = check(Path(argv[1]).resolve(), st, path, pulled)
            print(f"{st}: {min(r[:2]):.2%}\n" if r else f"{st}: no download to compare with\n")
        return
    if len(argv) < 2:
        sys.exit(__doc__)
    data, states = Path(argv[0]).resolve(), [s.upper() for s in argv[1:]]
    days = sorted(p for p in RAW.glob("20*") if (p / "rule500.json").exists())
    if not days:
        sys.exit("nothing downloaded yet: run fetch first")
    got = json.loads((days[-1] / "rule500.json").read_text(encoding="utf-8"))
    day = dt.date.fromisoformat(got["read"])
    ours = collections.defaultdict(list)
    for r in got["rows"]:
        ours[r["pwsid"]].append(r)
    path, pulled = older.newest_zip()
    print(f"Envirofacts: {len(got['rows']):,} rows with rule code 500, read {day}. EPA's big file: {path.name}, pulled {pulled}")
    cname, mark, there = big_file(path, {(r["pwsid"], str(r["violation_id"])) for r in got["rows"]})
    print(f"the big file has {sum(there.values()):,} violations with rule code 500 (by state and health mark: {dict(there.most_common(12))}), and {len(mark):,} of Envirofacts' rows under any rule: {dict(collections.Counter(mark.values()))}")
    out, stop = [], []
    for st in states:
        for f in ("water-systems.json", "neighbors.json"):
            p = data / st / f
            if not p.exists():
                print(f"{st}/{f}: not there"); continue
            text = p.read_text(encoding="utf-8")
            j = json.loads(text)
            if json.dumps(j, separators=(",", ":"), ensure_ascii=False) != text:
                stop.append(f"{st}/{f} isn't written the way the pipeline writes it"); continue
            meta, rows = j.setdefault("meta", {}), j["rows"] if f == "water-systems.json" else j.get("systems") or []
            if meta.get("rule500"):
                print(f"{st}/{f}: these rows are in since {meta['rule500']['read']}. Nothing to do"); continue
            if not meta.get("older"):
                stop.append(f"{st}/{f}: run pipeline/older.py first"); continue
            if f == "water-systems.json":
                first = dt.date.fromisoformat(meta["window_start"])
                if not (days[-1] / f"all-{st}.json").exists():
                    stop.append(f"{st}: no all-{st}.json in {days[-1].name}: run fetch for it"); continue
                x, y, differs, seen = check(data, st, path, pulled)
                if min(x, y) < AGREE:
                    stop.append(f"{st}: the two sources agree on {x:.1%} and {y:.1%} only"); continue
                by = {r["pwsid"]: r for r in rows}
                for d in differs:
                    by[d["pwsid"]].setdefault("differs", []).append({k: d[k] for k in ("kind", "contaminant", "begin", "end", "says", "letter")} | {"read": seen, "pulled": str(pulled)})
            first = first_day(data, st)
            mine = {r["pwsid"]: r for r in rows if r["pwsid"] in ours}
            pool = older.read_epa(path, set(mine)) if mine else {}
            c, names, past, odd, biggest, since2000, twice = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(), [], [], collections.Counter()
            for w, sysrow in mine.items():
                new, old = [], []
                has = {(v["name"], v["begin"].isoformat()) for v in pool.get(w, []) if v["begin"]}
                for r in ours[w]:
                    if mark.get((w, str(r["violation_id"]))) == "Y":
                        c["there already"] += 1; continue
                    n, (b, e, status) = name(r, cname), read(r)
                    if not e or not b or b > got["read"]:
                        odd[f"{w} {n} {b} to {e}"] += 1; continue
                    if {(n, b), (SAME.get(r["contaminant_code"]), b)} & has:
                        c["twice"] += 1; twice[n] += 1; continue
                    is_open = e == "open"
                    if dt.date.fromisoformat(b) >= first:
                        new.append({"contaminant": n, "rule": RULE, "begin": b, "end": e, "returned_to_compliance": not is_open, "status": status, "fixed": None if is_open else e})
                        names[n] += 1
                    else:
                        old.append({"name": n, "limit": r["violation_category_code"] in older.LIMIT, "begin": dt.date.fromisoformat(b), "end": None if is_open else dt.date.fromisoformat(e), "open": is_open})
                if new:
                    c["none before"] += not sysrow["violations_5y"]
                    sysrow["violations_5y"] = sorted(sysrow["violations_5y"] + new, key=lambda v: v["begin"], reverse=True)
                    c["new"] += len(new); c["new systems"] += 1; c["open"] += sum(v["end"] == "open" for v in new)
                    biggest.append((sysrow.get("population") or 0, w, sysrow["name"], dict(collections.Counter(v["contaminant"] for v in new)), max(v["end"] for v in new)))
                if old:
                    rest, bad, _ = older.take_away(pool.get(w, []), [v for v in sysrow["violations_5y"] if v["rule"] != RULE], first if f == "water-systems.json" else first + dt.timedelta(days=14))
                    if bad:
                        stop.append(f"{st}/{f} {w}: {bad[0]}"); continue
                    c["old open"] += sum(v["open"] for v in old)
                    sysrow["older"] = older.squeeze(rest + old, max(day, pulled))
                    c["old"] += len(old); c["old systems"] += 1
                    past.update(v["name"] for v in old)
                    if max(v["begin"] for v in old) >= dt.date(2000, 1, 1):
                        since2000.append(f"{w} {sysrow['name']}: {dict(collections.Counter(v['name'] for v in old))}, the newest from {max(v['begin'] for v in old)}")
                if new or old:
                    sysrow["envirofacts"] = len(new) + len(old)      # the report says how many of a system's violations came from here
            print(f"{st}/{f}: {c['new']:,} violations since {first} at {c['new systems']:,} systems ({c['none before']:,} of them had an empty list), {c['open']:,} open; {c['old']:,} older ones at {c['old systems']:,} systems, {c['old open']:,} of them open; {c['there already']:,} were there already, {c['twice']:,} left out because the big file has the same substance from the same day {dict(twice) or ''}")
            print(f"  by name: {dict(names.most_common())}; older: {dict(past.most_common())}")
            ids = sorted(w for w in mine if mine[w].get("envirofacts"))
            print(f"  systems that change ({len(ids):,}): {' '.join(ids[:150])}{' ...' if len(ids) > 150 else ''}")
            for x in since2000:
                print("  older, but begun since 2000: " + x)
            if nameless := [n for n in {*names, *past} if n.startswith("A substance EPA")]:
                print(f"  LOOK: codes with no name: {nameless}")
            for x in sorted(biggest, key=lambda x: -x[0])[:10]:
                print("  {:,} people | {} | {} | {} | to {}".format(*x))
            if odd:
                print(f"  left out, because a day is missing or can't be right: {dict(odd)}")
            meta["rule500"] = {"read": got["read"], "added": c["new"], "older": c["old"]}
            if f == "water-systems.json":
                meta["notes"] = meta.get("notes", "") + NOTE.format(read=got["read"])
            out.append((p, j))
    if stop:
        sys.exit("STOP, nothing was written:\n  " + "\n  ".join(stop))
    if not write:
        print("Nothing was written. Add --write"); return
    for p, j in out:
        tmp = p.with_name(p.name + ".new")
        tmp.write_text(json.dumps(j, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
        os.replace(tmp, p)
        print(f"wrote {p.parent.name}/{p.name}: {p.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main(sys.argv[1:])
