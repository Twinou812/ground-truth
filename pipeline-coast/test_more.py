"""Tries what more.py and akaz_tools.py do with shapes and points as real map servers send them: rings that touch, cross or repeat, ZIP code areas whose
outline touches itself, points on a border, in the sea and just outside. Needs no network.

  python -I pipeline-coast/test_more.py <the app's public/data/OK folder> <an empty folder>
"""
import collections, json, math, random, sys
from pathlib import Path
src, work = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(Path(__file__).resolve().parent))
import shapely  # noqa: E402
import more as m, akaz_tools as t  # noqa: E402
rnd = random.Random(5)
fails = []
def expect(ok, what):
    print(("ok    " if ok else "WRONG ") + what)
    if not ok:
        fails.append(what)

# Awkward outlines, as map servers send them. Each is a list of rings and what is inside by "an odd number of rings go around it".
sq = lambda x, y, w, h=None: [[x, y], [x, y + (h or w)], [x + w, y + (h or w)], [x + w, y], [x, y]]
ODD = {"a hole that touches the edge along a line": ([sq(0, 0, 2), sq(0, 0.5, 1, 0.5)], 3.5), "two that cross": ([sq(0, 0, 2), sq(1, 1, 2)], 6), "a hole that touches at a corner": ([sq(0, 0, 2), [[0, 0], [1, 0.5], [0.5, 1], [0, 0]]], 3.625),
       "one that crosses itself": ([[[0, 0], [2, 2], [2, 0], [0, 2], [0, 0]]], 2), "an eight in one ring": ([[[0, 0], [0, 1], [1, 1], [1, 0], [2, 0], [2, -1], [1, -1], [1, 0], [0, 0]]], 2), "side by side": ([sq(0, 0, 2), sq(2, 0, 2)], 8),
       "a side shared in part": ([sq(0, 0, 2), sq(2, 0.5, 1)], 5), "an island in a hole": ([sq(0, 0, 4), sq(1, 1, 2), sq(1.5, 1.5, 1)], 13), "the same ring twice": ([sq(0, 0, 2), sq(0, 0, 2)], 4), "the same ring from another corner": ([sq(0, 0, 2), sq(0, 0, 2)[2:] + sq(0, 0, 2)[1:3]], 4), "a spike": ([[[0, 0], [0, 2], [2, 2], [3, 2], [2, 2], [2, 0], [0, 0]]], 4),
       "a pocket whose mouth is a line": ([[[0, 0], [10, 0], [10, 4], [4, 4], [4, 6], [10, 6], [10, 4], [10, 10], [0, 10], [0, 0]]], 88), "not closed": ([sq(0, 0, 2)[:4]], 4), "a flat one beside a good one": ([sq(0, 0, 2), [[5, 0], [6, 0], [7, 0], [5, 0]]], 4), "a point with no number": ([sq(0, 0, 2) + [[None, 1]]], 4), "only flat": ([[[0, 0], [1, 0], [2, 0], [0, 0]]], None), "nothing": ([], None),
       # These four together stop shapely's build_area ("side location conflict"), as California's layers did on December 26, 2026.
       "rings that stop build_area": ([[[4.0, 1.4], [3.6, 0.3], [2.5, -0.1], [1.7, 0.2], [0.9, 0.4], [0.4, 1.4], [0.7, 2.2], [1.7, 2.5], [2.6, 3.1], [3.4, 2.4], [4.0, 1.4]], [[2.6, 3.4], [2.6, 2.9], [2.3, 2.6], [1.8, 2.4], [1.3, 2.4], [1.0, 2.6], [0.9, 3.1], [0.4, 3.4], [0.6, 3.8], [1.0, 4.2], [1.3, 4.6], [1.8, 4.7], [2.1, 4.3], [2.8, 3.9], [2.6, 3.4]],
                                       [[3.0, 1.1], [2.9, 0.6], [2.6, 0.1], [2.1, -0.1], [1.6, -0.1], [1.1, 0.1], [0.8, 0.6], [0.7, 1.1], [0.8, 1.6], [1.1, 2.0], [1.6, 2.2], [2.1, 2.2], [2.6, 2.0], [2.9, 1.6], [3.0, 1.1]], [[5.6, 0.1], [3.7, -1.8], [1.8, 0.1], [3.7, 2.0], [5.6, 0.1]]], "count")}
def oddly(rings, x, y):
    """Even or odd, by hand."""
    n = 0
    for g in rings:
        for (x1, y1), (x2, y2) in zip(g, g[1:] + g[:1]):
            n += (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1
    return n % 2 == 1

print("map library", shapely.__version__, shapely.geos_version_string)
for what, (rings, area) in ODD.items():
    g = m.from_rings(rings)
    if area == "count":
        area = sum(oddly(rings, x / 50 + 0.007, y / 50 + 0.007) for x in range(-50, 350) for y in range(-100, 300)) / 2500
    expect(g is None if area is None else g.is_valid and g.geom_type in ("Polygon", "MultiPolygon") and abs(g.area - area) < 0.02, f"shapes: {what} ({'nothing' if g is None else round(g.area, 2)})")
wrong = 0
for _ in range(400):       # rings thrown at random, each looked at in 60 places
    rs = []
    for _ in range(rnd.randint(1, 5)):
        cx, cy, k, n = rnd.uniform(0, 4), rnd.uniform(0, 4), rnd.uniform(0.2, 2), rnd.randint(3, 12)
        g = [[round(cx + k * math.cos(-6.2832 * i / n) * rnd.uniform(0.2, 1.5), 1), round(cy + k * math.sin(-6.2832 * i / n) * rnd.uniform(0.2, 1.5), 1)] for i in range(n)]
        rs.append(g + [g[0]])
    g = m.from_rings(rs)
    for _ in range(60):
        x, y = rnd.uniform(-1, 6) + 0.00123, rnd.uniform(-1, 6) + 0.00321
        wrong += (g is not None and bool(shapely.contains_xy(g, x, y))) != oddly(rs, x, y)
expect(wrong == 0, f"shapes: 400 heaps of random rings, 24,000 places inside or outside as counted by hand ({wrong} wrong)")

# --- half a mile has to be half a mile: every state's map in meters
from pyproj import CRS  # noqa: E402
import importlib  # noqa: E402
for st in ("or", "ca"):
    if (Path(__file__).resolve().parent / f"{st}.py").exists():
        s = getattr(importlib.import_module(st), st.upper())
        expect(CRS(s.epsg).axis_info[0].unit_name == "metre", f"{st}.py measures in meters (map {s.epsg})")

# --- ZIP code areas: four squares side by side, one of them an eight whose two halves touch in a point, one with a hole. Then points all over
at = lambda x, y: [-121 + x, 44 + y]
ring = lambda *p: [at(*q) for q in p]
polys = {"97001": [[ring((0, 0), (.1, 0), (.1, .1), (0, .1), (0, 0))]], "97002": [[ring((.1, 0), (.2, 0), (.2, .1), (.1, .1), (.1, 0))]],
         "97003": [[ring((.2, 0), (.25, .05), (.3, 0), (.3, .1), (.25, .05), (.2, .1), (.2, 0))]], "97004": [[ring((.4, 0), (.6, 0), (.6, .2), (.4, .2), (.4, 0)), ring((.45, .05), (.55, .05), (.55, .15), (.45, .15), (.45, .05))]],
         "97005": [[ring((.45, .05), (.5, .05), (.5, .15), (.45, .15), (.45, .05))], [ring((-3, .3), (3, .3), (3, .4), (-3, .4), (-3, .3))]]}
def state(name, epsg, shapes):
    d = work / name; d.mkdir(parents=True)
    s = m.State(name, epsg); s.site = d
    (d / "zcta-shapes.json").write_text(json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"zcta": z}, "geometry": {"type": "MultiPolygon", "coordinates": p}} for z, p in shapes.items()]}))
    return s
s = state("T1", 2991, polys)
topo = m.State("OK", 5070); topo.site = src
o = t.outlines(topo)
r = t.rings(topo)
lost = [(z, round(1 - g.area / a, 4)) for z, g in zip(o.zcta, o.geometry) if (a := sum(m.from_rings(p).area for p in r[z])) and g.area < 0.999 * a]
expect(not lost, f"every ZIP code area of a real state keeps all of its land, also where its outline touches itself ({lost[:3]})")
def both(state, pts):
    z = {c: len(v) for c, v in m.by_zip(state, [(i, a, b) for i, (a, b) in enumerate(pts)]).items()}
    return z, m.recount(state, pts)
spots = [(44 + rnd.uniform(-.03, .43), -121 + rnd.uniform(-.05, .65)) for _ in range(6000)] + [(44 + y, -121 + x) for x in (0, .05, .1, .15, .2, .3, .45, .5) for y in (0, .05, .1, .15)] * 3 + [(44.3995, -118.5), (44.3005, -120.9), (0.0, 0.0)]
z, a = both(s, spots)
expect(not m.differ("made-up ZIP code areas", z, a) and sum(z.values()) > 2500, "points inside, on a border, on a corner, in a hole and outside: counted alike in two ways")
verts = [p for v in r.values() for poly in v for g in poly for p in g]
spots = [(y + rnd.gauss(0, .004), x + rnd.gauss(0, .006)) for x, y in rnd.sample(verts, min(20000, len(verts)))]
z, a = both(topo, spots)
expect(not m.differ("points along the real outlines", z, a), "20,000 points along the outlines of a real state: counted alike in two ways")
# A ZIP code area in two parts. Making the outlines simpler can push its small part over its own large one, and so over the edge of the neighbor whose hole it
# sits in. A place where the two parts overlap is in that ZIP code area, not outside it because two rings go around it (California, 95219, December 27, 2026).
small = ring((.09, .04), (.13, .04), (.13, .06), (.09, .06), (.09, .04))
two = {"97010": [[ring((0, 0), (.1, 0), (.1, .1), (0, .1), (0, 0))], [small]], "97011": [[ring((.1, 0), (.2, 0), (.2, .1), (.1, .1), (.1, 0)), small]]}
s2 = state("T2", 2991, two)
z, a = both(s2, [(44.05, -120.905), (44.05, -120.88), (44.05, -120.95), (44.05, -120.82)] + [(44 + rnd.uniform(0, .1), -121 + rnd.uniform(0, .2)) for _ in range(3000)])
expect(not m.differ("a ZIP code area whose two parts overlap", z, a), "where two parts of one ZIP code area overlap: counted alike in two ways")
# A hole that shares a side with the edge around it, from the app's own kind of file: the hole stays a hole
def topo_state(name, shapes):
    arcs, geo = [], []
    for z, ps in shapes.items():
        geo.append({"type": "MultiPolygon", "properties": {"zcta": z}, "arcs": []})
        for p in ps:
            geo[-1]["arcs"].append([])
            for g in p:
                q = [(round((x + 121) * 1e4), round((y - 44) * 1e4)) for x, y in g]
                arcs.append([q[0], *((c - a, d - b) for (a, b), (c, d) in zip(q, q[1:]))]); geo[-1]["arcs"][-1].append([len(arcs) - 1])
    d = work / name; d.mkdir(parents=True)
    s = m.State(name, 2991); s.site = d
    (d / "zcta-shapes.json").write_text(json.dumps({"type": "Topology", "transform": {"scale": [1e-4, 1e-4], "translate": [-121, 44]}, "arcs": arcs, "objects": {"zcta": {"type": "GeometryCollection", "geometries": geo}}}))
    return s
inner = ring((.06, .02), (.1, .02), (.1, .08), (.06, .08), (.06, .02))
s3 = topo_state("T3", {"97010": [[ring((0, 0), (.1, 0), (.1, .1), (0, .1), (0, 0)), inner]], "97011": [[inner]]})
z, a = both(s3, [(44.05, -120.92), (44.05, -120.98)] + [(44 + rnd.uniform(0, .1), -121 + rnd.uniform(0, .1)) for _ in range(3000)])
expect(not m.differ("a hole that shares a side", z, a) and abs(sum(g.area for g in t.outlines(s3).geometry) - 0.01) < 1e-9, "a hole that shares a side with the edge stays a hole: counted alike in two ways")
pocket = ring((0, 0), (.1, 0), (.1, .04), (.04, .04), (.04, .06), (.1, .06), (.1, .04), (.1, .1), (0, .1), (0, 0))
spike = ring((0, .2), (.1, .2), (.1, .25), (.13, .25), (.1, .25), (.1, .3), (0, .3), (0, .2))
s4 = topo_state("T4", {"97010": [[pocket]], "97011": [[ring((.04, .04), (.1, .04), (.1, .06), (.04, .06), (.04, .04))]], "97012": [[spike, ring((.06, .27), (.1, .27), (.1, .29), (.06, .29), (.06, .27))]]})
z, a = both(s4, [(44.05, -120.93), (44.251, -120.868)] + [(44 + rnd.uniform(0, .31), -121 + rnd.uniform(-.01, .14)) for _ in range(6000)])
expect(not m.differ("a pocket and a spike", z, a) and t.outlines(s4).geometry[0].area < 0.0089, "a pocket whose mouth has shrunk to a line stays outside, and a spike still counts as the closest line: counted alike in two ways")
z, a = both(topo, spots)
for what, change in (("feet taken for meters", lambda: {c: len(v) for c, v in m.by_zip(topo, [(i, *p) for i, p in enumerate(spots)], 0.15).items()}), ("one count too high", lambda: z | {(k := max(z, key=z.get)): round(z[k] * 1.6)}),
                     ("a ZIP code area left out", lambda: {c: n for c, n in z.items() if c != max(z, key=z.get)})):
    expect(bool(m.differ(what, change(), a)), f"the second count notices: {what}")
expect(m.recount(topo, []) == {} and not m.differ("nothing at all", {}, {}), "an empty list: nothing, and nothing breaks")
far = [(p[0] + 20, p[1]) for p in spots[:50]]
expect(both(topo, far) == ({}, {}), "points far away belong to no ZIP code area")

# --- shares, with shapes that only touch, lines left over, and nothing
g = m.frame(s, m.as_wkt([({"k": 1}, m.from_rings([ring((0, 0), (.05, 0), (.05, .1), (0, .1), (0, 0)), ring((.05, 0), (.1, 0), (.1, .1), (.05, .1), (.05, 0))])), ({"k": 2}, None), ({"k": 3}, shapely.GeometryCollection([shapely.LineString([at(.1, 0), at(.1, .1)]), shapely.Polygon(ring((.2, 0), (.2, .1), (.19, .1), (.19, 0)))]))]), ("k",))
got = {c: round(v, 2) for c, v in m.share(s, g).items()}
expect(got == {"97001": 1.0, "97002": 0.1}, f"shares of a ZIP code area: whole, a tenth, and none for one that is only touched ({got})")
near = m.from_rings([ring((0, 0), (.1, 0), (.1, .1), (0, .1), (0, 0)), [at(.02, .02), at(.0999999, .02), at(.0999999, .08), at(.02, .08), at(.02, .02)]])      # a hole a centimeter from the edge
got = m.share(s, m.frame(s, m.as_wkt([({"k": 1}, near)]), ("k",)))
expect(near.is_valid and abs(got["97001"] - 0.52) < 0.001, f"a hole that shares a side with the edge once the shape is saved stays a hole ({round(got['97001'], 3)} of the ZIP code area, not 1)")
expect(m.share(s, m.frame(s, [], ("k",))) == {}, "an empty layer: no shares, and nothing breaks")
expect([m.calm(x) for x in ("SAN LUIS CITY OF", "SCWC LACW Main", "Oak Hill WSC")] == ["City of San Luis", m.calm("SCWC LACW Main"), "Oak Hill WSC"] and not __import__("re").search(r"\b[A-Z]{4,} [A-Z]{4,}\b", m.calm("SCWC LACW Main")), "no name keeps two words in capitals side by side")
print("\nALL GOOD" if not fails else f"\n{len(fails)} WRONG: {fails}")
sys.exit(1 if fails else 0)
