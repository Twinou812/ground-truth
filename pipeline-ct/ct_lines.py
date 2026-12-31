"""Connecticut: gives five Aquarion systems their own part of one outline that EPA's map draws as a single system.

usage: .venv/bin/python -B -I pipeline-ct/ct_lines.py site-data/CT/site [--write]      after the shared build, before by_hand.py and ct_people.py. A second run changes nothing

What is wrong in the source. The state gave EPA one outline of Aquarion's pipes in lower Fairfield County, under the number of Aquarion-Eastern Fairfield County (CT0150011). It also covers
Greenwich, Stamford, Darien and New Canaan, and most of the pipes in Newtown and Bethel. Each of those has a system number, tests and violations of its own. So EPA's map
put Eastern Fairfield's record in front of about 208,000 people who drink another system's water, and EPA's computer drew small spots for the real ones in other towns
(Greenwich's in Wolcott, 45 miles away; Stamford's in Weston; New Canaan's in Easton).

How we know. 1) People (2020 Census blocks) inside the outline: 577,935. EPA and the state both say the system serves 351,756. 2) The part in each town holds about the people that the town's own
system serves: Greenwich 55,360 and 53,297; Stamford 122,529 and 119,214; Darien 19,653 and 18,737; New Canaan 10,599 and 10,097; Newtown and Bethel together 6,002 and 6,054 (EPA's number is the second of each pair).
3) The state's list of community systems (pws_community.xlsx, read December 29, 2026) gives each of the five its town, and the towns that Aquarion lists for Eastern Fairfield don't include
Greenwich, Stamford, Darien or New Canaan. 4) Newtown is less sure: Aquarion lists it for both systems. The big piece around the town center, with Bethel's, goes to Newtown Regional. The small
piece at the Monroe line stays with Eastern Fairfield. The report says that we moved these lines.

The cut is along the Census Bureau's 2020 town lines. Shares of land are worked out as water.py does: at least 0.5% of the ZIP area or 5% of the system's own area.
"""
import json, sys
from pathlib import Path
import geopandas as gpd, pyogrio, shapely
from shapely.ops import unary_union
ROOT = Path(__file__).resolve().parent.parent
BIG = "CT0150011"
TOWNS = {"CT0570011": "Greenwich", "CT1350011": "Stamford", "CT0350011": "Darien", "CT0900011": "New Canaan"}
NEWTOWN = "CT0970011"
NOTE = " In Connecticut, the outline that EPA's map gives Aquarion-Eastern Fairfield County (CT0150011) was cut along town lines by Ground Truth, and the parts in Greenwich, Stamford, Darien, New Canaan and most of Newtown and Bethel were given to the systems of those towns (pipeline-ct/ct_lines.py)."
dump = lambda o: json.dumps(o, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def new_lines():
    raw = gpd.read_file(ROOT / "data/raw/US/CT/us_epa_cws_boundaries/water_system_boundaries_CT.geojson").to_crs(5070).set_index("PWSID").geometry.make_valid()
    f = sorted((ROOT / "data/raw/CT-local").glob("*/tl_2020_09_cousub.zip"))[-1]
    town = pyogrio.read_dataframe(f"zip://{f}")[["NAME", "geometry"]].to_crs(5070).set_index("NAME").geometry
    big, got = raw[BIG], {}
    for p, t in TOWNS.items():
        got[p] = big.intersection(town[t])
    part = [g for g in shapely.get_parts(big.intersection(town["Newtown"])) if g.area > 5e6]
    assert len(part) == 1, len(part)
    got[NEWTOWN] = unary_union([part[0], big.intersection(town["Bethel"]), raw[NEWTOWN]])
    got[BIG] = big.difference(unary_union([town[t] for t in TOWNS.values()] + [town["Bethel"], part[0]]))
    only = lambda g: unary_union([x for x in shapely.get_parts(g) if x.geom_type.endswith("Polygon") and x.area > 2e4])       # no slivers
    return {p: only(g) for p, g in got.items()}


def to_topo(wb, shapes):
    """Puts these outlines into the file, each ring as an arc of its own, and drops arcs that nothing uses."""
    sys.path.insert(0, str(ROOT / "pipeline-us"))
    from by_hand import flat, renumber
    (sx, sy), (tx, ty) = wb["transform"]["scale"], wb["transform"]["translate"]
    geoms = [g for g in wb["objects"]["water"]["geometries"] if g["properties"]["pwsid"] not in shapes]
    for p, s in sorted(shapes.items()):
        polys = []
        for q in shapely.get_parts(s):
            q = shapely.geometry.polygon.orient(q, -1)          # as the rest of the file: outer rings clockwise, for d3
            ids = []
            for ring in [q.exterior, *q.interiors]:
                pts, last, arc = [], None, []
                for x, y in ring.coords:
                    k = (round((x - tx) / sx), round((y - ty) / sy))
                    if k != last:
                        pts.append(k)
                    last = k
                if len(pts) < 4:
                    continue
                px = py = 0
                for x, y in pts:
                    arc.append([x - px, y - py])
                    px, py = x, y
                ids.append([len(wb["arcs"])])
                wb["arcs"].append(arc)
            if ids:
                polys.append(ids)
        geoms.append({"type": "MultiPolygon", "arcs": polys, "properties": {"pwsid": p}} if len(polys) > 1 else {"type": "Polygon", "arcs": polys[0], "properties": {"pwsid": p}})
    used = sorted({i if i >= 0 else ~i for g in geoms for i in flat(g.get("arcs", []))})
    new = {i: k for k, i in enumerate(used)}
    for g in geoms:
        if "arcs" in g:
            g["arcs"] = renumber(g["arcs"], new)
    wb["arcs"] = [wb["arcs"][i] for i in used]
    wb["objects"]["water"]["geometries"] = geoms


def main(folder, write):
    folder = Path(folder)
    files = {n: json.loads((folder / n).read_text(encoding="utf-8")) for n in ("water-systems.json", "zcta-water.json", "water-boundaries.json")}
    ws, zw, wb = files.values()
    if NOTE in zw["meta"]["notes"]:
        return print("done before, nothing changed")
    lines = new_lines()
    z = gpd.read_file(f"zip://{ROOT / 'data/raw/census_geo/2026-12-22/cb_2020_us_zcta520_500k.zip'}").to_crs(5070).set_index("GEOID20").geometry
    known = {r["zcta"] for r in json.loads((folder / "zcta.json").read_text(encoding="utf-8"))["rows"]}
    z = z[z.index.isin(known)]
    rows = {r["zcta"]: r for r in zw["rows"]}
    for r in rows.values():
        r["systems"] = [s for s in r["systems"] if s["pwsid"] not in lines]
    for p, g in lines.items():
        a = z.intersection(g).area
        for q, v in a[a > 0].items():
            if v / z[q].area >= .005 or v / g.area >= .05:
                rows.setdefault(q, {"zcta": q, "systems": []})["systems"].append({"pwsid": p, "share": round(v / z[q].area, 2), "match": "overlap"})
    for r in rows.values():
        r["systems"].sort(key=lambda s: -s.get("share", -1))
    zw["rows"] = [r for _, r in sorted(rows.items()) if r["systems"]]
    for r in ws["rows"]:
        if r["pwsid"] in lines:
            r["boundary_type"] = "provided"
    wgs = gpd.GeoSeries(lines, crs=5070).to_crs(4326).simplify(.002, preserve_topology=True).make_valid()
    to_topo(wb, {p: unary_union([x for x in shapely.get_parts(g) if x.geom_type.endswith("Polygon")]) for p, g in wgs.items()})
    zw["meta"]["notes"] += NOTE
    wb["meta"]["notes"] += NOTE
    for p, g in lines.items():
        print(p, f"{g.area / 1e6:,.1f} km2", " ".join(f"{r['zcta']}:{s['share']}" for r in zw["rows"] for s in r["systems"] if s["pwsid"] == p))
    if write:
        for n, o in files.items():
            (folder / n).write_text(dump(o), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], "--write" in sys.argv)
