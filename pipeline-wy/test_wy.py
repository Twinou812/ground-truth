"""Tests for wy.py, stray.py and wy_towns.py on made-up pages and made-up land. Asks no server, changes nothing.

usage: .venv/bin/python -B -I pipeline-wy/test_wy.py <empty folder>
"""
import csv, io, sys
from contextlib import redirect_stdout
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "pipeline-us")]
import geopandas as gpd, pandas as pd
from shapely.geometry import MultiPolygon, box
import stray, wy, wy_towns as T

M, bad = T.MILE, []


def ok(name, x):
    print(("ok    " if x else "WRONG ") + name)
    if not x:
        bad.append(name)


def stops(f):
    try:
        with redirect_stdout(io.StringIO()):
            f()
    except SystemExit as e:
        return str(e)
    return ""


tmp = Path(sys.argv[1]).resolve()
if tmp.exists() and any(tmp.iterdir()):
    sys.exit("STOP: give an empty folder")
tmp.mkdir(parents=True, exist_ok=True)

# ---- the state's bulletin on algae
cell = lambda *c: "<tr>" + "".join(f"<td><p>{x}</p></td>" for x in c) + "</tr>"
page = "<style>td{}</style><table>" + cell("Waterbody", "Location", "Type", "Date Issued") + cell("Boysen&nbsp;Reservoir", "Marina", "Toxin", "8/4/2026") + cell("Boysen Reservoir", "Dam", "Bloom", "8/9/2026") \
    + cell("Lake  A", "", "Bloom", "9/1/2026") + "</table><table>" + cell("Call us", "", "", "") + "</table>"
rows = wy.table(page)
ok("bulletin: three rows read, with clean names, and the next table left alone", rows == [("Boysen Reservoir", "Marina", "Toxin", "8/4/2026"), ("Boysen Reservoir", "Dam", "Bloom", "8/9/2026"), ("Lake A", "", "Bloom", "9/1/2026")])


class Raw:
    def __init__(self, **files):
        self.files = files

    def raw_json(self, name):
        return self.files[name.split(".")[0]]


real = wy.WY
many = [[f"Lake {i}", "", "Bloom", "9/1/2026"] for i in range(60)]
wy.WY = Raw(bulletin=[list(r) for r in rows] + many)
w = wy.warned()
ok("bulletin: a water with toxin at one spot and a bloom at another counts as toxin", w["Boysen Reservoir"] is True and w["Lake A"] is False and len(w) == 62)
wy.WY = Raw(bulletin=many + [["Lake X", "", "Scum", "9/1/2026"]])
ok("bulletin: a new word stops the run", "Scum" in stops(wy.warned))
wy.WY = Raw(bulletin=many + [["Lake X", "", "Bloom", "9/1/2027"]])
ok("bulletin: another year stops the run", "2027" in stops(wy.warned))

# ---- dams
dam = lambda i, c, a=43.0, b=-107.0: {"NIDID": i, "CONDITION_ASSESSMENT": c, "CONDITION_ASSESS_DATE": None, "lat": a, "lon": b}
wy.WY = Raw(dams=[dam("WY1", "Poor"), dam("WY1", "Poor"), dam("WY2", None, 44.0), dam("WY00204", "Unsatisfactory", 42.7)])
ok("dams: a dam listed twice counts once, and LaPrele, taken down, is out", [r["NIDID"] for r in wy.dam_rows()] == ["WY1", "WY2"])
wy.WY = Raw(dams=[dam("WY1", "Excellent")])
ok("dams: a new rating stops the run", "Excellent" in stops(wy.dam_rows))
wy.WY = real
ok("a download far from the last count stops the run", "Look before going on" in stops(lambda: wy.sized("dams.json", [0] * 40)) and wy.sized("dams.json", [0] * 100))

# ---- stray pieces
b = lambda x, y, s=1: box(x * M, y * M, (x + s) * M, (y + s) * M)
g = stray.groups(MultiPolygon([b(0, 0, 3), b(4, 0), b(8, 0), b(60, 0), b(62, 0)]), 5)
ok("stray: pieces close to each other are one group, the largest first", [len(c) for c in g] == [3, 2])
ok("stray: every system and ZIP code in its tables is Wyoming's", all(p.startswith("WY56") for p in stray.WRONG) and all(82000 <= int(q) <= 83128 for q in [*stray.OPEN, *(q for x in stray.WRONG.values() for q in x[2])]))

# ---- a town's share of the people: a ZIP area 40 miles square whose town, in a tiny outline, has 9 of 10 people
own = list(csv.DictReader(open(HERE / "own_town-WY.csv", encoding="utf-8", newline="")))
A = next(r["pwsid"] for r in own if r["town"] == "Torrington")
R = "WY5600000"
z = gpd.GeoDataFrame({"zcta": ["82240"]}, geometry=[b(0, 0, 40)])
town = b(18, 18, 2)
pl = gpd.GeoDataFrame({"GEOID": ["5677530"], "NAME": ["Torrington"]}, geometry=[town])
hit = gpd.GeoDataFrame(pd.DataFrame([{"zcta": "82240", "town": "5677530", "n": 9000., "geometry": town}, {"zcta": "82240", "town": None, "n": 1000., "geometry": z.geometry[0].difference(town)}]), geometry="geometry")
lines = {A: town, R: b(0, 0, 10)}
tie = lambda s: {"match": "overlap", "share": s}
ws = [{"pwsid": p, "name": n, "population": 100} for p, n in ((A, "TORRINGTON"), (R, "RURAL"))]
import common
(tmp / "us" / "places").mkdir(parents=True)
(tmp / "us" / "places" / "by_hand.csv").write_text("state,pwsid,do,zip,places_en,places_es,basis,people\n")
common.HERE = tmp / "us"
T.load = lambda folder: (ws, z, hit, pl, lines, {"82240": {R: tie(.06), A: tie(.002)}})
with redirect_stdout(io.StringIO()) as say:
    T.rows(tmp, tmp / "rows.csv", "2026-12-29")
got = [(r["state"], r["pwsid"], r["do"], r["zip"], float(r["people"])) for r in csv.DictReader(open(tmp / "rows.csv", encoding="utf-8", newline=""))]
ok("a town with 9 of 10 people gets that share, though its outline has hardly any land", got == [("WY", A, "tie", "82240", .9)])
ok("the list says who comes first now", f"first in 82240 (10,000 people): {A} TORRINGTON, before {R} RURAL" in say.getvalue())

print(f"{len(bad)} wrong")
sys.exit(bool(bad))
