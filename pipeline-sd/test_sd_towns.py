"""Tests for sd_towns.py on made-up land. Asks no server, changes nothing.

usage: .venv/bin/python -B -I pipeline-sd/test_sd_towns.py <empty folder>
"""
import csv, io, json, os, sys, urllib.parse
from contextlib import redirect_stdout
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sd_towns as T
import geopandas as gpd, pandas as pd
from shapely.geometry import Point, box
from shapely.ops import unary_union

M, bad = T.MILE, []


def ok(name, x):
    print(("ok    " if x else "WRONG ") + name)
    if not x:
        bad.append(name)


tmp = Path(sys.argv[1]).resolve()
if tmp.exists() and any(tmp.iterdir()):
    sys.exit("STOP: give an empty folder")
tmp.mkdir(parents=True, exist_ok=True)

# Aberdeen's kind: a ZIP area 40 miles square, the town in its middle with 9 of 10 people, and a rural district over all the rest of the land.
# Beside it a second ZIP area with a small town whose outline is small (Webster), and a third where the town is a minority of the people.
z = gpd.GeoDataFrame({"zcta": ["57401", "57274", "57999"]}, geometry=[box(0, 0, 40 * M, 40 * M), box(40 * M, 0, 80 * M, 40 * M), box(80 * M, 0, 120 * M, 40 * M)])
own = [t for t in csv.DictReader(open(HERE / "own_town-SD.csv", encoding="utf-8", newline=""))]
pick = {n: next(r["pwsid"] for r in own if r["town"] == n) for n in ("Aberdeen", "Webster", "Webb") if any(r["town"] == n for r in own)}
A, W = pick["Aberdeen"], pick["Webster"]
C = next(r for r in own if r["town"] not in ("Aberdeen", "Webster"))
R = "SD4600000"
town = {"4600100": box(18 * M, 18 * M, 22 * M, 22 * M), "4669300": box(58 * M, 18 * M, 60 * M, 20 * M), "4611111": box(98 * M, 18 * M, 100 * M, 20 * M)}
pl = gpd.GeoDataFrame({"GEOID": [*town, "2700100"], "NAME": ["Aberdeen", "Webster", C["town"], "Aberdeen"]}, geometry=[*town.values(), box(-9 * M, 0, -8 * M, M)])
hit = pd.DataFrame([{"zcta": q, "town": t, "n": n, "geometry": g} for q, t, n, g in [
    ("57401", "4600100", 27000., town["4600100"]), ("57401", None, 3000., z.geometry[0].difference(town["4600100"])),
    ("57274", "4669300", 1800., town["4669300"]), ("57274", None, 1200., z.geometry[1].difference(town["4669300"])),
    ("57999", "4611111", 300., town["4611111"]), ("57999", None, 1700., z.geometry[2].difference(town["4611111"]))]])
hit = gpd.GeoDataFrame(hit, geometry="geometry")
lines = {A: box(17 * M, 17 * M, 23 * M, 23 * M), W: box(58 * M, 18 * M, 60 * M, 20 * M), C["pwsid"]: box(98 * M, 18 * M, 100 * M, 20 * M), R: unary_union(list(z.geometry)).difference(box(17 * M, 17 * M, 23 * M, 23 * M))}
tie = lambda s: {"match": "overlap", "share": s}
# the town's outline holds more of the land of 57274 than the made-up truth, so that its land share (.7) beats its people's share (.6)
ties = {"57401": {R: tie(.98), A: tie(.02)}, "57274": {R: tie(.9), W: tie(.7)}, "57999": {R: tie(1), C["pwsid"]: tie(.01)}}
ws = [{"pwsid": p, "name": n, "population": 100} for p, n in ((A, "ABERDEEN"), (W, "WEBSTER"), (C["pwsid"], C["town"].upper()), (R, "RURAL"))]

sys.path.insert(0, str(HERE.parent / "pipeline-us"))
import common
hand = tmp / "us" / "places"
hand.mkdir(parents=True)
(hand / "by_hand.csv").write_text("state,pwsid,do,zip,places_en,places_es,basis,people\n")
common.HERE = tmp / "us"


def run(name, **k):
    v = {"ws": ws, "z": z, "hit": hit, "pl": pl, "lines": lines, "ties": ties, **k}
    T.load = lambda folder: (v["ws"], v["z"], v["hit"], v["pl"], v["lines"], v["ties"])
    say = io.StringIO()
    with redirect_stdout(say):
        T.rows(tmp, tmp / f"{name}.csv", "2026-12-28")
    return list(csv.DictReader(open(tmp / f"{name}.csv", encoding="utf-8", newline=""))), say.getvalue()


got, say = run("plain")
short = {(r["pwsid"], r["zip"]): (r["do"], float(r["people"])) for r in got}
ok("three rows, all for South Dakota, none that takes something away", len(got) == 3 and all(r["state"] == "SD" and r["do"] == "tie" for r in got))
ok("Aberdeen gets 90 percent of the people", short.get((A, "57401")) == ("tie", .9))
ok("a town whose outline has more of the land than its people's share still gets its row", short.get((W, "57274")) == ("tie", .6))
ok("a town with few of the people gets its share, and stays behind the rural system", short.get((C["pwsid"], "57999")) == ("tie", .15) and "first in 57999" not in say)
ok("the list says who comes first now, and who came first before", f"first in 57401 (30,000 people): {A} ABERDEEN, before {R} RURAL" in say and f"first in 57274 (3,000 people): {W} WEBSTER, before {R}" in say and "2 ZIP areas get another first system, 33,000 people" in say)
ok("Minnesota's Aberdeen isn't mixed up with ours", "places on the Census map are named Aberdeen" not in say)
ok("the towns that this made-up state lacks are only named", say.count("isn't among this state's systems") == len(own) - 3)

(hand / "by_hand.csv").write_text(f"state,pwsid,do,zip,places_en,places_es,basis,people\nSD,{W},tie,57274,,,x,\n")
got, say = run("held")
ok("a system that by_hand.csv has already is left alone", W not in {r["pwsid"] for r in got} and A in {r["pwsid"] for r in got})
(hand / "by_hand.csv").write_text("state,pwsid,do,zip,places_en,places_es,basis,people\n")

got, say = run("away", lines={**lines, W: box(5 * M, 5 * M, 6 * M, 6 * M)})
ok("an outline 50 miles from the town comes off the map, and the town's own row comes", [(r["do"], r["zip"], r["people"]) for r in got if r["pwsid"] == W] == [("unmap", "", ""), ("tie", "57274", "0.6")])

two = gpd.GeoDataFrame(pd.concat([pl, gpd.GeoDataFrame({"GEOID": ["4609999"], "NAME": ["Webster"]}, geometry=[box(1, 1, 2, 2)])], ignore_index=True), geometry="geometry")
got, say = run("two", pl=two)
ok("two places of one name: left out, and said", W not in {r["pwsid"] for r in got} and "2 places on the Census map are named Webster" in say)

# ---- the state's points
rows = [{"attributes": {"objectid": i, "epa_id": f"SD46{i:05d}"}, "geometry": {"x": -100 + i / 1000, "y": 44.0}} for i in range(631)]
rows[5]["geometry"] = {"x": 0.0, "y": 0.0}
rows[6]["geometry"] = None


class Answer(io.StringIO):
    pass


def fake(cut=0, count=631):
    def go(url, timeout):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        if "returnCountOnly" in q:
            return Answer(json.dumps({"count": count}))
        a = int(q["resultOffset"])
        return Answer(json.dumps({"features": rows[: len(rows) - cut][a:a + int(q["resultRecordCount"])]}))
    return go


T.urllib.request.urlopen = fake()
with redirect_stdout(io.StringIO()) as say:
    T.get_points(tmp / "points")
pts = json.loads((tmp / "points" / "points.json").read_text())["rows"]
ok("points: 631 read in two pages, the two with no place in South Dakota left out", len(pts) == 629 and "631 systems on the state's list, 629 with" in say.getvalue())
for name, f in (("a page comes short", fake(cut=3)), ("the list shrank to 300", fake(cut=331, count=300))):
    T.urllib.request.urlopen = f
    try:
        with redirect_stdout(io.StringIO()):
            T.get_points(tmp / name.replace(" ", "-"))
        ok("points stop when " + name, False)
    except SystemExit as e:
        ok("points stop when " + name, "STOP" in str(e) and not (tmp / name.replace(" ", "-")).exists())

# ---- the look
from pyproj import Transformer
back = Transformer.from_crs(common.ALBERS, common.WGS84, always_xy=True).transform
at = lambda x, y: back(x * M, y * M)
place = {A: at(20, 20), W: at(5, 5), R: at(30, 30)}
(tmp / "p.json").write_text(json.dumps({"rows": [(p, y, x) for p, (x, y) in place.items()]}))
stray = {**lines, R: unary_union([box(0, 0, 10 * M, 10 * M), box(105 * M, 0, 110 * M, 5 * M)])}
stray.pop(A)
v = (ws + [{"pwsid": "084690475", "name": "PINE RIDGE", "population": 7482}], z, hit, pl, stray, {**ties, "57999": {"084690475": {"match": "zip_listed"}}})
T.load = lambda folder: v
with redirect_stdout(io.StringIO()) as say:
    T.look(tmp, tmp / "p.json")
s = say.getvalue()
ok("look: a point far from the outline is named", f"LOOK {W} WEBSTER" in s and "miles from the state's point, which is in 57401" in s)
ok("look: a system with no outline is named with its ZIP area", f"no outline: {A} ABERDEEN" in s and "the state's point is in 57401" in s)
ok("look: a part far from the rest is named", f"LOOK {R} RURAL: a part of 25.0 square miles lies 95 miles from the rest, in 57999" in s)
ok("look: people inside an outline whose report doesn't name the system", f"about 300 people of 57999 live inside its outline" in s)
ok("look: every tribal system is listed with its ZIP codes", "tribal 084690475 PINE RIDGE, 7,482 people, no outline: 57999 (zip_listed)" in s)

print("\nWRONG: " + "; ".join(bad) if bad else "\nALL GOOD")
sys.exit(bool(bad))
