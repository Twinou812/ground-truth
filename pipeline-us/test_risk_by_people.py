"""usage: python -I pipeline-us/test_risk_by_people.py     (made-up places on a flat map; no files read)"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import geopandas as gpd, pandas as pd, shapely
from by_people import pieces
from risk_by_people import change, higher

box = lambda x, y, w, h: shapely.box(x * 1000, y * 1000, (x + w) * 1000, (y + h) * 1000)
frame = lambda **k: gpd.GeoDataFrame(k, crs="EPSG:5070")
# T1, T2: a town in two tracts. T3: desert with 40 people. T4: on the coast. T5: empty.
tr = frame(GEOID=["T1", "T2", "T3", "T4", "T5"], geometry=[box(0, 0, 5, 5), box(5, 0, 5, 5), box(0, 5, 10, 50), box(10, 0, 5, 5), box(50, 50, 5, 5)])
pl = frame(GEOID=["P1"], geometry=[box(0, 0, 10, 5)])
pop = {"T1": 6000, "T2": 4000, "T3": 40, "T4": 3500, "T5": 0, "P1": 10000}
z = frame(zcta=["10001", "10002", "10003", "10004"], geometry=[box(0, 0, 10, 55), box(5, 0, 10, 5), box(0, 10, 10, 20), box(50, 50, 5, 5)])
hit = pieces(z, tr, pl, pop)
hit["land"] = hit.area
parts = hit.groupby(["zcta", "tract"], as_index=False).agg(people=("n", "sum"), land=("land", "sum"))
nri = pd.DataFrame({"HWAV_RISKR": ["Very High", "Relatively High", "Very Low", "Relatively High", "Very Low"], "HWAV_RISKS": [98.0, 90.0, 5.0, 88.0, 1.0],
                    "CFLD_RISKR": ["Not Applicable", "Not Applicable", "Not Applicable", "Relatively High", "Not Applicable"], "CFLD_RISKS": [0.0, 0.0, 0.0, 95.0, 0.0]}, index=tr.GEOID)
old = {"heat_wave": {"rating": "Very Low", "score": 13.0}, "coastal_flooding": {"rating": "No Rating", "score": 0.0}}
rows = [{"zcta": q, "nri": dict(old)} for q in z.zcta]
rows[1]["nri"] = {"heat_wave": {"rating": "Relatively High", "score": 89.0}, "coastal_flooding": {"rating": "No Rating", "score": 47.5}}
new, same, all_, moved, stay, quiet = change(rows, parts, nri)
assert new["10001"]["heat_wave"]["rating"] == "Very High" and new["10001"]["heat_wave"]["score"] > 90, new["10001"]
print("ok a town with a lot of desert gets the town's rating")
assert same >= 7 and all_ == 8, (same, all_)
print("ok by land it finds what the file says")
assert new["10002"]["heat_wave"]["rating"] == "Relatively High" and new["10002"]["coastal_flooding"]["rating"] == "Relatively High", new["10002"]
print("ok a risk that half the people have isn't hidden by the half with no rating")
assert new["10001"]["coastal_flooding"] == {"rating": "No Rating", "score": 0.0}
print("ok a hazard FEMA doesn't rate there stays with no rating")
assert new["10003"] == old and new["10004"] == old and stay == {"10003", "10004"}
print("ok with hardly anyone, or no one, it stays by land")
assert {m[0] for m in moved} == {"10001", "10002"} and rows[0]["nri"] == old
print("ok the changes are listed, and the rows it was given stay as they were")

# One ZIP area over five tracts, with people as (Very Low, Low, Moderate, High, Very High). What it had by land comes first.
RATED = ["Very Low", "Relatively Low", "Relatively Moderate", "Relatively High", "Very High"]
def town(land, people, no_rating=0):
    n = [*people, no_rating]
    p = pd.DataFrame({"zcta": "20001", "tract": list("abcdef"), "people": n, "land": [1.0] * 6})
    t = pd.DataFrame({"IFLD_RISKR": [*RATED, "Not Applicable"], "IFLD_RISKS": [5.0, 30, 55, 80, 97, 0]}, index=list("abcdef"))
    o, _, _, m, _, q = change([{"zcta": "20001", "nri": {"riverine_flooding": {"rating": land, "score": 1.0}}}], p, t)
    v = o["20001"]["riverine_flooding"]
    return v["rating"], v.get("people"), higher(v), q["riverine_flooding"], m
r, p, h, q, m = town("Relatively High", [0, 1700, 4100, 2800, 1400])
assert (r, p, round(h, 2)) == ("Relatively Moderate", [0, .17, .41, .28, .14], .42) and q == [0, 0] and round(m[0][5], 2) == .42, (r, p, h, q, m)
print("ok losing a high rating leaves the share that still has one")
assert town("Very Low", [0, 4000, 0, 3000, 3000])[0] == "Relatively High" and town("Very Low", [0, 5000, 0, 5000, 0])[0] == "Relatively High"
print("ok it's the middle rating and not the most common one, and a tie goes up")
r, p, h, q, m = town("Relatively Low", [0, 9000, 0, 700, 300])
assert (r, round(h, 2), q) == ("Relatively Low", .1, [1000, 0]) and not m, (r, h, q)
r, p, h, q, m = town("Very High", [0, 9900, 0, 100, 0])
assert (r, h, q) == ("Relatively Low", 0, [0, 100]), (r, h, q)
print("ok people in high tracts who aren't told are counted, by land and by people")
r, p, h, q, m = town("No Rating", [0, 0, 0, 500, 0], 9500)
assert (r, p, h) == ("No Rating", [0, 0, 0, .05, 0], .05) and town("Relatively High", [0, 0, 0, 1000, 0])[1] is None
print("ok a small rated part is named where FEMA doesn't rate the rest, and nothing is added where no one lives higher")
p = pd.DataFrame({"zcta": "20002", "tract": ["a", "d"], "people": [10.0, 30.0], "land": [2.0, 1.0]})
t = pd.DataFrame({"IFLD_RISKR": [RATED[0], RATED[3]], "IFLD_RISKS": [5.0, 80]}, index=["a", "d"])
r = [{"zcta": "20002", "nri": {"riverine_flooding": {"rating": "Very Low", "score": 5.0}}}]
a, b = change(r, p, t), change(r, p, t, {"20002": 40})
assert a[4] == {"20002"} and a[0]["20002"] == r[0]["nri"] and not b[4] and b[0]["20002"]["riverine_flooding"]["rating"] == "Relatively High", (a, b)
print("ok a tiny ZIP code area that the survey counts many people in goes by its tracts, only when asked")
p = pd.DataFrame({"zcta": "20003", "tract": list("abcde"), "people": [0, 9900.0, 0, 100, 0], "land": [1.0] * 5})
t = pd.DataFrame({"IFLD_RISKR": RATED, "IFLD_RISKS": [5.0, 30, 55, 80, 97]}, index=list("abcde"))
r, k = [{"zcta": "20003", "nri": {"riverine_flooding": {"rating": "Very High", "score": 9.0}}}], []
b = change(r, p, t, (), k)
assert b[0]["20003"]["riverine_flooding"] == {"rating": "Very High", "score": 9.0} and k == [["20003", "riverine_flooding"]] and b[5]["riverine_flooding"] == [0, 0] and not b[3], (b, k)
print("ok a high rating by land stays where too few live under one to be named, only when asked")
print("risk_by_people: 13 passed")
