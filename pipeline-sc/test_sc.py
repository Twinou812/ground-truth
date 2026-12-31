"""Tests for sc.py, sc_people.py and sc_names.py on made-up rows. Asks no server, changes nothing.

usage: .venv/bin/python -B -I pipeline-sc/test_sc.py
"""
import io, sys
from contextlib import redirect_stdout
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "pipeline-us")]
import sc, sc_names, sc_people as P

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


real, at = sc.SC, {"lat": 34.0, "lon": -81.0}
# ---- a new word stops the run
sc.SC = Raw(spots=[{"STATION": "A", "IMPAIRMENT": "E_COLI", "USE_": "BOATING", **at}])
ok("waters: a new kind of use stops the run", "BOATING" in stops(sc.waters))
sc.SC = Raw(spots=[{"STATION": "A", "IMPAIRMENT": "PH", "USE_": "REC", **at}])
ok("waters: a spot whose reason names no germ stops the run", "names none" in stops(sc.waters))
sc.SC = Raw(shellfish=[{"C2026": "X"}])
ok("shellfish: a new class stops the run", "X" in stops(sc.closed_rows))
sc.SC = Raw(shellfish=[{"C2026": c} for c in "APR"])
ok("shellfish: only restricted and prohibited water counts", [r["C2026"] for r in sc.closed_rows()] == ["P", "R"])
sc.SC = Raw(farms=[{"PrmtPrmtNum": "1", "PrmtPrmtTypeDescr": "Fish Farm", **at}])
ok("farms: a new kind stops the run", "Fish Farm" in stops(sc.animals))
sc.SC = Raw(dams=[{"FEDERAL_ID": "SC1", "CONDITION_ASSESSMENT": "Excellent", "LAST_INSPECTION_DATE": None, **at}])
ok("dams: a new rating stops the run", "Excellent" in stops(sc.dams))
sc.SC = real
ok("farms: each kind goes to its own count", [sc.kind({"PrmtPrmtTypeDescr": t}) for t in ("Large Swine Facility", "Turkey", "Dairy", "Composting Facility")] == ["hogs", "birds", "other", "none"])
ok("a download far from the last count stops the run", "Look before going on" in stops(lambda: sc.sized("dams.json", [0] * 10)) and sc.sized("dams.json", [0] * 679))

# ---- who has the most people
tie = lambda p, s: {"pwsid": p, "match": "overlap", "share": s}
ws = {"rows": [{"pwsid": p, "population": n, "boundary_type": t} for p, n, t in (("BIG", 900, "provided"), ("TOWN", 800, "provided"), ("GUESS", 50, "modeled"), ("SELLS", 0, "provided"))]}
Z = lambda *s: {"rows": [{"zcta": "29000", "systems": [dict(x) for x in s]}]}


def run(z, inside, total=1000):
    o = P.mark(z, ws, {"29000": inside}, {"29000": total})
    return o, {s["pwsid"]: (s.get("inside"), s.get("open")) for s in z["rows"][0]["systems"]}


o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 200, "TOWN": 700})
ok("people: each system gets its share, and a clear first one isn't open", o == {"29000": False} and s == {"BIG": (.2, None), "TOWN": (.7, None)})
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 400, "TOWN": 500})
ok("people: two close ones leave it open, marked on the first", o == {"29000": True} and s == {"BIG": (.4, None), "TOWN": (.5, True)})
o, s = run(Z(tie("GUESS", .9), tie("TOWN", .1)), {"GUESS": 700, "TOWN": 100})
ok("people: a guessed outline in first place leaves it open", s["GUESS"] == (.7, True))
o, s = run(Z(tie("SELLS", .9), tie("TOWN", .1)), {"SELLS": 990, "TOWN": 600})
ok("people: a system that only sells to others can't be the first or the next one", o == {"29000": False} and s["SELLS"] == (.99, None))
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {})
ok("people: nobody in any outline, so nothing is written", o == {} and s == {"BIG": (None, None), "TOWN": (None, None)})
z = Z(tie("BIG", .9), {"pwsid": "TOWN", "match": "community"})
o, s = run(z, {"BIG": 400, "TOWN": 500})
ok("people: a system tied by its town's name gets no share", s == {"BIG": (.4, None), "TOWN": (None, None)})
once = repr(z)
run(z, {"BIG": 400, "TOWN": 500})
ok("people: a second run changes nothing", repr(z) == once)

for raw, said in (("SAMPLE CITY OF (SC0110001)", "CITY OF SAMPLE"), ("SAMPLE TOWN OF (2010001)", "TOWN OF SAMPLE"), ("BGWC SAMPLE", "BLUE GRANITE WATER COMPANY - SAMPLE"), ("SAMPLE MHP", "SAMPLE MOBILE HOME PARK"),
                  ("SAMPLE S/D", "SAMPLE SUBDIVISION"), ("SAMPLE CO W&SA", "SAMPLE COUNTY WATER AND SEWER AUTHORITY"), ("SAMPLE CPW", "SAMPLE CPW")):
    ok(f"names: {raw}", sc_names.spelled(raw) == said and sc_names.spelled(said) == said)

print(f"{len(bad)} wrong")
sys.exit(bool(bad))
