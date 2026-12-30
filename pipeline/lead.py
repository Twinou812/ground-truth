"""Picks each water system's newest lead test from EPA's file, and writes it into files the app already has.

usage, from the project's folder:  .venv/bin/python -I pipeline/lead.py release/public/data <state> [<state> ...] [--write]

Why: water.py used the test period that ended last, and left out every period that hasn't ended. EPA's file already has results for many of
those: a system tested in the summer has its number in the file while its period runs to the end of the year, or for three years. The page then
called an older number the latest one. Nothing written down says why open periods were left out. The likely reason is a good one, so it is kept:
more tests can still count toward the number until the period ends (40 CFR 141.86(e)). So such a result is shown, marked "open".

Which one is newest: EPA's file gives the first and last day of a test period and the day a result was first reported, never the day of the
tests. The tests can't be later than either, so the earlier of the two (period's end, first report) is the last day they can have been done.
The newest result is the one where that day is latest. Ties: the later period end, the later start, then the higher SAR_ID (EPA's newer record).
By period end alone, a three-year period reported in its first year would stand in front of a half year tested after it.
Two results are "unsure" when their test periods, each cut off at that last day, overlap: the file can't show which tests came last. Unless
another result on the newest one's side of 15 is from a period that began after that day: then the first of the two is over for certain.

lead_copper then has:
  lead_90th_ppb, period_start, period_end, lead_above_action    the newest result
  open     true when the period ended after EPA made the file, so the number may still change
  other    a result on the other side of 15 ppb, so that nobody reads one number alone: the most recent of those that are unsure, that are for a
           period still open, that stood right before the newest, or that water.py's old rule would have picked. when = "before", "unsure", or
           "same" for an earlier report on the very same test period (EPA's file doesn't say if the newer number corrects it or adds to it);
           sent = the day it was first reported, when its period ends no earlier than the newest one's.
  keep     true when the newest is 15 or less but the advice about lead stays: water.py's old pick was over 15, or it is unsure which came last
  doubt    (on the newest or on other) the highest of the system's other results in ten years, when this one is 100 ppb or more and ten times
           that. It may be a real jump or a slip in the record. The page says both. A doubtful other never sets keep by being unsure.
Copper stays in only when it is for the same period, as before.

Without --write it only says what would change. Running it again changes nothing. scripts/check-data.mjs asks for it.
"""
import collections, csv, datetime as dt, io, json, os, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from older import day, newest_zip

LEVEL = 15
CANT_BE = 1_000_000                                         # ppb: a tenth of a percent lead isn't water. Pennsylvania's East Taylor has 30,037,000.
R = collections.namedtuple("R", "last end start sar ppb first")
NOTE = (" lead_copper: the newest lead result in EPA's file, picked by pipeline/lead.py: the one whose tests can have been done last, by the period's end or the day it was first "
        "reported, whichever is earlier. open = the period ended after EPA made its file. other = a result on the other side of 15 ppb. keep = the newest is 15 or less but the advice stays. "
        "doubt = far above the system's other results.")
OLD_NOTE = "lead_copper: latest ended monitoring period's 90th-percentile value."


def result(start, end, first, sar, measure, made, lead=True):
    e = day(end)
    try:
        v = float(measure)
    except (TypeError, ValueError):
        return None
    if not e or v < 0 or v != v:
        return None
    f = day(first)
    return R(min(e, f or made, made), e, day(start) or dt.date.min, float(sar) if sar else float("-inf"), round(v * 1000, 1) if lead else round(v, 3), f)


def read_epa(path, wanted):
    """({system: its lead results}, {system: its copper results}, the day EPA made the file)"""
    lead, copper = collections.defaultdict(list), collections.defaultdict(list)
    with zipfile.ZipFile(path) as z:
        made = dt.date(*z.getinfo("SDWA_LCR_SAMPLES.csv").date_time[:3])
        rd = csv.reader(io.TextIOWrapper(z.open("SDWA_LCR_SAMPLES.csv"), encoding="latin-1", newline=""))
        ix = {c: i for i, c in enumerate(next(rd))}
        p, code, s, e, f, sar, v, unit = (ix[c] for c in ("PWSID", "CONTAMINANT_CODE", "SAMPLING_START_DATE", "SAMPLING_END_DATE", "SAMPLE_FIRST_REPORTED_DATE", "SAR_ID", "SAMPLE_MEASURE", "UNIT_OF_MEASURE"))
        for r in rd:
            if r[p] in wanted and r[code] in ("PB90", "CU90"):
                if r[v] and r[unit].lower() != "mg/l":
                    sys.exit(f"STOP: {r[p]} has a result in {r[unit]!r}, not mg/L")
                x = result(r[s], r[e], r[f], r[sar], r[v], made, r[code] == "PB90")
                if x:
                    (lead if r[code] == "PB90" else copper)[r[p]].append(x)
    return lead, copper, made


def old_rule(rs, made):
    """What water.py picks: the period that ended last, of those that have ended."""
    return max((r for r in rs if r.end <= made), key=lambda r: (r.end, r.start, r.sar), default=None)


def doubtful(x, rs):
    """The highest other result in ten years, when x is so far above it that the record may be wrong."""
    rest = [r.ppb for r in rs if r is not x and r.ppb != x.ppb and abs(r.end.year - x.end.year) <= 10]
    return max(rest) if rest and x.ppb >= 100 and x.ppb >= 10 * max(rest) else None


def pick(rs, made):
    """The app's lead_copper for one system, from all of its lead results. None without any."""
    if not rs:
        return None
    rs = sorted(rs)
    new, was = rs[-1], old_rule(rs, made)
    if new.ppb >= CANT_BE:                                  # nor is an older one the latest then: the page says nothing on lead
        return None
    over = lambda r: r.ppb > LEVEL
    iso = lambda d: None if d == dt.date.min else d.isoformat()

    def show(r):
        d = {"period_start": iso(r.start), "period_end": iso(r.end)}
        if r.end > made:
            d["open"] = True
        n = doubtful(r, rs)
        if n is not None:
            d["doubt"] = n
        return d
    same = [r for r in rs[:-1] if (r.start, r.end) == (new.start, new.end)]
    passed = lambda r: any(x.start > r.last for x in rs if over(x) == over(new))     # one like the newest came after it for certain
    unsure = [r for r in rs[:-1] if r.last >= new.start and r not in same and not passed(r)]
    before = [r for r in rs[:-1] if r.end.year >= new.end.year - 10][-1:]
    across = [r for r in same + unsure + before + [r for r in rs if r.end > made] + ([was] if was else []) if over(r) != over(new)]
    out = {"lead_90th_ppb": new.ppb, **show(new), "lead_above_action": over(new)}
    if across:
        o = max(across)
        out["other"] = {"ppb": o.ppb, **show(o), "when": "same" if o in same else "unsure" if o in unsure else "before"}
        if o.end >= new.end and o.first:
            out["other"]["sent"] = o.first.isoformat()
        if over(o) and (o is was or (o in unsure and "doubt" not in out["other"])):
            out["keep"] = True
        elif not over(new) and was and over(was):
            sys.exit(f"STOP: {was} was over the level and would lose its advice")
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
    lead, copper, made = read_epa(path, {r["pwsid"] for *_, rows in files for r in rows})
    print(f"EPA's file: made {made}, pulled {pulled}")
    log = []
    for st, p, whole, rows in files:
        c = collections.Counter()
        for r in rows:
            was, now = r.get("lead_copper") or {}, pick(lead.get(r["pwsid"], []), made)
            if now:
                same = [x for x in copper.get(r["pwsid"], []) if (x.end.isoformat(), x.start.isoformat()) == (now["period_end"], now["period_start"])]
                if same:
                    cu = max(same)
                    now.update(copper_90th_mgl=cu.ppb, copper_above_action=cu.ppb > 1.3)
                r["lead_copper"] = now
            else:
                r.pop("lead_copper", None)
            now = now or {}
            a, b = was.get("lead_90th_ppb"), now.get("lead_90th_ppb")
            c.update(systems=1, changed=(a, was.get("period_end")) != (b, now.get("period_end")), open="open" in now, other="other" in now, keep="keep" in now, doubt="doubt" in now or "doubt" in now.get("other", {}))
            if (a or 0) > LEVEL or (b or 0) > LEVEL or "other" in now or "doubt" in now:
                log.append({"state": st, "file": p.name, "pwsid": r["pwsid"], "name": r["name"], "people": r.get("population"), "was": [a, was.get("period_end")], "now": now})
        meta = whole.setdefault("meta", {})
        # counted from EPA's own rows, not from what pick() chose, so check-data can tell a state without any (Pennsylvania) from one where they were skipped
        in_file = sum(any(x.end > made for x in lead.get(r["pwsid"], [])) for r in rows)
        meta["lead"] = {"epa_file_made": made.isoformat(), "epa_file_pulled": pulled.isoformat(), "systems_with_open": in_file}
        if p.name == "water-systems.json":
            meta["notes"] = meta.get("notes", "").replace(OLD_NOTE, "").replace(NOTE, "") + NOTE
        print(f"{st}/{p.name}: {dict(c)}")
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
    if os.environ.get("LEAD_LOG"):
        Path(os.environ["LEAD_LOG"]).write_text(json.dumps(out, indent=0, ensure_ascii=False), encoding="utf-8")
