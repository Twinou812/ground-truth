"""How good are the rules that place a system without a map? A test on the systems that have one.

usage: python -I pipeline-us/test_rules.py [states...]      (after split.py; reads built states, writes nothing)

For every system EPA's map ties to ZIP areas:
1. are the ZIP codes it gave EPA in the PFAS testing among them?
2. by_town.py's rule for a town that is all in one ZIP area: is that ZIP area among them, where EPA's record names just that town?
3. is the ZIP code of the address in EPA's record? Only a test: addresses are often an office somewhere else, so no rule uses them.
"""
import collections, csv, io, json, os, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("GT_ROOT") or HERE.parent)
sys.path.insert(0, str(HERE))
from states import INFO, LIVE
os.environ.setdefault("GT_STATE", "OK")          # by_town.py wants a state; only its two name functions are used here
import by_town as keys

csv.field_size_limit(10**9)
with open(ROOT / "data/raw/MANIFEST.csv", newline="") as f:
    got = [r for r in csv.DictReader(f) if r["status"] == "ok" and "SDWA_latest_downloads.zip" in r["file_path"]]
address, people = {}, {}
with zipfile.ZipFile(ROOT / max(got, key=lambda r: r["date_pulled"])["file_path"]) as z:
    for r in csv.DictReader(io.TextIOWrapper(z.open("SDWA_PUB_WATER_SYSTEMS.csv"), encoding="latin-1", newline="")):
        if r["PWS_ACTIVITY_CODE"] == "A" and r["PWS_TYPE_CODE"] == "CWS":
            address[r["PWSID"]] = (r.get("ZIP_CODE") or "").strip()[:5]
            people[r["PWSID"]] = int(float(r["POPULATION_SERVED_COUNT"] or 0))
town, addr = collections.Counter(), collections.defaultdict(collections.Counter)
wrong = []
n = some = every = codes = good = 0
off = []
for st in sys.argv[1:] or list(INFO):
    d = ROOT / ("us-compare" if st in LIVE else "site-data") / st / "site"
    f = ROOT / "data/work/US/_split" / st / "ucmr_zips.csv"
    if not f.exists():
        f = ROOT / "data/work/US" / st / "ucmr_zips.csv"
    if not f.exists() or not (d / "zcta-water.json").exists():
        continue
    rows = json.loads((d / "zcta-water.json").read_text(encoding="utf-8"))["rows"]
    area, mapped, told = {r["zcta"] for r in json.loads((d / "zcta.json").read_text(encoding="utf-8"))["rows"]}, {}, {}
    for r in rows:
        for s in r["systems"]:
            if s.get("match", "overlap") == "overlap":
                mapped.setdefault(s["pwsid"], set()).add(r["zcta"])
    with open(f, encoding="utf-8", newline="") as h:
        for x in csv.DictReader(h):
            if x["ZIP"] in area:
                told.setdefault(x["PWSID"], set()).add(x["ZIP"])
    w = ROOT / "data/work/US" / st
    if (w / "town_one_zip.json").exists():
        bk = keys
        one, names = json.loads((w / "town_one_zip.json").read_text()), collections.defaultdict(list)
        for i, name in json.loads((w / "town_ids.json").read_text()):
            names[bk.key(name)].append(i)
        serves = collections.defaultdict(set)
        with open(ROOT / "data/work/US/_split" / st / "geo.csv", encoding="utf-8", newline="") as h:
            for x in csv.DictReader(h):
                if x["CITY_SERVED"].strip():
                    serves[x["PWSID"]].add(bk.served(x["CITY_SERVED"].strip()))
        for p in mapped:
            if len(serves[p]) == 1:
                k, kind = next(iter(serves[p]))
                if kind != "T" and len(names[k]) == 1 and names[k][0] in one:
                    ok = one[names[k][0]] in mapped[p]
                    town[ok] += 1
                    if not ok:
                        wrong.append((p, k, one[names[k][0]], sorted(mapped[p])[:4]))
    for p in mapped:
        q = address.get(p, "")
        size = "up to 500 people" if people.get(p, 0) <= 500 else "501 to 3,300" if people[p] <= 3300 else "more"
        addr[size]["right" if q in mapped[p] else "in the state, not on the map" if q in area else "not a ZIP area here"] += 1
    for p in sorted(told.keys() & mapped.keys()):
        both = told[p] & mapped[p]
        n, codes, good = n + 1, codes + len(told[p]), good + len(both)
        some, every = some + bool(both), every + (both == told[p])
        if not both:
            off.append((p, sorted(told[p])[:4], sorted(mapped[p])[:4]))
print(f"{n:,} systems with a map and ZIP codes given to EPA: {some:,} ({some / max(n, 1):.1%}) have at least one ZIP code in common, {every:,} ({every / max(n, 1):.1%}) all of them; {good:,} of {codes:,} ZIP codes ({good / max(codes, 1):.1%}) are on the map")
print(f"none in common: {len(off)}; the first 25:")
for x in off[:25]:
    print("  ", *x)
t = sum(town.values())
print(f"town all in one ZIP area: {t:,} systems with a map, {town[True]:,} ({town[True] / max(t, 1):.1%}) right; the first 25 that aren't:")
for x in wrong[:25]:
    print("  ", *x)
for size, c in addr.items():
    print(f"address in EPA's record, {size}: " + ", ".join(f"{k} {v:,} ({v / sum(c.values()):.0%})" for k, v in c.most_common()))
