"""Runs or.py from fetch to check on made-up data in the real shape. Oklahoma's public files stand in for Oregon's: moved to Oregon's place on the
map and given Oregon's ZIP codes and system numbers. A made-up map server answers the questions, and refuses any field that holds people's details.

  python -I pipeline-coast/test_or.py <the app's public/data/OK folder> <an empty folder>
"""
import io, json, random, re, sys, contextlib, urllib.parse
from pathlib import Path
src, work = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(Path(__file__).resolve().parent))
import more as m, akaz_tools as t  # noqa: E402
rnd = random.Random(7)
site = work / "site-data" / "OR" / "site"
site.mkdir(parents=True)
t.HERE = work
DY, DX = 8.6, -21.5
J = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in src.glob("*.json")}

# --- Oklahoma as Oregon
zs = sorted(J["zcta.json"]["rows"], key=lambda r: r["lon"])
coast = "97138 97110 97102 97130 97141 97136 97107 97135 97112 97149 97367 97341 97388 97391 97394 97365 97376 97498 97439 97453 97493 97467 97441 97449 97459 97420 97423 97411 97465 97444 97415 97146 97103 97121 97145".split()
kits = open(Path(__file__).resolve().parent / "or-free-radon-kits.txt").read().split("\n", 1)[1].split()
rest = [z for z in dict.fromkeys(["97838", "97818", "97844", "97701", *kits, *[str(97001 + i) for i in range(990)]]) if z not in coast and z != "97201"][:len(zs) - 36] + ["97201"]
new = dict(zip([r["zcta"] for r in zs[:35]], coast)) | dict(zip([r["zcta"] for r in sorted(zs[35:], key=lambda r: (-r["lat"], r["lon"]))], rest))
for r in zs:
    r["zcta"], r["lat"], r["lon"] = new[r["zcta"]], round(r["lat"] + DY, 4), round(r["lon"] + DX, 4)
at = {r["zcta"]: r for r in zs}
for r in J["towns.json"]["rows"]:
    r["lat"], r["lon"] = r["lat"] + DY, r["lon"] + DX
s = J["zcta-shapes.json"]
s["transform"]["translate"] = [s["transform"]["translate"][0] + DX, s["transform"]["translate"][1] + DY]
for g in s["objects"]["zcta"]["geometries"]:
    g["properties"]["zcta"] = new[g["properties"]["zcta"]]
ids = {r["pwsid"]: f"OR41{i + 1:05}" for i, r in enumerate(J["water-systems.json"]["rows"])}
for r in J["water-systems.json"]["rows"]:
    r["pwsid"] = ids[r["pwsid"]]
home = {}
for r in J["zcta-water.json"]["rows"]:
    r["zcta"] = new[r["zcta"]]
    for x in r["systems"]:
        x["pwsid"] = ids.get(x["pwsid"], x["pwsid"])
        home.setdefault(x["pwsid"], []).append((x.get("share") or 0, r["zcta"]))
for n in ("zcta.json", "towns.json", "zcta-shapes.json", "water-systems.json", "zcta-water.json"):
    (site / n).write_text(json.dumps(J[n]), encoding="utf-8")
names = {r["pwsid"]: r["name"] for r in J["water-systems.json"]["rows"]}
lost = sorted(home)[:12]
# twelve systems with no place in the shared build
zw = json.loads((site / "zcta-water.json").read_text())
for r in zw["rows"]:
    r["systems"] = [x for x in r["systems"] if x["pwsid"] not in lost]
(site / "zcta-water.json").write_text(json.dumps(zw))
(site.parent / "unplaced.csv").write_text("pwsid,name,people,county_served\n" + "".join(f"{k},{names[k]},{0 if i == 3 else 100 + i},{at[max(home[k])[1]]['county_name']}\n" for i, k in enumerate(lost)), encoding="utf-8")
table = work / "OR.csv"
table.write_text("pwsid,kind,census_id,name,zips,serves_en,serves_es,basis\n", encoding="utf-8")

# --- the made-up map servers
spot = lambda z, w=0.01: (round(at[z]["lat"] + rnd.uniform(-w, w), 5), round(at[z]["lon"] + rnd.uniform(-w, w), 5))
some = lambda n, w=0.02: [spot(rnd.choice(zs)["zcta"], w) for _ in range(n)]
box = lambda a, b, c, d: [[[c, a], [c, b], [d, b], [d, a], [c, a]]]
lines = [p for v in t.rings(type("S", (), {"load": staticmethod(lambda n: s)})).values() for poly in v for g in poly for p in g]
edge = lambda n, w=0.006: [(round(y + rnd.gauss(0, w), 5), round(x + rnd.gauss(0, w), 5)) for x, y in rnd.sample(lines, n)]       # places along the outlines: inside, just outside, on the line
def odd_box(la, lo, h, w):
    """A box as real layers send it: with a hole that touches its edge, a hole sent twice, a flat ring and a ring that crosses itself beside it."""
    b = box(la - h, la + h, lo - w, lo + w)[0]
    hole = [[lo - w, la], [lo - w, la + h / 9], [lo - w * .8, la + h / 9], [lo - w * .8, la], [lo - w, la]]
    eight = [[lo + w * 1.1, la], [lo + w * 1.2, la + h / 5], [lo + w * 1.2, la], [lo + w * 1.1, la + h / 5], [lo + w * 1.1, la]]
    return [b, hole, hole, [[lo, la], [lo + w / 9, la], [lo + w / 5, la], [lo, la]], eight]
systems = []
for i, (k, v) in enumerate(sorted(home.items())):
    la, lo = spot(max(v)[1], 0.002)
    systems.append({"PWS": k[4:], "PWSName": names.get(k, "CAMP " + k).upper(), "CountyServed": at[max(v)[1]]["county_name"].upper(), "SystemType": "C", "PopulationServed": 50, "pwslat": la, "pwslong": lo, "dataonline": "x"})
la, lo = spot("97701")
systems += [{"PWS": "90001", "PWSName": "PINE MEADOW CAMPGROUND", "CountyServed": "DESCHUTES", "SystemType": "Transient Non-community", "PopulationServed": 25, "pwslat": la, "pwslong": lo, "dataonline": "x"},
            {"PWS": "90002", "PWSName": "TIDEWATER GRANGE DIST IMP CO", "CountyServed": "DESCHUTES", "SystemType": "Oregon Very Small", "PopulationServed": 25, "pwslat": la, "pwslong": lo, "dataonline": "x"}]
while len(systems) < 3000:
    la, lo = some(1)[0]
    systems.append({"PWS": str(20000 + len(systems)), "PWSName": "X", "CountyServed": "Y", "SystemType": "Transient Non-community", "PopulationServed": 30, "pwslat": la, "pwslong": lo, "dataonline": "x"})
sysk = [k for k in sorted(home) if k not in lost]
day = 1767268800000
notices = [(sysk[0][4:], "Boil Water", "E. coli detected in the distribution system"), (sysk[1][4:], "Do Not Drink Water", "Nitrate exceeds MCL"), (sysk[2][4:], "Do Not Drink Water", "Arsenic MCL"), (sysk[3][4:], "Boil Water", "Loss of pressure"),
           (sysk[3][4:], "Do Not Drink Water", "Lead"), (lost[0][4:], "Boil Water", "Coliform"), ("90001", "Boil Water", "Something new"), (sysk[5][4:], "Do Not Drink Water", None), (sysk[6][4:], "Boil Water", "Nitrate"), ("90002", "Boil Water", "Treatment Failure, Filtration")]
def pt(rows):
    return [({k: v for k, v in r.items() if k not in ("y", "x")}, {"y": r["y"], "x": r["x"]}) for r in rows]
def poly(rows):
    return [(a, {"rings": g}) for a, g in rows]
def attrs(rows):
    return [(r, None) for r in rows]
low = lambda zz: (min(at[z]["lat"] for z in zz), max(at[z]["lat"] for z in zz), min(at[z]["lon"] for z in zz), max(at[z]["lon"] for z in zz))
risk = lambda i: ("Not Assigned/Insufficient Data", i % 5) if i % 4 == 0 else ((lambda w, n: f"*{w}*" if n < 20 else w)(("Low", "Moderate", "High")[i % 3], 5 + i % 60), 5 + i % 60)
river = [z for z in ("97217", "97230", "97231") if z in at]      # Portland: only the river's water is in the zone
LAYERS = {
    "pws_active/FeatureServer/0": ("ObjectId", attrs(systems)),
    "advisories/FeatureServer/0": ("ObjectId", attrs([{"PWS_Number": a, "Advisory_Type": b, "Advisory_Reason": c, "Begin_Date": day, "Area_Affected": "System-wide", "Admin_Name": "SECRET"} for a, b, c in notices])),
    "Indoor_Radon_Risk_WFL1/FeatureServer/1": ("OBJECTID", attrs([{"ZIP_CODE": r["zcta"], "Join_Count": risk(i)[1], "USER_MaxOfTestResult": 1, "USER_AvgOfTestResult": 1, "USER_MaxOfGTE4": 0, "PercGTE4": 0, "Overall_risk_cat": risk(i)[0]} for i, r in enumerate(zs[:-20])])),
    "Groundwater_Management_Areas/FeatureServer/0": ("OBJECTID", poly([({"NAME": "Lower Umatilla Groundwater Management Area"}, sum((box(at[z]["lat"] - .05, at[z]["lat"] + .05, at[z]["lon"] - .05, at[z]["lon"] + .05) for z in ("97838", "97818", "97844")), []))])),
    "CAO_Facility_Map_Data_August_2026/FeatureServer/0": ("ObjectId", attrs([{"CAO_Permit_Status": rnd.choice(["Not Started"] * 8 + ["In Progress", "Complete"]), "Lat": str(a), "Long": str(b)} for a, b in some(420)] + [{"CAO_Permit_Status": "Not Started", "Lat": None, "Long": ""}])),
    "Dry_well_complaints_public_v2c/MapServer/0": ("OBJECTID", pt([{"date_dry_or_slow": day - rnd.randrange(8) * 31536000000, "problem_type": rnd.choice(["dry", "producing_less"]), "record_status": rnd.choice(["active", "resolved", "not_tracking"]), "well_status": "active", "first_name": "SECRET", "y": a, "x": b} for a, b in some(1100) + edge(400)])),
    "MILO/MapServer/1": ("OBJECTID", attrs([{"Type": "metal", "CommoditiesProduced": "Gold", "YearProductionStarted": None, "Latitude": a, "Longitude": b, "Owner": "SECRET"} for a, b in some(1200) + edge(1000) + [(41.0, -130.0)] * 18] )),
    "SLIDO_Inventory/MapServer/1": ("OBJECTID", pt([{"UNIQUE_ID": i, "YEAR": (None, 0, 1928, 1996, 2024)[i % 5], "y": a, "x": b} for i, (a, b) in enumerate(some(9000) + edge(6000))])),
    "OTGC1/MapServer/12": ("OBJECTID", poly([({"Tsunami_Region": w}, odd_box(at[z]["lat"], at[z]["lon"], .01, .01)) for z in coast for w in ("Distant Tsunami Evacuation Zone", "Local Tsunami Evacuation Zone")] + [({"Tsunami_Region": "Distant Tsunami Evacuation Zone"}, odd_box(at[z]["lat"], at[z]["lon"], .02, .02)) for z in river] + [({"Tsunami_Region": "Local Tsunami Evacuation Zone"}, [[[-120, 44], [-119, 44], [-118, 44], [-120, 44]]])] + [({"Tsunami_Region": "Outside Hazard Area"}, box(*low(["97701", "97701"])[:2], -125, -115))])),
}
asked = {}
def fake(url, tries=4):
    if url.endswith(".pdf"):
        return b"%PDF-1.4 not a real one"
    p = urllib.parse.urlparse(url)
    q = {k: v[0] for k, v in urllib.parse.parse_qs(p.query).items()}
    key = next(k for k in LAYERS if p.path.endswith(k + "/query"))
    oid, rows = LAYERS[key]
    if q.get("returnCountOnly"):
        return json.dumps({"count": len(rows)}).encode()
    want = q["outFields"].split(",")
    asked.setdefault(key, set()).update(want)
    if "*" in want or any(re.search(r"name$|phone|mail|owner|address|admin|regul|editor", w, re.I) and w not in ("PWSName", "NAME") for w in want):
        raise SystemExit(f"TEST FAILS: {key} was asked for {want}")
    if missing := [w for w in want if w != oid and w not in rows[0][0]]:
        return json.dumps({"error": f"no field {missing}"}).encode()
    a = int(q.get("resultOffset", 0))
    out = []
    for i, (r, g) in list(enumerate(rows))[a:a + int(q["resultRecordCount"])]:
        f = {"attributes": {oid: i + 1, **{w: r[w] for w in want if w != oid}}}
        if q.get("returnGeometry") == "true":
            f["geometry"] = g
        out.append(f)
    return json.dumps({"features": out}).encode()
t.get = fake
m.get = fake
import importlib  # noqa: E402
st = importlib.import_module("or")
st.OR.raw, st.OR.site, st.OR.out = work / "raw", site, work / "local"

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

c, out = run(st.fetch); print(out); expect(not c, f"fetch ends well ({c})")
c, out = run(st.places, table); print(out); expect(not c, f"places ends well ({c})")
import csv  # noqa: E402
rows = list(csv.DictReader(table.open()))
expect(len(rows) == 11 and {r["pwsid"] for r in rows} == set(lost) - {lost[3]}, f"11 of 12 systems placed, the one that serves nobody left out ({len(rows)})")
expect(all(r["zips"] in {z for _, z in home[r["pwsid"]]} for r in rows), "each in a ZIP code area its map really reaches")
c, out = run(st.places, table); expect(len(list(csv.DictReader(table.open()))) == 11, "a second run adds nothing twice")
c, out = run(st.build); (work / 'lines.txt').write_text(out); expect(not c, f"build ends well ({c})")
c, out = run(st.check); print(out); expect(c == 0, f"check passes ({c})")
f = {x["key"]: x for x in json.loads((work / "local" / "local-facts.json").read_text())["facts"]}
g = lambda n: f[f"boil_OR41{notices[n][0]}"]
expect("full rolling boil" in g(0)["en"]["note"], "germs: boil")
expect("boiling makes nitrate stronger" in g(1)["en"]["note"] and "borbotones" not in g(1)["es"]["note"], "nitrate: don't boil, in both languages")
expect("boiling makes arsenic stronger" in g(2)["en"]["note"], "arsenic: don't boil")
expect("not to drink" in g(3)["en"]["one"] and "rolling" not in g(3)["en"]["note"], "a system with both kinds gets the stricter one")
expect("which has a water system of its own" in g(6)["en"]["one"] and set(g(6)["zips"]) == {"97701"}, "a campground is named as a place of its own, in its own ZIP code area")
expect("Tidewater Grange District Improvement Company, a very small water system" in g(9)["en"]["one"] and "at that place" not in g(9)["en"]["note"] and "ese sistema" in g(9)["es"]["note"], "a small system that serves homes isn't called a place, and its name is written out")
expect(river and not set(river) & set(f["tsunami"]["zips"]) and set(f["tsunami"]["zips"]) >= {"97138", "97110"}, f"no tsunami line where only the river's water is in the zone ({river})")
expect("even boiled" in g(7)["en"]["note"], "no reason given: don't drink it, boiled or not")
expect("rolling" not in g(8)["en"]["note"] and "bottled" in g(8)["en"]["note"], "a boil notice for nitrate: bottled water, not boiling")
for k in ("low", "moderate", "high"):
    a, b = f[f"radon_{k}_few"], f[f"radon_{k}"]
    expect(max(a["zips"].values()) <= 19 and min(b["zips"].values()) >= 20 and "asterisks" in a["en"]["note"] and "asteriscos" in a["es"]["note"] and "asterisks" not in b["en"]["note"], f"radon {k}: a rating the state marks with asterisks says it rests on few tests, the others don't")
expect("SECRET" not in (work / "local" / "local-facts.json").read_text(), "nobody's details written out")
expect(not any("SECRET" in p.read_text(errors="replace") for p in (work / "raw").rglob("*.json")), "nor saved on disk")
expect("Statewide, 6,000 of the 15,000 on the list have no year, and the others date from 1928 to 2024." in f["landslides"]["en"]["note"] and "6,000 de los 15,000 de la lista no tienen año, y los demás son de 1928 a 2024." in f["landslides"]["es"]["note"], "landslides: the years come from the list, and it says how many have none")

# --- blanks: real layers leave a field empty here and there. In every field of every layer three rows get one, each of another kind. Nothing may stop, and no line may be made from a blank
def blanked(layers, skip=()):
    """Puts the blanks in, and gives a function that takes them out."""
    was = []
    for key, rows in layers.items():
        rows = [r for r in rows if r]
        for i, f in enumerate(k for k in rows[0] if rows[0][k] != "SECRET" and (key, k) not in skip):
            for n, v in enumerate((None, "", "  ")):
                r = rows[(17 + 31 * i + 7 * n) % len(rows)]
                if len(rows) > 60 and not (isinstance(r[f], (int, float)) and v is not None):       # a number is null when it is missing, never text
                    was.append((r, f, r[f])); r[f] = v
    def undo():
        for r, f, v in reversed(was):
            r[f] = v
    return len(was), undo
import shutil  # noqa: E402
n, undo = blanked({k: [x for x, _ in v[1]] for k, v in LAYERS.items()}, skip={("pws_active/FeatureServer/0", "PWS"), ("OTGC1/MapServer/12", "Tsunami_Region")})      # a system with no number stops the run: nothing could be tied to it
zones_ = LAYERS["OTGC1/MapServer/12"][1]; zones_ += [({"Tsunami_Region": v}, {"rings": odd_box(at["97701"]["lat"], at["97701"]["lon"], .05, .05)}) for v in (None, "", " ")]      # a zone with no name, over Bend: no line there
camp = next(x for x in systems if x["PWS"] == "90001"); camp["SystemType"], kind = None, camp["SystemType"]; very = next(x for x in systems if x["PWS"] == "90002"); very["PWSName"], called = None, very["PWSName"]
shutil.rmtree(work / "raw"); c, o = run(st.fetch); c1, o1 = run(st.build); c2, o2 = run(st.check) if not c1 else (1, "")
g90 = {x["key"]: x for x in json.loads((work / "local" / "local-facts.json").read_text())["facts"]}["boil_OR4190001"]["en"]
expect(not c and not c1 and not c2, f"{n} blanks, in every field of every layer: fetch, build and check end well ({str(c)[:300]}, {str(c1)[:600]}, {[x for x in o2.splitlines() if x][-4:] if c2 else 0})")
expect("Pine Meadow Campground" in g90["one"] and "system of its own" not in g90["one"] and "very small" not in g90["one"], "a system with no kind: its name, and nothing on what it is")
g91 = {x["key"]: x for x in json.loads((work / "local" / "local-facts.json").read_text())["facts"]}["boil_OR4190002"]
expect("for system 4190002, a very small" in g91["en"]["one"] and "para el sistema 4190002, un sistema de agua muy pequeño" in g91["es"]["one"], "a system with no name goes by its number")
undo(); del zones_[-3:]; camp["SystemType"] = kind; very["PWSName"] = called; shutil.rmtree(work / "raw"); run(st.fetch); run(st.build)

# --- things that must stop it
def broken(what, change, undo, step=st.build, clear=True):
    change()
    if clear:
        import shutil
        shutil.rmtree(work / "raw")
        code, _ = run(st.fetch)
        if not code:
            code, _ = run(step)
    else:
        code, _ = run(step)
    undo()
    expect(bool(code), f"stops: {what} ({str(code)[:110]!r})")
L = LAYERS
r0 = L["advisories/FeatureServer/0"][1][0][0]
broken("a new kind of notice", lambda: r0.update(Advisory_Type="Shelter"), lambda: r0.update(Advisory_Type="Boil Water"))
r1 = L["Indoor_Radon_Risk_WFL1/FeatureServer/1"][1][1][0]; keep = r1["Overall_risk_cat"]
broken("a new radon word in asterisks", lambda: r1.update(Overall_risk_cat="*Extreme*"), lambda: r1.update(Overall_risk_cat=keep))
ra = [r for r, _ in L["Indoor_Radon_Risk_WFL1/FeatureServer/1"][1]]; was = [r["Overall_risk_cat"] for r in ra]
broken("asterisks that don't go with few tests", lambda: [r.update(Overall_risk_cat="*Low*") for r in ra], lambda: [r.update(Overall_risk_cat=w) for r, w in zip(ra, was)])
broken("a new radon word", lambda: r1.update(Overall_risk_cat="Extreme"), lambda: r1.update(Overall_risk_cat=keep))
r2 = L["Dry_well_complaints_public_v2c/MapServer/0"][1][0][0]; k2 = r2["record_status"]
broken("a new record status", lambda: r2.update(record_status="hoax"), lambda: r2.update(record_status=k2))
r3 = L["CAO_Facility_Map_Data_August_2026/FeatureServer/0"][1][0][0]; k3 = r3["CAO_Permit_Status"]
broken("a new review step", lambda: r3.update(CAO_Permit_Status="Paused"), lambda: r3.update(CAO_Permit_Status=k3))
o, sl = L["SLIDO_Inventory/MapServer/1"]
broken("a download that is far too short", lambda: L.update({"SLIDO_Inventory/MapServer/1": (o, sl[:4000])}), lambda: L.update({"SLIDO_Inventory/MapServer/1": (o, sl)}))
o2, ts = L["OTGC1/MapServer/12"]
broken("a tsunami zone with a new name", lambda: L.update({"OTGC1/MapServer/12": (o2, [({"Tsunami_Region": "XXL"}, ts[0][1]), *ts])}), lambda: L.update({"OTGC1/MapServer/12": (o2, ts)}))
ps = L["pws_active/FeatureServer/0"][1]; old = [(r["pwslat"], r["pwslong"]) for r, _ in ps]
def move():
    for r, _ in ps:
        r["pwslat"] += 0.6
def back():
    for (r, _), (a, b) in zip(ps, old):
        r["pwslat"], r["pwslong"] = a, b
broken("state points that don't agree with the maps", move, back, step=lambda: st.places(table))
import shutil  # noqa: E402
why = lambda s: next((e for w, e, _ in st.REASONS if st.re.search(r"\b" + st.re.escape(w), s.lower())), None)
expect(all(why(a) in st.STRONGER | st.VAPOR for a in ("TTHM over the limit", "HAA5", "Trihalomethanes", "Uranium", "Microcystin found", "Unconfirmed nitrate", "Chloroform")) and why("Unconfirmed E. coli").startswith("possible E. coli") and why("Low chlorine residual") == "a problem with the chlorine" and why("Vinyl chloride") is None, "what boiling can't fix is never told to boil")
expect([st.full_name(x) for x in ("UPPER LANE CO", "TIDEWATER GRANGE DIST IMP CO", "USFS LOST LAKE CG")] == ["Upper Lane County", "Tidewater Grange District Improvement Company", "USFS Lost Lake Campground"], "names written out")
shutil.rmtree(work / "raw"); run(st.fetch); run(st.build)
p = work / "local" / "local-facts.json"
good = p.read_text()
def edit(fn):
    j = json.loads(good); fn({x["key"]: x for x in j["facts"]}, j); p.write_text(json.dumps(j, ensure_ascii=False))
for what, fn in (("one landslide count changed", lambda k, j: k["landslides"]["zips"].update({max(k["landslides"]["zips"], key=k["landslides"]["zips"].get): 5000})),
                 ("a notice in another ZIP code", lambda k, j: g_(j).update(zips={"97701": 1})), ("ten radon ratings missing", lambda k, j: [k["radon_low"]["zips"].pop(z) for z in list(k["radon_low"]["zips"])[:10]]), ("half the free kits gone", lambda k, j: k["radon_kit"].update(zips=dict(list(k["radon_kit"]["zips"].items())[::2]))), ("no tsunami line in Newport", lambda k, j: k["tsunami"]["zips"].pop("97365")),
                 ("a notice missing", lambda k, j: j["facts"].remove(g_(j))), ("a radon count changed", lambda k, j: k["radon_low"]["zips"].update({next(iter(k["radon_low"]["zips"])): 999})),
                 ("a marked radon rating shown as a full one", lambda k, j: k["radon_low"]["zips"].update({(z := next(iter(k["radon_low_few"]["zips"]))): k["radon_low_few"]["zips"].pop(z)})), ("a stranger's phone number", lambda k, j: k["dry_wells"]["en"].update(note="Call 503-555-0101.")), ("a home's place written out", lambda k, j: k["dry_wells"].update(lat=44.1)),
                 ("the nitrate area gone from Hermiston", lambda k, j: [x["zips"].pop("97838", None) for x in j["facts"] if x["key"].startswith("nitrate_area")])):
    g_ = lambda j: next(x for x in j["facts"] if x["key"].startswith("boil_"))
    edit(fn)
    code, out = run(st.check)
    expect(bool(code), f"check fails on: {what} ({[l for l in out.splitlines() if l][-1][:120]})")
p.write_text(good)
print("\nALL GOOD" if not fails else f"\n{len(fails)} WRONG: {fails}")
sys.exit(1 if fails else 0)
