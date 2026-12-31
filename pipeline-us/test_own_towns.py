"""Run: .venv/bin/python -I pipeline-us/test_own_towns.py"""
import io, json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import geopandas as gpd, shapely
from shapely.geometry import Point, box
import own_towns
from own_towns import FIELDS, MILE, county_of, outlines, rows_for

n = 0
def ok(name, x):
    global n
    assert x, name
    n += 1
    print("ok", name)

B = lambda x1, y1, x2, y2: box(*(v * MILE for v in (x1, y1, x2, y2)))
P = lambda x, y: Point(x * MILE, y * MILE)
# Two ZIP areas side by side, 20 miles square each. The town lies across the line: 9,000 of its people in A, 1,000 in B. 1,000 others live in A and 19,000 in B.
zips = gpd.GeoDataFrame({"zcta": ["39001", "39002"]}, geometry=[B(0, 0, 20, 20), B(20, 0, 40, 20)])
town, a, b = B(11, 0, 21, 10), B(11, 0, 20, 10), B(20, 0, 21, 10)
hit = gpd.GeoDataFrame({"zcta": ["39001", "39002", "39001", "39002"], "town": ["28T", "28T", None, None], "n": [9000., 1000., 1000., 19000.]},
                       geometry=[a, b, B(0, 0, 20, 20).difference(a), B(20, 0, 40, 20).difference(b)])
cty = {"28001": B(0, 0, 40, 20)}
T, O = "MS0010001", "MS0010002"
def run(lines, wells=None, ties=None, skip=(), modeled=(T, O), names=()):
    r, said = rows_for({T: ("28T", "Town")}, hit, zips, {"28T": town}, lines, wells or {}, ties or {}, set(skip), "Dec 28, 2026", cty, set(modeled), names)
    return [(x["pwsid"], x["do"], x["zip"], x["people"]) for x in r], said, r
over = lambda p, s: {p: {"pwsid": p, "share": s, "match": "overlap"}}

got, said, rows = run({T: B(11, 10, 14, 12)}, ties={"39001": over(T, .015)})
ok("a town whose outline is only beside it: its ZIP areas name it by its people", got == [(T, "untie", "39001", ""), (T, "tie", "39001", .9), (T, "tie", "39002", .05)])
ok("and each row says where, in both languages, and why", all(x["basis"] for x in rows) and rows[1]["places_en"] == "in Town" and rows[1]["places_es"] == "en Town" and list(rows[1]) == FIELDS)
got, _, _ = run({T: town}, ties={"39001": over(T, .225), "39002": over(T, .025)})
ok("a town that EPA's map has: only its share of the people is added, where that says more than the land", got == [(T, "tie", "39001", .9), (T, "tie", "39002", .05)])
got, _, _ = run({T: town}, ties={"39001": over(T, .95), "39002": over(T, .5)})
ok("and nothing where the land says more", got == [])
got, _, _ = run({T: a}, ties={"39001": over(T, .225)})
ok("a town that EPA's map has in one ZIP area only: the other gets it", got == [(T, "tie", "39001", .9), (T, "tie", "39002", .05)])
got, _, _ = run({T: B(0, 0, 40, 20).difference(town)}, ties={"39001": over(T, .7), "39002": over(T, .9)})
ok("an outline with a hole where the town is", got == [(T, "untie", "39001", ""), (T, "tie", "39001", .9), (T, "untie", "39002", ""), (T, "tie", "39002", .05)])
got, said, _ = run({T: B(30, 15, 32, 17)}, {T: [P(15, 5)]}, {"39002": over(T, .01)})
ok("an outline miles from the town and from the wells goes", got == [(T, "unmap", "", ""), (T, "tie", "39001", .9), (T, "tie", "39002", .05)] and any("off the map" in x for x in said))
got, _, _ = run({T: B(30, 15, 32, 17)}, {T: [P(31, 16)]}, {"39002": over(T, .01)})
ok("one with its wells stays", [x[1] for x in got] == ["tie", "untie", "tie"])
got, _, _ = run({})
ok("a town's system without an outline", got == [(T, "tie", "39001", .9), (T, "tie", "39002", .05)])
got, _, _ = run({}, skip=[T])
ok("what by_hand.csv has is left alone", got == [])

away = {O: B(30, 15, 32, 17), T: town}
both = {"39001": over(T, .95), "39002": {**over(T, .5), **over(O, .01)}}
got, _, rows = run(away, {O: [P(5, 15), P(6, 15)]}, both)
ok("another system miles from its wells moves to them", got == [(O, "unmap", "", ""), (O, "tie", "39001", "")] and rows[1]["places_en"].startswith("where") and "2 of its 2 wells" in rows[1]["basis"])
got, said, _ = run(away, {O: [P(23, 10), P(24, 10)]}, both, modeled=[T])
ok("a permit area of the state's with its wells some miles off: only named", got == [] and any("LOOK left alone" in x for x in said) and len(run(away, {O: [P(23, 10), P(24, 10)]}, both)[0]) == 2)
ok("and one more than ten miles off is another system's of that name", len(run(away, {O: [P(5, 15), P(6, 15)]}, both, modeled=[T])[0]) == 2)
ok("one well close to the outline is enough to leave it", run(away, {O: [P(5, 15), P(30, 13)]}, both)[0] == [])
got, said, _ = run(away, {O: [P(5, 15), P(5, 30), P(6, 30)]}, both)
ok("wells outside its county: only named", got == [] and any("LOOK only named" in x for x in said))
ok("no wells on the list: left alone", run(away, {}, both)[0] == [])
ok("the county in a system's number", county_of("MS0240003") == "28047" and county_of("MS0180008") == "28035" and county_of("MS0380005") == "28075")

got, said, rows = run({T: town}, {O: [P(5, 15), P(6, 15), P(25, 5)], "MS0010003": [P(5, 15)]}, {"39002": {**over("MS0010003", .2)}}, names=[T, O, "MS0010003", "MS0010004"])
ok("a system with no outline and in no ZIP area goes to its wells", [x for x in got if x[0] != T] == [(O, "tie", "39001", ""), (O, "tie", "39002", "")] and "2 of its 3 wells" in rows[-2]["basis"])

def stray(ties, wells, keep=()):
    r, said = rows_for({}, hit, zips, {}, {}, wells, ties, set(), "Dec 28, 2026", {"28001": B(0, 0, 40, 20), "28003": B(60, 0, 80, 20)}, set(), (), keep)
    return [(x["pwsid"], x["do"], x["zip"]) for x in r], said
S = "MS0020001"
ok("a tie far from the wells and the county goes", stray({"39001": over(S, .3), "39002": over(S, .3)}, {S: [P(70, 5)]})[0] == [(S, "untie", "39001"), (S, "untie", "39002")])
ok("not one with a well close by, or one the table keeps", stray({"39002": over(S, .3)}, {S: [P(55, 5)]})[0] == [] and stray({"39001": over(S, .3)}, {S: [P(70, 5)]}, {S})[0] == [])
got, said = stray({"39001": {S: {"pwsid": S, "match": "community", "places": ["Town"]}}}, {})
ok("one by its name is only named", got == [] and any("LOOK far away" in x for x in said))

# Rule 3: a system whose outline has two pieces near its wells and one 60 miles off, in another county.
two = {"28001": B(0, 0, 40, 20), "28003": B(80, 0, 120, 20)}
wide = gpd.GeoDataFrame({"zcta": ["39001", "39002", "39009"]}, geometry=[B(0, 0, 20, 20), B(20, 0, 40, 20), B(80, 0, 120, 20)])
near, more, other = B(2, 2, 6, 6), B(10, 2, 12, 6), B(90, 5, 99, 10)
O3 = {O: shapely.union_all([near, more, other])}
t3 = {"39001": over(O, .1), "39009": over(O, .06)}
def far(lines, wells, table, ties=t3, skip=()):
    r, said, left = own_towns.far_pieces(lines, wells, wide, ties, set(skip), "Dec 28, 2026", two, table, lambda p: f"{p.y / MILE:.1f},{p.x / MILE:.1f}")
    return [(x["pwsid"], x["do"], x["zip"], x["places_en"]) for x in r], said, left
ok("pieces close together are one", len(own_towns.pieces_of(O3[O])) == 2)
got, said, left = far(O3, {O: [P(3, 3)]}, [(O, P(89, 5), "cut", "Central's land")])
ok("a piece of another utility's goes, with its tie, and the rest stays", got == [(O, "cut", "", "7.5,94.5"), (O, "untie", "39009", "")] and left[O].equals(shapely.union_all([near, more])) and any("piece cut" in x and "Central's land" in x for x in said))
got, said, left = far(O3, {}, [(O, P(89, 5), "cut", "Central's land")])
ok("with no well on the list, its county decides", [x[1] for x in got] == ["cut", "untie"])
got, said, left = far(O3, {O: [P(3, 3)]}, [])
ok("one that isn't in the table is only named", got == [] and left[O] is O3[O] and any("LOOK a piece far away" in x for x in said))
got, said, left = far(O3, {O: [P(3, 3)]}, [(O, P(89, 5), "keep", "its own")])
ok("one that the table keeps stays", got == [] and any("as the table says" in x for x in said))
ok("one with a well there isn't far", far(O3, {O: [P(3, 3), P(95, 6)]}, [])[:2] == ([], []))
got, said, _ = far({O: shapely.union_all([near, more])}, {O: [P(3, 3)]}, [(O, P(89, 5), "cut", "Central's land")])
ok("a row whose piece isn't there says so", got == [] and any("no such piece" in x for x in said))

topo = {"transform": {"scale": [1, 1], "translate": [0, 0]}, "arcs": [[[0, 0], [4, 0], [0, 4]], [[4, 4], [-4, 0], [0, -4]], [[1, 1], [0, 2], [2, 0], [0, -2], [-2, 0]]],
        "objects": {"water": {"geometries": [{"type": "Polygon", "properties": {"pwsid": "x"}, "arcs": [[0, 1], [2]]}, {"type": "MultiPolygon", "properties": {"pwsid": "y"}, "arcs": [[[~2]]]}]}}}
s = outlines(topo)
ok("outlines keep their holes", s["x"].area == 12 and s["y"].area == 4)

def fake(url, timeout):
    asked.append(url)
    return io.BytesIO(json.dumps(answers.pop(0)).encode())
f = lambda i, y, x: {"attributes": {"DOH_ID": i, "Latitude": y, "Longitude": x}}
own_towns.urllib.request.urlopen, own_towns.time.sleep = fake, lambda s: None
asked, answers = [], [{"features": [f("0010001-01", 31.5, -91.4), f("0010001-01", 31.5, -91.4), f("0010001-02", 0, 0), f("0010002-01", 31.6, -91.3)]}] + [{"features": []}] * 16
with tempfile.TemporaryDirectory() as d:
    own_towns.get_wells(Path(d) / "w")
    w = json.loads((Path(d) / "w" / "wells.json").read_text())["rows"]
    ok("wells: each once, none without a place, and nobody's name asked for", w == [["MS0010001", 31.5, -91.4], ["MS0010002", 31.6, -91.3]] and len(asked) == 17 and not any("Owner" in u for u in asked))
    answers = [{"features": [], "exceededTransferLimit": True}]
    try:
        own_towns.get_wells(Path(d) / "v")
        ok("a cut list stops it", False)
    except SystemExit as e:
        ok("a cut list stops it", "STOP" in str(e))
print(f"{n} tests passed")
