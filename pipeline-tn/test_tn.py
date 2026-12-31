"""Tests for tn.py, tn_people.py and tn_names.py on made-up rows. Asks no server, changes nothing.

usage: .venv/bin/python -B -I pipeline-tn/test_tn.py
"""
import io, json, sys, tempfile
from contextlib import redirect_stdout
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "pipeline-us")]
import tn, tn_names, tn_people as P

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


class Raw:
    def __init__(self, **files):
        self.files = files

    def raw_json(self, name):
        return self.files[name.split(".")[0]]


real = tn.TN
W = lambda *s: [{"ATTAINMENT": x} for x in s]
ok("waters: only the ones that don't meet the standards count", len(tn.failing(W("Not Supporting", "Not Supporting (Evaluated)", "Fully Supporting", "Not Assessed", "Threatened"), "ATTAINMENT")) == 2)
ok("waters: a new word from the state stops the run", "Partly" in stops(lambda: tn.failing(W("Partly"), "ATTAINMENT")))
site = lambda status, controls: {"FACILITY_ID": "1", "STATUS": status, "SITE_CONTROLS": controls, "lat": 36.1, "lon": -86.8}
tn.TN = Raw(sites=[site("Reopened", "Unknown")])
ok("cleanup: a new status stops the run", "Reopened" in stops(tn.cleanup))
tn.TN = Raw(sites=[site("Open", "Land use limit")])
ok("cleanup: once the state fills in site controls, the wording must change, so the run stops", "Land use limit" in stops(tn.cleanup))
tn.TN = Raw(wells=[{"PERMIT_NO": "1", "PURPOSE_OF_WELL": "Helium", "lat": 36.1, "lon": -86.8}])
ok("oil and gas: a new kind of well stops the run", "Helium" in stops(tn.wells))
tn.TN = real
ok("a download far from the last count stops the run", "Look before going on" in stops(lambda: tn.sized("dams.json", [0] * 10)) and tn.sized("dams.json", [0] * 275))
with tempfile.TemporaryDirectory() as t:
    (Path(t) / "TN").mkdir()
    f, keep = Path(t) / "TN/lands.json", tn.m.to_app
    tn.m.to_app = lambda *a: None
    f.write_text('{"meta":{},"rows":[]}'); tn.app(t); empty = json.loads(f.read_text())["meta"].get("none", "")
    f.write_text('{"meta":{},"rows":[1]}'); tn.app(t); full = json.loads(f.read_text())["meta"]
    tn.m.to_app = keep
ok("tribal land: an empty file says why, a full one doesn't", "Tennessee" in empty and full == {})

# ---- who has the most people
tie = lambda p, s: {"pwsid": p, "match": "overlap", "share": s}
ws = {"rows": [{"pwsid": p, "population": n, "boundary_type": t} for p, n, t in (("BIG", 900, "provided"), ("TOWN", 800, "provided"), ("GUESS", 50, "modeled"), ("SELLS", 0, "provided"))]}
Z = lambda *s: {"rows": [{"zcta": "37000", "systems": [dict(x) for x in s]}]}


def run(z, inside, total=1000):
    o = P.mark(z, ws, {"37000": inside}, {"37000": total})
    return o, {s["pwsid"]: (s.get("inside"), s.get("open")) for s in z["rows"][0]["systems"]}


o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 200, "TOWN": 700})
ok("people: each system gets its share, and a clear first one isn't open", o == {"37000": False} and s == {"BIG": (.2, None), "TOWN": (.7, None)})
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 400, "TOWN": 500})
ok("people: two close ones leave it open, marked on the first", o == {"37000": True} and s == {"BIG": (.4, None), "TOWN": (.5, True)})
o, s = run(Z(tie("GUESS", .9), tie("TOWN", .1)), {"GUESS": 700, "TOWN": 100})
ok("people: a guessed outline in first place leaves it open", s["GUESS"] == (.7, True))
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {})
ok("people: nobody in any outline, so nothing is written", o == {} and s == {"BIG": (None, None), "TOWN": (None, None)})
z = Z(tie("BIG", .9), {"pwsid": "TOWN", "match": "community"})
o, s = run(z, {"BIG": 400, "TOWN": 500})
ok("people: a system tied by its town's name gets no share", s == {"BIG": (.4, None), "TOWN": (None, None)})
once = repr(z)
run(z, {"BIG": 400, "TOWN": 500})
ok("people: a second run changes nothing", repr(z) == once)

for raw, said in (("SAMPLE U.D.", "SAMPLE UTILITY DISTRICT"), ("SAMPLE CO B.P.U. #2", "SAMPLE COUNTY BOARD OF PUBLIC UTILITIES NO. 2"), ("SAMPLE W&S DEPT", "SAMPLE WATER & SEWER DEPARTMENT"), ("SAMPLE MHP", "SAMPLE MOBILE HOME PARK"),
                  ("H.B.& T.S. U.D.", "H.B.& T.S. UTILITY DISTRICT"), ("JEA-MERCER PLANT", "JEA-MERCER PLANT")):
    ok(f"names: {raw}", tn_names.spelled(raw) == said and tn_names.spelled(said) == said)

print(f"{len(bad)} wrong")
sys.exit(bool(bad))
