"""Water systems of a neighbor state that serve part of this state's ZIP areas, one file a state, for a report that knows only its own state.

usage: .venv/bin/python -I pipeline-us/neighbors.py      (after build.py and check.py for every state)

Writes us-results/neighbors/<state>.json: systems (the neighbor's own rows, with "state"), zctas (which of them each ZIP area has, with share)
and pfas (their rows of pfas.json).
Without it a report names only the systems of its own state.
A file of its own from an earlier run goes when that state has no such system any more, but only if every state was read this time.
"""
import collections, json, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("GT_ROOT") or HERE.parent)
sys.path.insert(0, str(HERE))
from states import INFO, LIVE

site = lambda s: ROOT / ("us-compare" if s in LIVE else "site-data") / s / "site"
out = ROOT / "us-results" / "neighbors"
out.mkdir(parents=True, exist_ok=True)
rows, seen, unread, links = {}, {}, [], collections.defaultdict(lambda: collections.defaultdict(list))
for st in INFO:
    b = ROOT / "data/work/US" / st / "border_links.json"
    if not b.exists() or not (site(st) / "water-systems.json").exists():
        unread.append(st)
        continue
    mine = {r["pwsid"]: r for r in json.loads((site(st) / "water-systems.json").read_text(encoding="utf-8"))["rows"]}
    for x in json.loads(b.read_text()):
        r = mine.get(x["pwsid"])
        if x["zip_state"] and x["zip_state"] != st and r and r["population"]:
            rows[x["pwsid"]] = {**r, "state": st}
            seen[st] = 1
            links[x["zip_state"]][x["zcta"]].append({"pwsid": x["pwsid"], "share": round(x["share"] or 0, 2), "match": "overlap"})
pfas = {}
for st in seen:                                  # their tests for PFAS, as in pfas.json
    p = site(st) / "pfas.json"
    if p.exists():
        pfas.update({r["pwsid"]: r for r in json.loads(p.read_text(encoding="utf-8"))["rows"] if r["pwsid"] in rows})
only = []
for st, zs in sorted(links.items()):
    ids = sorted({s["pwsid"] for v in zs.values() for s in v})
    body = {"meta": {"note": "Systems of a neighbor state whose service area covers part of a ZIP area here, from EPA's service map."}, "systems": [rows[p] for p in ids],
            "zctas": [{"zcta": q, "systems": sorted(v, key=lambda s: -s["share"])} for q, v in sorted(zs.items())],
            "pfas": [pfas[p] for p in ids if p in pfas]}
    (out / f"{st}.json").write_text(json.dumps(body, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if not (site(st) / "zcta-water.json").exists():
        continue
    own = {r["zcta"]: len(r["systems"]) for r in json.loads((site(st) / "zcta-water.json").read_text(encoding="utf-8"))["rows"]}
    only += [(st, q) for q in zs if not own.get(q)]
    print(f"{st}: {len(zs)} ZIP areas, {len(ids)} systems of a neighbor, {sum(rows[p]['population'] for p in ids):,} people")
old = sorted(p for p in out.glob("[A-Z][A-Z].json") if p.stem in INFO and p.stem not in links)
if old and (unread or not links):
    print(f"files of an earlier run, left as they are because {len(unread)} states weren't read: {' '.join(p.stem for p in old)}")
elif old:
    for p in old:
        p.unlink()
    print(f"files of an earlier run taken out, no system from across the line there now: {' '.join(p.stem for p in old)}")
home = {p for st in INFO if (site(st) / "zcta-water.json").exists() for r in json.loads((site(st) / "zcta-water.json").read_text(encoding="utf-8"))["rows"] for s in r["systems"] for p in [s["pwsid"]]}
lost = sorted((p for p in rows if p not in home), key=lambda p: -rows[p]["population"])
print(f"systems only a neighbor's ZIP areas have: {len(lost)}: " + "; ".join(f"{p} {rows[p]['name']} ({rows[p]['population']:,})" for p in lost[:30]))
print(f"ZIP areas with no system but a neighbor's: {len(only)}: {only[:30]}")
