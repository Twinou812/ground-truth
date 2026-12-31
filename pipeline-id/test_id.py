"""Tests for idaho.py, id_people.py, id_names.py and stray.py on made-up rows. Asks no server, changes nothing.

usage: .venv/bin/python -B -I pipeline-id/test_id.py
"""
import io, sys
from contextlib import redirect_stdout
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "pipeline-us")]
import idaho as ida, id_names, id_people as P, stray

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
        return self.files[name.split(".")[0].replace("-", "_")]


real = ida.ID
at = {"lat": 43.6, "lon": -116.2}
# ---- a new word stops the run
w = {"reportingcycle": 2024, "pathogens": "Cause", "mercury": "None", "metals_other_than_mercury": "Meeting Criteria", "assessmentunitidentifier": "ID1", "g": None}
ida.ID = Raw(streams=[{**w, "reportingcycle": 2026}], areas=[])
ok("waters: another report year stops the run", "2026" in stops(ida.waters))
for k in ("pathogens", "mercury", "metals_other_than_mercury"):
    ida.ID = Raw(streams=[], areas=[{**w, k: "Maybe"}])
    ok(f"waters: a new word about {k} stops the run", "Maybe" in stops(ida.waters))
ida.ID = Raw(dams=[{"FEDERAL_ID": "ID1", "CONDITION_ASSESSMENT": "Excellent", **at}])
ok("dams: a new rating stops the run", "Excellent" in stops(ida.dams))
ida.ID = real
ok("streams: under a quarter mile is left out, and the least shown is one", ida.whole_miles({"a": .2, "b": .3, "c": 7.6}) == {"b": 1, "c": 8})
ok("a download far from the last count stops the run", "Look before going on" in stops(lambda: ida.sized("dams.json", [0] * 10)) and ida.sized("dams.json", [0] * 106))

# ---- stray pieces of an outline
from shapely.geometry import MultiPolygon, box
near, far = box(0, 0, 100, 100), box(50 * 1609, 0, 50 * 1609 + 10, 10)
g = stray.groups(MultiPolygon([far, near, box(200, 0, 260, 60)]), 5)
ok("stray: pieces close together are one group, and the largest group comes first", [len(c) for c in g] == [2, 1] and g[1][0].equals(far))

# ---- who has the most people
tie = lambda p, s: {"pwsid": p, "match": "overlap", "share": s}
ws = {"rows": [{"pwsid": p, "population": n, "boundary_type": t} for p, n, t in (("BIG", 900, "provided"), ("TOWN", 800, "provided"), ("GUESS", 50, "modeled"), ("SELLS", 0, "provided"))]}
Z = lambda *s: {"rows": [{"zcta": "17000", "systems": [dict(x) for x in s]}]}


def run(z, inside, total=1000):
    o = P.mark(z, ws, {"17000": inside}, {"17000": total})
    return o, {s["pwsid"]: (s.get("inside"), s.get("open")) for s in z["rows"][0]["systems"]}


o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 200, "TOWN": 700})
ok("people: each system gets its share, and a clear first one isn't open", o == {"17000": False} and s == {"BIG": (.2, None), "TOWN": (.7, None)})
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 400, "TOWN": 500})
ok("people: two close ones leave it open, marked on the first", o == {"17000": True} and s == {"BIG": (.4, None), "TOWN": (.5, True)})
o, s = run(Z(tie("GUESS", .9), tie("TOWN", .1)), {"GUESS": 700, "TOWN": 100})
ok("people: a guessed outline in first place leaves it open", s["GUESS"] == (.7, True))
o, s = run(Z(tie("SELLS", .9), tie("TOWN", .1)), {"SELLS": 990, "TOWN": 600})
ok("people: a system that only sells to others can't be the first or the next one", o == {"17000": False} and s["SELLS"] == (.99, None))
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {})
ok("people: nobody in any outline, so nothing is written", o == {} and s == {"BIG": (None, None), "TOWN": (None, None)})
z = Z(tie("BIG", .9), {"pwsid": "TOWN", "match": "community"})
o, s = run(z, {"BIG": 400, "TOWN": 500})
ok("people: a system tied by its town's name gets no share", s == {"BIG": (.4, None), "TOWN": (None, None)})
once = repr(z)
run(z, {"BIG": 400, "TOWN": 500})
ok("people: a second run changes nothing", repr(z) == once)

for raw, said in (("GARDEN CITY WATER AND SEWER SYSTEM", "GARDEN CITY WATER AND SEWER SYSTEM"), ("PRESTON CITY OF", "CITY OF PRESTON"), ("SAMPLE SUBD HOA", "SAMPLE SUBDIVISION HOMEOWNERS ASSOCIATION"), ("SAMPLE WATER ASSN", "SAMPLE WATER ASSOCIATION"),
                  ("BIA NORTH IDAHO", "BUREAU OF INDIAN AFFAIRS - NORTH IDAHO"), ("SAMPLE MHP", "SAMPLE MOBILE HOME PARK"), ("M AND M MOUNTAIN VIEW SUBDIVISION EM2", "M AND M MOUNTAIN VIEW SUBDIVISION EM2")):
    ok(f"names: {raw}", id_names.spelled(raw) == said and id_names.spelled(said) == said)

print(f"{len(bad)} wrong")
sys.exit(bool(bad))
