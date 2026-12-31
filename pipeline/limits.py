"""Finds the water systems over a federal limit for nitrate, arsenic, uranium, radium or gross alpha in EPA's newest records, with the number EPA has, for files the app already has.

usage, from the project's folder:  .venv/bin/python -I pipeline/limits.py release/public/data <state> [<state> ...] [--write]

Why: a report listed these violations and said to call the system. Nothing said what to drink meanwhile. The app now says it in the box above the list
of water systems (src/lib/limits.ts), and needs to know which systems, how much, and for which months.

Each such system gets "over", one entry for each of the five:
  what    nitrate (with nitrite counted in it, where the state files the two together), arsenic, uranium, radium (226 and 228 together) or alpha (gross alpha, without radon and uranium)
  v       the highest number EPA's file has for those months: mg/L for nitrate, ppb for arsenic and uranium, pCi/L for radium and alpha. Left out when the file has none
          that is over the limit.
  begin, end    the months, YYYY-MM-DD. end is null while EPA's file has the violation open.
Only violations of a measured limit count (EPA's category MCL), never a missed test.

Which are the newest records: a state's files on radium and uranium reach EPA months after those on nitrate and arsenic. On October 13, 2026 the file had
Texas's nitrate and arsenic through June, and its radium and uranium only through March: not one through June, after 12 systems in March. So the newest
quarter is found for each of the five in each state by itself: the last one the file has any violation for, if that is the newest quarter in the whole file or
the one right before it. A system over in that quarter, or with a violation still open, gets an entry. "Not in the newer quarter" is never read as fixed.
Missouri files each of these under the whole year its average covers, like July 2025 through June 2026, not under the quarter it was worked out in. That counts by the
quarter it ends in (found December 30, 2026: Clubb Villa's radium was missed before). No other state's results changed.

Late quarters: when a state's newest quarter for uranium, radium or alpha is behind the rest of the file, that quarter can still be coming in. In Texas 8 of the 15
systems over for radium at the end of 2025 are missing from the first quarter of 2026, most of them after years at the same number (Council Creek Village:
30 to 41 in every quarter since 2023). So there a system over in the quarter before it counts too, with its own months and "late": true, and the report says that
EPA's file has nothing newer on it.

Run it after rule500.py and lead.py; scripts/check-data.mjs asks for it. Without --write it only says what would change. Running it again changes nothing.
"""
import collections, csv, datetime as dt, io, json, os, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from older import OPEN, day, newest_zip

WHAT = {"1040": "nitrate", "1038": "nitrate", "1005": "arsenic", "4006": "uranium", "4010": "radium", "4000": "alpha"}
LATE = ("uranium", "radium", "alpha")
LIMIT = {"nitrate": 10, "arsenic": 10, "uranium": 30, "radium": 5, "alpha": 15}
SCALE = {"nitrate": {"MG/L": 1, "UG/L": 0.001}, "arsenic": {"MG/L": 1000, "UG/L": 1}, "uranium": {"MG/L": 1000, "UG/L": 1}, "radium": {"PCI/L": 1}, "alpha": {"PCI/L": 1}}
ORDER = list(LIMIT)
NOTE = (" over: over a federal limit for nitrate, arsenic, uranium, radium or gross alpha (alpha) in EPA's newest records, picked by pipeline/limits.py: v = the highest number in EPA's file for those months "
        "(mg/L, ppb, ppb, pCi/L, pCi/L), end null = still open in EPA's file, late = only in the quarter before the newest one, which can still be coming in.")


ODD = 100  # times the limit: more likely a mistake in the units than a test (Vintage on the Ponds, Wisconsin: 7,020 ppb of arsenic)


def value(what, measure, unit):
    """The file's number in the app's unit, or None when it has none, one that isn't over the limit, or one too high to be true."""
    k = SCALE[what].get((unit or "").strip().upper())
    try:
        v = float(measure)
    except (TypeError, ValueError):
        return None
    if k is None or not LIMIT[what] < v * k <= ODD * LIMIT[what]:
        return None
    return float(f"{v * k:.4g}")


def read_epa(path):
    """{state of the number's first two letters or digits: {system: its limit violations}}, one for each (system, violation id)"""
    seen, out = set(), collections.defaultdict(list)
    with zipfile.ZipFile(path) as z:
        made = dt.date(*z.getinfo("SDWA_VIOLATIONS_ENFORCEMENT.csv").date_time[:3])
        f = z.open("SDWA_VIOLATIONS_ENFORCEMENT.csv")
        head = f.readline().decode("latin-1")
        ix = {c: i for i, c in enumerate(next(csv.reader([head])))}
        p, i, con, cat, beg, end, st, m, u = (ix[c] for c in ("PWSID", "VIOLATION_ID", "CONTAMINANT_CODE", "VIOLATION_CATEGORY_CODE", "NON_COMPL_PER_BEGIN_DATE",
                                                             "NON_COMPL_PER_END_DATE", "VIOLATION_STATUS", "VIOL_MEASURE", "UNIT_OF_MEASURE"))
        for r in csv.reader(io.TextIOWrapper(f, encoding="latin-1", newline="")):
            if r[con] not in WHAT or r[cat] != "MCL" or (r[p], r[i]) in seen:
                continue
            seen.add((r[p], r[i]))
            what = WHAT[r[con]]
            out[r[p]].append({"what": what, "begin": day(r[beg]), "end": day(r[end]), "open": r[st] in OPEN, "v": value(what, r[m], r[u])})
    return out, made


def quarter(v):
    """The last day of the one calendar quarter a violation covers, or of the four quarters in a row that a yearly average is worked out from, or None."""
    b, e = v["begin"], v["end"]
    if v["open"] or not b or not e or b.day != 1 or b.month % 3 != 1 or (e + dt.timedelta(1)).day != 1:
        return None
    return e if (e.year - b.year) * 12 + e.month - b.month in (2, 11) else None


def before(q):
    """The last day of the quarter before."""
    return dt.date(q.year, q.month - 2, 1) - dt.timedelta(1)


def file_reaches(violations):
    """The newest quarter in the whole file. One that only a few early reports have doesn't count."""
    n = collections.Counter(q for q in map(quarter, violations) if q)
    most = max(n.values())
    return max(q for q, c in n.items() if c * 5 >= most)


def newest(violations, top):
    """{what: the newest quarter to go by}, from all of one state's violations. top is the newest in the file."""
    last = {}
    for v in violations:
        q = quarter(v)
        if q:
            last[v["what"]] = max(q, last.get(v["what"], q))
    return {w: q for w, q in last.items() if q >= before(top)}


def floors(upto, top):
    """{what: the oldest quarter that still counts}: the one before the newest, where the newest can still be coming in."""
    return {w: before(q) if w in LATE and q < top else q for w, q in upto.items()}


def pick(vs, upto, floor=None):
    """One system's entries, from its violations, its state's newest quarters and the oldest ones that still count."""
    floor = floor or upto
    out = []
    for what in ORDER:
        now = [v for v in vs if v["what"] == what and v["begin"] and (v["open"] or (upto.get(what) and v["end"] and v["end"] >= floor[what]))]
        if not now:
            continue
        # Quarters that are over and one still open: the open one says more.
        opened = [v for v in now if v["open"]]
        newer = [v for v in now if v["end"] and upto.get(what) and v["end"] >= upto[what]]
        use = opened or newer or now
        nums = [v["v"] for v in use if v["v"] is not None]
        e = {"what": what, **({"v": max(nums)} if nums else {}), "begin": min(v["begin"] for v in use).isoformat(), "end": None if opened else max(v["end"] for v in use).isoformat(),
             **({} if opened or newer else {"late": True})}
        out.append(e)
    return out


def main(argv):
    write = "--write" in argv
    argv = [a for a in argv if a != "--write"]
    if len(argv) < 2:
        sys.exit(__doc__)
    data, files = Path(argv[0]).resolve(), []
    for st in argv[1:]:
        for f, k in (("water-systems.json", "rows"), ("neighbors.json", "systems")):
            p = data / st.upper() / f
            if p.exists():
                j = json.loads(p.read_text(encoding="utf-8"))
                files.append((st.upper(), p, j, j.get(k) or []))
    path, pulled = newest_zip()
    epa, made = read_epa(path)
    print(f"EPA's file: made {made}, pulled {pulled}")
    by = collections.defaultdict(list)                       # a tribal system's number starts with its EPA region ("06"), so those go by the region's
    for p, vs in epa.items():
        by[p[:2]] += vs
    top = file_reaches(v for vs in epa.values() for v in vs)
    upto = {k: newest(vs, top) for k, vs in by.items()}
    low = {k: floors(u, top) for k, u in upto.items()}
    log = []
    for st, p, whole, rows in files:
        c = collections.Counter()
        for r in rows:
            r.pop("over", None)
            over = pick(epa.get(r["pwsid"], []), upto.get(r["pwsid"][:2], {}), low.get(r["pwsid"][:2]))
            if over:
                r["over"] = over
                c.update(systems=1, people=r.get("population") or 0, **{x["what"]: 1 for x in over}, no_number=sum("v" not in x for x in over))
                log.append({"state": st, "file": p.name, "pwsid": r["pwsid"], "name": r["name"], "people": r.get("population"), "over": over})
        meta = whole.setdefault("meta", {})
        meta["over"] = {"epa_file_made": made.isoformat(), "epa_file_pulled": pulled.isoformat(), "through": {w: q.isoformat() for w, q in upto.get(st.upper(), {}).items()},
                        "since": {w: q.isoformat() for w, q in low.get(st.upper(), {}).items()}}
        if p.name == "water-systems.json":
            meta["notes"] = meta.get("notes", "").replace(NOTE, "") + NOTE
        print(f"{st}/{p.name}: {dict(c)} {meta['over']['through']}")
    if not write:
        print("nothing written")
        return log
    for _, p, whole, _ in files:
        tmp = p.with_name(p.name + ".new")
        tmp.write_text(json.dumps(whole, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
        os.replace(tmp, p)
    return log


if __name__ == "__main__":
    out = main(sys.argv[1:])
    if os.environ.get("LIMITS_LOG"):
        Path(os.environ["LIMITS_LOG"]).write_text(json.dumps(out, indent=0, ensure_ascii=False), encoding="utf-8")
