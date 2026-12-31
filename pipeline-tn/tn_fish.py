"""Tennessee: waters where the state says no one should eat some or all kinds of fish, and the ZIP code areas each one touches.

The state's list is a PDF with no map. Its rows, their ends and their miles are typed below from our own reading of the list of August 2026 (reports-dec26/TN-research/04-fish.md, read on December 30, 2026).
The shapes are the state's own, from its 2024 water quality map (tn.py fetch), by the state's number for each stretch. So the match between the two is Ground Truth's work, and the report says so.
A ZIP code area is listed when the water comes within 100 m of it over at least 400 m of river, or 2 hectares of lake. Only Tennessee's ZIP code areas are looked at: a river that runs into another state has
that state's own advice there. "miles" cuts a river that many miles from its start (the mouth, or the state line for the Mississippi).

Run from the project's top folder: .venv/bin/python -B -I pipeline-tn/tn_fish.py     writes pipeline-tn/fish-zips.json"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tn as s  # noqa: E402
R = Path(__file__).resolve().parent.parent
P = "TN0"
# our short name: (lines by the state's number, areas by the state's number, miles, length in the state's list)
WATERS = {
    "cypress": (["8010210032_1000", "8010210032_2000"], [], None, 7.7),
    "loosahatchie": (["8010209001_1000", "8010209002_1000", "8010209002_2000"], [], 17, 17),
    "mckellar": ([], ["8010100001_1200"], None, None),
    "mississippi": (["8010100001_1000", "8010100001_2000"], ["8010100001_1100"], 31, 31),
    "nonconnah": (["801021100711_1000"], [], 1.8, 1.8),
    "wolf": (["8010210001_1000", "8010210002_1000", "8010210002_2000"], [], 18.9, 18.9),
    "beech": (["60400011163_1000", "60400011163_2000", "60400011163_3000"], [], None, 16.7),
    "bear": (["6010207026_0600"], [], None, None),
    "beaver": (["6010102042_1000", "6010102042_2000"], [], None, 20),
    "chattanooga": (["60200011244_1000", "60200011244_2000"], [], None, 7.7),
    "eastfork": (["6010207026_1000", "6010207026_2000"], [], 15, 15),
    "fortloudoun": ([], ["6010201020_1000", "6010201020_2000"], None, None),
    "littleriver": ([], ["6010201026_1000"], None, None),
    "meltonhill": ([], ["6010207006_1000"], None, None),
    "northfork": (["6010101001_1000"], [], None, 6.2),
    "poplar": ([], ["6010207001_0100"], None, None),
    "clinch": ([], ["6010207001_1000"], None, None),
    "wattsbar": ([], ["6010201001_1000", "6010201001_2000"], None, None),
}
# the end each cut river starts from: (lat, lon) near it
START = {"loosahatchie": (35.17, -90.07), "mississippi": (34.99, -90.31), "nonconnah": (35.08, -90.11), "wolf": (35.19, -90.06), "eastfork": (35.95, -84.38)}
MILE = 1609.344


def cut(g, start, meters):
    """The part of a river within so many meters of its start, along the water. A braided one is cut on its network of pieces."""
    import collections, heapq, shapely
    n = lambda p: (round(p[0] / 15), round(p[1] / 15))
    net, lines = collections.defaultdict(list), []
    for p in shapely.get_parts(shapely.node(g)):
        c = list(p.coords)
        for a, b in zip(c, c[1:]):
            w = shapely.LineString([a, b]).length
            lines.append((n(a), n(b), a, b))
            net[n(a)].append((n(b), w)), net[n(b)].append((n(a), w))
    first = min(net, key=lambda q: (q[0] * 15 - start.x) ** 2 + (q[1] * 15 - start.y) ** 2)
    far, todo = {}, [(0.0, first)]
    while todo or len(far) < len(net):
        if not todo:        # a gap where two stretches don't quite meet: step over it at its narrowest, 300 m at most
            gap, q, r = min((15 * ((q[0] - r[0]) ** 2 + (q[1] - r[1]) ** 2) ** .5, q, r) for q in far for r in net if r not in far)
            if gap > 300:
                break
            todo = [(far[q] + gap, r)]
        d, q = heapq.heappop(todo)
        if q not in far:
            far[q] = d
            for r, w in net[q]:
                if r not in far:
                    heapq.heappush(todo, (d + w, r))
    keep = [(a, b) for i, j, a, b in lines if min(far.get(i, 1e9), far.get(j, 1e9)) < meters]
    return shapely.MultiLineString(keep), max(far.values()), len(net) - len(far)


def main():
    import geopandas as gpd, shapely
    load = lambda n: {r["SOURCE_FEATUREID"]: r for r in s.TN.raw_json(n)}
    st, la = load("streams.json"), load("lakes.json")
    put = lambda gs: gpd.GeoSeries(gs, crs=4326).to_crs(32616)
    Z = s.m.zones(s.TN)
    out = {}
    for k, (lines, areas, miles, said) in WATERS.items():
        got, note = {}, ""
        if lines:
            g = shapely.union_all(list(put([shapely.from_wkt(st[P + i]["g"]) for i in lines])))
            whole = g.length
            if miles:
                q = START[k]
                g, reach, lost = cut(g, put([shapely.Point(q[1], q[0])]).iloc[0], miles * MILE)
                note = f"reach {reach / MILE:.1f} mi, {lost} corners not joined; "
            note += f"{whole / MILE:.1f} mi drawn, {g.length / MILE:.1f} used, {said} in the list; "
            for z, a in zip(Z.zcta, Z.geometry):
                n = g.intersection(a.buffer(100)).length
                if n:
                    got[str(z)] = max(got.get(str(z), 0), n / 400)
        for i in areas:
            g = shapely.make_valid(put([s.m.whole(shapely.from_wkt(la[P + i]["g"]))]).iloc[0])
            for z, a in zip(Z.zcta, Z.geometry):
                n = g.intersection(a.buffer(100)).area
                if n:
                    got[str(z)] = max(got.get(str(z), 0), n / 20_000)
        out[k] = sorted(z for z, n in got.items() if n >= 1)
        assert out[k], k
        print(k, note, out[k], "left out", {z: round(n, 2) for z, n in got.items() if n < 1})
    (R / "pipeline-tn/fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    main()
