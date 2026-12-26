"""Takes out the outlines that EPA's service map draws in the wrong place (pipeline/wrong_maps.csv).

usage: .venv/bin/python -I pipeline/fix_maps.py <TX|LA> [site dir]     (default site dir: site-data/<state>/site)

EPA's map covers most systems, but it can put one in another county: its computer model drew Franklin Parish's Turkey Creek Water System on the
village of Turkey Creek, 124 km away, and a report for that village showed the wrong system's violations. Each system in the csv is one whose
area lies more than 8 km from the county that both its own number and EPA's record give. For each, this takes out:
- its outline (water-boundaries.json and .geojson), and with it the map a pin is checked against
- its boundary_type, so the report doesn't say there is a map
- its ties to ZIP areas that came from that outline (match=overlap). A tie by name stays.
build_all.py runs it before add_by_town.py, which may then tie the system by its town's name. If not, reports name it in its own county.
It changes nothing else, and running it twice changes nothing the second time. When EPA moves an outline near the right county, it says so and stops:
take the row out of the csv then.
"""
import csv, json, math, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from add_tribal import ROOT, dump

NOTE = " Left out: {n} systems whose area EPA's map draws in the wrong county (pipeline/wrong_maps.csv)."


def flat(a):
    return [a] if isinstance(a, int) else [y for x in a for y in flat(x)]


def renumber(a, new):
    return [renumber(x, new) for x in a] if isinstance(a, list) else new[a] if a >= 0 else ~new[~a]


def points(topo, geom):
    (sx, sy), (tx, ty) = topo["transform"]["scale"], topo["transform"]["translate"]
    for i in flat(geom["arcs"]):
        x = y = 0
        for dx, dy, *_ in topo["arcs"][i if i >= 0 else ~i]:
            x += dx; y += dy
            yield x * sx + tx, y * sy + ty


def main(argv):
    if not argv or argv[0] not in ("TX", "LA"):
        sys.exit(__doc__)
    st, site = argv[0], Path(argv[1]) if len(argv) > 1 else ROOT / "site-data" / argv[0] / "site"
    with open(HERE / "wrong_maps.csv", encoding="utf-8", newline="") as f:
        wrong = {r["pwsid"]: r for r in csv.DictReader(f) if r["state"] == st}
    names = ("water-systems.json", "zcta-water.json", "water-boundaries.json")
    text = {n: (site / n).read_text(encoding="utf-8") for n in names}
    ws, zw, wb = (json.loads(text[n]) for n in names)
    for n, o in zip(names, (ws, zw, wb)):
        if dump(o) != text[n]:
            sys.exit(f"fix_maps {st}: {n} isn't written the way the pipeline writes it. Nothing was written.")
    known = {r["pwsid"]: r for r in ws["rows"]}
    gone = sorted(set(wrong) - set(known))
    if gone:
        print(f"fix_maps {st}: no longer in the list of systems, so nothing to do for {gone}")

    # an outline that EPA has moved since is no longer the one a person looked at
    shapes = wb["objects"]["water"]["geometries"]
    for g in shapes:
        p = g["properties"]["pwsid"]
        if p in wrong:
            la, lo = map(float, wrong[p]["drawn_at"].split())
            near = min(math.hypot((x - lo) * 111 * math.cos(math.radians(la)), (y - la) * 111) for x, y in points(wb, g))
            if near > 25:
                sys.exit(f"fix_maps {st}: EPA's outline for {p} is now {near:.0f} km from where it was. Look at it, and take it out of wrong_maps.csv if it's right. Nothing was written.")

    drop = [g for g in shapes if g["properties"]["pwsid"] in wrong]
    wb["objects"]["water"]["geometries"] = keep = [g for g in shapes if g["properties"]["pwsid"] not in wrong]
    used = sorted({i if i >= 0 else ~i for g in keep for i in flat(g.get("arcs", []))})
    new = {i: k for k, i in enumerate(used)}
    if drop:
        for g in keep:
            if "arcs" in g:
                g["arcs"] = renumber(g["arcs"], new)
        wb["arcs"] = [wb["arcs"][i] for i in used]
        if "bbox" in wb:
            xs, ys = zip(*(q for g in keep if "arcs" in g for q in points(wb, g)))
            wb["bbox"] = [round(v, 5) for v in (min(xs), min(ys), max(xs), max(ys))]
    untyped = [p for p in wrong if p in known and known[p].pop("boundary_type", None)]
    cut = []
    for r in zw["rows"]:
        stay = [s for s in r["systems"] if not (s["pwsid"] in wrong and s["match"] == "overlap")]
        cut += [(r["zcta"], s["pwsid"], s.get("share")) for s in r["systems"] if s not in stay]
        r["systems"] = stay
    empty = [r["zcta"] for r in zw["rows"] if not r["systems"]]
    zw["rows"] = [r for r in zw["rows"] if r["systems"]]

    print(f"fix_maps {st}: {len(drop)} outlines, {len(untyped)} map labels and {len(cut)} ties to ZIP areas taken out")
    for z, p, s in cut:
        print(f"  {z}: {p} {known[p]['name']} ({known[p]['population']:,} people, {wrong[p]['county']}; share was {s})")
    if empty:
        print("  no system left in:", empty)
    if not (drop or untyped or cut):
        return
    note = NOTE.format(n=len([p for p in wrong if p in known]))
    for o in (ws, zw, wb):
        if "wrong_maps.csv" not in o["meta"]["notes"]:
            o["meta"]["notes"] += note
    for n, o in zip(names, (ws, zw, wb)):
        (site / n).write_text(dump(o), encoding="utf-8")
    gj = site / "water-boundaries.geojson"
    if gj.exists():
        o = json.loads(gj.read_text(encoding="utf-8"))
        o["features"] = [f for f in o["features"] if f["properties"]["pwsid"] not in wrong]
        gj.write_text(json.dumps(o, separators=(",", ":"), allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
