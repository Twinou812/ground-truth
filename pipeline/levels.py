"""Puts the level EPA's file has for each violation of a measured limit on the violation, in files the app already has.

usage, from the project's folder, after older.py and rule500.py (and after limits.py, or before it: neither touches the other's part):
  .venv/bin/python -I pipeline/levels.py fetch                                        # Envirofacts' levels for rule code 500, into data/raw/rule500/<today>/
  .venv/bin/python -I pipeline/levels.py release/public/data <state> [<state> ...] [--write]

Why: a report said "over the limit" and not by how much (asked on December 31, 2026, for the radium in ZIP code 19801). EPA's file has the number, in
VIOL_MEASURE and UNIT_OF_MEASURE. water.py and older.py don't copy it.

What it adds, on each violation in violations_5y and each entry in "older" that is over a measured limit (EPA's category MCL or MRDL; never germs, a
treatment rule, lead or copper, which have no such number, and get "s" instead):
  lv   the level, in the unit of content/violation-limits.json; [lowest, highest] where an older entry stands for several that differ
  no   why there is none:  n = the file has no number, or 0    u = it has no unit    w = the unit isn't one for this limit    h = too high to be right
       l = not over the federal limit    c = California's nitrate from before 2016, which was counted another way    m = more than one of these
  miss  in "older", how many of its violations have no usable level, where others do
  lu   the unit, where it isn't the limit's: uranium in pCi/L, and the limits a state sets itself
  lm   the limit, where it isn't in violation-limits.json: a limit the state set (Envirofacts' STATE_MCL). null: the file doesn't give it
  s    for every other violation: which step it was, by EPA's violation code (STEP below), the most common first. Asked on December 31, 2026, for the lead and
       copper violation in ZIP code 14564, which had no number and stood above a lead test below the action level. The words are st_* in src/lib/i18n.ts
  era  old = all from before today's limit took effect, when it was higher ("was" in violation-limits.json); mix = some

A level is never guessed. mg/L and ug/L are the only units turned into each other (1 mg/L = 1,000 ppb). A mistake of a thousand times in the unit, the usual
one, leaves a number at or under the limit or more than 100 times over it, and both are left out. So is one more than 10 times over the limit when no other
violation of the same system and substance is within three times of it, and any more than 10 times over the limit for a disinfection byproduct.
California sent nitrate as nitrate, with a limit of 45 mg/L, until the end of 2015, and as nitrogen, with a limit of 10, since: the same system goes from 59 to 14
between the last quarter of one and the first of the other. Those numbers would read as four times too high.

How it checks itself: every violation the report lists must be found in EPA's file by its system, first day, last day and name, and every older entry must stand for
as many violations as before. If not, it stops and writes nothing. Running it again changes nothing.
"""
import collections, csv, datetime as dt, io, json, os, re, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import older
import rule500

ODD, FAR = 100, 10
KEYS = ("lv", "no", "miss", "lu", "lm", "era", "s")
# EPA's violation code to the key of the words for it. What codes 57 to 65 cover is from EPA's own "State Implementation Guidance for the LCRMR", Appendix B, October 2001,
# Table 7; the rest from the names in the file's SDWA_REF_CODE_VALUES.csv. 2E (pipe list) and 12 (operator license) have a name that says it all.
STEP = {"57": "plan", "58": "install", "59": "readings", "63": "source", "64": "pipes", "65": "tell", "2A": "check", "2B": "check", "2C": "fix", "2D": "startup", "33": "report", "37": "change",
        "41": "treat", "42": "filter", "43": "cloudy", "44": "cloudy", "45": "defect", "46": "carbon", "47": "cover", "48": "germs"}
NAMED = re.compile(r"pipe list|operator license", re.I)
GERMS = re.compile(r"coliform|e\.? ?coli", re.I)
CHEMICALS = re.compile(r"acrylamide|epichlorohydrin", re.I)


def step(v):
    """Which step a violation that has no level was about. germ: a limit on how many tests find germs. none: a limit, but no level we can use. unknown: EPA's code doesn't say."""
    if NAMED.search(v["name"]):
        return None
    if v["limit"]:
        return "germ" if GERMS.search(v["name"]) else "none"
    return "chemicals" if CHEMICALS.search(v["name"]) else STEP.get(v["code"], "unknown")
NONE = re.compile(r"pipe list|rule|treatment|coliform|e\.? ?coli|carbon, total|lead|copper|acrylamide|epichlorohydrin|turbidity", re.I)      # the same words as NOT_A_LIMIT in src/lib/violations.ts
MASS = {"MG/L": 1000.0, "UG/L": 1.0, "NG/L": 0.001}
# Limits a state sets itself: the unit to show, and the limits (in that unit) that Envirofacts' STATE_MCL may give. A number that isn't one of these is a mistake in the unit.
STATE = {"1017": ("mg/L", (250,)), "1055": ("mg/L", (250,)), "1930": ("mg/L", (500, 1000)), "1028": ("ppb", (300, 600, 1000)), "1032": ("ppb", (50, 150, 300, 500)),
         "2805": ("ppt", (10,)), "2806": ("ppt", (10,)), "2210": ("ppb", (5,)), "2214": ("ppb", (5,)), "2216": ("ppb", (5,)), "4109": ("pCi/L", (15,)), "4002": ("pCi/L", (15,)),
         "4020": ("pCi/L", (5,)), "4030": ("pCi/L", (5,))}
IN = {"mg/L": 1000.0, "ppb": 1.0, "ppt": 0.001}
NOTE_1 = (" lv, no, miss, lu, lm, era: the level behind a violation of a measured limit, from VIOL_MEASURE and UNIT_OF_MEASURE in EPA's file, or why there is none (pipeline/levels.py says what each means).")
NOTE = (" lv, no, miss, lu, lm, era: the level behind a violation of a measured limit, from VIOL_MEASURE and UNIT_OF_MEASURE in EPA's file, or why there is none (pipeline/levels.py says what each means). s: for the other violations, which step of the rule it was, by EPA's violation code.")
num = lambda x: float(x) if re.fullmatch(r"\s*\d*\.?\d+(?:[eE]-?\d+)?\s*", str(x if x is not None else "")) else None
short = lambda v: (lambda x: int(x) if x == int(x) else x)(float(f"{v:.4g}"))


def level(v, limits):
    """One violation's {lv, lu, lm, era, over} or {no}. over: how many times the limit."""
    n, m, u = v["name"], num(v["measure"]), (v["unit"] or "").strip().upper()
    if not m:
        return {"no": "n"}
    if v.get("code500") is not None and n not in limits:
        return state_level(v, m, u)
    L = limits.get(n)
    if not L:
        return {"no": "w" if u else "u"}
    if not u:
        return {"no": "u"}
    if n in ("Nitrate", "Nitrate + nitrite") and v["pwsid"].startswith("CA") and v["begin"] and v["begin"] < dt.date(2016, 1, 1):
        return {"no": "c"}
    if n == "Uranium" and u == "PCI/L":      # a real way to count uranium, but not the limit's. 20 pCi/L is about the least that 30 ppb can be
        return {"lv": m, "lu": "pCi/L", "over": m / 20} if 20 <= m <= ODD * 20 else {"no": "l" if m < 20 else "h"}
    if L["unit"] in IN:
        if u not in ("MG/L", "UG/L"):
            return {"no": "w"}
        m = m * MASS[u] / IN[L["unit"]]
    elif u != L["unit"].upper():
        return {"no": "w"}
    old = bool(L.get("since") and v["begin"] and v["begin"].isoformat() < L["since"])
    if old and not L.get("was"):
        return {"no": "m"}
    era = "old" if old else None
    if old and v["begin"].isoformat() >= L.get("large", L["since"]):      # large systems had today's limit already: a number between the two was over that one
        old, era = m > L["was"], "mix" if m > L["was"] else None
    r = m / (L["was"] if old else L["limit"])
    if r <= 1 + 1e-9:
        return {"no": "l"}
    if r > (FAR if "byproduct" in n else ODD):
        return {"no": "h"}
    return {"lv": m, "over": r, **({"era": era} if era else {})}


def state_level(v, m, u):
    if v["code500"] == "1925":               # pH: a range, not a highest number
        return {"lv": m, "lu": "", "lm": None, "over": 1} if u == "SU" and 0 < m < 14 else {"no": "u"}
    if v["code500"] not in STATE:
        return {"no": "w" if u else "u"}
    unit, known = STATE[v["code500"]]
    if not u:
        return {"no": "u"}
    if unit in IN:
        if u not in MASS:
            return {"no": "w"}
        k = MASS[u] / IN[unit]
    elif u != unit.upper():
        return {"no": "w"}
    else:
        k = 1
    L = num(v["state_mcl"])
    if L:
        near = [x for x in known if abs(L * k - x) < 1e-6 * x or (unit == "pCi/L" and L == x + 0.5)]      # 5.5 is how a state files "over 5"
        if not near:
            return {"no": "w"}
        L = near[0]
        r = m * k / L
        return {"lv": m * k, "lu": unit, "lm": L, "over": r} if 1 < r <= ODD else {"no": "l" if r <= 1 else "h"}
    r = m * k / min(known)
    return {"lv": m * k, "lu": unit, "lm": None, "over": r} if 1 < r <= ODD else {"no": "w"}


def judge(vs, limits):
    """Every violation of one system, each with its level. A number far over the limit needs another near it."""
    for v in vs:
        v["got"] = level(v, limits) if v["limit"] and not NONE.search(v["name"]) else None
    for v in vs:
        g = v["got"]
        if g and g.get("over", 0) > FAR and not any(w is not v and w["name"] == v["name"] and w["got"] and w["got"].get("over") and w["got"].get("lu") == g.get("lu") and 1 / 3 <= w["got"]["over"] / g["over"] <= 3 for w in vs):
            v["alone"] = True
    for v in vs:
        if v.pop("alone", None):
            v["got"] = {"no": "h"}


def together(vs):
    """The fields for one entry that stands for these violations; {} where a level doesn't apply."""
    gs = [v["got"] for v in vs]
    if not all(gs):
        steps = collections.Counter(s for s in map(step, vs) if s)
        return {"s": sorted(steps, key=lambda s: (-steps[s], s))} if steps else {}
    have = [g for g in gs if "lv" in g]
    # Two units or two limits in one entry: the ones there are most of.
    kinds = collections.Counter((g.get("lu"), g.get("lm", "")) for g in have)
    if kinds:
        top = max(kinds, key=lambda k: (kinds[k], str(k)))
        have = [g for g in have if (g.get("lu"), g.get("lm", "")) == top]
    if not have:
        why = {g["no"] for g in gs}
        return {"no": why.pop() if len(why) == 1 else "m"}
    lo, hi = short(min(g["lv"] for g in have)), short(max(g["lv"] for g in have))
    eras = {g.get("era") for g in have}
    out = {"lv": lo if lo == hi else [lo, hi]}
    if len(have) < len(gs):
        out["miss"] = len(gs) - len(have)
    for k in ("lu", "lm"):
        if k in have[0]:
            out[k] = have[0][k]
    if eras != {None}:
        out["era"] = "old" if eras == {"old"} else "mix"
    return out


def read_epa(path, wanted):
    """As older.read_epa, with the number and unit, and the end as water.py lists it."""
    out, seen = collections.defaultdict(list), set()
    with zipfile.ZipFile(path) as z:
        text = lambda m: io.TextIOWrapper(z.open(m), encoding="latin-1", newline="")
        cname = {r["VALUE_CODE"]: r["VALUE_DESCRIPTION"] for r in csv.DictReader(text("SDWA_REF_CODE_VALUES.csv")) if r["VALUE_TYPE"] == "CONTAMINANT_CODE"}
        rd = csv.reader(text("SDWA_VIOLATIONS_ENFORCEMENT.csv"))
        ix = {c: i for i, c in enumerate(next(rd))}
        c = {k: ix[n] for k, n in dict(p="PWSID", v="VIOLATION_ID", h="IS_HEALTH_BASED_IND", con="CONTAMINANT_CODE", code="VIOLATION_CODE", cat="VIOLATION_CATEGORY_CODE", beg="NON_COMPL_PER_BEGIN_DATE",
                                       end="NON_COMPL_PER_END_DATE", st="VIOLATION_STATUS", m="VIOL_MEASURE", u="UNIT_OF_MEASURE").items()}
        for r in rd:
            if r[c["h"]] != "Y" or r[c["p"]] not in wanted or (r[c["p"]], r[c["v"]]) in seen:
                continue
            seen.add((r[c["p"]], r[c["v"]]))
            out[r[c["p"]]].append({"pwsid": r[c["p"]], "id": r[c["v"]], "name": older.name(r[c["con"]], r[c["code"]], cname), "limit": r[c["cat"]] in older.LIMIT, "code": r[c["code"]], "begin": older.day(r[c["beg"]]),
                                   "end": older.day(r[c["end"]]), "open": r[c["st"]] in older.OPEN, "measure": r[c["m"]], "unit": r[c["u"]]})
    return out, cname


def read_500(rows, cname, epa):
    """Envirofacts' rows with rule code 500, by the same choices as rule500.py: not one the big file has, by its number or as the same substance on the same day."""
    out = collections.defaultdict(list)
    for r in rows:
        w = r["pwsid"]
        n, (b, e, _) = rule500.name(r, cname), rule500.read(r)
        if w not in epa or not e or not b or str(r["violation_id"]) in {v["id"] for v in epa[w]}:
            continue
        has = {(v["name"], v["begin"].isoformat()) for v in epa[w] if v["begin"]}
        if {(n, b), (rule500.SAME.get(r["contaminant_code"]), b)} & has:
            continue
        out[w].append({"pwsid": w, "id": str(r["violation_id"]), "name": n, "limit": r["violation_category_code"] in older.LIMIT, "code": "", "begin": dt.date.fromisoformat(b), "end": None if e == "open" else dt.date.fromisoformat(e),
                       "open": e == "open", "measure": r["viol_measure"], "unit": r["unit_of_measure"], "code500": (r["contaminant_code"] or "").strip(), "state_mcl": r["state_mcl"]})
    return out


def plain(n):
    """pipeline-ny names a limit New York set itself, like "Iron (New York limit, set for color and stains)". EPA's name is the part before that."""
    return re.sub(r" \(New York limit[^)]*\)$", "", n)


def place(row, big, extra):
    """Puts the levels on one system's violations. What doesn't fit, as text."""
    bad = []
    pools = {False: collections.defaultdict(list), True: collections.defaultdict(list)}
    for is500, vs in ((False, big), (True, extra)):
        for v in vs:
            pools[is500][v["begin"].isoformat() if v["begin"] else None].append(v)
    for x in row["violations_5y"]:
        for k in KEYS:
            x.pop(k, None)
        same = pools[x.get("rule") == rule500.RULE][x["begin"]]
        fit = [v for v in same if v["name"] == plain(x["contaminant"])]
        is_open = x["end"] == "open"
        hit = next((v for v in fit if v["open"] == is_open and (is_open or (v["end"] and v["end"].isoformat() == x["end"]))), None) or next((v for v in fit if v["open"] == is_open), None)
        if not hit:
            bad.append(f"{x['contaminant']} from {x['begin']} isn't in EPA's file")
            continue
        same.remove(hit)
        x.update(together([hit]))
    rest = collections.defaultdict(list)
    for pool in pools.values():
        for vs in pool.values():
            for v in vs:
                rest[v["open"], v["name"], v["limit"]].append(v)
    entries = [(k == "open", e) for k in ("open", "past") for e in (row.get("older") or {}).get(k, [])]
    for is_open, e in entries:
        for k in KEYS:
            e.pop(k, None)
        vs = rest.pop((is_open, plain(e["contaminant"]), e["limit"]), [])
        if len(vs) != e["n"]:
            bad.append(f"older {e['contaminant']}: {e['n']} in the report, {len(vs)} in EPA's file")
            continue
        e.update(together(vs))
    bad += [f"EPA's file has {len(vs)} more of {k[1]}" for k, vs in rest.items()]
    return bad


def newest_500():
    p = max(rule500.RAW.glob("20*/rule500-levels.json"), default=None)
    if not p:
        sys.exit("no levels for rule code 500 yet: run fetch first")
    return json.loads(p.read_text(encoding="utf-8"))


def fetch():
    to = rule500.RAW / dt.date.today().isoformat()
    to.mkdir(parents=True, exist_ok=True)
    rule500.KEEP += ("viol_measure", "unit_of_measure", "state_mcl")
    path = f"RULE_CODE/500/{rule500.SCOPE}"
    rows = rule500.rows_of(path)
    (to / "rule500-levels.json").write_text(json.dumps({"read": to.name, "source": f"{rule500.API}/{path}", "rows": rows}, ensure_ascii=False), encoding="utf-8")
    print(f"{len(rows):,} rows in {to}")


def main(argv):
    if argv == ["fetch"]:
        return fetch()
    write, argv = "--write" in argv, [a for a in argv if a != "--write"]
    if len(argv) < 2:
        sys.exit(__doc__)
    data, files = Path(argv[0]).resolve(), []
    limits = json.loads((data.parent.parent / "content/violation-limits.json").read_text(encoding="utf-8"))["limits"]
    for st in argv[1:]:
        for f, k in (("water-systems.json", "rows"), ("neighbors.json", "systems")):
            p = data / st.upper() / f
            if p.exists():
                j = json.loads(p.read_text(encoding="utf-8"))
                files.append((f"{st.upper()}/{f}", p, j, j.get(k) or []))
    path, pulled = older.newest_zip()
    got = newest_500()
    epa, cname = read_epa(path, {r["pwsid"] for *_, rows in files for r in rows})
    extra = read_500(got["rows"], cname, epa | {r["pwsid"]: epa.get(r["pwsid"], []) for *_, rows in files for r in rows})
    for w in {*epa, *extra}:
        judge(epa.get(w, []) + extra.get(w, []), limits)
    stop, total = [], collections.Counter()
    for what, p, whole, rows in files:
        c = collections.Counter()
        for r in rows:
            stop += [f"{what} {r['pwsid']}: {b}" for b in place(r, epa.get(r["pwsid"], []), extra.get(r["pwsid"], []))]
            for v in r["violations_5y"]:
                c["5y " + ("level" if "lv" in v else v.get("no") or ("step" if "s" in v else "-"))] += 1
            for k in ("open", "past"):
                for v in (r.get("older") or {}).get(k, []):
                    c["older " + ("some" if "miss" in v else "level" if "lv" in v else v.get("no") or ("step" if "s" in v else "-"))] += 1
        meta = whole.setdefault("meta", {})
        meta["levels"] = {"epa_file_pulled": pulled.isoformat(), "envirofacts_read": got["read"]}
        if p.name == "water-systems.json":
            meta["notes"] = meta.get("notes", "").replace(NOTE, "").replace(NOTE_1, "") + NOTE
            total += c
        print(what, dict(sorted(c.items())))
    print("all states:", dict(sorted(total.items())))
    if stop:
        sys.exit(f"STOP, nothing was written: {len(stop):,} don't fit. The first ones:\n  " + "\n  ".join(stop[:25]))
    if not write:
        print("nothing written"); return
    for _, p, whole, _ in files:
        tmp = p.with_name(p.name + ".new")
        tmp.write_text(json.dumps(whole, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
        os.replace(tmp, p)


if __name__ == "__main__":
    main(sys.argv[1:])
