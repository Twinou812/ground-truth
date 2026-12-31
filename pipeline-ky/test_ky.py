"""Runs ky.py from fetch to check on made-up data in the real shape. Oklahoma's public files stand in for Kentucky's: moved to Kentucky's place on the
map and given Kentucky's ZIP codes. A made-up map server answers the questions, and refuses any field that holds people's details.

  python -I pipeline-ky/test_ky.py <the app's public/data/OK folder> <an empty folder>
"""
import io, json, random, re, shutil, sys, contextlib, urllib.parse
from pathlib import Path
src, work = Path(sys.argv[1]), Path(sys.argv[2])
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import ky_tools as m, akaz_tools as t  # noqa: E402
import ky  # noqa: E402
rnd = random.Random(7)
site = work / "site-data" / "KY" / "site"
site.mkdir(parents=True)
t.HERE = work
ky.KY.raw, ky.KY.site, ky.KY.out = work / "raw", site, work / "local"
DY, DX = 2.4, 12.9
J = {n: json.loads((src / n).read_text(encoding="utf-8")) for n in ("zcta.json", "towns.json", "zcta-shapes.json")}

# --- Oklahoma as Kentucky: the west gets 42..., the middle 40..., the east 41...
zs = sorted(J["zcta.json"]["rows"], key=lambda r: r["lon"])
third = len(zs) // 3
west = ["42001", "42431"] + [str(z) for z in range(42002, 42790) if z not in (42431, 42101, 42127)]
mid = ["40202", "40507", "42101", "42127"] + [str(z) for z in range(40003, 40990) if z not in (40202, 40507)]
east = ["41224", "41501"] + [str(z) for z in range(41001, 41860) if z not in (41224, 41501)]
new = {r["zcta"]: z for part, names in ((zs[:third], west), (zs[third:2 * third], mid), (zs[2 * third:], east)) for r, z in zip(part, names)}
for r in zs:
    r["zcta"], r["lat"], r["lon"] = new[r["zcta"]], round(r["lat"] + DY, 4), round(r["lon"] + DX, 4)
at = {r["zcta"]: r for r in zs}
for r in J["towns.json"]["rows"]:
    r["lat"], r["lon"] = r["lat"] + DY, r["lon"] + DX
s = J["zcta-shapes.json"]
s["transform"]["translate"] = [s["transform"]["translate"][0] + DX, s["transform"]["translate"][1] + DY]
for g in s["objects"]["zcta"]["geometries"]:
    g["properties"]["zcta"] = new[g["properties"]["zcta"]]
for n, j in J.items():
    (site / n).write_text(json.dumps(j), encoding="utf-8")

# --- the made-up map servers
quiet = {"42001", "40202", "40507"}      # no mines, coal permits or orphan wells near these
def far(la, lo):
    return all(t.miles(la, lo, at[z]["lat"], at[z]["lon"]) > 40 for z in quiet)
def some(n, w=0.03, pick=None):
    out = []
    while len(out) < n:
        z = rnd.choice(pick or zs)
        la, lo = round(z["lat"] + rnd.uniform(-w, w), 5), round(z["lon"] + rnd.uniform(-w, w), 5)
        if far(la, lo):
            out.append((la, lo))
    return out
box = lambda la, lo, h: [[[lo - h, la - h], [lo - h, la + h], [lo + h, la + h], [lo + h, la - h], [lo - h, la - h]]]
coal = [at[z] for z in ("41224", "41501", "42431")] + [r for r in zs if r["zcta"].startswith("41")][:60]
pt = lambda a: {"y": a[0], "x": a[1]}
ID = lambda i: 1000 + i
def seq(rows):
    return list(enumerate(rows, 1))
N = {k: v for k, v in ky.SEEN.items()}
mined = [({"STATUS": "Inactive" if i % 50 else " ", "MINE_TYPE": rnd.choice(["UC", "ATC", "SRC"]), "COMPANY": "SECRET", "MINE_NAME": "SECRET"}, {"rings": box(*p, rnd.uniform(.002, .02))}) for i, p in enumerate([(at[z]["lat"], at[z]["lon"]) for z in ("41224", "41501", "42431")] + some(6000, .06, coal))]
ky.SEEN["mined.json"] = len(mined)
permits = [({"PermitNo": f"P{i // 2}", "FeatCLS": "SF" if i // 2 % 5 < 3 else "UG", "Type_Flag": "ACT", "ACT_INAC": "Active", "PER_NAME": "SECRET", "Contact": "SECRET"}, {"rings": box(*p, .006)}) for i, p in enumerate(q for q in some(800, .05, coal) for _ in range(2))]
wells = []
for p in some(26000, .08):
    for _ in range(rnd.choice([1, 1, 2])):
        wells.append(({"KGS_Recno": len(wells), "PlotSymbol": rnd.choice(["OIL", "GAS", "O&G"]), "Plug_Afdvt": "PA" if rnd.random() < .05 else " ", "Org_Farm": "SECRET"}, pt(p)))
ky.SEEN["wells.json"] = len(wells)
wells.append(({"KGS_Recno": -1, "PlotSymbol": "OIL", "Plug_Afdvt": None, "Org_Farm": "SECRET"}, {"y": 0, "x": 0}))
orphans = [({"primary_identifier": f"KY{i}", "type": "Oil", "well_name": "SECRET"}, pt(p)) for i, p in enumerate(some(15000, .08))]
dams = [({"MASTER_AI_ID": 7000 + i // 3 if i % 9 < 3 else 9000 + i, "SUBJECT_ITEM_ID": i % 3 + 1 if i % 9 < 3 else 1, "HAZARD_CLASS_DESC": rnd.choice(["HIGH", "SIGNIFICANT", "LOW", "LOW", "LOW"]), "DAM_STATUS_DESC": "ACTIVE", "NID_CONDITION": rnd.choice(["Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated"]), "NID_CONDITION_DATE": None, "MASTER_AI_NAME": "SECRET", "OWNER_EMAIL": "SECRET"}, pt(p)) for i, p in enumerate(some(990))]
sites = [({"MASTER_AI_ID": 5000 + i, "SUBJECT_ITEM_ID": 1, "SITE_STATUS_DESC": rnd.choice(["Active", "Managed"]), "MASTER_AI_NAME": "SECRET"}, pt(p)) for i, p in enumerate(some(560))]
homes = [({"AKGWA": f"{i:08d}", "MASTER_AI_ID": 55000 + i % 700, "SUBJECT_ITEM_ID": i % 40, "STATUS": rnd.choice(["active", "active", "", "plugged", "inactive", "lost / destroyed"]), "SPECIFICUSE": "Domestic - single household", "OWNER": "SECRET"}, pt(p)) for i, p in enumerate(some(31000, .08))]
cause = ["Escherichia coli (E. coli)-5", "Fecal Coliform-4A; pH-5", "pH-4A", None, "Pathogens-4A"]
streams = [({"CYC_AU_ID": 16000 + i, "AU_CAT": rnd.choice(["4A", "4C", "5"]), "IR_CYCLE": "2026", "PCR_CAUSE": rnd.choice(cause), "SCR_CAUSE": None}, {"paths": [[[p[1], p[0]], [p[1] + .02, p[0] + .015], [p[1] + .05, p[0] + .01]]]}) for i, p in enumerate(some(2140, .05))]
g = [at[z] for z in ("42101", "42127")]
easy = [({"SENSITIVIT": "5"}, {"rings": box(z["lat"], z["lon"], .5)}) for z in g] + [({"SENSITIVIT": rnd.choice(["1", "2", "2.5", "3", "4"])}, {"rings": box(*p, .05)}) for p in some(327)]
# --- awkward ones, as real map servers send them. Real files have rings that touch or cross themselves, and California's fetch stopped on them
sq = lambda x, y, w, h: [[x, y], [x, y + h], [x + w, y + h], [x + w, y], [x, y]]
AWKWARD = {      # name: (rings on a small grid, the area they cover by the rule "inside an odd number of rings")
    "a hole": ([sq(0, 0, 4, 4), sq(1, 1, 1, 1)], 15), "an island in a hole": ([sq(0, 0, 8, 8), sq(1, 1, 6, 6), sq(2, 2, 1, 1)], 29), "a bow tie": ([[[0, 0], [4, 4], [4, 0], [0, 4], [0, 0]]], 8),
    "a ring that touches itself at a corner": ([[[0, 0], [2, 2], [0, 4], [4, 4], [2, 2], [4, 0], [0, 0]]], 8), "a ring with a loop on its edge": ([[[0, 0], [0, 4], [2, 4], [2, 5], [3, 5], [3, 4], [2, 4], [4, 4], [4, 0], [0, 0]]], 17),
    "two rings with one edge": ([sq(0, 0, 4, 4), sq(4, 0, 4, 4)], 32), "two rings with part of an edge": ([sq(0, 0, 4, 4), sq(4, 1, 4, 2)], 24), "two rings that touch at a corner": ([sq(0, 0, 4, 4), sq(4, 4, 2, 2)], 20),
    "rings that cross": ([sq(0, 0, 4, 4), sq(2, 2, 4, 4)], 24), "a hole along the edge": ([sq(0, 0, 4, 4), sq(0, 1, 2, 1)], 14), "a hole that sticks out": ([sq(0, 0, 4, 4), sq(3, 1, 2, 1)], 16),
    "one ring twice": ([sq(0, 0, 4, 4)] * 2, 16), "one ring twice, from another corner": ([sq(0, 0, 4, 4), [[4, 4], [4, 0], [0, 0], [0, 4], [4, 4]]], 16),
    "one that touches itself, twice, from another corner": ([[[0, 0], [2, 1], [2, 2], [0, 0], [1, 2], [2, 4], [0, 4], [0, 0]], [[0, 0], [1, 2], [2, 4], [0, 4], [0, 0], [2, 1], [2, 2], [0, 0]]], 5),
    "an island that fills its hole": ([sq(0, 0, 4, 4), sq(1, 1, 2, 2)[::-1], sq(1, 1, 2, 2)], 16), "a spike": ([[[0, 0], [0, 4], [4, 4], [4, 2], [9, 2], [4, 2], [4, 0], [0, 0]]], 16), "a ring that isn't closed": ([sq(0, 0, 4, 4)[:4]], 16),
    "a ring with no area beside a good one": ([sq(0, 0, 4, 4), [[6, 6], [7, 7], [8, 8], [6, 6]]], 16), "a dot of a ring": ([sq(0, 0, 4, 4), [[6, 6]] * 4], 16), "a point with no number": ([sq(0, 0, 4, 4)[:2] + [["NaN", "NaN"]] + sq(0, 0, 4, 4)[2:]], 16),
    "only a line": ([[[0, 0], [1, 1], [2, 2], [0, 0]]], 0), "sixty rings in a row": ([sq(i, 0, 1, 1) for i in range(60)], 60), "sixty rings inside each other": ([sq(i, i, 120 - 2 * i, 120 - 2 * i) for i in range(60)], sum((-1) ** i * (120 - 2 * i) ** 2 for i in range(60)))}
def put(rings, la, lo, k=.001):
    """The small grid laid down at a place."""
    return {"rings": [[[round(lo + x * k, 6), round(la + y * k, 6)] if isinstance(x, (int, float)) else [x, y] for x, y in r] for r in rings]}
for z in coal[:12]:
    for i, (rings, area) in enumerate(AWKWARD.values()):
        la, lo = z["lat"] + rnd.uniform(-.05, .05), z["lon"] + rnd.uniform(-.05, .05)
        if far(la, lo) and area:
            mined.append(({**mined[0][0]}, put(rings, la, lo)))
            permits.append(({**permits[0][0], "PermitNo": f"A{len(permits)}", "FeatCLS": "UG"}, put(rings, la, lo)))
mined.append(({**mined[0][0]}, {"rings": AWKWARD["only a line"][0]})); mined.append(({**mined[0][0]}, None))
ky.SEEN["mined.json"] = len(mined)
easy += [({"SENSITIVIT": "5"}, put(rings, at["42127"]["lat"] + rnd.uniform(-.1, .1), at["42127"]["lon"] + rnd.uniform(-.1, .1), .002)) for rings, area in AWKWARD.values() if area]
for path in ([[-83.5, 37.5]] * 2, [[-83.5, 37.5], [-83.5, 37.5], [-83.45, 37.52]], [[-83.5, 37.5], [-83.4, 37.6], [-83.4, 37.5], [-83.5, 37.6]]):      # no length, a point twice, a line that crosses itself
    streams.append(({**streams[0][0]}, {"paths": [path, [[-83.5, 37.5], [-83.48, 37.5]]]}))
streams.append(({**streams[0][0]}, {"paths": [[[-83.5, 37.5]] * 2]}))
# Points just outside every ZIP code area, which the build gives to the closest one within half a mile. Oregon's check didn't know that rule.
import shapely
Z = m.zones(ky.KY); whole = shapely.union_all(Z.geometry.values)
edge_zip, near_edge = None, []
for code, a in zip(Z.zcta, Z.geometry):
    x = shapely.difference(shapely.difference(a.buffer(700), a.buffer(150)), whole.buffer(100))      # meters: 500 to 2,300 feet out
    if x.area > 3e6 and far(at[code]["lat"], at[code]["lon"]):
        edge_zip, spot = code, x; break
import geopandas as gpd
x0, y0, x1, y1 = spot.bounds
while len(near_edge) < 500:
    q = shapely.Point(rnd.uniform(x0, x1), rnd.uniform(y0, y1))
    if spot.contains(q):
        near_edge.append(q)
near_edge = [(round(q.y, 5), round(q.x, 5)) for q in gpd.GeoSeries(near_edge, crs=ky.KY.epsg).to_crs(4326)]
orphans += [({"primary_identifier": f"E{i}", "type": "Oil", "well_name": "SECRET"}, pt(p)) for i, p in enumerate(near_edge)]
orphans += [({"primary_identifier": None, "type": "Oil", "well_name": "SECRET"}, pt(p)) for p in some(3)]      # no number of their own: three wells, not one
homes += [({"AKGWA": f"E{i:07d}", "MASTER_AI_ID": 54999, "SUBJECT_ITEM_ID": i, "STATUS": "active", "SPECIFICUSE": "Domestic - single household", "OWNER": "SECRET"}, pt(p)) for i, p in enumerate(near_edge)]
# --- numbers that come more than once, as Kentucky's servers sent them on December 27, 2026
spot = lambda z, a=0.0, b=0.0: {"y": round(at[z]["lat"] + a, 5), "x": round(at[z]["lon"] + b, 5)}
# one facility with fifteen entries far apart, one with six in one ZIP code area, one with an active and a managed entry a few steps apart
line = [z["zcta"] for z in zs if far(z["lat"], z["lon"])][5:20]
site = lambda who, item, word, g: ({"MASTER_AI_ID": who, "SUBJECT_ITEM_ID": item, "SITE_STATUS_DESC": word, "MASTER_AI_NAME": "SECRET"}, g)
sites += [site(104, i + 1, "Managed", spot(z)) for i, z in enumerate(line)] + [site(51957, i + 1, "Active", spot("42431", i * .0004)) for i in range(6)] + [site(294, 4, "Managed", spot("41501")), site(294, 9, "Active", spot("41501", .0001))]
dam = lambda who, item, g: ({**dams[0][0], "MASTER_AI_ID": who, "SUBJECT_ITEM_ID": item, "HAZARD_CLASS_DESC": "HIGH", "NID_CONDITION": "Poor"}, g)
dams += [dam(134011, 1, spot("41501", .01))] * 8 + [dam(3188, i, spot("41501", .02 * i)) for i in (1, 2, 3)]      # one dam sent for each of eight owners, and three dams of one owner
homes += [(dict(a), g) for a, g in homes[100:141]]                                                                # the same well twice
streams += [(dict(a), g) for a, g in streams[200:236]]                                                            # the same section twice
streams.append(({**streams[7][0], "SCR_CAUSE": "Pathogens-5"}, {"paths": [[[-83.5, 37.5], [-83.45, 37.55]]]}))    # a section whose two rows don't agree
bad_dams = {(a["MASTER_AI_ID"], a["SUBJECT_ITEM_ID"]) for a, _ in dams if a["HAZARD_CLASS_DESC"] == "HIGH" and a["NID_CONDITION"] in ("Poor", "Unsatisfactory")}
ky.SEEN["dams shown"] = len(bad_dams)
turn = [0]
LAYERS = {
    "Ky_Mined_Out_Areas_WGS84WM/MapServer/1": ("OBJECTID_1", mined), "Ky_SMIS_WGS84WM/MapServer/0": ("OBJECTID", permits), "Ky_Oil_Gas_Wells_StorageFields_WGS84WM/MapServer/0": ("OBJECTID", wells),
    "Ky_Dow_Regulated_Dams_WSG84WM/MapServer/0": ("OBJECTID", dams), "Superfund_Sites/MapServer/0": ("MASTER_AI_ID", sites), "Ky_DOW_WaterWell_GCS/MapServer/0": ("ESRI_OID", homes),
    "EPA_FINAL_STREAMS/MapServer/0": ("CYC_AU_ID", streams), "Ky_Groundwater_Sensitivity_Regions_WGS84WM/MapServer/0": ("OBJECTID", easy), "US_Documented_Unplugged_Orphaned_Oil_and_Gas_Well_Dataset/FeatureServer/0": ("ObjectId", orphans)}
WORDS = {"SITE_STATUS_DESC": ["Active", "Managed", "Closed"], "AU_CAT": ["1", "2", "2B", "2C", "4A", "4C", "5"]}
asked = {}
def fake(url, tries=4):
    p = urllib.parse.urlparse(url)
    q = {k: v[0] for k, v in urllib.parse.parse_qs(p.query).items()}
    if "kgs.uky.edu" in p.netloc:
        raise SystemExit("TEST FAILS: the survey's own server was asked")
    key = next(k for k in LAYERS if k in p.path)
    oid, rows = LAYERS[key]
    if not p.path.endswith("/query"):
        return json.dumps({"fields": [{"name": oid, "type": "esriFieldTypeOID"}] + [{"name": k, "type": "esriFieldTypeString"} for k in rows[0][0]]}).encode()
    if "HAZARD" in q.get("where", ""):
        rows = [x for x in rows if x[0]["HAZARD_CLASS_DESC"] == "HIGH" and x[0]["NID_CONDITION"] in ("Poor", "Unsatisfactory")]
    if q.get("returnCountOnly"):
        f = q.get("outFields")
        return json.dumps({"count": len({a.get(f, i) for i, (a, _) in enumerate(rows)}) if q.get("returnDistinctValues") else len(rows)}).encode()
    want = q["outFields"].split(",")
    asked.setdefault(key, set()).update(want)
    if "*" in want or any(re.search(r"name$|phone|mail|owner|address|farm|oper|company|contact|comment|driller", w, re.I) for w in want):
        raise SystemExit(f"TEST FAILS: {key} was asked for {want}")
    if q.get("returnDistinctValues"):
        return json.dumps({"features": [{"attributes": {want[0]: w}} for w in WORDS[want[0]]]}).encode()
    if missing := [w for w in want if w != oid and w not in rows[0][0]]:
        return json.dumps({"error": f"no field {missing}"}).encode()
    a = int(q.get("resultOffset", 0))
    out, asked_order = [], [w for w in q.get("orderByFields", "").split(",") if w]
    rows = list(enumerate(rows))
    if oid == "ESRI_OID" and asked_order == [oid]:      # the well list numbers its rows again for each question
        turn[0] += 1
        random.Random(turn[0]).shuffle(rows)
    elif all(w in rows[0][1][0] for w in asked_order):
        rows.sort(key=lambda x: [x[1][0][w] for w in asked_order])
    for n, (i, (r, g)) in list(enumerate(rows))[a:a + int(q["resultRecordCount"])]:
        f = {"attributes": {oid: r.get(oid, n + 1 if oid == "ESRI_OID" else i + 1), **{w: r[w] for w in want if w != oid}}}
        if q.get("returnGeometry") == "true" and q.get("outSR") != "4326":
            raise SystemExit(f"TEST FAILS: {key} was asked for shapes in the layer's own units, not in degrees")
        if q.get("returnGeometry") == "true":
            f["geometry"] = g
        out.append(f)
    return json.dumps({"features": out}).encode()
t.get = m.get = fake

def run(f, *a):
    b, code = io.StringIO(), 0
    with contextlib.redirect_stdout(b):
        try:
            f(*a)
        except SystemExit as e:
            code = e.code
    return code, b.getvalue()

fails = []
def expect(ok, what):
    print(("ok    " if ok else "WRONG ") + what)
    if not ok:
        fails.append(what)

# Units. Oregon's map was in feet, so its half mile was 0.15 mile, and a check on the same map can't see that. Here miles come from latitude alone.
from pyproj import CRS  # noqa: E402
expect({a.unit_name for a in CRS(ky.KY.epsg).axis_info} == {"metre"}, f"Kentucky's map (EPSG {ky.KY.epsg}) is in meters")
lone = type("S", (), {"epsg": ky.KY.epsg, "load": lambda self, n: {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"zcta": "40001"}, "geometry": {"type": "Polygon", "coordinates": [[[-85, 37], [-84.9, 37], [-84.9, 37.1], [-85, 37.1], [-85, 37]]]}}]}})()
off = lambda mi: (f"{mi}", 37.1 + mi / 69.0, -84.95)      # a degree of latitude is 69.0 miles here
got = m.by_zip(lone, [off(x) for x in (0.05, 0.2, 0.4, 0.48, 0.53, 0.7, 1.5)]).get("40001", [])
expect(sorted(got) == ["0.05", "0.2", "0.4", "0.48"], f"half a mile is half a mile: wells up to 0.48 mile outside count, from 0.53 on they don't {sorted(got)}")
acres = float(m.frame(ky.KY, [{"g": "POLYGON ((-85 37, -84.9 37, -84.9 37.1, -85 37.1, -85 37))"}]).geometry.area.iloc[0]) / 40469 * 10
expect(abs(acres / 24394 - 1) < 0.005, f"an acre is an acre: {acres:,.0f} in a tenth of a degree each way, 24,394 by the size of the earth alone")
tip = {"type": "Topology", "arcs": [AWKWARD["a bow tie"][0][0]], "objects": {"zcta": {"geometries": [{"type": "Polygon", "arcs": [[0]], "properties": {"zcta": "40001"}}]}}}
tip = t.outlines(type("S", (), {"load": lambda self, n: tip})()).geometry.iloc[0]
expect(abs(tip.area - 8) < 1e-6, f"a ZIP code area whose outline crosses itself keeps both halves: {tip.area:.2f} of 8")
# California's 95206 came out 7 percent too large on December 27: the map library fills a hole that shares a side with the edge
edge_hole = {"type": "Topology", "arcs": AWKWARD["a hole along the edge"][0], "objects": {"zcta": {"geometries": [{"type": "Polygon", "arcs": [[0], [1]], "properties": {"zcta": "40001"}}]}}}
holed = t.outlines(type("S", (), {"load": lambda self, n: edge_hole})()).geometry.iloc[0]
expect(abs(holed.area - 14) < 1e-6, f"a ZIP code area keeps a hole that shares a side with its edge: {holed.area:.2f} of 14")
saved = shapely.Polygon(*(lambda r: (r[0], r[1:]))(AWKWARD["a hole along the edge"][0]))
expect(abs(m.whole(saved).area - 14) < 1e-6, f"so does a saved shape: {m.whole(saved).area:.2f} of 14")
for what, (rings, area) in AWKWARD.items():
    g = m.from_rings(rings)
    expect((g is None and not area) or (g is not None and g.is_valid and g.geom_type in ("Polygon", "MultiPolygon") and abs(g.area - area) < 1e-6), f"shape: {what}, area {0 if g is None else round(g.area, 3)}")

c, out = run(ky.fetch); print(out); expect(not c, f"fetch ends well ({c})")
c, out = run(ky.build); (work / "lines.txt").write_text(out); print(out[:6000]); expect(not c, f"build ends well ({str(c)[:1500]})")
if c:
    sys.exit(1)
c, out = run(ky.check); print(out); expect(c == 0, f"check passes ({c})")
written = "".join(p.read_text() for p in (work / "local").iterdir())
expect("SECRET" not in written and not any("SECRET" in p.read_text(errors="replace") for p in (work / "raw").rglob("*.json")), "nobody's name or address written out, or saved on disk")
f = {x["key"]: x for x in json.loads((work / "local" / "local-facts.json").read_text())["facts"]}
outline = t.rings(ky.KY)[edge_zip]
inside = sum(t.inside(outline, g["y"], g["x"]) for _, g in orphans if t.miles(g["y"], g["x"], at[edge_zip]["lat"], at[edge_zip]["lon"]) < 60)
expect(f["orphan_wells"]["zips"].get(edge_zip, 0) >= inside + 400 and f"'{edge_zip}'" in out, f"wells just outside {edge_zip} count there, and the check looked: {f['orphan_wells']['zips'].get(edge_zip)} in the file, {inside} inside")
sent = {n: json.loads((ky.KY.day() / n).read_text()) for n in ("homes.json", "streams.json", "sites.json")}
expect(len(sent["homes.json"]) == len(homes) and len({r["thing"] for r in sent["homes.json"]}) == len(homes) - 41 and not any("AKGWA" in r for r in sent["homes.json"]), "every home well came once or twice as sent, none was skipped between pages, and the state's well number isn't saved")
expect(len(sent["streams.json"]) == len({a["CYC_AU_ID"] for a, _ in streams}) and sum(r["SCR_CAUSE"] == "Pathogens-5" for r in sent["streams.json"]) == 1, f"a stream section sent twice is one section: {len(sent['streams.json'])}")
shown = json.loads((work / "local" / "local-sites.json").read_text())["groups"][0]["sites"]
expect(len(shown) == len(bad_dams) > 15, f"every dangerous dam is there once: {len(shown)} of {len(bad_dams)}, though their item numbers are only 1, 2 and 3")
area = lambda word, z: {r["MASTER_AI_ID"] for r, g in sites if r["SITE_STATUS_DESC"] == word and t.inside(t.rings(ky.KY)[z], g["y"], g["x"])}
expect(all({**f["cleanup_managed"]["zips"], **f["cleanup_managed_only"]["zips"]}.get(z, 0) >= 1 for z in line), "a facility with fifteen entries counts in each of its fifteen ZIP code areas")
A, M = f["cleanup_active"]["zips"], {**f["cleanup_managed"]["zips"], **f["cleanup_managed_only"]["zips"]}
expect(set(f["cleanup_managed"]["zips"]) <= set(A) and not set(f["cleanup_managed_only"]["zips"]) & set(A) and len(f["cleanup_managed_only"]["zips"]) > 9, "'more sites' is only said after a line on active sites")
expect("here are on it" not in written and "The rest is mostly" not in written, "each line makes sense by itself")
expect(A.get("42431") == len(area("Active", "42431")) and 51957 in area("Active", "42431"), f"six entries of one plant count as one place in Madisonville: {A.get('42431')}")
expect(M.get("41501", 0) == len(area("Managed", "41501") - area("Active", "41501")) and 294 in area("Managed", "41501"), f"a place with an active and a managed entry counts as active only: {A.get('41501')} and {M.get('41501', 0)} in Pikeville")
expect(f["mined_out"]["zips"].get("41224", 0) >= 1 and "42001" not in f["mined_out"]["zips"], "old mines in Inez, none in Paducah")
expect(f["groundwater_fast"]["zips"].get("42101", 0) > 90, "nearly all of Bowling Green is easy to pollute")
own = sum(t.inside(t.rings(ky.KY)["41224"], g["rings"][0][0][1] + .006, g["rings"][0][0][0] + .006) for r, g in permits[::2] if r["FeatCLS"] == "SF" and t.miles(at["41224"]["lat"], at["41224"]["lon"], g["rings"][0][0][1], g["rings"][0][0][0]) < 30)
expect(own <= f["coal_surface"]["zips"].get("41224", 0) <= own + 12, f"two shapes of one permit count once: {f['coal_surface']['zips'].get('41224')} in Inez, {own} with their middle there")
two = sum(1 for r, _ in wells if (r["Plug_Afdvt"] or " ").strip() == "")
expect(len(json.loads((work / "local" / "oil-gas-points.json").read_text())["lat"]) < 0.8 * two, "drilling records at one spot count once")
expect(all("name" not in x for g in json.loads((work / "local" / "local-sites.json").read_text())["groups"] for x in g["sites"]), "no dam has a name")

# --- things that must stop it
def broken(what, change, undo, name, part):
    """Fetches the one file that changed again and runs the one part that reads it. build() runs all parts through more.parts(), tried first here."""
    change()
    (ky.KY.day() / name).unlink()
    code, _ = run(ky.fetch)
    if not code:
        code, _ = run(m.parts, part)
    undo()
    (ky.KY.day() / name).unlink(missing_ok=True); shutil.rmtree(work / "raw" / f"part-{t.dt.date.today().isoformat()}", ignore_errors=True)
    run(ky.fetch)
    expect(bool(code), f"stops: {what} ({str(code)[:130]!r})")
def swap(row, **kw):
    old = {k: row[k] for k in kw}
    return (lambda: row.update(kw)), (lambda: row.update(old))
broken("a new kind of coal permit", *swap(permits[0][0], FeatCLS="XX"), "permits.json", ky.permits)
broken("a new dam condition", *swap(dams[0][0], NID_CONDITION="Shaky"), "dams.json", ky.dams)
broken("a new plugging word", *swap(wells[5][0], Plug_Afdvt="ZZ"), "wells.json", ky.wells)
broken("a new groundwater class", *swap(easy[3][0], SENSITIVIT="6"), "easy.json", ky.easy)
broken("a new home well word", *swap(homes[3][0], STATUS="haunted"), "homes.json", ky.homes)
broken("a cleanup list that is far too short", lambda: LAYERS.update({"Superfund_Sites/MapServer/0": ("MASTER_AI_ID", sites[:300])}), lambda: LAYERS.update({"Superfund_Sites/MapServer/0": ("MASTER_AI_ID", sites)}), "sites.json", ky.cleanup)
broken("a stream list of another year", *swap(streams[0][0], IR_CYCLE="2028"), "streams.json", ky.streams)
broken("a new cleanup word", lambda: WORDS.update(SITE_STATUS_DESC=["Active", "Reopened"]), lambda: WORDS.update(SITE_STATUS_DESC=["Active", "Managed", "Closed"]), "site-words.json", ky.cleanup)
L = "US_Documented_Unplugged_Orphaned_Oil_and_Gas_Well_Dataset/FeatureServer/0"
broken("a download that is far too short", lambda: LAYERS.update({L: ("ObjectId", orphans[:4000])}), lambda: LAYERS.update({L: ("ObjectId", orphans)}), "orphans.json", ky.orphans)
def too_far():
    j = json.loads(p.read_text()); q = next(x for x in j["facts"] if x["key"] == "orphan_wells"); q["zips"][edge_zip] += 60; p.write_text(json.dumps(j, ensure_ascii=False))
p, d = work / "local" / "local-facts.json", work / "local" / "local-sites.json"
good, gd = p.read_text(), d.read_text()
top = lambda z: max(z, key=z.get)
for what, fn in (("one orphan well count changed", lambda k: k["orphan_wells"]["zips"].update({top(k["orphan_wells"]["zips"]): 9000})), ("a share changed", lambda k: k["mined_out"]["zips"].update({top(k["mined_out"]["zips"]): 1})),
                 ("a stranger's phone number", lambda k: k["home_wells"]["en"].update(note="Call 502-555-0101.")), ("a home's place written out", lambda k: k["home_wells"].update(lat=37.1)),
                 ("a line on more sites with none before it", lambda k: k["cleanup_managed"]["zips"].update({next(iter(k["cleanup_managed_only"]["zips"])): 1})), ("a small count of home wells", lambda k: k["home_wells"]["zips"].update({"41224": 2})), ("more germs than streams", lambda k: k["streams_germs"]["zips"].update({"41224": 999})),
                 ("old mines gone from Pikeville", lambda k: [k[q]["zips"].pop("41501", None) for q in k if q.startswith("mined_out")])):
    j = json.loads(good); fn({x["key"]: x for x in j["facts"]}); p.write_text(json.dumps(j, ensure_ascii=False))
    code, out = run(ky.check)
    expect(bool(code), f"check fails on: {what} ({[l for l in out.splitlines() if l][-1][:120]})")
p.write_text(good); too_far(); code, out = run(ky.check); expect(bool(code), "check fails on: more wells at the edge than there are within half a mile"); p.write_text(good)
j = json.loads(gd); j["groups"][0]["sites"][0]["name"] = "Somebody Lake"; d.write_text(json.dumps(j))
code, out = run(ky.check); expect(bool(code), "check fails on: a dam with a name"); d.write_text(gd)
j = json.loads(gd); j["groups"][0]["sites"] = j["groups"][0]["sites"][:15]; d.write_text(json.dumps(j))
code, out = run(ky.check); expect(bool(code), "check fails on: most of the dangerous dams missing"); d.write_text(gd)
print("\nALL GOOD" if not fails else f"\n{len(fails)} WRONG: {fails}")
sys.exit(1 if fails else 0)
