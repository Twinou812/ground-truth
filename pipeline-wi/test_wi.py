"""Tests for wi.py, wi_people.py and wi_names.py on made-up rows. Asks no server, changes nothing.

usage: .venv/bin/python -B -I pipeline-wi/test_wi.py
"""
import io, sys
from contextlib import redirect_stdout
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "pipeline-us")]
import wi, wi_names, wi_people as P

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


real = wi.WI
W = lambda status, pollutant, all_: {"ASSESSMENT_UNIT_SEQ_NO": 1, "IMPAIRED_WATER_STATUS": status, "IMPAIRED_WATER_POLLUTANT": pollutant, "ALL_IMPAIRMENTS": all_}
GERM = "Recreational Restrictions - Pathogens"
ok("waters: germs count when the state names one", wi.germs(W("303d Listed", "E. coli", GERM)) and wi.germs(W("TMDL Approved", "PCBs, Fecal Coliform", "PCBs, " + GERM)))
ok("waters: phosphorus alone isn't a germ", not wi.germs(W("303d Listed", "Total Phosphorus", GERM)) and not wi.germs(W("303d Listed", "E. coli", "Low DO")))
ok("waters: one taken off the list doesn't count, unless it is still on for something", not wi.germs(W("Water Delisted", "E. coli", GERM)) and wi.germs(W("Water Delisted, 303d Listed", "E. coli", GERM)))
ok("lakes: too much algae, by either of the state's words", wi.algae(W("303d Listed", None, "Excess Algal Growth")) and wi.algae(W("303d Listed", None, "Recreational Restrictions - Blue Green Algae")) and not wi.algae(W("Delist", None, "Excess Algal Growth")))
wi.WI = Raw(dams=[{"FEDERAL_ID": "WI1", "CONDITION_ASSESSMENT": "Excellent", "LAST_INSPECTION_DATE": None, "lat": 44.0, "lon": -89.0}])
ok("dams: a new rating stops the run", "Excellent" in stops(wi.dams))
wi.WI = real
ok("a download far from the last count stops the run", "Look before going on" in stops(lambda: wi.sized("dams.json", [0] * 10)) and wi.sized("dams.json", [0] * 197))

# ---- who has the most people
tie = lambda p, s: {"pwsid": p, "match": "overlap", "share": s}
ws = {"rows": [{"pwsid": p, "population": n, "boundary_type": t} for p, n, t in (("BIG", 900, "provided"), ("TOWN", 800, "provided"), ("GUESS", 50, "modeled"), ("SELLS", 0, "provided"))]}
Z = lambda *s: {"rows": [{"zcta": "53000", "systems": [dict(x) for x in s]}]}


def run(z, inside, total=1000):
    o = P.mark(z, ws, {"53000": inside}, {"53000": total})
    return o, {s["pwsid"]: (s.get("inside"), s.get("open")) for s in z["rows"][0]["systems"]}


o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 200, "TOWN": 700})
ok("people: each system gets its share, and a clear first one isn't open", o == {"53000": False} and s == {"BIG": (.2, None), "TOWN": (.7, None)})
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 400, "TOWN": 500})
ok("people: two close ones leave it open, marked on the first", o == {"53000": True} and s == {"BIG": (.4, None), "TOWN": (.5, True)})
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

for raw, said in (("BELOIT CITY OF", "CITY OF BELOIT"), ("SAMPLE SAN DIST NO 1", "SAMPLE SANITARY DISTRICT 1"), ("SAMPLE MHP", "SAMPLE MOBILE HOME PARK"), ("OAKS THE", "THE OAKS"),
                  ("MENDOTA MENTAL HEALTH INST", "MENDOTA MENTAL HEALTH INSTITUTE"), ("COULEE CREEK ESTATES BV", "COULEE CREEK ESTATES BV")):
    ok(f"names: {raw}", wi_names.spelled(raw) == said and wi_names.spelled(said) == said)

print(f"{len(bad)} wrong")
sys.exit(bool(bad))
