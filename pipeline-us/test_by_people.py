"""usage: python -I pipeline-us/test_by_people.py     (made-up places on a flat map; no files read)"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import geopandas as gpd, shapely
from by_people import MILE, fill, home_part, pieces, settle, shares

CRS = "EPSG:3338"
box = lambda x, y, w, h: shapely.box(x * MILE, y * MILE, (x + w) * MILE, (y + h) * MILE)
frame = lambda **k: gpd.GeoDataFrame(k, crs=CRS)

cty = frame(GEOID=["02001", "02002", "02003"], NAME=["City", "Wild", "Next"], STATEFP=["02"] * 3, geometry=[box(0, 0, 40, 40), box(-400, 0, 400, 100), box(40, 0, 60, 40)])
tr = frame(GEOID=["02001000100", "02002000100", "02003000100"], geometry=[box(0, 0, 40, 40), box(-400, 0, 400, 100), box(40, 0, 60, 40)])
pl = frame(GEOID=["0200001", "0200002", "0200003", "0200004", "0200005"], geometry=[box(0, 0, 10, 10), box(-300, 50, 1, 1), box(42, 0, 2, 2), box(20, 20, 2, 2), box(-240, 15, 1, 1)])
pop = {"02001000100": 10300, "02002000100": 500, "02003000100": 900, "0200001": 10000, "0200002": 100, "0200003": 800, "0200004": 200, "0200005": 4}
zc = frame(zcta=["99001", "99002", "99003", "99004", "99005", "99006", "99007", "99008"], geometry=[
    shapely.MultiPolygon([box(1, 1, 2, 2), box(-250, 10, 20, 20)]),          # a downtown, and 230 miles off a hundred times its land with a hamlet of 4 (99503, 99701)
    shapely.union_all([box(25, 0, 15, 10), box(40, 0, 4.5, 10)]),            # more land in City, the town in Next
    box(3, 3, 3, 3),                                                         # inside the town: nothing to say
    box(20, 12, 20, 20),                                                     # one county, a town in its corner, the point in the hills
    shapely.MultiPolygon([box(3, 0, 7, 3), box(-301, 49, 3, 3)]),            # a town, and a small village 300 miles off in the same ZIP code (99559: Bethel and Kongiganak)
    box(-100, 50, 30, 30),                                                   # hardly anyone: stays
    shapely.MultiPolygon([box(6, 6, 1, 1), box(-302, 48, 5, 5)]),            # half the people in a far village with more land
    shapely.MultiPolygon([box(-300, 50, 1, 1), box(-242, 12, 6, 6)])])       # two villages of one wild county, the smaller with more land (99571: Cold Bay and Nelson Lagoon)
pts = {"99001": box(-250, 10, 20, 20).centroid, "99002": box(25, 0, 10, 10).centroid, "99003": box(3, 3, 3, 3).centroid, "99004": box(36, 14, 1, 1).centroid,
       "99005": box(-301, 49, 1, 1).centroid, "99006": box(-100, 50, 30, 30).centroid, "99007": box(6, 6, 1, 1).centroid, "99008": box(-300, 50, 1, 1).centroid}
before = zc.geometry.to_wkb().tolist()
homes, county, moved, rows = settle(zc, cty, tr, pl, pop, pts)
said, shape = {x["zcta"]: x for x in rows}, dict(zip(zc.zcta, zc.geometry))

assert zc.geometry.to_wkb().tolist() == before
print("ok no outline changes")
assert county["99001"] == "02001" and box(1, 1, 2, 2).contains(moved["99001"]) and "far_land" in said["99001"] and homes["99001"].equals(box(1, 1, 2, 2)), said.get("99001")
print("ok with most land far from the people, the county and the point follow the people, and only the home part is weighed")
assert county["99002"] == "02003" and box(42, 0, 2, 2).contains(moved["99002"]), said.get("99002")
print("ok the county is the one most people live in, not the one with most of the land")
assert not {"99003", "99006"} & {*said, *county, *moved, *homes}
print("ok a ZIP code area inside its town, or with hardly anyone, stays as it is")
assert "99004" not in county and box(20, 20, 2, 2).contains(moved["99004"]) and said["99004"]["miles"] > 3, said.get("99004")
print("ok a point far from the town moves to the town")
assert "99005" not in homes and "99005" not in county and box(3, 0, 7, 3).contains(moved["99005"]) and not {"99007", "99008"} & {*homes}, (said.get("99005"), said.get("99007"))
print("ok a village far from the big town of its ZIP code stays in it, so does one where a real part of the people live, and so does a second village of the same county")

# Water systems: the town's, a village's far from it, and one that stands only on the far land of 99001
ws = frame(PWSID=["TOWN", "VILLAGE", "HAMLET"], geometry=[box(1, 1, 2, 1), box(-300, 50, 1, 1), box(-240, 15, 1, 1)])
z = zc.assign(zarea=zc.area)
ov = gpd.overlay(z, ws, how="intersection", keep_geom_type=True)
got = {(q, p): s for q, p, s in zip(ov.zcta, ov.PWSID, shares(ov, homes))}
raw = {(q, p): s for q, p, s in zip(ov.zcta, ov.PWSID, ov.area / ov.zarea)}
assert abs(got["99001", "TOWN"] - .5) < 1e-9 and raw["99001", "TOWN"] < .01
assert got["99001", "HAMLET"] == raw["99001", "HAMLET"] > 0 and got["99005", "VILLAGE"] == raw["99005", "VILLAGE"] > 0 and got.keys() == raw.keys()
assert all(got[k] == raw[k] for k in raw if k[0] != "99001")
print("ok a town's system covers its share of the home part, and no system is lost, not in a far village and not on the far land")
h = dict(zip(zc.zcta, home_part(z, homes).geometry))
assert h["99001"].equals(homes["99001"]) and all(h[q].equals(shape[q]) for q in shape if q != "99001")
print("ok hazards and fires are weighed over the home part, and over the whole ZIP code area everywhere else")

# Connecticut: the tracts carry the planning regions' numbers, the outlines the old counties'
c2 = frame(GEOID=["09001", "09003"], NAME=["Fairfield", "Hartford"], STATEFP=["09"] * 2, geometry=[box(0, 0, 40, 40), box(40, 0, 40, 40)])
t2 = frame(GEOID=["09110000100", "09190000200"], geometry=[box(0, 0, 40, 40), box(40, 0, 40, 40)])
p2 = frame(GEOID=["0900001"], geometry=[box(35, 0, 4, 4)])
_, county, _, said = settle(frame(zcta=["06001"], geometry=[box(35, 0, 15, 4)]), c2, t2, p2, {"09110000100": 6000, "09190000200": 100, "0900001": 5000}, {"06001": box(44, 1, 1, 1).centroid})
assert county == {"06001": "09001"}, (county, said)
print("ok the county comes from the outline, not from the tract's number")

# Louisville: a town on the map that the survey has no count for. Its people are the tract's
t3 = frame(GEOID=["21111000100", "21111000200"], geometry=[box(0, 0, 4, 4), box(4, 0, 8, 4)])
p3 = frame(GEOID=["2148000", "2170050"], NAME=["Louisville", "Shively"], geometry=[box(0, 0, 6, 4), box(10, 0, 2, 4)])
z3, n3 = frame(zcta=["40202", "40216"], geometry=[box(0, 0, 4, 4), box(4, 0, 8, 4)]), {"21111000100": 4000, "21111000200": 6000, "2170050": 1500}
got = pieces(z3, t3, p3, n3).groupby("zcta").n.sum()
assert abs(got["40202"] - 4000) < 1 and abs(got["40216"] - 6000) < 1, got
print("ok a town without a count of its own keeps the people of its tracts")
def stops(*a):
    try:
        pieces(*a)
    except SystemExit as e:
        return str(e)
    return ""
assert "2170050 Shively" in stops(z3, t3, p3, {k: v for k, v in n3.items() if k != "2170050"})
print("ok any other town without a count stops it by name")
assert "21111000100" in stops(z3, t3, p3, {**n3, "2148000": 0})
print("ok a tract that loses its people stops it too")
# Brentwood: neither the town, nor its tracts, nor its ZIP area has a count in the survey
t4 = frame(GEOID=["36103145601", "36103145602", "36103146000"], geometry=[box(0, 0, 4, 4), box(4, 0, 4, 4), box(8, 0, 4, 4)])
p4 = frame(GEOID=["3608026", "3600002"], NAME=["Brentwood", "Next"], geometry=[box(0, 0, 8, 4), box(8, 0, 4, 4)])
z4, n4 = frame(zcta=["11717", "11722"], geometry=[box(0, 0, 8, 4), box(8, 0, 4, 4)]), {"36103146000": 5000, "3600002": 5000}
c4 = lambda: {"36103145601": 3000, "36103145602": 4000, "36103146000": 1, "01001000100": 700}
now = fill(t4.GEOID, n4, c4)
got = pieces(z4, t4, p4, now).groupby("zcta").n.sum()
assert abs(got["11717"] - 7000) < 1 and abs(got["11722"] - 5000) < 1 and "36103145601" not in n4, got
print("ok where the survey left a town's tracts out, they have the 2020 Census's people, and a tract with a count keeps its own")
def never():
    raise AssertionError("asked for the 2020 count, and no tract needs it")
assert fill(["36103146000"], n4, never) is n4 and fill(["01001000100"], n4, c4) == n4
print("ok nothing changes where every tract has a count, or in a county that isn't named")
try:
    fill(["36103888888"], n4, c4)
    raise AssertionError("it went on")
except SystemExit as e:
    assert "36103888888" in str(e)
print("ok a tract there with no count anywhere stops it by name")
print("by_people: 15 passed")
