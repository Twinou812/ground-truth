"""Runs ca.py from fetch to check on made-up data in the real shape. Oklahoma's public files stand in for California's: moved to California's place on
the map and given California's ZIP codes and system numbers. A made-up server answers the questions, and refuses any field that holds people's details.

  python -I pipeline-coast/test_ca.py <the app's public/data/OK folder> <an empty folder>
"""
import collections, contextlib, csv, datetime as dt, importlib, io, json, random, re, shutil, sys, urllib.parse, zipfile
from pathlib import Path
src, work = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(Path(__file__).resolve().parent))
import more as m, akaz_tools as t  # noqa: E402
rnd = random.Random(11)
site = work / "site-data" / "CA" / "site"
site.mkdir(parents=True)
t.HERE = work
DY, DX = 1.4, -21.0
J = {n: json.loads((src / n).read_text(encoding="utf-8")) for n in ("zcta.json", "towns.json", "zcta-shapes.json", "water-systems.json", "zcta-water.json")}
zs = sorted(J["zcta.json"]["rows"], key=lambda r: r["lon"])
coast = ["95531", "94111", *[str(95501 + i) for i in range(20)], *[str(94901 + i) for i in range(20)], *[str(93901 + i) for i in range(28)]]
inland = ["96161", "93301", "93268", "90755", "93640", "93615", *[str(93201 + i) for i in range(60) if 93201 + i != 93268], *[str(95601 + i) for i in range(700)]]
inland = [z for z in dict.fromkeys(inland) if z not in coast]
new = dict(zip([r["zcta"] for r in zs], [*coast, *inland]))
for r in zs:
    r["zcta"], r["lat"], r["lon"] = new[r["zcta"]], round(r["lat"] + DY, 4), round(r["lon"] + DX, 4)
at = {r["zcta"]: r for r in zs}
for r in J["towns.json"]["rows"]:
    r["lat"], r["lon"] = r["lat"] + DY, r["lon"] + DX
s = J["zcta-shapes.json"]
s["transform"]["translate"] = [s["transform"]["translate"][0] + DX, s["transform"]["translate"][1] + DY]
for g in s["objects"]["zcta"]["geometries"]:
    g["properties"]["zcta"] = new[g["properties"]["zcta"]]
ids = {r["pwsid"]: f"CA{1000001 + i}" for i, r in enumerate(J["water-systems.json"]["rows"])}
for r in J["water-systems.json"]["rows"]:
    r["pwsid"] = ids[r["pwsid"]]
home = {}
for r in J["zcta-water.json"]["rows"]:
    r["zcta"] = new[r["zcta"]]
    for x in r["systems"]:
        x["pwsid"] = ids.get(x["pwsid"], x["pwsid"])
        home.setdefault(x["pwsid"], []).append((x.get("share") or 0, r["zcta"]))
names = {r["pwsid"]: r["name"] for r in J["water-systems.json"]["rows"]}
lost = sorted(home)[:8]
for r in J["zcta-water.json"]["rows"]:
    r["systems"] = [x for x in r["systems"] if x["pwsid"] not in lost]
for n, j in J.items():
    (site / n).write_text(json.dumps(j), encoding="utf-8")
(site.parent / "unplaced.csv").write_text("pwsid,name,people,county_served\n" + "".join(f"{k},{names[k]},{0 if i == 2 else 100 + i},X\n" for i, k in enumerate(lost)) + "090600001,A RANCHERIA,80,X\n", encoding="utf-8")
table = work / "CA.csv"
table.write_text("pwsid,kind,census_id,name,zips,serves_en,serves_es,basis\n", encoding="utf-8")

codes = [r["zcta"] for r in zs]
spot = lambda z, w: (round(at[z]["lat"] + rnd.uniform(-w, w), 5), round(at[z]["lon"] + rnd.uniform(-w, w), 5))
some = lambda n, w=0.02, zz=codes: [spot(rnd.choice(zz), w) for _ in range(n)]
box = lambda la, lo, h, w: [[[lo - w, la - h], [lo - w, la + h], [lo + w, la + h], [lo + w, la - h], [lo - w, la - h]]]
A = lambda rows: [(r, None) for r in rows]
lines = [p for v in t.rings(type("S", (), {"load": staticmethod(lambda n: s)})).values() for poly in v for g in poly for p in g]
edge = lambda n, w=0.006: [(round(y + rnd.gauss(0, w), 5), round(x + rnd.gauss(0, w), 5)) for x, y in rnd.sample(lines, n)]       # places along the outlines: inside, just outside, on the line
def odd_box(la, lo, h, w):
    """A box as real layers send it: with a hole that touches its edge, a hole sent twice, a flat ring and a ring that crosses itself beside it."""
    b = box(la, lo, h, w)[0]
    hole = [[lo - w, la], [lo - w, la + h / 9], [lo - w * .8, la + h / 9], [lo - w * .8, la], [lo - w, la]]
    eight = [[lo + w * 1.1, la], [lo + w * 1.2, la + h / 5], [lo + w * 1.2, la], [lo + w * 1.1, la + h / 5], [lo + w * 1.1, la]]
    return [b, hole, hole, [[lo, la], [lo + w / 9, la], [lo + w / 5, la], [lo, la]], eight]
wells = [{"API": f"04{i:08}", "WellStatus": rnd.choice(["Active"] * 2 + ["Idle"] + ["Plugged"] * 5 + ["Canceled", "New"]), "WellType": rnd.choice(["OG", "OG", "SC", "WD", "Multi", "OB", "EPA5", "DH"]), "inHPZ": rnd.choice(["Verified HPZ", "Not Within HPZ", "Uncertainty Area", None]), "Latitude": a, "Longitude": b, "OperatorName": "SECRET"} for i, (a, b) in enumerate(some(14000) + edge(6000))]
wells += [{**wells[0], "WellStatus": "Active", "WellType": "OG", "Latitude": at["90755"]["lat"], "Longitude": at["90755"]["lon"]}, {**wells[1], "API": "x1", "WellStatus": "Plugged", "WellType": "OG", "Latitude": at["90755"]["lat"], "Longitude": at["90755"]["lon"]},
          {**wells[1], "API": "x2", "WellStatus": "Idle", "WellType": "OG", "Latitude": at["93268"]["lat"], "Longitude": at["93268"]["lon"]}, {**wells[1], "API": "x3", "Latitude": 0, "Longitude": 0, "WellStatus": "Idle", "WellType": "OG"}]
wells += [{**wells[i], "WellStatus": w, "WellType": "OG", "Latitude": a, "Longitude": b} for i, w, (a, b) in zip(range(40, 60), ["Active", "Idle", "Plugged", "Active"] * 5, some(20))]      # the same number twice, in another place
risk = [({"mtrs": f"M{i}", "wq": rnd.choice(["high", "medium", "low", "unknown"]), "ws": "low", "sl1": rnd.choice([" ", "AS", "NO3N; TCPR123", "NO3N; AS; U", "PFOA", None, "AL"]), "dwr_dom_count": 3}, {"rings": box(a, b, .007, .009)}) for i, (a, b) in enumerate(some(3000, 0.05) + edge(1000))]
risk += [({"mtrs": f"Z{i}", "wq": "high", "ws": "low", "sl1": "NO3N", "dwr_dom_count": 3}, {"rings": box(*spot("93615", 0.005), .007, .009)}) for i in range(4)]
fail = [k for k in sorted(home) if k not in lost][:300]
status = {k: "Failing" if k in fail else "At-Risk" for k in home if k not in lost} | {f"CA99{i:05}": "Failing" for i in range(60)}
safer_map = [({"water_system_number": k, "water_system_name": names.get(k, "SOME SCHOOL"), "final_safer_status": v, "federal_classification": "COMMUNITY", "ac_email": "SECRET"}, {"rings": box(*spot(max(home[k])[1] if k in home else rnd.choice(codes), .002), .01, .01)}) for k, v in status.items()]
areas = [({"WATER_SYSTEM_NUMBER": k, "BOUNDARY_TYPE": "Water Service Area"}, {"rings": odd_box(at[max(home[k])[1]]["lat"], at[max(home[k])[1]]["lon"], .003, .003)}) for k in lost[:7]] + [({"WATER_SYSTEM_NUMBER": lost[7], "BOUNDARY_TYPE": "Water Service Area"}, {"rings": [[[-120, 37], [-119, 37], [-118, 37], [-120, 37]]]})] + [({"WATER_SYSTEM_NUMBER": lost[0], "BOUNDARY_TYPE": "Jurisdictional"}, {"rings": box(40, -121, .5, .5)})] + [({"WATER_SYSTEM_NUMBER": k, "BOUNDARY_TYPE": "Water Service Area"}, {"rings": box(39, -122, .01, .01)}) for k in fail]
la0, la1, lo0, lo1 = min(r["lat"] for r in zs) - 1, max(r["lat"] for r in zs) + 1, min(r["lon"] for r in zs) - 1, max(r["lon"] for r in zs) + 1
N = 30
ces = [({"tract": i * N + k, "Pesticides": rnd.choice([0, 0, 12.4, 900.2, -999]) if not (i, k) == (0, 0) else 5, "Diesel_PM_Pctl": rnd.choice([0.4, 55.5, 99.9, -999])}, {"rings": box(la0 + (i + .5) * (la1 - la0) / N, lo0 + (k + .5) * (lo1 - lo0) / N, (la1 - la0) / N / 2, (lo1 - lo0) / N / 2)}) for i in range(N) for k in range(N)]
for a, g in ces:
    (x0, y0), (x1, y1) = g["rings"][0][0], g["rings"][0][2]
    if x0 <= at["93640"]["lon"] <= x1 and y0 <= at["93640"]["lat"] <= y1:
        a["Pesticides"] = 700.0
fs = [({"FHSZ_Description": rnd.choice(["Very High", "High", "Moderate", "NonWildland"])}, {"rings": odd_box(*p, .03, .03)}) for p in some(300, .05, [z for z in codes if z not in ("94111",) and abs(at[z]["lat"] - at["94111"]["lat"]) + abs(at[z]["lon"] - at["94111"]["lon"]) > 1])] + [({"FHSZ_Description": "Very High"}, {"rings": box(at["96161"]["lat"], at["96161"]["lon"], .2, .2)}), ({"FHSZ_Description": "Very High"}, {"rings": [[[-120, 37], [-119, 37], [-118, 37], [-120, 37]]]}), ({"FHSZ_Description": "Very High"}, None)]
dams = [{"State_ID": str(i), "National_ID": f"CA{i}", "Dam_Name": f"UPPER LAKE {i}", "Latitude": a, "Longitude": b, "Downstream_Hazard": rnd.choice(["Extremely High", "High", "Low", "Significant"]), "Condition_Assessment": rnd.choice(["Satisfactory"] * 8 + ["Fair", "Poor", "Not Rated"]), "Restricted": "No", "Owner_Name": "SECRET"} for i, (a, b) in enumerate(some(400))]
gt = [{"global_id": f"T{i}", "case_type": rnd.choice(["LUST Cleanup Site", "Cleanup Program Site", "Cleanup Program Site"]), "status": rnd.choice(["Open - Inactive", "Open - Remediation"]), "latitude": a, "longitude": b, "caseworker": "SECRET"} for i, (a, b) in enumerate(some(2500) + edge(500))]
L = {
    "WellSTAR/Wells/MapServer/0": ("OBJECTID", A(wells)), "Envirostor_Public_Data_Export/FeatureServer/0": ("OBJECTID", A([{"envirostor_id": i, "site_type": "Evaluation", "status": "Active", "supervisor": "SECRET"} for i in range(500)])),
    "geotracker_sites_download/FeatureServer/371": ("objectid", A(gt)), "CombinedRiskAnalysis2026/FeatureServer/1": ("objectid", risk),
    "CombinedRiskAnalysis2026/FeatureServer/0": ("objectid", A([{"pwsid": f"S{i}", "wq": "low", "lat": a, "long": b, "sysname": "SECRET"} for i, (a, b) in enumerate(some(900))])),
    "Public_Water_Systems_SAFER_Status_ARGQ/FeatureServer/0": ("objectid", safer_map), "California_Drinking_Water_System_Area_Boundaries/FeatureServer/0": ("OBJECTID", areas),
    "calenviroscreen50results_F_070126_gdb/FeatureServer/2": ("OBJECTID", ces), "FHSZSRA_23_3/FeatureServer/0": ("OBJECTID", fs), "FHSALRA25_v1_All/FeatureServer/0": ("FID", fs[:40]),
    "i17_California_Jurisdictional_Dams/MapServer/0": ("OBJECTID", A(dams)),
    "CA_Tsunami_Hazard_Area/FeatureServer/0": ("FID", [({"Evacuate": "Yes, Tsunami Hazard Area"}, {"rings": odd_box(at[z]["lat"], at[z]["lon"], .01, .01)}) for z in codes[:70]] + [({"Evacuate": "No, Outside Hazard Area"}, {"rings": box(37, -118, 3, 2)})]),
    "RadonPotentialZones/MapServer/0": ("OBJECTID", [({"Rn_ZONE_POTENTIAL": w, "STUDY_AREA": "X"}, {"rings": odd_box(at[z]["lat"], at[z]["lon"], .05, .05)}) for z, w in zip(codes[5::9], ["Low", "Moderate", "High", "Very High", "Unknown"] * 5)]),
}
SAFER = {"head": ["Water System Number", "Water System Name", "Final SAFER Status", "Failing Start Date", "Contact Email"], "rows": [[k, names.get(k, "SOME SCHOOL"), v, "1/1/2020", "SECRET"] for k, v in status.items()]}
DRY = {"head": ["Report Date", "First Name", "LATITUDE", "LONGITUDE", "Status", "Phone"], "rows": [["2022-05-01", "SECRET", a, b, rnd.choice(["Outage", "Resolved"]), "SECRET"] for a, b in some(2500)] + [["2022-05-01", "SECRET", "", "", "Outage", "SECRET"]]}
def sheet(d):
    b = io.StringIO(); csv.writer(b).writerows([d["head"], *d["rows"]]); return b.getvalue().encode()
def xlsx():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("xl/workbook.xml", '<workbook><sheets><sheet name="Rates" sheetId="1"/></sheets></workbook>')
        z.writestr("xl/sharedStrings.xml", "<sst><si><t>County</t></si><si><t>Kern</t></si></sst>")
        z.writestr("xl/worksheets/sheet1.xml", '<sheetData><row r="1"><c r="A1" t="s"><v>0</v></c></row><row r="2"><c r="A2" t="s"><v>1</v></c><c r="B2"><v>300.5</v></c></row></sheetData>')
    return b.getvalue()
NEVER = re.compile(r"operator|lease|owner|phone|mail|addr|caseworker|supervisor|sysname|sysnm|business|verified_name|edited|created|comment|^\*$", re.I)
def fake(url, tries=4):
    if "drinking-water-risk-assessment" in url:
        return sheet(SAFER)
    if "householdwatersupply" in url:
        return sheet(DRY)
    if url.endswith(".xlsx"):
        return xlsx()
    p = urllib.parse.urlparse(url)
    q = {k: v[0] for k, v in urllib.parse.parse_qs(p.query).items()}
    key = next(k for k in L if p.path.removesuffix("/query").endswith(k))
    oid, rows = L[key]
    if not p.path.endswith("/query"):
        return json.dumps({"objectIdField": oid, "fields": [{"name": oid, "type": "esriFieldTypeOID"}, *({"name": k, "type": "x"} for k in rows[0][0])]}).encode()
    if q.get("returnCountOnly"):
        return json.dumps({"count": len(rows)}).encode()
    want = q["outFields"].split(",")
    if bad := [w for w in want if NEVER.search(w)]:
        raise SystemExit(f"TEST FAILS: {key} was asked for {bad}")
    if [w for w in want if w != oid and w not in rows[0][0]]:
        return json.dumps({"error": "no such field"}).encode()
    a = int(q.get("resultOffset", 0))
    return json.dumps({"features": [{"attributes": {oid: i + 1, **{w: r[w] for w in want if w != oid}}, **({"geometry": g} if g and q.get("returnGeometry") == "true" else {})} for i, (r, g) in list(enumerate(rows))[a:a + int(q["resultRecordCount"])]]}).encode()
t.get = m.get = fake
st = importlib.import_module("ca")
st.CA.raw, st.CA.site, st.CA.out = work / "raw", site, work / "local"
st.DRY_OPEN = True          # first the script as it is when the state gives its dry well file; near the end, as it is now
st.SEEN = {"wells.json": len(wells), "envirostor.json": 500, "geotracker.json": 3000, "risk.json": len(risk), "safer-map.json": len(safer_map), "areas.json": len(areas), "ces.json": len(ces), "fire-state.json": len(fs), "fire-city.json": 40, "dams.json": 400}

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

c, out = run(st.fetch); print(out); expect(not c, f"fetch ends well ({c})")
expect("Rates" in out and "Kern" in out, "the Valley fever file is only looked at")
c, out = run(st.places, table); print(out); expect(not c, f"places ends well ({c})")
rows = list(csv.DictReader(table.open()))
expect({r["pwsid"] for r in rows} == set(lost[:7]) - {lost[2]}, f"6 of 9 placed: not the one that serves nobody, the one with no outline, the tribal one ({len(rows)})")
expect(all(max(home[r["pwsid"]])[1] in r["zips"].split() for r in rows), "each in the ZIP code area its outline is in")
expect("40" not in " ".join(r["basis"] for r in rows if r["pwsid"] == lost[0]).split("Boundaries")[0][-40:] and rows[-1]["basis"].startswith("the state's map of its service area"), "a service area wins over where a district may serve")
c, out = run(st.build); (work / "lines.txt").write_text(out); print("\n".join(x for x in out.splitlines() if not x.startswith("  "))); expect(not c, f"build ends well ({c})")
c, out = run(st.check); print(out); expect(c == 0, f"check passes ({c})")
F = lambda: {x["key"]: x for x in json.loads((work / "local" / "local-facts.json").read_text())["facts"]}
f = F()
expect(sum(k.startswith("failing_CA") for k in f) == 300 and sum(f["failing_other_places"]["zips"].values()) == 60, "300 systems named, 60 other places counted")
expect(f["fire_zone"]["zips"].get("96161", 0) >= 60 and "94111" not in f["fire_zone"]["zips"], "fire zone shares")
expect(f["well_near_nitrate"]["zips"]["93615"] >= 4, "nitrate counted near home wells")
expect(not set(f["dry_wells"]["zips"]) & set(f["dry_wells_few"]["zips"]), "a few dry wells: no count")
sites = json.loads((work / "local" / "local-sites.json").read_text())["groups"]
want = sum(d["Downstream_Hazard"].endswith("High") and d["Condition_Assessment"] == "Poor" for d in dams)
expect(len(sites[0]["sites"]) == want, f"{want} dams in poor condition with many people below")
every = "".join(p.read_text(errors="replace") for d in ("raw", "local") for p in (work / d).rglob("*.json"))
expect("SECRET" not in every, "nobody's details written out or saved on disk")

keep = work / "raw-good"
shutil.copytree(work / "raw", keep)
def again(files=()):
    shutil.rmtree(work / "raw"); shutil.copytree(keep, work / "raw")
    day = next((work / "raw").iterdir())
    for n in files:
        (day / n).unlink()
def stops(what, files, change, undo, step=st.build):
    """Changes the made-up server, downloads only those files again, and expects a stop."""
    change(); again(files)
    code, _ = run(st.fetch)
    if not code:
        code, _ = run(step)
    undo(); again()
    expect(bool(code), f"stops: {what} ({str(code)[:120]!r})")
def swap(row, k, v):
    old = row[k]
    return lambda: row.update({k: v}), lambda: row.update({k: old})
stops("a new well status", ["wells.json"], *swap(wells[5], "WellStatus", "Lost"))
stops("a new kind of well", ["wells.json"], *swap(wells[5], "WellType", "H2"))
stops("a new home well word", ["risk.json"], *swap(risk[3][0], "wq", "extreme"))
stops("a new fire class", ["fire-state.json"], *swap(fs[3][0], "FHSZ_Description", "Extreme"))
stops("a new radon class", ["radon-zones.json"], *swap(L["RadonPotentialZones/MapServer/0"][1][0][0], "Rn_ZONE_POTENTIAL", "Super"))
stops("a new dam word", ["dams.json"], *swap(dams[3], "Condition_Assessment", "Great"))
old = L["Envirostor_Public_Data_Export/FeatureServer/0"]
stops("EnviroStor caught empty", ["envirostor.json"], lambda: L.update({"Envirostor_Public_Data_Export/FeatureServer/0": (old[0], old[1][:10])}), lambda: L.update({"Envirostor_Public_Data_Export/FeatureServer/0": old}))
n = len(SAFER["rows"])
sr = SAFER["rows"][:]
stops("a Failing list far too short", ["safer.json"], lambda: SAFER.update(rows=sr[:50]), lambda: SAFER.update(rows=sr))
def renamed(files, change, undo):
    change(); again(files); c1, o1 = run(st.fetch); c2, o2 = run(st.build); g = F() if not c2 else {}; undo(); again()
    return c1 or c2, o1, g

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
n, undo = blanked({k: [a for a, _ in v[1]] for k, v in L.items()}, skip={("WellSTAR/Wells/MapServer/0", "API"), *(("geotracker_sites_download/FeatureServer/371", k) for k in ("case_type", "status"))})      # the question asks only for rows with these two
dams += [{**dams[0], "State_ID": f"b{i}", "Dam_Name": x, "Downstream_Hazard": h_, "Condition_Assessment": c_} for i, (x, h_, c_) in enumerate((("SANTA ROSA CREEK", "", ""), ("HALF BLANK", None, "Poor"), ("OTHER HALF", "High", " "), ("", "High", "Poor")))]
L["i17_California_Jurisdictional_Dams/MapServer/0"] = ("OBJECTID", A(dams)); again([q.name for q in next(keep.iterdir()).iterdir()])
c, o = run(st.fetch); c1, o1 = run(st.build); c2, o2 = run(st.check) if not c1 else (1, "")
shown = (work / "local" / "local-sites.json").read_text()
expect(not c and not c1 and not c2, f"{n} blanks, in every field of every layer: fetch, build and check end well ({str(c)[:300]}, {str(c1)[:600]}, {[x for x in o2.splitlines() if x][-4:] if c2 else 0})")
expect("Santa Rosa Creek" not in shown and "Half" not in shown and "Dam b3" in shown and "SANTA ROSA CREEK" in o1, "a dam with a blank rating is in the log and in no line. One with no name goes by its number")
print("\n".join(x for x in (o + o1).splitlines() if "blank" in x))
undo(); del dams[-4:]; L["i17_California_Jurisdictional_Dams/MapServer/0"] = ("OBJECTID", A(dams)); again()
stops("no numbers on the cleanup cases", ["geotracker.json"], lambda: [x.update(old_=x["global_id"], global_id=None) for x in gt], lambda: [x.update(global_id=x.pop("old_")) for x in gt])
stops("no health zones on the wells", ["wells.json"], lambda: [x.update(old_=x["inHPZ"], inHPZ=None) for x in wells], lambda: [x.update(inHPZ=x.pop("old_")) for x in wells])
stops("a column that is suddenly mostly blank", ["dams.json"], lambda: [x.update(old_=x["Condition_Assessment"], Condition_Assessment="") for x in dams[:200]], lambda: [x.update(Condition_Assessment=x.pop("old_")) for x in dams[:200]])
h = SAFER["head"]
c, o, g = renamed(["safer.json"], lambda: SAFER.update(head=["A", "B", "C", "D", "E"]), lambda: SAFER.update(head=h))
expect(not c and "LOOK" in o and "February 23, 2026" in g[f"failing_{fail[0]}"]["en"]["one"], "a daily list with unknown columns: the older map is used, and the line says its date")
h2 = DRY["head"]
c, o, g = renamed(["dry-wells.json"], lambda: DRY.update(head=["A", "B", "C", "D", "E", "F"]), lambda: DRY.update(head=h2))
expect(not c and "LOOK" in o and "dry_wells" not in g, "a dry well file with unknown columns: nothing shown, nothing broken")
# As it is since December 26, 2026: the file isn't asked for, and every report says so
st.DRY_OPEN = False
real = fake
def no_dry(url, tries=4):
    if "householdwatersupply" in url:
        raise SystemExit("TEST FAILS: the refused file was asked for")
    return real(url, tries)
t.get = m.get = no_dry
again(["dry-wells.json"]); c, o = run(st.fetch); c1, o1 = run(st.build); c2, o2 = run(st.check); g = F() if not c1 else {}
expect(not c and not c1 and c2 == 0 and "not asked for" in o, f"no dry well file: fetch, build and check end well ({c}, {c1}, {c2})")
expect("dry_wells" not in g and "dry_wells_few" not in g and set(g["dry_wells_not_shown"]["zips"]) == set(codes) and "doesn't show it" in g["dry_wells_not_shown"]["en"]["one"] and "no la muestra" in g["dry_wells_not_shown"]["es"]["one"], "every ZIP code area says that dry wells aren't shown, in both languages")
p = work / "local" / "local-facts.json"; good = p.read_text()
j = json.loads(good); j["facts"] = [x for x in j["facts"] if x["key"] != "dry_wells_not_shown"]; p.write_text(json.dumps(j, ensure_ascii=False))
code, out = run(st.check); expect(bool(code), "check fails when nothing says that dry wells aren't shown")
# One file that doesn't come: the others are saved, and the stop names it
def one_out(url, tries=4):
    if "drinking-water-risk-assessment" in url:
        raise OSError("HTTP Error 403: Forbidden")
    return no_dry(url, tries)
t.get = m.get = one_out
shutil.rmtree(work / "raw"); (work / "raw" / f"part-{dt.date.today().isoformat()}").mkdir(parents=True); (work / "raw" / f"part-{dt.date.today().isoformat()}" / "safer.json").write_text("{}")
c, o = run(st.fetch); had = {q.name for q in next((work / "raw").glob("20*")).iterdir()}
expect("safer.json: OSError" in str(c) and "wells.json" in had and "safer.json" not in had, f"one file refused: named, and {len(had)} others saved ({str(c)[:120]!r})")
t.get = m.get = no_dry
c, o = run(st.fetch); c1, _ = run(st.build); expect(not c and not c1, "the next run asks only for what is missing, and the build ends well")
st.DRY_OPEN = True; t.get = m.get = real; again()
run(st.build)
p = work / "local" / "local-facts.json"; good = p.read_text()
for what, fn in (("one well count changed", lambda k: k["wells_plugged"]["zips"].update({max(k["wells_plugged"]["zips"], key=k["wells_plugged"]["zips"].get): 9000})), ("a dry well count of 2", lambda k: k["dry_wells"]["zips"].update({"93301": 2})),
                 ("half the systems of the Failing list gone", lambda k: [k[q].update(zips={}) for q in [q for q in k if q.startswith("failing_CA")][::2]]), ("the other places on the Failing list three times over", lambda k: k["failing_other_places"].update(zips={z: 3 * n for z, n in k["failing_other_places"]["zips"].items()})),
                 ("a failing system in another ZIP code", lambda k: next(k[q] for q in k if q.startswith("failing_CA")).update(zips={"99999": 1})), ("half of the TCP squares gone", lambda k: k["well_near_tcp"].update(zips=dict(list(k["well_near_tcp"]["zips"].items())[::2]))),
                 ("half the nitrate gone", lambda k: k["well_near_nitrate"].update(zips=dict(list(k["well_near_nitrate"]["zips"].items())[::2]))), ("a stranger's phone", lambda k: k["diesel"]["en"].update(note="Call 916-555-0101.")), ("a dam gone", None), ("a fire share of 140", lambda k: k["fire_zone"]["zips"].update({"96161": 140}))):
    j = json.loads(good); (fn or (lambda k: 0))({x["key"]: x for x in j["facts"]}); p.write_text(json.dumps(j, ensure_ascii=False))
    ps = work / "local" / "local-sites.json"; gs = ps.read_text()
    if not fn:
        q = json.loads(gs); q["groups"][0]["sites"].pop(); ps.write_text(json.dumps(q, ensure_ascii=False))
    code, out = run(st.check); ps.write_text(gs)
    expect(bool(code), f"check fails on: {what} ({[x for x in out.splitlines() if x][-1][:130]})")
p.write_text(good)
print("\nALL GOOD" if not fails else f"\n{len(fails)} WRONG: {fails}")
sys.exit(1 if fails else 0)
