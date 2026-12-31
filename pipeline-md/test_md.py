"""Tests for md_people.py and md_names.py on made-up rows. Asks no server, changes nothing.

usage: .venv/bin/python -B -I pipeline-md/test_md.py
"""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "pipeline-us")]
import md_names, md_people as P

bad = []


def ok(name, x):
    print(("ok    " if x else "WRONG ") + name)
    if not x:
        bad.append(name)


# ---- who has the most people
tie = lambda p, s: {"pwsid": p, "match": "overlap", "share": s}
ws = {"rows": [{"pwsid": p, "population": n, "boundary_type": b} for p, n, b in (("BIG", 900, "provided"), ("TOWN", 800, "provided"), ("GUESS", 50, "modeled"))]}
Z = lambda *s: {"rows": [{"zcta": "21000", "systems": [dict(x) for x in s]}]}


def run(z, inside, total=1000):
    o = P.mark(z, ws, {"21000": inside}, {"21000": total})
    return o, {s["pwsid"]: (s.get("inside"), s.get("open")) for s in z["rows"][0]["systems"]}


o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 200, "TOWN": 700})
ok("people: each system gets its share, and a clear first one isn't open", o == {"21000": False} and s == {"BIG": (.2, None), "TOWN": (.7, None)})
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 400, "TOWN": 500})
ok("people: two close ones leave it open, marked on the first", o == {"21000": True} and s == {"BIG": (.4, None), "TOWN": (.5, True)})
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {})
ok("people: nobody in any outline, so nothing is written", o == {} and s == {"BIG": (None, None), "TOWN": (None, None)})

for raw, said in (("SAMPLE MHP", "SAMPLE MOBILE HOME PARK"), ("MD AMERICAN WATER - SAMPLE", "MARYLAND AMERICAN WATER - SAMPLE"), ("SAMPLE COUNTY D.P.W.", "SAMPLE COUNTY DEPARTMENT OF PUBLIC WORKS"), ("MT. SAMPLE  NURSING & REHAB", "MOUNT SAMPLE NURSING & REHABILITATION"),
                  ("SAMPLE WATER CO.", "SAMPLE WATER COMPANY"), ("SAMPLE WATER CO, INC.", "SAMPLE WATER COMPANY, INC."), ("SAMPLE CHASE/ OTHER M.H.P.S", "SAMPLE CHASE/OTHER MOBILE HOME PARKS"), ("SAMPLE M.H.P. DISTRIBUTION SYSTEM", "SAMPLE MOBILE HOME PARK DISTRIBUTION SYSTEM"), ("SAMPLE - ACDS", "SAMPLE - ACDS")):
    ok(f"names: {raw}", md_names.spelled(raw) == said and md_names.spelled(said) == said)

# ---- two towns whose outlines are the wrong way round in EPA's file
import contextlib, io, json, tempfile
import md
at = lambda y, x: [[round((x + 80) * 1000), round((y - 37) * 1000)], [5, 0], [0, 5], [-5, -5]]
with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
    f = Path(d) / "MD"
    f.mkdir()
    geo = lambda p, i: {"type": "Polygon", "properties": {"pwsid": p}, "arcs": [[i]]}
    (f / "water-boundaries.json").write_text(json.dumps({"transform": {"scale": [.001, .001], "translate": [-80, 37]}, "arcs": [at(38.66, -76.06), at(38.79, -76.22)], "objects": {"water": {"geometries": [geo("MD0200006", 0), geo("MD0200007", 1), geo("OTHER", 1)]}}}))
    (f / "zcta-water.json").write_text(json.dumps({"rows": [{"zcta": "21673", "systems": [{"pwsid": "MD0200006"}, {"pwsid": "OTHER"}]}, {"zcta": "21663", "systems": [{"pwsid": "MD0200007"}]}]}))
    seen = lambda: ([[s["pwsid"] for s in r["systems"]] for r in json.loads((f / "zcta-water.json").read_text())["rows"]], [g["properties"]["pwsid"] for g in json.loads((f / "water-boundaries.json").read_text())["objects"]["water"]["geometries"]])
    md.swap(d)
    one = seen()
    md.swap(d)
    two = seen()
ok("St. Michaels and Trappe trade outlines and ZIP codes, and no other system changes", one == ([["MD0200007", "OTHER"], ["MD0200006"]], ["MD0200007", "MD0200006", "OTHER"]))
ok("a second run changes nothing", two == one)

print(f"{len(bad)} wrong")
sys.exit(bool(bad))
