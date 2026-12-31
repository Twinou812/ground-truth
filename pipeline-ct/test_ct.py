"""Tests for connecticut.py, ct_people.py and ct_names.py on made-up rows. Asks no server, changes nothing.

usage: .venv/bin/python -B -I pipeline-ct/test_ct.py
"""
import io, sys
from contextlib import redirect_stdout
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "pipeline-us")]
import connecticut as ct, ct_names, ct_people as P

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


real = ct.CT
at = {"lat": 41.6, "lon": -72.7}
# ---- a new word stops the run
w = {"reportingcycle": 2024, "pathogens": "Cause", "fishconsumption_use": "Not Supporting", "assessmentunitidentifier": "CT1", "g": None}
ct.CT = Raw(streams=[{**w, "reportingcycle": 2026}], areas=[])
ok("waters: another report year stops the run", "2026" in stops(ct.waters))
ct.CT = Raw(streams=[], areas=[{**w, "pathogens": "Maybe"}])
ok("waters: a new word about germs stops the run", "Maybe" in stops(ct.waters))
ct.CT = Raw(streams=[{**w, "fishconsumption_use": "Fine"}], areas=[])
ok("waters: a new word about eating the fish stops the run", "Fine" in stops(ct.waters))
ok("fish: only a stretch that fails for eating the fish counts, never one nobody checked", [ct.fish({"fishconsumption_use": u}) for u in ("Not Supporting", "Not Assessed", "Insufficient Information", "Fully Supporting")] == [True, False, False, False])
site = lambda i, p, s, g: {"site": i, "program": p, "status": s, "stage": g, **at}
ct.CT = Raw(sites=[site(1, "tank", "Open", "Investigation Started"), site(2, "tank", "Resolved", ""), site(3, "tank", "Open", "Cleanup Complete - No LTS"), site(4, "hazard", "Open", ""), site(5, "hazard", "Escalated", "")])
ok("sites: closed cases, finished cleanups and words the state doesn't explain are left out", [[r["site"] for r in ct.still_open(p)] for p in ("tank", "hazard")] == [[1], [4]])
ct.CT = Raw(sites=[site(1, "tank", "Paused", "")])
ok("sites: a new status stops the run", "Paused" in stops(ct.sites))
ct.CT = Raw(sites=[site(1, "tank", "Open", "Cleanup Paused")])
ok("sites: a new stage stops the run", "Cleanup Paused" in stops(ct.sites))
ct.CT = Raw(dams=[{"FEDERAL_ID": "CT1", "CONDITION_ASSESSMENT": "Excellent", **at}])
ok("dams: a new rating stops the run", "Excellent" in stops(ct.dams))
ct.CT = real
ok("streams: under a quarter mile is left out, and the least shown is one", ct.whole_miles({"a": .2, "b": .3, "c": 7.6}) == {"b": 1, "c": 8})
ok("a download far from the last count stops the run", "Look before going on" in stops(lambda: ct.sized("dams.json", [0] * 100)) and ct.sized("dams.json", [0] * 282))

# ---- who has the most people
tie = lambda p, s: {"pwsid": p, "match": "overlap", "share": s}
ws = {"rows": [{"pwsid": p, "population": n, "boundary_type": t} for p, n, t in (("BIG", 900, "provided"), ("TOWN", 800, "provided"), ("GUESS", 50, "modeled"), ("SELLS", 0, "provided"))]}
Z = lambda *s: {"rows": [{"zcta": "06000", "systems": [dict(x) for x in s]}]}


def run(z, inside, total=1000):
    o = P.mark(z, ws, {"06000": inside}, {"06000": total})
    return o, {s["pwsid"]: (s.get("inside"), s.get("open")) for s in z["rows"][0]["systems"]}


o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 200, "TOWN": 700})
ok("people: each system gets its share, and a clear first one isn't open", o == {"06000": False} and s == {"BIG": (.2, None), "TOWN": (.7, None)})
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 400, "TOWN": 500})
ok("people: two close ones leave it open, marked on the first", o == {"06000": True} and s == {"BIG": (.4, None), "TOWN": (.5, True)})
o, s = run(Z(tie("GUESS", .9), tie("TOWN", .1)), {"GUESS": 700, "TOWN": 100})
ok("people: a guessed outline in first place leaves it open", s["GUESS"] == (.7, True))
o, s = run(Z(tie("SELLS", .9), tie("TOWN", .1)), {"SELLS": 990, "TOWN": 600})
ok("people: a system that only sells to others can't be the first or the next one", o == {"06000": False} and s["SELLS"] == (.99, None))
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {})
ok("people: nobody in any outline, so nothing is written", o == {} and s == {"BIG": (None, None), "TOWN": (None, None)})
z = Z(tie("BIG", .9), {"pwsid": "TOWN", "match": "community"})
o, s = run(z, {"BIG": 400, "TOWN": 500})
ok("people: a system tied by its town's name gets no share", s == {"BIG": (.4, None), "TOWN": (None, None)})
once = repr(z)
run(z, {"BIG": 400, "TOWN": 500})
ok("people: a second run changes nothing", repr(z) == once)

for raw, said in (("CTWC - NORTHERN REG-WESTERN SYSTEM", "CONNECTICUT WATER COMPANY - NORTHERN REGION - WESTERN SYSTEM"), ("SCWA, HILLCREST DIVISION (HLC)", "SOUTHEASTERN CONNECTICUT WATER AUTHORITY - HILLCREST DIVISION"),
                  ("BETHEL WATER DEPT", "BETHEL WATER DEPARTMENT"), ("GRISWOLD MHP LLC", "GRISWOLD MOBILE HOME PARK, LLC"), ("AQUARION-EASTERN FAIRFIELD COUNTY", "AQUARION - EASTERN FAIRFIELD COUNTY"),
                  ("CLC OWNERS CORPORATION", "CLC OWNERS CORPORATION"), ("WATERFORD WPCA", "WATERFORD WPCA")):
    ok(f"names: {raw}", ct_names.spelled(raw) == said and ct_names.spelled(said) == said)

# ---- made from another state's script: none of that state's words or links may be left
left = [f"{p.name}: {x}" for p in sorted(HERE.glob("*.py")) if p.name != "test_ct.py" for x in ("Indiana", "/in.gov", "www.in.gov", "IDEM") if x in p.read_text(encoding="utf-8")]
ok(f"no other state's name or link in these scripts {left or ''}", not left)

print(f"{len(bad)} wrong")
sys.exit(bool(bad))
