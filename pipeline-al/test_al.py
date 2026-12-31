"""Tests of al.py from start to end on a made-up corner of Alabama, with a stand-in for the servers. No network.
usage: .venv/bin/python -B -I pipeline-al/test_al.py <a new empty folder>"""
import contextlib, io, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import al, local as L  # noqa: E402

base, passed = Path(sys.argv[1]), 0


def is_(a, b, what):
    global passed
    if a != b:
        sys.exit(f"FAIL {what}: {a!r}, not {b!r}")
    passed += 1


def quiet(f, *a):
    o = io.StringIO()
    with contextlib.redirect_stdout(o):
        try:
            r = f(*a)
        except SystemExit as e:
            r = f"exit {e.code}"
    return r, o.getvalue()


# three ZIP areas side by side, the third with a hole that is the second's
box = lambda x, y, d: [[x, y], [x + d, y], [x + d, y + d], [x, y + d], [x, y]]
shapes = {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"zcta": z}, "geometry": {"type": "Polygon", "coordinates": r}} for z, r in
          (("35001", [box(-87.5, 33, .2)]), ("35002", [box(-87.2, 33.05, .05)]), ("35003", [box(-87.3, 33, .2), box(-87.2, 33.05, .05)]))]}
site = base / "site-data" / "AL" / "site"
site.mkdir(parents=True)
(site / "zcta-shapes.json").write_text(json.dumps(shapes))
L.HERE = base
W = lambda api, s, t, x, y: ({"API": api, "StatusDesc": s, "TypeDesc": t, "WellName": "A FAMILY NAME", "Operator": "SOMEONE"}, x, y)
C = al.COAL
wells = [W("01-125-00001-00-00", "Producing", C, -87.45, 33.05), W("01-125-00001-01-00", "Plugged Back", C, -87.45, 33.05),       # one hole, two bores: open
         W("01-125-00002-00-00", "Producing", "Oil", -87.44, 33.05), W("01-125-00003-00-00", "Plugged and Abandoned", "Oil", -87.43, 33.05),
         W("01-125-00004-00-00", "Converted", "Gas", -87.42, 33.05), W("01-125-00005-00-00", "Abandoned", "Gas", -87.42, 33.06),
         W("01-125-00006-00-00", "Temporarily Abandoned", "Water Disposal", -87.18, 33.07), W("01-125-00007-00-00", "Shut In", "Oil", -87.25, 33.1),
         W("01-125-00008-00-00", "Active", "Water Well (Domestic)", -87.25, 33.11), W("01-125-00009-00-00", "Dry and Abandoned", "Undesignated", -87.25, 33.12),
         W("01-097-00010-00-00", "Producing", "Gas", -88.0, 30.2), W("01-097-00011-00-00", "Producing", "Gas", None, None), W("", "Active", "Oil", -87.41, 33.05), W("", "Active", "Oil", -87.41, 33.05)]
points = lambda ps: [({"name": "A FAMILY'S DAM", "ownerNames": "SOMEONE"}, x, y) for x, y in ps]
SERVER = {al.WELLS: wells, al.ORPHANS: points([(-87.45, 33.1), (-87.18, 33.07), (-87.0, 34.0)]), al.DAMS: points([(-87.45, 33.1), (-87.18, 33.06), (None, None), (-87.18, 33.06)])}
for name, rows in (("wells", wells), ("orphans", SERVER[al.ORPHANS]), ("dams", SERVER[al.DAMS])):
    L.LAYERS["AL"][name]["seen"] = len(rows)
L.LAYERS["AL"]["wells"]["page"] = 4
asked = []


def ask(url, **q):
    rows = [({"pKey": 10 * i + 3, **a}, x, y) for i, (a, x, y) in enumerate(SERVER[url])]
    where = q["where"]
    if m := re.search(r"StatusDesc IN \((.*?)\) AND TypeDesc NOT IN \((.*?)\)", where):
        a, b = ([w.strip("'") for w in g.split(",")] for g in m.groups())
        rows = [r for r in rows if r[0]["StatusDesc"] in a and r[0]["TypeDesc"] not in b]
    if m := re.search(r"pKey >= (\d+) AND pKey <= (\d+)", where):
        rows = [r for r in rows if int(m[1]) <= r[0]["pKey"] <= int(m[2])]
    if q.get("returnCountOnly"):
        return {"count": len(rows)}
    if q.get("returnIdsOnly"):
        return {"objectIds": [r[0]["pKey"] for r in rows]}
    asked.append(q["outFields"])
    return {"features": [{"attributes": {k: v for k, v in a.items() if k in q["outFields"].split(",")}, **({"geometry": {"x": x, "y": y}} if x else {})} for a, x, y in rows]}


L.ask = ask
L.get = lambda url: {"maxRecordCount": 2000, "fields": [{"name": n, "type": "esriFieldTypeOID" if n == "pKey" else "x"} for n in ("pKey", "API", "StatusDesc", "TypeDesc", "WellName", "Operator")]}
quiet(L.fetch, "AL")
is_(set(asked), {"API,StatusDesc,TypeDesc,pKey", "pKey"}, "only the named fields are asked for")
is_("FAMILY" in "".join(p.read_text() for p in L.raw_dir("AL").glob("*.json")), False, "no name is saved")
out = base / "out"
r, said = quiet(al.build, site, out)
is_(r, None, "build: " + said)
read = lambda f: json.loads((out / f).read_text())
is_({x["zcta"]: x["wells"] for x in read("oil-gas.json")["rows"]}, {"35001": 4, "35002": 1, "35003": 1}, "wells by ZIP code")
is_(len(read("oil-gas-points.json")["lat"]), 7, "points: each open hole once, rows with no number stay apart, one is offshore")
f = {x["key"]: x["zips"] for x in read("local-facts.json")["facts"]}
is_(f, {"coalbed_wells": {"35001": 1}, "wells_unclear": {"35001": 2}, "orphan_wells": {"35001": 1, "35002": 1}}, "the lines by ZIP code")
g = read("local-sites.json")["groups"][0]
is_(g["sites"], [{"lat": 33.06, "lon": -87.18, "zips": ["35002"]}, {"lat": 33.1, "lon": -87.45, "zips": ["35001"]}], "dams: each place once, no name, in its own ZIP code (the hole isn't the ZIP area around it)")
for x in [*read("local-facts.json")["facts"], g]:
    is_(set(x["en"]), set(x["es"]), "both languages whole")
    is_(re.findall(r"[\u2013\u2014]", json.dumps([x["en"], x["es"]], ensure_ascii=False)), [], "no dashes")
r, said = quiet(al.check, site, out)
is_((r, said.strip().splitlines()[-1]), (True, "PASS"), "check: " + said)
# check sees a wrong count, and build stops at a new word
o = read("oil-gas.json")
o["rows"][0]["wells"] = 9
(out / "oil-gas.json").write_text(json.dumps(o))
is_(quiet(al.check, site, out)[0], False, "check sees a wrong count")
raw = L.raw_dir("AL") / "wells.json"
d = json.loads(raw.read_text())
d["rows"][0]["a"]["StatusDesc"] = "Lost"
raw.write_text(json.dumps(d))
is_("words nobody has read" in str(quiet(al.build, site, out)[0]), True, "a new status stops the build")
print(f"al: {passed} passed")
