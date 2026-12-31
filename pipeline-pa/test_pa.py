"""Tests for pa.py and pa_people.py on made-up rows. Asks no server, changes nothing.

usage: .venv/bin/python -B -I pipeline-pa/test_pa.py
"""
import io, sys
from contextlib import redirect_stdout
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "pipeline-us")]
import pa, pa_people as P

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


real = pa.PA
# ---- old mines
h = lambda i, s, p, **k: {"SF_ID": i, "SF_STATUS": s, "SF_PRIORITY": p, "SF_TYPE": "x", **k}
at = {"lat": 41.0, "lon": -76.0}
sq = "POLYGON((-76 41, -75.9 41, -75.9 41.1, -76 41.1, -76 41))"
pa.PA = Raw(aml_points=[h("1", "Abandoned", "Health or Safety Impact", **at), h("2", "Reclamation Complete", "Health or Safety Impact", **at), h("3", "Abandoned", "Environmental Impact", **at),
                        h("4", "Abandoned", "Extreme Health or Safety Impact", **at)], aml_areas=[h("5", "Abandoned", "Health or Safety Impact", g=sq), h("6", "Abandoned", "Health or Safety Impact", g=None)])
got = pa.hazards()
ok("mines: only dangers to people that aren't marked done count, and an area becomes a point inside it", [r["SF_ID"] for r in got] == ["1", "4", "5"] and 41 < got[2]["lat"] < 41.1)
pa.PA = Raw(aml_points=[h("1", "Under Way", "Health or Safety Impact", **at)], aml_areas=[])
ok("mines: a new status stops the run", "Under Way" in stops(pa.hazards))
pa.PA = Raw(aml_points=[h("1", "Abandoned", "Priority Z", **at)], aml_areas=[])
ok("mines: a new priority stops the run", "Priority Z" in stops(pa.hazards))
# ---- streams, wells, dams: a new word stops the run
pa.PA = Raw(streams=[{"reportingcycle": 2028, "pathogens": "Cause", "g": None}], lakes=[])
ok("streams: another report year stops the run", "2028" in stops(pa.waters))
pa.PA = Raw(streams=[{"reportingcycle": 2026, "pathogens": "Maybe", "g": None}], lakes=[])
ok("streams: a new word stops the run", "Maybe" in stops(pa.waters))
pa.PA = Raw(dams=[{"NIDID": "PA1", "CONDITION_ASSESSMENT": "Excellent", **at}])
ok("dams: a new rating stops the run", "Excellent" in stops(pa.dams))
pa.PA = real
ok("streams: under a quarter mile is left out, and the least shown is one", pa.whole_miles({"a": .2, "b": .3, "c": 7.6}) == {"b": 1, "c": 8})
ok("a download far from the last count stops the run", "Look before going on" in stops(lambda: pa.sized("dams.json", [0] * 300)) and pa.sized("dams.json", [0] * 800))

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

import pa_names  # noqa: E402
for raw, said in (("PAW CEASETOWN", "PENNSYLVANIA AMERICAN WATER - CEASETOWN"), ("LCA EMMAUS CONS DIV", "LEHIGH COUNTY AUTHORITY - EMMAUS CONSECUTIVE DIVISION"), ("MUN WATER AUTH OF ALIQUIPPA", "MUNICIPAL WATER AUTHORITY OF ALIQUIPPA")):
    ok(f"names: {raw}", pa_names.spelled(raw) == said and pa_names.spelled(said) == said)
import json, tempfile  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    f = Path(d) / "water-systems.json"
    def put(*r): f.write_text(json.dumps({"rows": [{"pwsid": p, "name": "X", "lead_copper": {"lead_90th_ppb": v}} for p, v in r]}))
    put(("PA4110043", 30037000), ("PA0000001", 12))
    pa.lead(d)
    first = f.read_text()
    pa.lead(d)
    ok("lead: the result that can't be real goes, others stay, twice is the same", [r["lead_copper"] for r in json.loads(first)["rows"]] == [None, {"lead_90th_ppb": 12}] and f.read_text() == first)
    put(("PA0000002", 2000000))
    ok("lead: a new impossible result stops, so a person reads it", stops(lambda: pa.lead(d)))

print(f"{len(bad)} wrong")
sys.exit(bool(bad))
