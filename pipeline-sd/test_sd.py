"""Runs sd.py from fetch to check on made-up data in the real shape. Oklahoma's public files stand in for South Dakota's: moved to South Dakota's place on the
map and given its ZIP codes. A made-up map server answers the questions, and refuses any field that holds people's details.

  python -I pipeline-sd/test_sd.py <the app's public/data/OK folder> <an empty folder>
"""
import io, json, random, re, shutil, sys, contextlib, urllib.parse
from pathlib import Path
src, work = Path(sys.argv[1]), Path(sys.argv[2])
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import ky_tools as m, akaz_tools as t  # noqa: E402
import sd  # noqa: E402
rnd = random.Random(11)
site = work / "site-data" / "SD" / "site"
site.mkdir(parents=True)
t.HERE = work
sd.SD.raw, sd.SD.site, sd.SD.out = work / "raw", site, work / "local"
DY, DX = 9.0, -2.0
J = {n: json.loads((src / n).read_text(encoding="utf-8")) for n in ("zcta.json", "towns.json", "zcta-shapes.json")}

# --- Oklahoma as South Dakota: the west gets 577.., the rest 570 to 576
zs = sorted(J["zcta.json"]["rows"], key=lambda r: r["lon"])
west = ["57720", "57735", "57718", "57783", "57785"] + [str(z) for z in range(57701, 57799) if z not in (57720, 57735, 57718, 57783, 57785)]
east = ["57104", "57401"] + [str(z) for z in range(57001, 57700) if z not in (57104, 57401)]
new = {r["zcta"]: z for part, names in ((zs[:len(west)], west), (reversed(zs[len(west):]), east)) for r, z in zip(part, names)}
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

quiet = {"57104", "57401"}      # no oil and no gypsum near these
far = lambda la, lo: all(t.miles(la, lo, at[z]["lat"], at[z]["lon"]) > 40 for z in quiet)
def some(n, w=0.03, pick=None):
    out = []
    while len(out) < n:
        z = rnd.choice(pick or zs)
        la, lo = round(z["lat"] + rnd.uniform(-w, w), 5), round(z["lon"] + rnd.uniform(-w, w), 5)
        if far(la, lo):
            out.append((la, lo))
    return out
box = lambda la, lo, h: [[[lo - h, la - h], [lo - h, la + h], [lo + h, la + h], [lo + h, la - h], [lo - h, la - h]]]
pt = lambda a: {"y": a[0], "x": a[1]}
spot = lambda z, a=0.0, b=0.0: {"y": round(at[z]["lat"] + a, 5), "x": round(at[z]["lon"] + b, 5)}
W = [at[z] for z in west]
STATUS = ["Plugged and Abandoned"] * 6 + ["Producing", "Producing", "Shut In", "Never drilled", "Converted-Fresh Water Supply", "Injecting", "Temporarily Abandoned", "Converted-Domestic Gas", "Converted-Water Supply-Injection", "Abandoned-Not Regulated", "Not Spudded"]
P = some(2100, .05, W) + [(at[z]["lat"], at[z]["lon"]) for z in ("57720", "57735")]
wells = [({"API_Number": f"40 {i:05d}", "Well_AdminStatus": "Producing" if i >= 2100 else rnd.choice(STATUS), "EXPORT_DATE": 1766880000000, "Well_Name": "SECRET", "Operator": "SECRET"}, pt(p)) for i, p in enumerate(P)]
wells.append(({**wells[0][0], "API_Number": "x"}, {"y": 0, "x": 0}))
homes = [({"WELL_TYPE": "DOM", "LAST_NAME": "SECRET", "OwnerAddress": "SECRET"}, pt(p)) for p in some(38000, .08)] + [({"WELL_TYPE": "DOM", "LAST_NAME": "SECRET", "OwnerAddress": "SECRET"}, None)] * 3
TY = ["Other", "ATP", "Federal", "PFAS", "Lust Trust", "Other(See Case File)", "Brownfields", "Clean Site", "Certified Ready"]
# every kind the state's closed cases had on December 28, 2026, typed in by hand from the server's own answer and not taken from sd.py
SHUT_TY = ["Aquifer", "ATP", "Brownfields", "CERCLIS", "Certified Ready", "Clean Site", "Combined", "Combined(See Case File)", "Federal", "Former Landfill", "Hazardous Waste", "Lust Trust", "Non-Aquifer", "Oil Field", "Other", "Other(See Case File)", "PFAS",
           "Source Water", "Surface Water", "Unknown(See Case File)", "Withdrawn ATP", ""]
spills = [({"id": f"{1980 + i % 40}.{i}", "site_type": rnd.choice(TY), "status": rnd.choice(["O", "O", "M", "I", "I2"]), "site_name": "SECRET", "street": "SECRET", "resp_party": "SECRET"}, pt(p)) for i, p in enumerate(some(480))]
spills += [(dict(a), g) for a, g in spills[:4]]                                       # one case sent twice
spills += [({**spills[9][0]}, spot("57718", .01)), ({**spills[10][0], "site_type": "Other"}, spot("57718"))]
closed = [({"id": f"{1980 + i % 40}.{i + 5000}", "site_type": rnd.choice(SHUT_TY + ["Clandestine Drug Lab"]), "status": rnd.choice(["C", "NFA"]), "site_name": "SECRET", "street": "SECRET", "resp_party": "SECRET"}, pt(p)) for i, p in enumerate(some(15300))]
tanks = [({"FACILITY_ID": i, "Display": "UT", "OWNER_NAME": "SECRET"}, pt(p)) for i, p in enumerate(some(910))]
dams = [({"nationalid": f"SD{i:05d}", "downstream": "H", "down_hazar": "H1" if i % 19 == 0 else "H0", "dam_name": "SECRET"}, pt(p)) for i, p in enumerate(some(93))]
pits = [({"siteno": f"{i // 2}", "condition": "X", "created_user": "SECRET"}, {"rings": box(*p, .004)}) for i, p in enumerate(q for q in some(870) for _ in range(2))] + [({"siteno": None, "condition": "X", "created_user": "SECRET"}, {"rings": box(at["57718"]["lat"], at["57718"]["lon"], .003)})] * 2
names = ["Enemy Swim Lake", "Lynn Lake", "Goose Lake", "Lake Alice", "Twin Lakes", "Twin Lakes"] + [f"Made Up Lake {i}" for i in range(26)]
fish = [({"lakename": n + (" " if i % 5 == 0 else ""), "county": "Day", "merclevel": "Elevated", "testyear": 2012 + i % 14}, pt(p)) for i, (n, p) in enumerate(zip(names, some(32)))]
CAT = ["Impaired with approved TMDL", "Impaired without approved TMDL"]
streams = [({"sourceid": f"SD-BS-R-S_{i}", "category": rnd.choice(CAT), "last_assessed_cycle": 2026}, {"paths": [[[p[1], p[0]], [p[1] + .05, p[0] + .03], [p[1] + .12, p[0] + .02]]]}) for i, p in enumerate(some(124, .05))]
lakes = [({"auid": f"SD-BS-L-L_{i}", "CATEGORY": rnd.choice(CAT), "last_assessed_cycle": 2014 + 2 * (i % 7)}, {"rings": box(*p, rnd.uniform(.002, .02))}) for i, p in enumerate(some(144, .05))]
streams[0][0]["sourceid"] = "SD-GR-R-GRAND_S_FORK_02"      # i = 0: "Meeting criteria" below. The state's table has its bad result under 03, which its map doesn't have
causes = [({"AUID": "SD-GR-R-GRAND_S_FORK_03", "Parameter": "ESCHERICHIA COLI", "PARAMETER_ATTAINMENT": "Not meeting criteria"}, None)] + \
         [({"AUID": a["sourceid"], "Parameter": "ESCHERICHIA COLI", "PARAMETER_ATTAINMENT": "Not meeting criteria" if i % 2 else "Meeting criteria"}, None) for i, (a, _) in enumerate(streams)] + \
         [({"AUID": a["auid"], "Parameter": "ESCHERICHIA COLI", "PARAMETER_ATTAINMENT": "Not meeting criteria"}, None) for a, _ in lakes[:18] for _ in range(2)] + [({"AUID": "SD-XX-R-GONE_01", "Parameter": "ESCHERICHIA COLI", "PARAMETER_ATTAINMENT": "Not meeting criteria"}, None)]
# the samples as the state sent them on December 28, 2026: a number first, then text, names with a space after them, one lake at several spots
A = [("Reid Lake", 0, "0.00", "4.370", None), ("Clear Lake ", 0, "1.078", "14.405", None), ("Lake Alvin", 0, "0.00", "0.468", None), ("Wall Lake", 0.483, "0.422", "94.450", None), ("Twin Lakes", 397.4, "2.242", None, None), ("Redfield Lake", 0, "0.541", "7.385", None),
     ("Lake Poinsett", 0, "2.836", "29.6", "2.473"), ("Lake Poinsett", 0, "1.116", "4.408", "32.460"), ("Lake Albert", 1.144, "0.373", "4.983", "199.825"), ("Lake Cochrane ", None, "0.85", None, "1.628"), ("Lake Kampeska", None, None, "0.00", "0.00")]
algae = [({"Waterbody": n, "Microcystin_1": a, "Microcystin_2": b, "Microcystin_3": c, "Microcystin_4": d, "Microcystin_5": None}, pt(p)) for (n, a, b, c, d), p in zip(A + A[2:3] * 6, some(17))]
rock = [({"NAME": "TrPs"}, {"rings": box(at[z]["lat"], at[z]["lon"], .06)}) for z in ("57718", "57783")] + [({"NAME": "TrPs"}, {"rings": box(at["57785"]["lat"], at["57785"]["lon"], .002)})] + \
       [({"NAME": "TrPs"}, {"rings": box(*p, .02)}) for p in some(62, .1, [z for z in W if t.miles(z["lat"], z["lon"], at["57785"]["lat"], at["57785"]["lon"]) > 45])]      # near Sturgis only a sliver, as may be
sd.SEEN.update({n + ".json": len(v) for n, v in dict(wells=wells, homes=homes, spills=spills, closed=closed, tanks=tanks, dams=dams, pits=pits, fish=fish, streams=streams, lakes=lakes, algae=algae, rock=rock).items()})
LAYERS = {"SDGS_Interactive_Data_Map/MapServer/9": ("OBJECTID", wells), "SDGS_Interactive_Data_Map/MapServer/22": ("OBJECTID", rock), "NR68_WellLogs_Public/MapServer/0": ("OBJECTID", homes), "NR42_SpillReports_Public/MapServer/0": ("OBJECTID", spills),
          "NR40_TankFacilities_Public/MapServer/0": ("OBJECTID", tanks), "Safety_of_Dams_Inventory_/FeatureServer/0": ("fid", dams), "NR32_Publish_2026_view/FeatureServer/3": ("objectid", pits), "MercuryAdvisoryNew_View/FeatureServer/0": ("objectid", fish),
          "Integrated_Report_Data_2026/FeatureServer/0": ("OBJECTID", streams), "Integrated_Report_Data_2026/FeatureServer/1": ("OBJECTID", lakes), "Integrated_Report_Data_2026/FeatureServer/9": ("OBJECTID", causes), "2026_Shoreline_Microcystin_Samples_View/FeatureServer/0": ("FID", algae)}
WORDS = {"Well_AdminStatus": sorted(set(STATUS)), "status": ["O", "C", "M", "I", "I2", "NFA", "T", "W"], "merclevel": ["Acceptable", "Elevated"], "category": CAT + ["All Uses Met", "Insufficient data"], "CATEGORY": CAT + ["All Uses Met", None]}
asked = {}
def fake(url, tries=4):
    p = urllib.parse.urlparse(url)
    q = {k: v[0] for k, v in urllib.parse.parse_qs(p.query).items()}
    key = next(k for k in LAYERS if re.search(re.escape(k) + r"(/query)?$", p.path))
    oid, rows = LAYERS[key]
    if key.startswith("NR42") and "NFA" in q.get("where", ""):
        rows = closed
    if not p.path.endswith("/query"):
        return json.dumps({"fields": [{"name": oid, "type": "esriFieldTypeOID"}] + [{"name": k, "type": "esriFieldTypeString"} for k in rows[0][0]]}).encode()
    if "H0" in q.get("where", ""):
        rows = [x for x in rows if x[0]["down_hazar"] == "H0"]
    if q.get("returnCountOnly"):
        return json.dumps({"count": len(rows)}).encode()
    want = q["outFields"].split(",")
    asked.setdefault(key, set()).update(want)
    if "*" in want or any(re.search(r"^(?!lakename$|NAME$)\w*name$|phone|mail|owner|address|street|party|oper|company|contact|comment|driller|user|LINK|IMAGE", w, re.I) for w in want):
        raise SystemExit(f"TEST FAILS: {key} was asked for {want}")
    if q.get("returnDistinctValues"):
        return json.dumps({"features": [{"attributes": {want[0]: w}} for w in WORDS[want[0]]]}).encode()
    if missing := [w for w in want if w != oid and w not in rows[0][0]]:
        return json.dumps({"error": f"no field {missing}"}).encode()
    if q.get("orderByFields") != oid:
        raise SystemExit(f"TEST FAILS: {key}: pages with no order")
    a, out = int(q.get("resultOffset", 0)), []
    for i, (r, g) in list(enumerate(rows, 1))[a:a + int(q["resultRecordCount"])]:
        f = {"attributes": {oid: i, **{w: r[w] for w in want if w != oid}}}
        if q.get("returnGeometry") == "true":
            if q.get("outSR") != "4326":
                raise SystemExit(f"TEST FAILS: {key} was asked for shapes in the layer's own units, not in degrees")
            if g is not None:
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

from pyproj import CRS  # noqa: E402
expect({a.unit_name for a in CRS(sd.SD.epsg).axis_info} == {"metre"}, f"the map (EPSG {sd.SD.epsg}) is in meters")
for lon in (-103.9, -96.6):      # the far west and the far east: is half a mile half a mile?
    lone = type("S", (), {"epsg": sd.SD.epsg, "load": lambda self, n: {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"zcta": "57001"}, "geometry": {"type": "Polygon", "coordinates": [[[lon, 44], [lon + .1, 44], [lon + .1, 44.1], [lon, 44.1], [lon, 44]]]}}]}})()
    got = m.by_zip(lone, [(f"{mi}", 44.1 + mi / 69.05, lon + .05) for mi in (0.05, 0.4, 0.49, 0.51, 0.7)]).get("57001", [])
    expect(sorted(got) == ["0.05", "0.4", "0.49"], f"half a mile is half a mile at {lon}: {sorted(got)}")
c, out = run(sd.fetch); print(out); expect(not c, f"fetch ends well ({c})")
c, out = run(sd.build); built = out; (work / "lines.txt").write_text(out); print(out[:9000]); expect(not c, f"build ends well ({str(c)[:1500]})")
if c:
    sys.exit(1)
c, out = run(sd.check); checked = out; print(out); expect(c == 0, f"check passes ({c})")
written = "".join(p.read_text() for p in (work / "local").iterdir())
expect("SECRET" not in written and not any("SECRET" in p.read_text(errors="replace") for p in (work / "raw").rglob("*.json")), "nobody's name or address written out, or saved on disk")
raws = "".join(p.read_text() for p in (sd.SD.day()).glob("*.json") if p.name in ("spills.json", "closed.json", "tanks.json"))
expect('"id"' not in raws and "FACILITY_ID" not in raws, "the state's case numbers aren't saved")
f = {x["key"]: x for x in json.loads((work / "local" / "local-facts.json").read_text())["facts"]}
g = {x["key"]: x for x in json.loads((work / "local" / "local-sites.json").read_text())["groups"]}
expect(set(f) == {"home_wells", "waters_impaired", "waters_germs", "spills_closed", "tanks_underground", "pits", "gypsum_rock"}, f"seven lines: {sorted(f)}")
expect(len(g["dams_high"]["sites"]) == sum(a["down_hazar"] == "H0" for a, _ in dams), "every dam but the ones marked as breached")
expect(len(g["spills_open"]["sites"]) == len({(a["id"], q["y"], q["x"]) for a, q in spills if a["site_type"] not in ("Clean Site", "Certified Ready")}), "a case sent twice counts once, two places of one case count as two, and a site with no release is left out")
expect(sum(f["spills_closed"]["zips"].values()) <= sum(a["site_type"] not in ("Clean Site", "Clandestine Drug Lab", "Certified Ready") for a, _ in closed), "drug labs are left out")
expect(sorted(x["name"] for x in g["algae_2026"]["sites"]) == ["Clear Lake (Hamlin)", "Lake Albert (Kingsbury)", "Lake Poinsett (Hamlin)", "Twin Lakes (Spink)", "Wall Lake (Minnehaha)"], "five lakes with high toxin, each once and with its county, none under 8")
expect(len(g["fish_mercury"]["sites"]) == 33 and any(x["name"] == "Lake Louise (Hand)" for x in g["fish_mercury"]["sites"]) and all(re.fullmatch(r"\S.*\S \([A-Z][a-z]+\)", x["name"]) for x in g["fish_mercury"]["sites"]), "32 lakes and Lake Louise, each with its county, no space too many")
touching = lambda ids, rows, key: {r[key] for r, _ in rows} & ids
expect(all(v <= f["waters_impaired"]["zips"][z] for z, v in f["waters_germs"]["zips"].items()), "no more waters with E. coli than waters in trouble")
expect(f["gypsum_rock"]["zips"].get("57718", 0) > 1 and "57104" not in f["gypsum_rock"]["zips"], "gypsum in Black Hawk, none in Sioux Falls")
expect("57785" not in f["gypsum_rock"]["zips"] and "Sturgis" in checked and "since it is under 1" in checked, "under 1 percent of Sturgis's ZIP code area: no line, and the check passes")
expect("not found: ['SD-XX-R-GONE_01']" in built, "the stretch of the Grand River with two numbers is found, a number nobody knows is not")
kinds = {r["site_type"] for r in sd.SD.raw_json("closed.json")}
expect({"Combined", "Hazardous Waste", "Unknown(See Case File)"} <= kinds and kinds == set(SHUT_TY) | {"Clandestine Drug Lab"}, "every kind of closed case the state has was in this test")
expect(f["pits"]["zips"].get("57718", 0) >= 2, "two pits with no number are two")

def broken(what, change, undo, name, part):
    """Fetches the one file that changed again and runs the one part that reads it."""
    change()
    (sd.SD.day() / name).unlink()
    code, _ = run(sd.fetch)
    if not code:
        code, _ = run(m.parts, part)
    undo()
    (sd.SD.day() / name).unlink(missing_ok=True); shutil.rmtree(work / "raw" / f"part-{t.dt.date.today().isoformat()}", ignore_errors=True)
    run(sd.fetch)
    expect(bool(code), f"stops: {what} ({str(code)[:130]!r})")
def swap(row, **kw):
    old = {k: row[k] for k in kw}
    return (lambda: row.update(kw)), (lambda: row.update(old))
word = lambda k, v: (lambda old: ((lambda: WORDS.update({k: old + [v]})), (lambda: WORDS.update({k: old}))))(WORDS[k])
broken("a new well status", *word("Well_AdminStatus", "Orphaned"), "well-words.json", sd.wells)
broken("a new spill status", *word("status", "X"), "spill-words.json", sd.spills)
broken("a new kind of spill", *swap(spills[0][0], site_type="Volcano"), "spills.json", sd.spills)
broken("a new kind of closed case", *swap(closed[0][0], site_type="Volcano"), "closed.json", sd.closed)
broken("a new dam word", *swap(dams[1][0], down_hazar="H2"), "dams.json", sd.dams)
broken("a new class of lake", *word("CATEGORY", "Dry"), "water-words.json", sd.waters)
broken("a new mercury word", *word("merclevel", "High"), "fish-words.json", sd.fish)
broken("a lake with a warning is gone", *swap(fish[1][0], lakename="Other Lake"), "fish.json", sd.fish)
broken("a toxin result nobody can read", *swap(algae[0][0], Microcystin_3="high"), "algae.json", sd.algae)
broken("a lake with an advisory has no high sample", *swap(algae[3][0], Microcystin_3="1"), "algae.json", sd.algae)
def other():
    for a, _ in causes: a["AUID"] = a["AUID"].replace("SD-", "SD_")
def back():
    for a, _ in causes: a["AUID"] = a["AUID"].replace("SD_", "SD-")
broken("the numbers of the two lake tables no longer fit", other, back, "causes.json", sd.waters)
K = "Safety_of_Dams_Inventory_/FeatureServer/0"
broken("a dam list that is far too short", lambda: LAYERS.update({K: ("fid", dams[:40])}), lambda: LAYERS.update({K: ("fid", dams)}), "dams.json", sd.dams)
p, d = work / "local" / "local-facts.json", work / "local" / "local-sites.json"
good, gd = p.read_text(), d.read_text()
top = lambda z: max(z, key=z.get)
for what, fn in (("one count of home wells changed", lambda k: k["home_wells"]["zips"].update({top(k["home_wells"]["zips"]): 9000})), ("a share changed", lambda k: k["gypsum_rock"]["zips"].update({top(k["gypsum_rock"]["zips"]): 1})), ("closed cases changed", lambda k: k["spills_closed"]["zips"].update({top(k["spills_closed"]["zips"]): 1})),
                 ("a stranger's phone number", lambda k: k["home_wells"]["en"].update(note="Call 605-555-0101.")), ("a home's place written out", lambda k: k["home_wells"].update(lat=44.1)), ("a small count of home wells", lambda k: k["home_wells"]["zips"].update({"57718": 2})), ("more germs than waters", lambda k: k["waters_germs"]["zips"].update({"57718": 999})),
                 ("gypsum in Sioux Falls", lambda k: k["gypsum_rock"]["zips"].update({"57104": 3}))):
    j = json.loads(good); fn({x["key"]: x for x in j["facts"]}); p.write_text(json.dumps(j, ensure_ascii=False))
    code, out = run(sd.check); expect(bool(code), f"check fails on: {what} ({[l for l in out.splitlines() if l][-1][:120]})")
p.write_text(good)
for what, fn in (("a dam with a name", lambda k: k["dams_high"]["sites"][0].update(name="Somebody Dam")), ("half the dams missing", lambda k: k["dams_high"].update(sites=k["dams_high"]["sites"][:40])), ("a lake with no name", lambda k: k["fish_mercury"]["sites"][0].pop("name")), ("a lake missing", lambda k: k["algae_2026"]["sites"].pop())):
    j = json.loads(gd); fn({x["key"]: x for x in j["groups"]}); d.write_text(json.dumps(j, ensure_ascii=False))
    code, out = run(sd.check); expect(bool(code), f"check fails on: {what} ({[l for l in out.splitlines() if l][-1][:120]})")
d.write_text(gd)
rk = sd.SD.day() / "rock.json"
whole_rock = rk.read_text()
rk.write_text(json.dumps([x for i, x in enumerate(json.loads(whole_rock)) if i != 2]))
code, out = run(sd.check); expect(bool(code) and "Sturgis" in out.splitlines()[-1], f"check fails when the red rock at Sturgis is gone ({out.splitlines()[-1][:120]})")
rk.write_text(whole_rock)
code, out = run(sd.check); expect(code == 0, "check passes again")
print("\nALL GOOD" if not fails else f"\n{len(fails)} WRONG: {fails}")
sys.exit(1 if fails else 0)
