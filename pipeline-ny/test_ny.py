"""Runs ny.py from fetch to names on made-up data in the real shape. Oklahoma's public files stand in for New York's: moved to New York's place on
the map and given New York ZIP codes and system numbers. A made-up open data server answers, and refuses any column that holds people's details.

  python -I pipeline-ny/test_ny.py <the app's public/data/OK folder> <an empty folder>
"""
import contextlib, io, json, random, re, shutil, sys, urllib.parse
from pathlib import Path
src, work = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(Path(__file__).resolve().parent))
import more as m, akaz_tools as t  # noqa: E402
import ny  # noqa: E402
rnd = random.Random(7)
site = work / "site-data" / "NY" / "site"
site.mkdir(parents=True)
t.HERE = work
DY, DX = 7.2, 22.5
J = {n: json.loads((src / n).read_text(encoding="utf-8")) for n in ("zcta.json", "zcta-shapes.json", "water-systems.json", "neighbors.json", "towns.json", "zcta-water.json")}

# --- Oklahoma as New York
zs = J["zcta.json"]["rows"]
city = [str(z) for z in (*range(10001, 10041), *range(10301, 10315), *range(10451, 10476), *range(11201, 11240))]
new = dict(zip([r["zcta"] for r in zs], [*city, *[str(12000 + i) for i in range(len(zs))]]))
for r in zs:
    r["zcta"], r["lat"], r["lon"] = new[r["zcta"]], round(r["lat"] + DY, 4), round(r["lon"] + DX, 4)
s = J["zcta-shapes.json"]
s["transform"]["translate"] = [s["transform"]["translate"][0] + DX, s["transform"]["translate"][1] + DY]
for g in s["objects"]["zcta"]["geometries"]:
    g["properties"]["zcta"] = new[g["properties"]["zcta"]]
for n in ("zcta.json", "zcta-shapes.json"):
    (site / n).write_text(json.dumps(J[n]), encoding="utf-8")
codes = [r["zcta"] for r in zs]
at = {r["zcta"]: r for r in zs}
up = [z for z in codes if z >= "12000"]

# systems with no place, and the towns they are named after
special = [z for z in dict.fromkeys(v[2] for v in ny.VILLAGES) if z not in at] + ["14748"]
old = up[-len(special):]                         # the last areas take the real ZIP codes
swap = dict(zip(old, special))
for r in zs:
    r["zcta"] = swap.get(r["zcta"], r["zcta"])
for g in s["objects"]["zcta"]["geometries"]:
    g["properties"]["zcta"] = swap.get(g["properties"]["zcta"], g["properties"]["zcta"])
at = {r["zcta"]: r for r in zs}
codes, up = list(at), [z for z in at if z >= "12000"]
towns = [{"name": n, "kind": "town", "lat": at[z]["lat"], "lon": at[z]["lon"]} for _, n, z in ny.VILLAGES]
towns[1]["lat"] += 1.5                           # Victor's point is somewhere else: must be left out
towns = [x for x in towns if x["name"] != "Dryden"]      # and Dryden isn't in the list
rows = [{**J["water-systems.json"]["rows"][0], "pwsid": k, "name": ("VILLAGE OF " + n).upper()} for k, n, _ in ny.VILLAGES] + [{**J["water-systems.json"]["rows"][0], "pwsid": "020000016", "name": "SULLIVAN HOLLOW"}]
rows[3]["name"] = "SOMETHING ELSE"
tie = J["zcta-water.json"]["rows"]
for r in tie:
    r["zcta"] = swap.get(new.get(r["zcta"]), new.get(r["zcta"]))
tie[1]["systems"].append({"pwsid": "020000016", "share": None, "match": "community", "places": [], "chapters": []})     # tied to nothing yet, as in New Mexico
tie[0]["systems"].append({"pwsid": ny.VILLAGES[4][0], "share": .5, "match": "overlap"})     # this one has a place by now
# one area gets an outline that crosses itself, like a bow tie, in the middle of its old place; real maps have a few
import math  # noqa: E402
BOW = up[40]
sc, tr = s["transform"]["scale"], s["transform"]["translate"]
q = lambda la, lo: (round((lo - tr[0]) / sc[0]), round((la - tr[1]) / sc[1]))
la0, lo0 = at[BOW]["lat"], at[BOW]["lon"]
line = [q(la0 - .03, lo0 - .04), q(la0 + .03, lo0 + .04), q(la0 - .03, lo0 + .04), q(la0 + .03, lo0 - .04), q(la0 - .03, lo0 - .04)]
s["arcs"].append([list(line[0]), *[[b[0] - a[0], b[1] - a[1]] for a, b in zip(line, line[1:])]])
next(g for g in s["objects"]["zcta"]["geometries"] if g["properties"]["zcta"] == BOW).update(type="Polygon", arcs=[[len(s["arcs"]) - 1]])
for n, o in (("zcta.json", J["zcta.json"]), ("zcta-shapes.json", s), ("towns.json", {"meta": {}, "rows": towns}), ("water-systems.json", {"meta": {}, "rows": rows}), ("zcta-water.json", J["zcta-water.json"])):
    (site / n).write_text(json.dumps(o), encoding="utf-8")

# --- the made-up server. Every table has a column of people's details that must never be asked for
def some(n):
    out = []
    for _ in range(n):
        z = at[rnd.choice(codes)]
        out.append((str(round(z["lat"] + rnd.uniform(-.03, .03), 6)), str(round(z["lon"] + rnd.uniform(-.03, .03), 6))))
    return out
SITES = []
for i, (a, b) in enumerate(some(6100)):
    k = rnd.choices(["02", "A", "P", "C", "N", "04", "05", "03", "PR", None], [450, 700, 600, 2900, 1000, 300, 10, 100, 20, 10])[0]
    row = {"program_number": f"{130001 + i}", "program_type": "HW", "siteclass": k, "latitude": a, "longitude": b, "owner_name": "SECRET"}
    SITES += [row] * rnd.randint(1, 4)          # a row for each owner and chemical
SITES.append({**SITES[0], "siteclass": "C"}); SITES.append({**SITES[0], "siteclass": "02"})      # one site with two classes: the worst counts
SITES.append({**SITES[5], "program_number": "999999", "latitude": None, "longitude": None})
WELLS = [{"api_well_number": f"31{i:08}0000", "well_status": rnd.choice(["UL", "UM", "UN"]), "surface_latitude": a, "surface_longitude": b, "well_name": "SECRET"} for i, (a, b) in enumerate(some(7900))]
# land in no ZIP code area, like a park or the water: 60 wells just outside one area count for it, as in Oregon's desert
R = m.rings(ny.NY) if setattr(ny.NY, "site", site) is None else None
def rim():
    for z in up:
        for p in R[z]:
            for x, y in p[0][::7]:
                for dy, dx in ((.004, 0), (-.004, 0), (0, .005), (0, -.005)):
                    a, b = y + dy, x + dx
                    d = m.edge_miles(R[z], a, b)
                    if .15 < d < .4 and not any(m.edge_miles(R[c], a, b) <= d for c in at if c != z and abs(at[c]["lat"] - a) < .7 and abs(at[c]["lon"] - b) < .9):
                        return z, a, b
RIM, ra, rb = rim()
def extra(n, a, b, j):
    return [{"api_well_number": f"32{n + i:08}0000", "well_status": "UL", "surface_latitude": f"{a + i * 1e-7:.7f}", "surface_longitude": f"{b:.7f}", "well_name": "SECRET"} for i in range(j)]
WELLS = WELLS[:-160] + extra(0, ra, rb, 60) + extra(100, la0, lo0 - .03, 50) + extra(200, la0, lo0 + .03, 50)       # and 50 in each half of the bow tie
WELLS += [{**w, "api_well_number": "33" + w["api_well_number"][2:], "surface_latitude": None, "surface_longitude": None} for w in WELLS[:5]]
WELLS += [{**w, "api_well_number": w["api_well_number"][:10] + "0100"} for w in WELLS[:60]]      # side bores
WELLS += [{"api_well_number": f"31{i:08}0000", "well_status": w, "surface_latitude": "42", "surface_longitude": "-76", "well_name": "SECRET"} for i, w in enumerate(("AC", "PA", "NR", "Confidential"), 90000)]
LEAD = [{"zip": z, "county": "X", "year": "2023", "tests": "500", "less_than_5_mcg_dl": "1"} for z in up]
for i, z in enumerate((up * 4)[:1727]):
    if i >= len(up):
        z = str(14900 + i)                       # ZIP codes with no area of their own
    n = rnd.randint(0, 600)
    LEAD.append({"zip": z, "county": "X", "year": "2024", "tests": str(n), **({} if i % 5 == 0 else {"less_than_5_mcg_dl": str(n - min(n, rnd.randint(0, 40)))})})
HEAT = [{"zcta20": z, "hvi": str(1 + i % 5)} for i, z in enumerate([*city, *[str(11300 + i) for i in range(184 - len(city))]])]
TABLES = {"c6ci-rzpg": SITES, "szye-wmt3": WELLS, "d54z-enu8": LEAD, "4mhf-duep": HEAT}
SECRET = re.compile(r"owner|name|address|operator|phone|city|street", re.I)
def fake(url, tries=4):
    p = urllib.parse.urlparse(url)
    q = {k: v[0] for k, v in urllib.parse.parse_qs(p.query).items()}
    rows = TABLES[p.path.split("/")[-1].split(".")[0]]
    if "$select" not in q:
        assert p.path.endswith("4mhf-duep.json"), "a table was asked for without naming its columns"
        return json.dumps(rows[:int(q["$limit"])]).encode()
    want = q["$select"].split(",")
    if bad := [w for w in want if SECRET.search(w) or w == "*"]:
        raise SystemExit(f"TEST FAILS: asked for {bad}")
    if unknown := [w for w in want if not any(w in r for r in rows)]:
        return json.dumps({"error": True, "message": f"No such column: {unknown}"}).encode()
    if w := q.get("$where"):
        if a := re.fullmatch(r"(\w+) in\((.+)\)", w):
            rows = [r for r in rows if r.get(a[1]) in a[2].replace("'", "").split(",")]
        else:
            k, v = re.fullmatch(r"(\w+)='(.+)'", w).groups()
            rows = [r for r in rows if r.get(k) == v]
    rows = [{k: r[k] for k in want if r.get(k) is not None} for r in rows]      # this server leaves empty cells out
    if "$group" in q:
        rows = list({json.dumps(r, sort_keys=True): r for r in rows}.values())
    rows.sort(key=lambda r: [r.get(k, "") for k in q["$order"].split(",")])
    a = int(q["$offset"])
    return json.dumps(rows[a:a + int(q["$limit"])]).encode()
t.get = m.get = fake
ny.NY.raw, ny.NY.site, ny.NY.out = work / "raw", site, work / "local"

def run(f, *a):
    b = io.StringIO()
    code = 0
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

table = work / "NY.csv"
table.write_text("pwsid,kind,census_id,name,zips,serves_en,serves_es,basis\nNY3304331,zip,,x,13152,x,x,by hand\n")
c, out = run(ny.places, table); print(out); expect(not c, f"places ends well ({c})")
import csv  # noqa: E402
got = {r["pwsid"]: r["zips"] for r in csv.DictReader(table.open(encoding="utf-8"))}
want = {k: z for k, n, z in ny.VILLAGES} | {"020000016": "14748"}
for k in ("NY3401166", "NY5416960", ny.VILLAGES[3][0], ny.VILLAGES[4][0]):
    del want[k]
expect(got == want, f"places: {len(got)} rows, the ones that don't fit left out {set(got) ^ set(want)}")
again = table.read_bytes(); run(ny.places, table); expect(table.read_bytes() == again, "a second run adds nothing twice")
c, out = run(ny.fetch); print(out); expect(not c, f"fetch ends well ({c})")
c, out = run(ny.build); print(out); expect(not c, f"build ends well ({c})")
c, out = run(ny.check); print(out); expect(c == 0, f"check passes ({c})")
p = work / "local" / "local-facts.json"
good = p.read_text()
f = {x["key"]: x for x in json.loads(good)["facts"]}
expect(set(f) == {"cleanup_threat", "cleanup_active", "cleanup_maybe", "wells_unknown", "child_lead", "heat_rank"}, f"the six lines ({sorted(f)})")
wz = f["wells_unknown"]["zips"]
expect(wz[RIM] >= 60 and wz[BOW] >= 100, f"wells just outside an area count for it ({wz[RIM]}), and both halves of an outline that crosses itself count ({wz[BOW]})")
expect(sum(wz.values()) <= 7900, "a well's side bores don't count twice")
expect(sum(f["cleanup_threat"]["zips"].values()) <= len({r["program_number"] for r in SITES if r["siteclass"] == "02"}), "a site counts once, whatever its owners and chemicals")
lead24 = {r["zip"]: r for r in LEAD if r["year"] == "2024" and r["zip"] in at}
expect(all("less_than_5_mcg_dl" in lead24[z] for z in f["child_lead"]["zips"]), "no share where the state hides a number")
small = {z for z, r in lead24.items() if "less_than_5_mcg_dl" in r and int(r["tests"]) - int(r["less_than_5_mcg_dl"]) < 10}
expect(small and not small & set(f["child_lead"]["zips"]), f"none of the {len(small)} ZIP codes with fewer than 10 children at 5 or more")
expect("2024" in f["child_lead"]["en"]["many"] and "2023" not in f["child_lead"]["en"]["many"], "the newest year")
expect(set(f["heat_rank"]["zips"]) == set(city), "heat ranking for the city's ZIP code areas only")
expect("SECRET" not in good and not any("SECRET" in q.read_text() for q in (work / "raw").rglob("*.json")), "nobody's details written out or saved")

# the map library that stops with an error on rings that touch themselves, and the one that doesn't
import shapely  # noqa: E402
real = shapely.build_area
RINGS = {"a bow tie": ([[[0, 0], [2, 2], [2, 0], [0, 2], [0, 0]]], 2), "a ring that touches its own side": ([[[0, 0], [2, 0], [2, 2], [1, 0], [0, 2], [0, 0]]], 2), "a hole": ([[[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]], [[1, 1], [1, 2], [2, 2], [2, 1], [1, 1]]], 15),
         "rings that all run the same way": ([[[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]], [[1, 1], [2, 1], [2, 2], [1, 2], [1, 1]]], 15),
         "the same ring again from another corner": ([[[0, 0], [2, 0], [2, 2], [0, 2], [0, 0]], [[2, 2], [0, 2], [0, 0], [2, 0], [2, 2]]], 4),
         "the same hole again from another corner": ([[[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]], [[1, 1], [1, 2], [2, 2], [2, 1], [1, 1]], [[2, 2], [2, 1], [1, 1], [1, 2], [2, 2]]], 15),
         "a ring that touches itself, and an island": ([[[0, 0], [2, 0], [2, 2], [1, 0], [0, 2], [0, 0]], [[5, 5], [6, 5], [6, 6], [5, 6], [5, 5]]], 3)}
def stops(*a, **k):
    raise shapely.errors.GEOSException("TopologyException: side location conflict")
for how, f_ in (("as installed", real), ("stopping with an error", stops), ("giving nothing back", lambda *a, **k: shapely.Polygon())):
    shapely.build_area = f_
    got_ = {k: round(m.from_rings(g).area, 6) for k, (g, _) in RINGS.items()}
    expect(got_ == {k: a for k, (_, a) in RINGS.items()}, f"shapes from a map server, the library {how}: {got_}")
shapely.build_area = real

# half a mile is half a mile: the map's unit, and two points 0.45 and 0.55 miles north of the northernmost area, far from any other
from pyproj import CRS  # noqa: E402
expect(all(a.unit_name == "metre" and a.unit_conversion_factor == 1 for a in CRS(ny.NY.epsg).axis_info), f"New York's map ({ny.NY.epsg}) is in meters")
TOP = max(((y, x, z) for z in R for p in R[z] for x, y in p[0]))
two = m.by_zip(ny.NY, [("in", TOP[0] + .45 / 69.1, TOP[1]), ("out", TOP[0] + .55 / 69.1, TOP[1])], ny.REACH)
expect(list(two.values()) == [["in"]] and m.edge_miles(R[[*two][0]], TOP[0] + .45 / 69.1, TOP[1]) < .5, f"0.45 miles outside an area counts for it, 0.55 doesn't ({two})")

# --- what must stop it
def broken(what, change, undo):
    change(); shutil.rmtree(work / "raw")
    code, _ = run(ny.fetch)
    if not code:
        code, _ = run(ny.build)
    undo()
    expect(bool(code), f"stops: {what} ({str(code)[:140]!r})")
for what, row, k, v in (("a class 1 cleanup site", SITES[9], "siteclass", "1"), ("a new cleanup class", SITES[9], "siteclass", "X9"), ("a new well status", WELLS[3], "well_status", "ZZ"),
                        ("a heat rank of 6", HEAT[0], "hvi", "6"), ("more children under 5 than tested", next(r for r in lead24.values() if "less_than_5_mcg_dl" in r), "less_than_5_mcg_dl", "9999")):
    old = row[k]
    broken(what, lambda: row.update({k: v}), lambda: row.update({k: old}))
broken("a download that is far too short", lambda: TABLES.update({"szye-wmt3": WELLS[:3000]}), lambda: TABLES.update({"szye-wmt3": WELLS}))
broken("a column that is gone", lambda: TABLES.update({"d54z-enu8": [{k: v for k, v in r.items() if k != "tests"} for r in LEAD]}), lambda: TABLES.update({"d54z-enu8": LEAD}))
shutil.rmtree(work / "raw"); run(ny.fetch); run(ny.build)
def edit(fn):
    j = json.loads(good); fn({x["key"]: x for x in j["facts"]}); p.write_text(json.dumps(j, ensure_ascii=False))
big = lambda x: max(x["zips"], key=x["zips"].get)
for what, fn in (("a well count changed", lambda k: k["wells_unknown"]["zips"].update({big(k["wells_unknown"]): 5000})), ("a cleanup count changed", lambda k: k["cleanup_threat"]["zips"].update({big(k["cleanup_threat"]): 500})),
                 ("a lead share changed", lambda k: k["child_lead"]["zips"].update({big(k["child_lead"]): 77})), ("a lead share for a hidden ZIP code", lambda k: k["child_lead"]["zips"].update({next(z for z, r in lead24.items() if "less_than_5_mcg_dl" not in r): 5})),
                 ("a heat rank changed", lambda k: k["heat_rank"]["zips"].update({"10001": 5 if k["heat_rank"]["zips"]["10001"] != 5 else 1})), ("a phone number that isn't ours", lambda k: k["heat_rank"]["en"].update(note="Call 212-555-0101."))):
    edit(fn)
    code, out = run(ny.check)
    expect(bool(code), f"check fails on: {what} ({[l for l in out.splitlines() if l][-1][:110]})")
p.write_text(good)
kept = ny.NY.raw_json
ny.NY.raw_json = lambda n: [{**r, "program_number": "S" + r["program_number"][:3]} for r in kept(n)] if n == "sites.json" else kept(n)
code, out = run(ny.check); ny.NY.raw_json = kept
expect(bool(code) and "site numbers: too many stand for more than one thing" in out, "check fails on: numbers that stand for more than one site")

# --- bases
fac = lambda i, n, a, b, x=5.0: {"id": i, "name": n, "lat": a, "lon": b, "year": 2025, "total_onsite_lbs": x}
def look(rows):
    (site / "facilities.json").write_text(json.dumps({"tri": rows})); return run(ny.bases)[1].splitlines()[-1]
fine = [fac("13602SRMYFHQ10T", "US ARMY FORT DRUM", 44.03, -75.75), fac("12189SDDSRBROAD", "US ARMY - WATERVLIET ARSENAL", 42.72, -73.7), fac("1", "ACME", 42, -75)]
expect(look(fine) == "LOOK: none" and "West Point" in run(ny.bases)[1].splitlines()[-2] and "Fort Drum" not in run(ny.bases)[1].splitlines()[-2], "bases where they should be, and the ones that aren't in the file are named")
expect(look([fac("13602SRMYFHQ10T", "US ARMY FORT DRUM", 43.97, -75.91 + 1)]) == "LOOK: 13602SRMYFHQ10T", "a base in the wrong town is named")
expect(look([*fine, fac("2", "NEW ARMY RANGE", 42, -75)]) == "LOOK: 2", "a new one is named")
yard = lambda a, b: look([*fine, fac("11205BRKLYBROOK", "BROOKLYN NAVY YARD COGENERATION FACILITY", a, b)])
expect(yard(40.6995, -73.975) == "LOOK: none" and yard(40.65, -73.95) == "LOOK: 11205BRKLYBROOK" and "power plant" not in run(ny.bases)[1].splitlines()[-2], "the power plant in the old Navy Yard is known, and named when its point is somewhere else")

# --- into the app, and Roosevelt Island
RI = city[3]
ws, zw = json.loads((site / "water-systems.json").read_text()), json.loads((site / "zcta-water.json").read_text())
zc = json.loads((site / "zcta.json").read_text())
keep_ = {n: (site / n).read_text() for n in ("water-systems.json", "zcta-water.json", "zcta.json")}
ws["rows"].append({**ws["rows"][0], "pwsid": "NY7003493", "name": "NEW YORK CITY SYSTEM"}); zc["rows"].append({**zc["rows"][0], "zcta": "10044"})
zw["rows"] = [r for r in zw["rows"] if r["zcta"] != "10044"]
for n_, j_ in (("water-systems.json", ws), ("zcta-water.json", zw), ("zcta.json", zc)):
    (site / n_).write_text(json.dumps(j_))
for what, first in (("no row", None), ("an empty row", {"zcta": "10044", "systems": []}), ("a row of its own", {"zcta": "10044", "systems": [{"pwsid": "NY1", "share": .5, "match": "overlap"}]})):
    (site / "zcta-water.json").write_text(json.dumps({**zw, "rows": zw["rows"] + ([first] if first else [])}))
    c, out = run(ny.app, work / "app1")
    w1 = json.loads((work / "app1/NY/zcta-water.json").read_text())["rows"]
    mine_ = [x["pwsid"] for r in w1 if r["zcta"] == "10044" for x in r["systems"]]
    expect(not c and mine_ == (["NY1"] if first and first["systems"] else ["NY7003493"]) and len(w1) == len(zw["rows"]) + 1, f"Roosevelt Island, {what}: {mine_} {c or ''}")
    expect("14418: left as it is" in out and "10044: " + ("left as it is (it has NY1)" if first and first["systems"] else "NEW YORK CITY SYSTEM put in") in out, f"served_zips.csv, {what}: it says what it did, and leaves out what isn't in the build")
for n_, t_ in keep_.items():
    (site / n_).write_text(t_)

# --- names
app = work / "app"
(app / "NY").mkdir(parents=True)
W, N = J["water-systems.json"], J["neighbors.json"]
for r in W["rows"]:
    r["violations_5y"] = []
v = lambda n, r="Miscellaneous": {"contaminant": n, "rule": r, "begin": "2022-01-01", "end": "2022-03-31"}
W["rows"][0]["violations_5y"] = [v("CHLORIDE"), v("Iron"), v("1,4-DIOXANE"), v("Perfluorooctanoic Acid"), v("PERFLUOROOCTANESULFONIC ACID (PFOS)"), v("Nitrate"), v("Perfluorobutanoic acid"), v("PFOA (a forever chemical)"), v("Odor"), v("Color"), v("Zinc")]
W["rows"][0]["older"] = {"open": [], "past": [{"contaminant": "Manganese", "n": 1}]}
N["systems"][0]["violations_5y"] = [v("Iron")]
dump = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
(app / "NY" / "water-systems.json").write_text(dump(W)); (app / "NY" / "neighbors.json").write_text(dump(N))
before = (app / "NY" / "neighbors.json").read_text()
c, out = run(ny.names, app); print(out); expect(not c, f"names ends well ({c})")
one = (app / "NY" / "water-systems.json").read_text()
got = [x["contaminant"] for x in json.loads(one)["rows"][0]["violations_5y"]]
expect(got == [ny.NAMES["chloride"], ny.NAMES["iron"], "1,4-Dioxane", ny.PFAS["PFOA"], ny.PFAS["PFOS"], "Nitrate", "Perfluorobutanoic acid", ny.PFAS["PFOA"], ny.NAMES["odor"], ny.NAMES["color"], ny.NAMES["zinc"]], f"names: {got}")
expect(json.loads(one)["rows"][0]["older"]["past"][0]["contaminant"] == ny.NAMES["manganese"], "older violations get the name too")
expect((app / "NY" / "neighbors.json").read_text() == before, "a neighbor state's iron violation keeps its name")
c, out = run(ny.names, app); expect((app / "NY" / "water-systems.json").read_text() == one, "a second run changes nothing")
print("\nALL GOOD" if not fails else f"\n{len(fails)} WRONG: {fails}")
sys.exit(1 if fails else 0)
