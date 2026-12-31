"""Runs nv.py from fetch to check on made-up data in the real shape. Arizona's public files stand in for Nevada's: moved on the map and given Nevada's
ZIP codes and system numbers. Made-up servers answer, and refuse any field that holds people's details.

  python -I pipeline-nv/test_nv.py <the app's public/data/AZ folder> <an empty folder>
"""
import contextlib, csv, io, json, math, random, re, shutil, sys, urllib.parse, zipfile
from pathlib import Path
src, work = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(Path(__file__).resolve().parent))
import more as m, akaz_tools as t  # noqa: E402
rnd = random.Random(5)
site = work / "site-data" / "NV" / "site"
site.mkdir(parents=True)
t.HERE = work
DY, DX = 4.2, -5.0
J = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in src.glob("*.json")}
zs = sorted(J["zcta.json"]["rows"], key=lambda r: r["zcta"])
key = ["89101", "89048", "89406", "89030", "89501", "89005", "89419"]
rest = [str(89001 + i) for i in range(899) if str(89001 + i) not in key]
big = sorted(range(len(zs)), key=lambda i: -(zs[i].get("population") or 0))[::40][:len(key)]
new = {zs[i]["zcta"]: k for i, k in zip(big, key)}
it = iter(rest)
for r in zs:
    new.setdefault(r["zcta"], None)
new = {k: v or next(it) for k, v in new.items()}
for r in zs:
    r["zcta"], r["lat"], r["lon"] = new[r["zcta"]], round(r["lat"] + DY, 4), round(r["lon"] + DX, 4)
at = {r["zcta"]: r for r in zs}
for r in zs:       # the soil zone may only be in Clark County
    r["county_name"] = "Clark County" if any(abs(r["lat"] - at[k]["lat"]) < 0.8 and abs(r["lon"] - at[k]["lon"]) < 0.8 for k in ("89101", "89030")) else r["county_name"].replace("Clark", "Clerk")
for r in J["towns.json"]["rows"]:
    r["lat"], r["lon"] = r["lat"] + DY, r["lon"] + DX
s = J["zcta-shapes.json"]
s["transform"]["translate"] = [s["transform"]["translate"][0] + DX, s["transform"]["translate"][1] + DY]
for g in s["objects"]["zcta"]["geometries"]:
    g["properties"]["zcta"] = new[g["properties"]["zcta"]]
listed = [r["pwsid"] for r in csv.DictReader((Path(__file__).resolve().parent / "nv-state-list.csv").open())]
listed = list(dict.fromkeys(listed))
nums = iter(listed[:20] + [f"NV{9000000 + i}" for i in range(9999)])
ids = {r["pwsid"]: next(nums) for r in sorted(J["water-systems.json"]["rows"], key=lambda r: r["pwsid"])}
for r in J["water-systems.json"]["rows"]:
    r["pwsid"] = ids[r["pwsid"]]
home = {}
for r in J["zcta-water.json"]["rows"]:
    r["zcta"] = new[r["zcta"]]
    for x in r["systems"]:
        x["pwsid"] = ids.get(x["pwsid"], x["pwsid"])
        home.setdefault(x["pwsid"], []).append((x.get("share") or 0, r["zcta"]))
names = {r["pwsid"]: r["name"] for r in J["water-systems.json"]["rows"]}
lost = [k for k in sorted(home) if k.startswith("NV9")][:10]
for r in J["zcta-water.json"]["rows"]:
    r["systems"] = [x for x in r["systems"] if x["pwsid"] not in lost]
for n in ("zcta.json", "towns.json", "zcta-shapes.json", "water-systems.json", "zcta-water.json"):
    (site / n).write_text(json.dumps(J[n]), encoding="utf-8")
(site.parent / "unplaced.csv").write_text("pwsid,name,people,county_served\n" + "".join(f"{k},{names[k]},{0 if i == 3 else 100 + i},{at[max(home[k])[1]]['county_name']}\n" for i, k in enumerate(lost)) + "NV0000699,HOME,708,Clark\nNV0000298,RED COACH,26,Clark\n", encoding="utf-8")
table = work / "NV.csv"
table.write_text("pwsid,kind,census_id,name,zips,serves_en,serves_es,basis\n", encoding="utf-8")

spot = lambda z, w=0.01: (round(at[z]["lat"] + rnd.uniform(-w, w), 5), round(at[z]["lon"] + rnd.uniform(-w, w), 5))
some = lambda n, w=0.02: [spot(rnd.choice(zs)["zcta"], w) for _ in range(n)]
box = lambda la, lo, h, w: {"rings": [[[lo - w, la - h], [lo - w, la + h], [lo + w, la + h], [lo + w, la - h], [lo - w, la - h]]]}
# Awkward outlines, as map servers send them. Each is a list of rings and what is inside by "an odd number of rings go around it".
sq = lambda x, y, w, h=None: [[x, y], [x, y + (h or w)], [x + w, y + (h or w)], [x + w, y], [x, y]]
ODD = {"a hole that touches the edge along a line": ([sq(0, 0, 2), sq(0, 0.5, 1, 0.5)], 3.5), "two that cross": ([sq(0, 0, 2), sq(1, 1, 2)], 6), "a hole that touches at a corner": ([sq(0, 0, 2), [[0, 0], [1, 0.5], [0.5, 1], [0, 0]]], 3.625),
       "one that crosses itself": ([[[0, 0], [2, 2], [2, 0], [0, 2], [0, 0]]], 2), "an eight in one ring": ([[[0, 0], [0, 1], [1, 1], [1, 0], [2, 0], [2, -1], [1, -1], [1, 0], [0, 0]]], 2), "side by side": ([sq(0, 0, 2), sq(2, 0, 2)], 8),
       "a side shared in part": ([sq(0, 0, 2), sq(2, 0.5, 1)], 5), "an island in a hole": ([sq(0, 0, 4), sq(1, 1, 2), sq(1.5, 1.5, 1)], 13), "the same ring twice": ([sq(0, 0, 2), sq(0, 0, 2)], 4), "the same ring from another corner": ([sq(0, 0, 2), sq(0, 0, 2)[2:] + sq(0, 0, 2)[1:3]], 4), "an island that fills a hole, so it runs the other way": ([sq(0, 0, 4), sq(1, 1, 2)[::-1], sq(1, 1, 2)], 16), "the same ring, not closed": ([sq(0, 0, 2), sq(0, 0, 2)[1:]], 4), "a spike": ([[[0, 0], [0, 2], [2, 2], [3, 2], [2, 2], [2, 0], [0, 0]]], 4),
       "not closed": ([sq(0, 0, 2)[:4]], 4), "a flat one beside a good one": ([sq(0, 0, 2), [[5, 0], [6, 0], [7, 0], [5, 0]]], 4), "a point with no number": ([sq(0, 0, 2) + [[None, 1]]], 4), "only flat": ([[[0, 0], [1, 0], [2, 0], [0, 0]]], None), "nothing": ([], None),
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
def small(rings, la, lo, size):
    """The same rings, small and around a place."""
    xs, ys = [p[0] for g in rings for p in g], [p[1] for g in rings for p in g]
    k = size / max(max(xs) - min(xs), max(ys) - min(ys))
    return {"rings": [[[round(lo + (p[0] - (min(xs) + max(xs)) / 2) * k, 5), round(la + (p[1] - (min(ys) + max(ys)) / 2) * k, 5)] for p in g] for g in rings]}
SHAPES = [v[0] for k, v in ODD.items() if v[1] and "no number" not in k]
hexes = []
for k, v in sorted(home.items()):
    la, lo = spot(max(v)[1], 0.002)
    hexes.append(({"number0": k + "   ", "systemname": names.get(k, k), "d_prin_cnty_svd_nm": "X", "activity_status_cd_sys": "A"}, box(la, lo, 0.02, 0.024)))
for k in listed[20:36]:
    la, lo = spot(rnd.choice(zs)["zcta"])
    hexes.append(({"number0": k, "systemname": k, "d_prin_cnty_svd_nm": "X", "activity_status_cd_sys": "A"}, box(la, lo, 0.02, 0.024)))
while len(hexes) < 1139:
    la, lo = some(1)[0]
    hexes.append(({"number0": f"NV{8000000 + len(hexes)}", "systemname": "X", "d_prin_cnty_svd_nm": "Y", "activity_status_cd_sys": "A"}, box(la, lo, 0.02, 0.024)))
day = 1746057600000
big_ones = [k for k in sorted(home) if k in names and k not in lost][:150]
pf = [{"pwsid": k, "pwsname": names[k], "sample_date": day + i * 86400000, "compound": c, "concentration": (5.9 if c == "PFOA" and i == 2 else 11.3 if c == "PFOS" and i < 8 else 47.0 if i == 3 else 1.2 if i % 2 else None), "unit": "ng/L", "sample_point_name": "SECRET"} for i, k in enumerate(big_ones) for c in ("PFOA", "PFOS")]
pf += [{"pwsid": None, "pwsname": "BASE", "sample_date": day, "compound": "PFOS", "concentration": 360.0, "unit": "ng/L", "sample_point_name": "SECRET"}]
basins = [({"BasinID": i, "BasinName": n, "SubAreaName": None, "DesignatedBasin": "Yes"}, box(at[z]["lat"], at[z]["lon"], 0.01, 0.01)) for i, n, z in (("212", "Las Vegas Valley", "89101"), ("162", "Pahrump Valley", "89048"), ("101", "Carson Desert", "89406"))]
# Two basins are drawn with rings that touch: a big one with a hole on its edge, away from the point where people live.
basins[0] = (basins[0][0], {"rings": [sq(at["89101"]["lon"] - 0.02, at["89101"]["lat"] - 0.02, 0.04), sq(at["89101"]["lon"] - 0.02, at["89101"]["lat"] + 0.005, 0.01, 0.005)]})
for i, g in enumerate(SHAPES):
    basins.append(({"BasinID": str(400 + i), "BasinName": "ODD SHAPE VALLEY", "SubAreaName": "NORTH PART", "DesignatedBasin": "Yes"}, small(g, at[key[4]]["lat"] + 0.3 * (i + 1), at[key[4]]["lon"], 0.05)))
    basins.append(({"BasinID": str(450 + i), "BasinName": "Odd", "SubAreaName": None, "DesignatedBasin": "No"}, small(g, 30, -130 - i, 0.05)))
while len(basins) < 282:
    basins.append(({"BasinID": str(300 + len(basins)), "BasinName": "Far", "SubAreaName": None, "DesignatedBasin": "No" if len(basins) % 5 else None}, box(30 + len(basins) * 0.001, -130, 0.001, 0.001)))
# Places just outside every ZIP code area: 40 within half a mile of one, 20 farther out. The build counts the first and leaves the others.
S0 = m.State("NV", 26911); S0.site = site
polys = t.rings(S0)
span = {c: [f(q[i] for poly in p for ring in poly for q in ring) + e for i in (1, 0) for f, e in ((min, -0.03), (max, 0.03))] for c, p in polys.items()}
edge = [q for c in sorted(polys) for ring in polys[c][0][:1] for q in ring[::5]]
rnd.shuffle(edge)
close_by, farther = [], []
for lo, la in edge:
    la, lo = round(la + rnd.uniform(-0.012, 0.012), 5), round(lo + rnd.uniform(-0.012, 0.012), 5)
    boxed = [c for c, (a, b, w, e) in span.items() if a < la < b and w < lo < e]
    d = min((t.edge_miles(polys[c], la, lo) for c in boxed), default=9)
    if 0.1 < d < 0.45 and len(close_by) < 40:
        close_by.append((la, lo))
    elif 0.55 < d < 0.9 and len(farther) < 20:
        farther.append((la, lo))
    if len(close_by) == 40 and len(farther) == 20:
        break
pt = lambda rows: [({k: v for k, v in r.items() if k not in "yx"}, {"y": r["y"], "x": r["x"]}) for r in rows]
SERVERS = {
    "PWS_Hexbin_SampleDetails/FeatureServer/0": ("objectid", hexes),
    "NDEP_PFAS_Sampling_Locations_and_Results_view/FeatureServer/4": ("objectid", [(r, None) for r in pf]),
    "Basins_State_Engineer_Designation_Orders/MapServer/0": ("OBJECTID", basins),
    "BCA_Corrective_Action_Release_Events/MapServer/0": ("OBJECTID", [({"AltSiteID": None if i == 3959 or i == 3900 else f"S{i // 2}" if i < 3900 else f"E{i}", "EventTypeCategory": "Confirmed Release", "ClosureStatus": "OPEN" if i % 9 == 0 or i >= 3900 else "CLOSED", "ReportDate": day, "Lat_Decdeg": a, "Long_Decdeg": b, "FACILITYADDRESS": "SECRET"}, None) for i, (a, b) in enumerate(some(3900) + [q for q in close_by + farther for _ in "x"])] + [({"AltSiteID": "Z", "EventTypeCategory": "Confirmed Release", "ClosureStatus": "OPEN", "ReportDate": day, "Lat_Decdeg": None, "Long_Decdeg": None, "FACILITYADDRESS": "SECRET"}, None)]),
    "OGHistoricData/FeatureServer/1": ("OBJECTID", pt([{"Status": rnd.choice(["Plugged"] * 8 + ["In Use", "Pending"]), "Well_Type": rnd.choice(["Prod", "Prod", "WW"]), "y": a, "x": b} for a, b in some(685) + close_by + farther])),
    "HistoricGeothermalData/FeatureServer/1": ("OBJECTID", pt([{"Status": rnd.choice(["P&A", "In Use", "Pending"]), "WellType": rnd.choice(["TG", "Obs", "Dom"]), "WellName": "SECRET", "y": a, "x": b} for a, b in some(846) + close_by + farther])),
    "GISMO/SoilsGuideline/MapServer/1": ("OBJECTID", [({"SoilType": "Blue", "LastUpdate": day}, box(at[z]["lat"], at[z]["lon"], 0.05, 0.05)) for z in ("89030", "89101")] + [({"SoilType": "Blue", "LastUpdate": day}, small(g, at["89101"]["lat"] + 0.01, at["89101"]["lon"] + 0.01, 0.04)) for g in SHAPES]),
}
# The university's pages as they are: everything stands twice, the table's first heading can name another county, Storey's page (4958) lists ZIP codes of
# its neighbors again in a second table, and some rows don't add up.
COUNTY = {4817: "Carson City", 4819: "Churchill", 4820: "Douglas", 4821: "Clark", 4822: "Elko", 4823: "Esmeralda", 4824: "Eureka", 4826: "Humboldt", 4827: "Lander", 4828: "Lincoln", 4829: "Lyon", 4955: "Mineral", 4956: "Nye", 4957: "Pershing", 4958: "Storey", 4959: "Washoe", 4961: "White Pine"}
PAGES = {i: sorted(at)[j::17] for j, i in enumerate(COUNTY)}
def six(n, high):
    a = rnd.randint(0, high)
    return [n, n - high, high, f"{100 * high / n:.1f}%", n - high, a, high - a, 0, 0, 0]
radon = {z: six(n, rnd.randint(0, n)) for z in at for n in [rnd.choice([1, 3, 9, 12, 40, 300])]}
OFF, SETTLED, TWICE, FEW2, SAME = (PAGES[i][1] for i in (4820, 4821, 4829, 4826, 4822))
radon[OFF] = [274, 217, 112, "40.8%", 217, 95, 16, 0, 0, 0]            # as 89705 on December 27, 2026
radon[SETTLED] = [1195, 764, 411, "34.4%", 784, 340, 61, 8, 2, 0]      # a slip in one cell, and the ranges add up
radon[TWICE], radon[FEW2], radon[SAME] = [306, 270, 36, "11.7%", 270, 32, 4, 0, 0, 0], [4, 0, 4, "100%", 0, 2, 1, 1, 0, 0], [40, 30, 10, "25%", 30, 10, 0, 0, 0, 0]
AGAIN = {TWICE: [398, 348, 50, "12.6%", 348, 46, 4, 0, 0, 0], FEW2: [8, 7, 1, "12.5%", 7, 0, 1, 0, 0, 0], SAME: radon[SAME]}
HEADS = ["Valid", "less than 4 p", "4p or greater", "% radon potential", ">0 <4", "&gt;4&lt;10", ">10<20", ">20<50", ">50<100", ">100", "Average&Dagger;", "Highest"]
def one_table(i, rows):
    cells = lambda r: "".join(f"<td>{x if isinstance(x, str) else f'{x:,}' if x else '-'}</td>" for x in r)
    return (f"<table><caption>Radon Potential by Zip Code</caption><thead><tr><th>{'Lyon' if i % 2 else COUNTY[i]} City Zip</th>" + "".join(f"<th>{h}</th>" for h in HEADS) + "</tr></thead>"
            + "".join(f"<tr><td>{z}</td>{cells(r)}<td>2.44</td><td>19.4</td></tr>" for z, r in rows) + "<tr><td>Totals</td>" + "<td>1</td>" * 11 + "<td></td></tr><tr><td>% of Totals Tests</td><td>60%</td></tr></table>")
def html(i):
    body = one_table(i, [(z, radon[z]) for z in PAGES[i]]) + (one_table(i, AGAIN.items()) if i == 4958 else "")
    name = COUNTY[i] + ("" if i in (4817, 4819, 4824) else " County")
    return f"<html><head><title>\n {name} Radon Map | Extension</title></head><body><h1>{name} Radon Map</h1>{body}<a href='publication.aspx?PubID=4961'>White Pine County Radon Map</a><div>{body}Published by</div></body></html>".encode()
FIRST = dict(PAGES)
def aqs():
    cols = ["State Code", "County Code", "Site Num", "Parameter Code", "Pollutant Standard", "Event Type", "Completeness Indicator", "Arithmetic Mean", "Primary Exceedance Count", "Latitude", "Longitude", "Address"]
    b, z = io.StringIO(), io.BytesIO()
    w = csv.writer(b); w.writerow(cols)
    for i, k in enumerate(("89101", "89501")):
        la, lo = spot(k)
        for p, std, d in (("44201", "Ozone 8-hour 2015", 22), ("81102", "PM10 24-hour 2006", i)):
            w.writerow(["32", "003", str(i), p, std, "No Events", "Y", 1, d, la, lo, "SECRET"])
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("a.csv", b.getvalue())
    return z.getvalue()
def fake(url, tries=4):
    p = urllib.parse.urlparse(url)
    q = {k: v[0] for k, v in urllib.parse.parse_qs(p.query).items()}
    if url.endswith(".pdf"):
        return b"%PDF-1.4 not a real one"
    if url == t.AQS:
        return aqs()
    if "radon/pub.aspx" in url:
        t1 = ("<table><tr><th>County</th><th>Valid</th><th>4p or greater</th><th>%</th></tr>" + "".join(f"<tr><td>{COUNTY[i]}{' County' if i % 2 else ''}</td><td>{sum(radon[z][0] for z in zz):,}</td><td>{sum(radon[z][2] for z in zz)}</td><td>x</td></tr>" for i, zz in FIRST.items())
              + f"<tr><td>Totals</td><td>{sum(radon[z][0] for z in at):,}</td><td>{sum(radon[z][2] for z in at)}</td><td>x</td></tr></table>")
        return ('<meta property="og:url" content="https://extension.unr.edu/publication.aspx?PubID=6652">' + t1 + t1 + '<a href="publication.aspx?PubID=4817">x</a><a href="publication.aspx?PubID=2619">Test kits</a>').encode()
    if "publication.aspx" in url:
        i = int(q["PubID"])
        return html(i) if i in PAGES else b"<p>Another page</p>"
    k = next(k for k in SERVERS if k in p.path)
    oid, rows = SERVERS[k]
    if not p.path.endswith("/query"):
        return json.dumps({"objectIdField": oid, "fields": [{"name": n, "type": "x"} for n in [oid, *rows[0][0]]]}).encode()
    if "PFOA" in q["where"]:
        rows = [r for r in rows if r[0]["pwsid"]]
    if q.get("returnCountOnly"):
        return json.dumps({"count": len(rows)}).encode()
    want = q["outFields"].split(",")
    if "*" in want or any(re.search(r"name$|phone|mail|owner|address|descr|comment|remark", w, re.I) and w not in ("systemname", "pwsname", "BasinName", "SubAreaName") for w in want):
        raise SystemExit(f"TEST FAILS: {k} was asked for {want}")
    if missing := [w for w in want if w != oid and w not in rows[0][0]]:
        return json.dumps({"error": f"no field {missing}"}).encode()
    a = int(q.get("resultOffset", 0))
    return json.dumps({"features": [{"attributes": {oid: i + 1, **{w: r[w] for w in want if w != oid}}, **({"geometry": g} if q.get("returnGeometry") == "true" else {})} for i, (r, g) in list(enumerate(rows))[a:a + int(q["resultRecordCount"])]]}).encode()
t.get = m.get = fake
import nv as st  # noqa: E402
st.NV.raw, st.NV.site, st.NV.out = work / "raw", site, work / "local"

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

import shapely  # noqa: E402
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
real_table = table.read_text()
c, out = run(st.fetch); print(out); expect(not c, f"fetch ends well ({c})")
expect("READING DONE: 0 faults" in out and "['2619']" in out, "the statewide page's own address isn't taken for a county's page, and the page of test kits is only named")
sent = next((work / "raw").glob("20*")) / "as-sent"
index = list(csv.DictReader((sent / "index.csv").open(encoding="utf-8")))
import hashlib  # noqa: E402
expect(len(index) == len(list(sent.iterdir())) - 1 and all(hashlib.sha256((sent / r["file"]).read_bytes()).hexdigest() == r["sha256"] for r in index) and any("PubID=4956" in r["url"] for r in index), f"every answer is saved as it came, with its address ({len(index)})")
asked = []
t.get = lambda u, tries=4: asked.append(u) or fake(u)
before = {x.name: x.read_bytes() for x in sent.parent.glob("*.json")}
run(st.fetch); c, out = run(lambda: st.fetch(ask=False))
expect(not asked and not c and {x.name: x.read_bytes() for x in sent.parent.glob("*.json")} == before, "a second fetch, and read, use the saved answers and give the same")
t.get = fake
(work / "pipeline-us" / "places").mkdir(parents=True); (work / "pipeline-us" / "places" / "NV.csv").write_text(real_table, encoding="utf-8")
stay = {x: x.read_bytes() for x in work.rglob("*") if x.is_file() and x.name != "build-faults.json"}
c, out = run(st.look, str(work / "look")); print(out)
expect(not c and "check says PASS" in out and "LOOK DONE" in out and st.NV.out == work / "local", "look goes through every step on what was saved, and puts things back")
expect(all(x.read_bytes() == b for x, b in stay.items()) and not (work / "local").exists() and "NV0000699" in (work / "look" / "NV.csv").read_text(), "look writes only in its own folder")
c, out = run(st.app, work / "nowhere"); expect("NOT WHOLE" not in str(c), f"with nothing missing, app isn't stopped by a fault ({str(c)[:80]})")
c, out = run(st.places, table); print(out); expect(not c, f"places ends well ({c})")
rows = list(csv.DictReader(table.open()))
expect({r["pwsid"] for r in rows} == (set(lost) - {lost[3]}) | {"NV0000699"}, f"nine small systems and the veterans home placed, not the one that serves nobody or the one with no well ({len(rows)})")
expect(all(set(r["zips"].split()) & {z for _, z in home[r["pwsid"]]} for r in rows if r["pwsid"] in home), "each in a ZIP code area its map really reaches")
run(st.places, table); expect(len(list(csv.DictReader(table.open()))) == len(rows), "a second run adds nothing twice")
c, out = run(st.build); c_out = out; (work / "lines.txt").write_text(out); expect(not c, f"build ends well ({c})")
c, out = run(st.check); print(out); expect(c == 0, f"check passes ({c})")
f = {x["key"]: x for x in json.loads((work / "local" / "local-facts.json").read_text())["facts"]}
expect("Boiling makes nitrate stronger" in f["over_NV0002214"]["en"]["note"] and "concentra más el nitrato" in f["over_NV0002214"]["es"]["note"], "nitrate: don't boil, in both languages")
expect("65" not in json.dumps(f["over_NV0000767"]) and "uranium" in f["over_NV0000767"]["en"]["one"], "uranium with a doubtful unit: no number")
expect("1.2" not in f["over_NV0002024"]["en"]["one"], "lead at a workplace with a doubtful number: no number")
two = [x for k, x in f.items() if k.startswith("pfas_NV") and "PFOA" in x["en"]["one"] and "PFOS" in x["en"]["one"]]
expect(two and all("in separate samples from" in x["en"]["one"] and "en muestras distintas de" in x["es"]["one"] for x in two), "PFOA and PFOS: not told as one sample")
expect(" a el " not in json.dumps([x["es"] for k, x in f.items() if k.startswith(("over_", "fault_"))], ensure_ascii=False), "Spanish: al, not a el")
expect("isn't a bad water test" in f["fault_NV0000767"]["en"]["note"], "a fault is not told as bad water")
import pyproj  # noqa: E402
expect({a.unit_name for a in pyproj.CRS(st.NV.epsg).axis_info} == {"metre"}, "Nevada is measured in meters, not feet")
expect(len(close_by) == 40 and len(farther) == 20 and "places with an open leak or spill: 495, 1 with no usable place, 20 in no ZIP code area" in c_out, "20 places over half a mile outside are left out, 40 closer ones are counted")
expect("Odd Shape Valley (North Part)" in (work / "local" / "local-facts.json").read_text() or not any(k.startswith("basin_4") for k in f), "a basin's name in capitals is written as a person would")
j = json.loads(next((work / "raw").glob("20*/radon.json")).read_text())
expect({p["county"] for p in j["pages"].values()} == set(COUNTY.values()) and len(j["pages"]) == 17, "radon: 17 pages, each with the county of its title, not of its table's heading")
expect(all(len(p["zips"][z]) == 1 for p in j["pages"].values() for z in p["zips"]), "radon: a table that stands twice on a page counts once")
share, few = f["radon_share"]["zips"], f["radon_few"]["zips"]
expect(all((share.get(z) == (0 if r[2] == 0 else max(1, round(100 * r[2] / r[0])))) if r[0] >= 10 else few.get(z) == r[0] for z, r in radon.items() if z not in (OFF, TWICE, FEW2)), "radon: every ZIP code whose numbers agree has its own share, or its few tests")
expect(share.get(SETTLED) == 34 and share.get(SAME) == 25, "radon: one slip that the ranges settle, and a neighbor's row that says the same, still give one share")
line = lambda k, l="en": f[k][l]["one"] + " " + f[k][l]["note"]
expect("Between 34 and 41 in 100" in line(f"radon_range_{OFF}") and "274 tests, but 217 low and 112 high" in line(f"radon_range_{OFF}") and "Entre 34 y 41 de cada 100" in line(f"radon_range_{OFF}", "es") and OFF not in share, "radon: a row that doesn't add up is told as a range, with its numbers")
expect("About 12 or 13 in 100" in line(f"radon_range_{TWICE}") and "36 high out of 306 and 50 high out of 398" in line(f"radon_range_{TWICE}") and TWICE not in share, "radon: two counts for one ZIP code are both told, never added up")
expect("(4 and 8 home radon tests)" in line(f"radon_counts_{FEW2}") and FEW2 not in few and FEW2 not in share, "radon: two counts that are both too few")
expect("SECRET" not in (work / "local" / "local-facts.json").read_text() and not any("SECRET" in p.read_text(errors="replace") for p in (work / "raw").rglob("*.json")), "nobody's details saved or written out")

def broken(what, change, undo, part, names, level="OUT"):
    """One thing is wrong: it is named, only its own part suffers, check says NOT WHOLE and not PASS, and nothing can go into the app."""
    change()
    shutil.rmtree(work / "raw"); shutil.rmtree(work / "local", ignore_errors=True)
    c1, o1 = run(st.fetch)
    c2, o2 = run(st.build)
    c3, o3 = run(st.check)
    c4, _ = run(st.app, work / "nowhere")
    undo()
    keys = " ".join(x["key"] for x in json.loads((work / "local" / "local-facts.json").read_text())["facts"])
    first = {"limits": "over_", "pfas": "pfas_", "radon": "radon_share", "basins": "basin_", "drilled": "oil_wells", "spills": "spills_open", "soil": "soil_zone", "air": "ozone"}
    there = {k for k, v in first.items() if v in keys or k == "air"}
    want = set(first) - ({part} if level == "OUT" else set())
    expect(not c1 and not c2 and c3 == 3 and "NOT WHOLE" in o3 and "NOT WHOLE" in str(c4) and re.search(rf"{level} \| {part} \| .*{names}", o1 + o2) and there == want,
           f"named, and only {part} is {level.lower()}: {what} ({[c1, c2, c3, str(c4)[:40]]}, {sorted(set(first) - there)}; {[x for x in (o1 + o2).splitlines() if f'{level} |' in x][:1]})"[:420])
S = SERVERS
r0 = S["BCA_Corrective_Action_Release_Events/MapServer/0"][1][0][0]
broken("a new status of a spill", lambda: r0.update(ClosureStatus="REVIEW"), lambda: r0.update(ClosureStatus="OPEN"), "spills", "REVIEW")
r1 = S["OGHistoricData/FeatureServer/1"][1][0][0]; k1 = r1["Status"]
broken("a new status of a well", lambda: r1.update(Status="Lost"), lambda: r1.update(Status=k1), "drilled", "Lost")
broken("PFAS in another unit", lambda: pf[0].update(unit="ug/L"), lambda: pf[0].update(unit="ng/L"), "pfas", "ug/l")
keep = dict(PAGES)
broken("one county's radon page is another page", lambda: PAGES.pop(4956), lambda: PAGES.update(keep), "radon", "Nye", "SHORT")
broken("a radon row that can't be read", lambda: radon[OFF].__setitem__(1, "many"), lambda: radon[OFF].__setitem__(1, 217), "radon", OFF, "SHORT")
o, hx = S["PWS_Hexbin_SampleDetails/FeatureServer/0"]
broken("a download far too short", lambda: S.update({"PWS_Hexbin_SampleDetails/FeatureServer/0": (o, hx[:900])}), lambda: S.update({"PWS_Hexbin_SampleDetails/FeatureServer/0": (o, hx)}), "limits", "900 rows now", "SHORT")
soil = "GISMO/SoilsGuideline/MapServer/1"; keep_soil = S[soil]
def refuse(url, tries=4):
    if "SoilsGuideline" in url:
        raise OSError("HTTP Error 403: Forbidden")
    return fake(url)
broken("a server that refuses", lambda: setattr(t, "get", refuse), lambda: setattr(t, "get", fake), "soil", "403: Forbidden")
def angry(url, tries=4):
    return b'{"error": {"code": 500, "message": "not now"}}' if "OGHistoricData" in url and "/query" in url else fake(url)
broken("a server that answers with an error", lambda: setattr(t, "get", angry), lambda: setattr(t, "get", fake), "drilled", "not now")
c, out = run(st.fetch); expect("READING DONE: 0 faults" in out, "the error isn't kept as an answer: the next fetch asks again, for that alone " + re.search(r"Answers saved now.*?\.", out)[0])
moved = [(a, {"rings": [[[x + 0.7, y] for x, y in g["rings"][0]]]}) for a, g in hx]
S.update({"PWS_Hexbin_SampleDetails/FeatureServer/0": (o, moved)}); shutil.rmtree(work / "raw"); run(st.fetch)
was = table.read_bytes(); c, out = run(st.places, table)
expect("PLACES LEFT OUT" in str(c) and "agree with EPA's map too seldom" in str(c) and table.read_bytes() == was, f"places is left out, and writes nothing, when the hexagons don't agree with the maps ({str(c)[:120]})")
S.update({"PWS_Hexbin_SampleDetails/FeatureServer/0": (o, hx)})

# Pages as badly made as they come, several at once: all are named in one go, and what can be read is read.
row = lambda z, r: "".join(f"<td>{x}" for x in [z, *r, 2, 9])
heads = "<tr><th>Zip" + "".join(f"<th>{h}" for h in HEADS)
some_z = {i: PAGES[i][:3] for i in COUNTY}
def bad_page(i):
    name = f"<title>{COUNTY[i]} County Radon Map</title>"
    z, r = some_z[i], [radon[k] for k in some_z[i]]
    return {
        4817: lambda: name + "<table>" + heads + "".join("<tr>" + row(k, v) for k, v in zip(z, r)) + "</table>",                                     # nothing closed
        4819: lambda: name + "<table><tr><td>menu<table>" + heads.replace("&gt;", "&amp;gt;").replace("&lt;", "&amp;lt;") + "".join(f"<tr>{row(k, v)}</tr>" for k, v in zip(z, r)) + "</table></td></tr></table>",      # in another table, signs written twice over
        4820: lambda: name + "<table><tr><th>County<th>Valid<th>4p or greater<th>% radon potential<th>&gt;0&lt;4<th>Average<th>Highest<tr><td>Douglas<td>4,437<td>1,804<td>40%<td>9<td>4<td>99</table>" + "<table>" + heads + "".join(f"<tr>{row(k, v)}</tr>" for k, v in zip(z, r)) + "</table>",      # by county first
        4821: lambda: name + "<table>" + heads.replace("less than 4 p", "under four") + "".join(f"<tr>{row(k, v)}</tr>" for k, v in zip(z, r)) + "</table>",
        4822: lambda: name + "<table>" + heads + f"<tr>{row(z[0], ['n/a?'] * 10)}</tr><tr>{row(z[1] + '*', r[1])}</tr><tr><td colspan=13>note</td></tr><tr>{row(z[2], ['—' if x == 0 else x for x in r[2]])}</tr></table>",
        4823: lambda: name + "<!-- <table><tr><td>89999 -->" + "<p>Moved</p>",
        4824: lambda: "<title>Page not found</title>",
        4826: lambda: name + "<table><tr><td>" + z[0] + "<td>5<td>1</table>",
        4827: lambda: name.replace(COUNTY[4827], "Lincoln") + "<table>" + heads + "".join(f"<tr>{row(k, v)}</tr>" for k, v in zip(z, r)) + "</table>",
    }.get(i, lambda: html(i).decode())().encode()
def bad(url, tries=4):
    if "publication.aspx" in url:
        i = int(url.split("=")[1])
        if i == 4961:
            raise OSError("HTTP Error 404: Not Found")
        return bad_page(i)
    return refuse(url) if "Soils" in url else angry(url)
shutil.rmtree(work / "raw"); t.get = bad
c, out = run(st.fetch); print(out)
t.get = fake
said = lambda *w: any(all(x in line for x in w) for line in out.splitlines())
expect(not c and all((said("SHORT", "radon", "White Pine: the page didn't come", "404"), said("SHORT", "PubID=4822", some_z[4822][0], "can't be read"), said("SHORT", "PubID=4823", "no row with a ZIP code"), said("SHORT", "PubID=4824", "no row"), said("SHORT", "PubID=4826", "no headings we know"),
       said("LOOK", "PubID=4820", "no ZIP code. No line uses it"), said("LOOK", "PubID=4821", "headings without"), said("LOOK", "PubID=4827", "title says Lincoln"), said("OUT", "soil", "403"), said("OUT", "drilled", "not now"))), "nine bad pages and two bad layers are all named in one go")
expect("headings: ['County', 'Valid', '4p or greater'" in out and "row: ['Douglas', '4,437', '1,804'" in out and "'under four'" in out, "each with its headings and its first rows")
j = json.loads(next((work / "raw").glob("20*/radon.json")).read_text())["pages"]
want = {i: some_z[i] for i in (4817, 4819, 4820, 4821, 4827)} | {4822: some_z[4822][1:]}
expect(all(sorted(j[str(i)]["zips"]) == sorted(z) and all(j[str(i)]["zips"][k][0][0] == radon[k][0] and j[str(i)]["zips"][k][0][2] == radon[k][2] for k in z) for i, z in want.items()), "and every row on them that can be read is read right: nothing closed, a table in a table, signs written twice over, a table by county first, a mark on a ZIP code, a long dash for none")
c, out = run(st.build); c2, o2 = run(st.check); expect(not c and c2 == 3 and "NOT WHOLE" in o2, f"the rest is still built and checked ({c}, {c2}, {o2.strip().splitlines()[-1][:160]})")
(work / "raw").joinpath(st.NV.day().name, "faults.json").unlink(); c, _ = run(st.app, work / "nowhere"); expect("fetch never came to its end" in str(c), "a download that never came to its end can't go into the app")
shutil.rmtree(work / "raw"); run(st.fetch); run(st.build)
p = work / "local" / "local-facts.json"
good = p.read_text()
for what, fn in (("one spill count changed", lambda k, j: k["spills_open"]["zips"].update({max(k["spills_open"]["zips"], key=k["spills_open"]["zips"].get): 900})),
                 ("a system of the state's list gone and another in", lambda k, j: k["over_NV0002214"].update(key="over_NV1111111")), ("a radon share changed", lambda k, j: k["radon_share"]["zips"].update({next(iter(k["radon_share"]["zips"])): 777})),
                 ("a radon range changed", lambda k, j: k[f"radon_range_{OFF}"]["en"].update(one="Between 60 and 70 in 100 home radon tests from this ZIP code were high.")), ("a radon line gone", lambda k, j: k["radon_few"]["zips"].pop(next(iter(k["radon_few"]["zips"])))),
                 ("a stranger's phone number", lambda k, j: k["oil_wells"]["en"].update(note="Call 775-555-0101.")), ("Las Vegas out of its basin", lambda k, j: k["basin_212"]["zips"].pop("89101") and k["basin_212"]["zips"].update({"89002": 1}))):
    j = json.loads(good); fn({x["key"]: x for x in j["facts"]}, j); p.write_text(json.dumps(j, ensure_ascii=False))
    code, out = run(st.check)
    expect(bool(code), f"check fails on: {what} ({[l for l in out.splitlines() if l][-1][:120]})")
p.write_text(good)
print("\nALL GOOD" if not fails else f"\n{len(fails)} WRONG: {fails}")
sys.exit(1 if fails else 0)
