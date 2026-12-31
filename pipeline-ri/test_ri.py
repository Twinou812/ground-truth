"""Tests for ri.py, ri_people.py and ri_names.py on made-up rows. Asks no server, changes nothing.

usage: .venv/bin/python -B -I pipeline-ri/test_ri.py
"""
import io, json, sys, tempfile
from contextlib import redirect_stdout
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "pipeline-us")]
import ri, ri_names, ri_people as P

bad = []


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


with tempfile.TemporaryDirectory() as t:
    (Path(t) / "RI").mkdir()
    f, keep = Path(t) / "RI/facilities.json", ri.m.to_app
    ri.m.to_app = lambda *a: None
    f.write_text('{"superfund":[{"name":"PPICILLO PIG FARM SUPERFUND SITE"}]}')
    ri.app(t)
    ok("names: the doubled letter in one Superfund site's name goes", '"PICILLO PIG' in f.read_text())
    ri.m.to_app = keep

# ---- who has the most people
tie = lambda p, s: {"pwsid": p, "match": "overlap", "share": s}
ws = {"rows": [{"pwsid": p, "population": n, "boundary_type": b} for p, n, b in (("BIG", 900, "provided"), ("TOWN", 800, "provided"), ("GUESS", 50, "modeled"))]}
Z = lambda *s: {"rows": [{"zcta": "02800", "systems": [dict(x) for x in s]}]}


def run(z, inside, total=1000):
    o = P.mark(z, ws, {"02800": inside}, {"02800": total})
    return o, {s["pwsid"]: (s.get("inside"), s.get("open")) for s in z["rows"][0]["systems"]}


o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 200, "TOWN": 700})
ok("people: each system gets its share, and a clear first one isn't open", o == {"02800": False} and s == {"BIG": (.2, None), "TOWN": (.7, None)})
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 400, "TOWN": 500})
ok("people: two close ones leave it open, marked on the first", o == {"02800": True} and s == {"BIG": (.4, None), "TOWN": (.5, True)})
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {})
ok("people: nobody in any outline, so nothing is written", o == {} and s == {"BIG": (None, None), "TOWN": (None, None)})

for raw, said in (("SAMPLE-CITY OF", "CITY OF SAMPLE"), ("SAMPLE, TOWN OF", "TOWN OF SAMPLE"), ("SAMPLE MHP", "SAMPLE MOBILE HOME PARK"), ("SAMPLE HILL, THE", "THE SAMPLE HILL"), ("JEMP 1 LLC", "JEMP 1 LLC")):
    ok(f"names: {raw}", ri_names.spelled(raw) == said and ri_names.spelled(said) == said)

print(f"{len(bad)} wrong")
sys.exit(bool(bad))
