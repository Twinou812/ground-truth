"""Permanent check: recount from EPA's raw SDWA files and compare with the published water-systems.json.

usage: python pipeline/check_violations.py <TX|LA|NM> [site dir]     (default site dir: site-data/<state>/site)
Exit code 0 = everything matches; 1 = any difference (build_all.py stops). Prints the first 20 differences.

What it recounts, straight from SDWA_latest_downloads.zip (newest copy in data/raw/MANIFEST.csv), with the export's rules
but written separately (csv module, no pandas, no pipeline code):
- scope: active (A) community (CWS) systems with the state's PWSID prefix; the published system list must be the same.
  Systems on tribal land have numbers without the state's letters (TRIBAL below) and are counted too.
- health-based violations (IS_HEALTH_BASED_IND = Y) whose NON_COMPL_PER_BEGIN_DATE is on or after the build date
  minus 5 years. One violation = one (PWSID, VIOLATION_ID) pair: the raw file repeats a violation once per enforcement
  action, and EPA reuses VIOLATION_IDs between systems. Compared: the state total, and per system the number of
  violations and the number still open (status Unaddressed or Addressed).
- lead 90th percentile on 20 random systems: the latest PB90 period that has ended by the build date (ties on the end
  date: later start, then higher SAR_ID), mg/L x 1000 rounded to 0.1 ppb, and its period end.
- formal_actions_5y on 20 random systems: distinct ENFORCEMENT_IDs of that system dated from build date minus 5 years
  to the build date that ECHO labels 'Formal' (or, with no label, an action type code ECHO labels Formal elsewhere).
"""
import collections, csv, datetime as dt, io, json, random, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
csv.field_size_limit(10**9)


def day(s):
    try:
        return dt.datetime.strptime((s or "").strip(), "%m/%d/%Y").date()
    except ValueError:
        return None


def minus_years(d, n):
    try:
        return d.replace(year=d.year - n)
    except ValueError:          # 29 Feb -> 28 Feb, as pandas DateOffset does
        return d.replace(year=d.year - n, day=28)


def sdwa_zip():
    with open(ROOT / "data/raw/MANIFEST.csv") as f:
        rows = [r for r in csv.DictReader(f) if r["status"] == "ok" and "SDWA_latest_downloads.zip" in r["file_path"]]
    return ROOT / sorted(rows, key=lambda r: r["date_pulled"])[-1]["file_path"]


# Tribal systems have numbers without the state's letters. Texas and Louisiana have few, so each is written out here,
# apart from the pipeline's own list (tribal_systems.csv), so that one can catch a mistake in the other.
TRIBAL = {"TX": ("061620001", "061870043", "061870124"), "LA": ("061800001",), "NM": ("0635", "NN35", "0935")}


def rows(z, member, st):
    for r in csv.DictReader(io.TextIOWrapper(z.open(member), encoding="latin-1")):
        if r["PWSID"].startswith((st, *TRIBAL.get(st, ()))):
            yield r


def main():
    st = sys.argv[1].upper()
    site = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "site-data" / st / "site"
    pub = json.loads((site / "water-systems.json").read_text())
    built = dt.date.fromisoformat(pub["meta"]["built"])
    five_y = minus_years(built, 5)
    pubi = {r["pwsid"]: r for r in pub["rows"]}
    z = zipfile.ZipFile(sdwa_zip())
    diffs, info = [], {}

    scope = {r["PWSID"] for r in rows(z, "SDWA_PUB_WATER_SYSTEMS.csv", st)
             if r["PWS_TYPE_CODE"] == "CWS" and r["PWS_ACTIVITY_CODE"] == "A"}
    for p in sorted(scope - set(pubi)):
        diffs.append(f"system {p}: active community system in EPA's file, missing from water-systems.json")
    for p in sorted(set(pubi) - scope):
        diffs.append(f"system {p}: in water-systems.json, not an active community system in EPA's file")

    seen, n, opn = set(), collections.Counter(), collections.Counter()
    formal_codes, enf = set(), collections.defaultdict(set)
    for r in rows(z, "SDWA_VIOLATIONS_ENFORCEMENT.csv", st):
        p = r["PWSID"]
        if p not in scope:
            continue
        if r["ENF_ACTION_CATEGORY"] == "Formal":
            formal_codes.add(r["ENFORCEMENT_ACTION_TYPE_CODE"])
        if r["ENFORCEMENT_ID"]:
            enf[p].add((r["ENFORCEMENT_ID"], r["ENFORCEMENT_ACTION_TYPE_CODE"], r["ENF_ACTION_CATEGORY"], day(r["ENFORCEMENT_DATE"])))
        if r["IS_HEALTH_BASED_IND"] != "Y" or (p, r["VIOLATION_ID"]) in seen:
            continue
        b = day(r["NON_COMPL_PER_BEGIN_DATE"])
        if not b or b < five_y:
            continue
        seen.add((p, r["VIOLATION_ID"]))
        n[p] += 1
        opn[p] += r["VIOLATION_STATUS"] in ("Unaddressed", "Addressed")

    tot_raw, tot_pub = sum(n.values()), sum(len(r["violations_5y"]) for r in pub["rows"])
    info.update(window_start=str(five_y), built=str(built), raw_total=tot_raw, published_total=tot_pub,
                raw_systems_with_any=len(n), published_systems_with_any=sum(1 for r in pub["rows"] if r["violations_5y"]),
                raw_open=sum(opn.values()), raw_systems_with_open=sum(1 for v in opn.values() if v),
                published_systems_with_open=sum(1 for r in pub["rows"] if any(v["end"] == "open" for v in r["violations_5y"])))
    ws_meta = pub["meta"].get("window_start")
    if ws_meta is not None and ws_meta != str(five_y):
        diffs.insert(0, f"meta.window_start is {ws_meta}, but the 5-year count starts {five_y}")
    if tot_raw != tot_pub:
        diffs.insert(0, f"STATE TOTAL: EPA raw {tot_raw}, water-systems.json {tot_pub}")
    bad_sys = 0
    for p in sorted(scope & set(pubi)):
        pv = pubi[p]["violations_5y"]
        po = sum(v["end"] == "open" for v in pv)
        if len(pv) != n[p] or po != opn[p]:
            bad_sys += 1
            diffs.append(f"system {p} {pubi[p]['name']}: EPA raw {n[p]} ({opn[p]} open), water-systems.json {len(pv)} ({po} open)")
    info["systems_compared"] = len(scope & set(pubi))
    info["systems_with_a_difference"] = bad_sys

    # lead 90th percentile, 20 random systems
    rng = random.Random()
    seed = rng.randrange(10**9)
    rng.seed(seed)
    info["random_seed"] = seed
    pb = collections.defaultdict(list)
    for r in rows(z, "SDWA_LCR_SAMPLES.csv", st):
        if r["CONTAMINANT_CODE"] == "PB90" and r["PWSID"] in scope:
            e = day(r["SAMPLING_END_DATE"])
            if e and e <= built:
                pb[r["PWSID"]].append(r)
    pool = sorted((set(pb) | {p for p, r in pubi.items() if r.get("lead_copper")}) & set(pubi))
    for p in rng.sample(pool, min(20, len(pool))):
        exp = None
        if pb.get(p):
            key = lambda r: (day(r["SAMPLING_END_DATE"]), day(r["SAMPLING_START_DATE"]) or dt.date.min,
                             float(r["SAR_ID"]) if r["SAR_ID"] else float("-inf"))
            best = max(pb[p], key=key)
            try:
                v = round(float(best["SAMPLE_MEASURE"]) * 1000, 1)
            except ValueError:
                v = None
            exp = (v, day(best["SAMPLING_END_DATE"]).isoformat()) if v is not None else None
        lc = pubi[p].get("lead_copper")
        got = (lc["lead_90th_ppb"], lc["period_end"]) if lc else None
        if exp != got:
            diffs.append(f"lead {p} {pubi[p]['name']}: EPA raw {exp}, water-systems.json {got}")
    info["lead_checked"] = min(20, len(pool))

    # formal actions, 20 random systems
    f5 = minus_years(built, 5)
    formal = {p: {e for e, code, cat, d in s if d and f5 <= d <= built and (cat == "Formal" or (not cat and code in formal_codes))}
              for p, s in enf.items()}
    active = sorted({p for p, s in formal.items() if s} | {p for p, r in pubi.items() if r.get("history", {}).get("formal_actions_5y")})
    pick = set(rng.sample(active, min(10, len(active))))
    rest = sorted(set(pubi) - pick)
    pick |= set(rng.sample(rest, min(20 - len(pick), len(rest))))
    for p in sorted(pick):
        exp, got = len(formal.get(p, ())), (pubi[p].get("history") or {}).get("formal_actions_5y")
        if exp != got:
            diffs.append(f"formal_actions_5y {p} {pubi[p]['name']}: EPA raw {exp}, water-systems.json {got}")
    info["formal_checked"] = len(pick)

    print(f"check_violations {st}: " + json.dumps(info))
    if diffs:
        print(f"FAIL: {len(diffs)} differences. First 20:")
        for x in diffs[:20]:
            print("  " + x)
        sys.exit(1)
    print(f"PASS: {st} matches EPA's raw file (state total, every system's count and open count, 20 lead values, 20 formal-action counts)")


if __name__ == "__main__":
    main()
