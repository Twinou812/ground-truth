"""Compares this build's Texas, Louisiana or New Mexico with the live files, row by row. Reads only.

usage: .venv/bin/python -I pipeline-us/compare.py NM [live folder]        (default: release/public/data/<state>)

Prints, for each file: rows on each side, rows that are the same, and every kind of difference with a count and examples.
A field only one side has on purpose (wildfire for Louisiana, uranium for Texas) is named once, not counted as a difference.
"""
import collections, json, os, sys
from pathlib import Path

ROOT = Path(os.environ.get("GT_ROOT") or Path(__file__).resolve().parents[1])
KEY = {"zcta.json": "zcta", "water-systems.json": "pwsid", "zcta-water.json": "zcta", "wells-grid.json": "id", "zcta-hazards.json": "zcta", "pfas.json": "pwsid", "flood-claims.json": "zcta", "towns.json": None, "lands.json": "zcta"}


def flat(o, pre=""):
    if isinstance(o, dict):
        return {k2: v2 for k, v in o.items() for k2, v2 in flat(v, f"{pre}{k}.").items()}
    return {pre[:-1]: o}


def diff(name, a, b, key):
    k = (lambda r: r[key]) if key else (lambda r: (r["name"], r["lat"], r["lon"]))
    A, B = {k(r): r for r in a}, {k(r): r for r in b}
    onlyA, onlyB = sorted(A.keys() - B.keys(), key=str), sorted(B.keys() - A.keys(), key=str)
    fa, fb = ({f for r in x.values() for f in flat(r)} for x in (A, B))
    skip = fa ^ fb
    same, kinds = 0, collections.defaultdict(list)
    for q in A.keys() & B.keys():
        x, y = flat(A[q]), flat(B[q])
        d = [f for f in (x.keys() | y.keys()) - skip if x.get(f) != y.get(f)]
        same += not d
        for f in d:
            kinds[f].append((q, x.get(f), y.get(f)))
    print(f"{name}: live {len(A):,}, new {len(B):,}; {same:,} the same; only live {len(onlyA)} {onlyA[:6]}; only new {len(onlyB)} {onlyB[:6]}")
    if skip:
        print(f"    fields only live has: {sorted(fa - fb)}; only new has: {sorted(fb - fa)}")
    for f, v in sorted(kinds.items(), key=lambda x: -len(x[1])):
        num = [abs(b_ - a_) for _, a_, b_ in v if isinstance(a_, (int, float)) and isinstance(b_, (int, float)) and not isinstance(a_, bool)]
        print(f"    {f}: {len(v)} differ" + (f", largest change {max(num):.4g}" if num else "") + "; e.g. " + "; ".join(f"{q}: {json.dumps(a_, ensure_ascii=False)[:90]} -> {json.dumps(b_, ensure_ascii=False)[:90]}" for q, a_, b_ in sorted(v, key=lambda x: str(x[0]))[:3]))


def main(argv):
    st = argv[0]
    live = Path(argv[1]) if len(argv) > 1 else ROOT / "release" / "public" / "data" / st
    new = ROOT / "us-compare" / st / "site"
    load = lambda d, n: json.loads((d / n).read_text(encoding="utf-8")) if (d / n).exists() else None
    a, b = load(live, "water-systems.json"), load(new, "water-systems.json")
    print(f"== {st}: live built {a['meta']['built']}, new built {b['meta']['built']}")
    for n, k in KEY.items():
        a, b = load(live, n), load(new, n)
        if a is None or b is None:
            print(f"{n}: {'live' if a is None else 'new'} has none")
            continue
        ra, rb = a["rows"], b["rows"]
        if n == "zcta-water.json":        # the order within a ZIP area carries the share, so compare each link by itself
            f = lambda rows: [{"pwsid": f"{r['zcta']} {s['pwsid']}", **{x: y for x, y in s.items() if x != "pwsid"}} for r in rows for s in r["systems"]]
            ra, rb, k = f(ra), f(rb), "pwsid"
        diff(n, ra, rb, k)
    a, b = load(live, "facilities.json"), load(new, "facilities.json")
    for part, k in (("tri", "id"), ("superfund", "id"), ("data_centers", "osm_id")):
        diff("facilities.json " + part, a[part], b[part], k)
    a, b = load(live, "fires.json"), load(new, "fires.json")
    if a and b:
        for x in (a, b):
            for f in x["fires"]:
                f["rings"], f["key"] = len(f["rings"]), f"{f['name']} {f['year']}"
                f.pop("id")
        diff("fires.json", a["fires"], b["fires"], "key")
    for n, o in (("zcta-shapes.json", "zcta"), ("water-boundaries.json", "water")):
        g = [load(d, n)["objects"][o]["geometries"] for d in (live, new)]
        ids = [{x["properties"].get("zcta") or x["properties"].get("pwsid") for x in y} for y in g]
        print(f"{n}: live {len(g[0])} shapes, new {len(g[1])}; only live {sorted(ids[0] - ids[1])[:8]}, only new {sorted(ids[1] - ids[0])[:8]}; bytes {(live / n).stat().st_size:,} -> {(new / n).stat().st_size:,}")
    c = [{f["id"] for f in load(d, "counties.json")["features"]} for d in (live, new)]
    print(f"counties.json: live {len(c[0])}, new {len(c[1])}, {'same set' if c[0] == c[1] else 'DIFFERENT set'}")


if __name__ == "__main__":
    main(sys.argv[1:])
