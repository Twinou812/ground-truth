"""Adds each water system's older health violations, the ones that began before the five years a report lists, to files the app already has.

usage, from the project's folder:  .venv/bin/python -I pipeline/older.py release/public/data <state> [<state> ...]

Why: water.py keeps a health violation only when it began in the last five years (meta.window_start). One from before that was left out with no
word about it, even when EPA's file still has it open. This adds them to the rows of water-systems.json and neighbors.json, as "older":
  open   status Unaddressed or Addressed: nothing in EPA's file closes it. One entry for each substance or rule: how many, the first and last start.
  past   Resolved, or Archived ("not Resolved, but more than five years past its noncompliance period end date"). One entry for each substance or
         rule: how many, the first and last month, and in how many separate stretches.
Nothing else in the files changes. Run it after a state's files are built or copied; scripts/check-data.mjs asks for it. Running it again changes nothing.

How it checks itself: it takes a system's health violations from EPA's file, takes away the ones the report lists already (by start date and
name), and what is left must all have begun before the report's first day. If one the report lists isn't in EPA's file, or a newer one is left
over, it stops and writes nothing: then the files weren't built from this EPA file.

Dates: the first federal limits for drinking water took effect on June 24, 1977, so an earlier start can't be right (EPA's file has a few, like
1901). Those are counted, but their date isn't shown.
"""
import collections, csv, datetime as dt, io, json, os, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from water import NOT_WATER, PLAIN

FIRST_RULES = dt.date(1977, 6, 24)
OPEN = ("Unaddressed", "Addressed")
LIMIT = ("MCL", "MRDL")                                     # EPA's kinds of violation: over a measured limit. TT is a treatment rule.
NOTE = (" older: health violations that began before window_start, from the same EPA file (pipeline/older.py), one entry for each substance or rule. open = EPA status "
        "Unaddressed or Addressed, with the first and last start date; past = Resolved or Archived, with the first and last month and the number of separate "
        "stretches (runs). limit = over a measured limit, not a treatment rule. A start before June 24, 1977, when the first federal limits took effect, is counted "
        "but given no date.")
csv.field_size_limit(10**9)


def day(s):
    try:
        return dt.datetime.strptime((s or "").strip(), "%m/%d/%Y").date()
    except ValueError:
        return None


def newest_zip():
    with open(ROOT / "data/raw/MANIFEST.csv", encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["status"] == "ok" and "SDWA_latest_downloads.zip" in r["file_path"]]
    r = max(rows, key=lambda r: r["date_pulled"])
    return ROOT / r["file_path"], dt.date.fromisoformat(r["date_pulled"][:10])


def read_epa(path, wanted):
    """{system: its health violations}, one for each (system, violation id): the file repeats one for every enforcement action."""
    with zipfile.ZipFile(path) as z:
        text = lambda m: io.TextIOWrapper(z.open(m), encoding="latin-1", newline="")
        cname = {r["VALUE_CODE"]: r["VALUE_DESCRIPTION"] for r in csv.DictReader(text("SDWA_REF_CODE_VALUES.csv")) if r["VALUE_TYPE"] == "CONTAMINANT_CODE"}
        rd = csv.reader(text("SDWA_VIOLATIONS_ENFORCEMENT.csv"))
        ix = {c: i for i, c in enumerate(next(rd))}
        p, v, h, con, code, cat, beg, end, st, rtc = (ix[c] for c in ("PWSID", "VIOLATION_ID", "IS_HEALTH_BASED_IND", "CONTAMINANT_CODE", "VIOLATION_CODE", "VIOLATION_CATEGORY_CODE",
                                                                    "NON_COMPL_PER_BEGIN_DATE", "NON_COMPL_PER_END_DATE", "VIOLATION_STATUS", "CALCULATED_RTC_DATE"))
        seen, out = set(), collections.defaultdict(list)
        for r in rd:
            if r[h] != "Y" or r[p] not in wanted or (r[p], r[v]) in seen:
                continue
            seen.add((r[p], r[v]))
            out[r[p]].append({"name": name(r[con], r[code], cname), "limit": r[cat] in LIMIT, "begin": day(r[beg]), "end": day(r[end]) or day(r[rtc]), "open": r[st] in OPEN})
    return out


def name(con, code, cname):
    """The same names water.py gives."""
    if (con, code) == ("8000", "1A"):
        return "E. coli bacteria (total coliform rule)"
    if (con, code) in NOT_WATER:
        return NOT_WATER[con, code]
    if con in PLAIN:
        return PLAIN[con]
    n = (cname.get(con) or con or "").strip()
    return n.capitalize() if n.isupper() else n


def take_away(all_, listed, first_day):
    """What the report doesn't list yet, and what is wrong with it: (older ones, problems, names that differ)."""
    left = collections.defaultdict(list)
    for v in all_:
        left[v["begin"].isoformat() if v["begin"] else None].append(v)
    bad, names = [], []
    for x in listed:
        same = left.get(x["begin"]) or []
        hit = next((v for v in same if v["name"] == x["contaminant"]), None)
        if not hit and same:
            hit = same[0]
            names.append((x["contaminant"], hit["name"]))
        if not hit:
            bad.append(f"the report lists {x['contaminant']} from {x['begin']}, EPA's file doesn't")
            continue
        same.remove(hit)
    rest = [v for vs in left.values() for v in vs]
    bad += [f"EPA's file has {v['name']} from {v['begin']}, the report doesn't" for v in rest if v["begin"] and v["begin"] >= first_day]
    return rest, bad, names


def squeeze(rest, pulled):
    """The older ones as the app gets them."""
    groups = collections.defaultdict(list)
    for v in rest:
        groups[v["open"], v["name"], v["limit"]].append(v)
    out = {"open": [], "past": []}
    iso = lambda d: d.isoformat() if d else None
    for (is_open, n, limit), vs in groups.items():
        ok = sorted((v for v in vs if v["begin"] and FIRST_RULES <= v["begin"] <= pulled), key=lambda v: v["begin"])
        e = {"contaminant": n, "limit": limit, "n": len(vs), "from": iso(ok[0]["begin"]) if ok else None}
        if is_open:
            out["open"].append({**e, "to": iso(ok[-1]["begin"]) if ok else None})
            continue
        runs, last = 0, None
        for v in ok:
            end = v["end"] if v["end"] and v["begin"] <= v["end"] <= pulled else v["begin"]
            if last is None or v["begin"] > last + dt.timedelta(days=1):
                runs += 1
            last = max(last or end, end)
        out["past"].append({**e, "to": iso(last), "runs": runs})
    out["open"].sort(key=lambda e: (e["from"] or "", e["contaminant"], e["limit"]))
    out["past"].sort(key=lambda e: (e["contaminant"], e["limit"]))
    out["past"].sort(key=lambda e: e["to"] or "", reverse=True)
    return {k: v for k, v in out.items() if v}


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    data, states = Path(argv[0]).resolve(), [s.upper() for s in argv[1:]]
    files = []                                              # (state, path, whole file, its rows, the report's first day)
    for st in states:
        ws = json.loads((data / st / "water-systems.json").read_text(encoding="utf-8"))
        first = dt.date.fromisoformat(ws["meta"]["window_start"])
        files.append((st, data / st / "water-systems.json", ws, ws["rows"], first))
        nb = data / st / "neighbors.json"
        if nb.exists():
            j = json.loads(nb.read_text(encoding="utf-8"))
            # A neighbor's rows come from its own build, a few days before or after this state's.
            files.append((st, nb, j, j.get("systems") or [], first + dt.timedelta(days=14)))
    path, pulled = newest_zip()
    epa = read_epa(path, {r["pwsid"] for *_, rows, _ in files for r in rows})
    print(f"EPA's file: {path.relative_to(ROOT)}, pulled {pulled}")
    problems, differ, write = [], collections.Counter(), []
    for st, p, whole, rows, first in files:
        c, odd = collections.Counter(), collections.Counter()
        for r in rows:
            r.pop("older", None)
            rest, bad, names = take_away(epa.get(r["pwsid"], []), r["violations_5y"], first)
            problems += [f"{st}/{p.name} {r['pwsid']}: {b}" for b in bad]
            differ.update(names)
            if not rest:
                continue
            r["older"] = squeeze(rest, pulled)
            op = [v for v in rest if v["open"]]
            c.update(systems=1, all=len(rest), office=sum(v["name"] in NOT_WATER.values() for v in rest), open=len(op), open_systems=bool(op), open_limit=sum(v["limit"] for v in op),
                     none=not r["violations_5y"], none_limit=not r["violations_5y"] and any(v["limit"] for v in rest))
            for v in rest:
                if not v["begin"] or not FIRST_RULES <= v["begin"] <= pulled:
                    odd[str(v["begin"])] += 1
        meta = whole.setdefault("meta", {})
        meta["older"] = {"before": first.isoformat() if p.name == "water-systems.json" else None, "epa_file_pulled": pulled.isoformat()}
        if p.name == "water-systems.json" and NOTE not in meta.get("notes", ""):
            meta["notes"] = meta.get("notes", "") + NOTE
        write.append((p, whole))
        print(f"{st}/{p.name}: {c['all']:,} older health violations at {c['systems']:,} systems ({c['office']:,} of them about a license or a pipe list). Still open: {c['open']:,} at {c['open_systems']:,} systems, "
              f"{c['open_limit']:,} for a measured limit. The five-year list is empty for {c['none']:,} of these systems, {c['none_limit']:,} of them once over a limit."
              + (f" No date shown for {sum(odd.values())}: {dict(odd.most_common(12))}" if odd else ""))
    for (a, b), n in differ.most_common(20):
        print(f"LOOK: {n} are called {a!r} in the report and {b!r} here")
    if problems:
        sys.exit(f"STOP, nothing was written: {len(problems):,} violations don't fit. The first ones:\n  " + "\n  ".join(problems[:20]))
    for p, whole in write:
        was = p.stat().st_size
        tmp = p.with_name(p.name + ".new")
        tmp.write_text(json.dumps(whole, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
        os.replace(tmp, p)
        print(f"wrote {p.parent.name}/{p.name}: {was / 1e6:.2f} MB, now {p.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main(sys.argv[1:])
