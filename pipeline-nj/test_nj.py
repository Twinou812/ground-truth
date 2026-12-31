"""Tests for newjersey.py, nj_people.py and nj_names.py on made-up rows. Asks no server, changes nothing.

usage: .venv/bin/python -B -I pipeline-nj/test_nj.py
"""
import io, json, re, sys
from contextlib import redirect_stdout
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "pipeline-us")]
import newjersey as nj, nj_names, nj_people as P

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


real, at = nj.NJ, {"lat": 40.2, "lon": -74.6}
# ---- a new word stops the run
w = {"reportingcycle": 2022, "pathogens": "Cause", "fishconsumption_use": "Not Supporting", "assessmentunitidentifier": "NJ1", "g": None}
for name, change, word in (("another report year", {"reportingcycle": 2024}, "2024"), ("a new word about germs", {"pathogens": "Maybe"}, "Maybe"), ("a new word about eating the fish", {"fishconsumption_use": "Fine"}, "Fine")):
    nj.NJ = Raw(waters=[{**w, **change}])
    ok(f"waters: {name} stops the run", word in stops(nj.waters))
site = {"PI_NUMBER": 1, "STATUS": "Active", **at}
case = lambda n, kind, status: {"PREF_ID_NUM": n, "IEC_NUM": 1, "IEC_TYPE": kind, "RECEPTOR_STATUS": status, **at}
nj.NJ = Raw(sites=[{**site, "STATUS": "Paused"}], urgent=[])
ok("sites: a new status stops the run", "Paused" in stops(nj.sites))
nj.NJ = Raw(sites=[site], urgent=[case(1, "Noise", "In Progress")])
ok("urgent cases: a new kind stops the run", "Noise" in stops(nj.sites))
nj.NJ = Raw(sites=[site], urgent=[case(1, "Vapor Intrusion", "Waiting")])
ok("urgent cases: a new status stops the run", "Waiting" in stops(nj.sites))
nj.NJ = Raw(urgent=[case(1, "Potable Well Contamination", "In Progress"), case(2, "Potable Well Contamination", "Receptor Addressed"), case(3, "Vapor Intrusion", "In Progress"), case(4, "Potable Well Contamination", "Operations and Maintenance")])
ok("urgent cases: one the state calls taken care of isn't counted", [r["PREF_ID_NUM"] for r in nj.going("Potable Well Contamination")] == [1, 4])
nj.NJ = Raw(dams=[{"FEDERAL_ID": "NJ1", "CONDITION_ASSESSMENT": "Excellent", **at}])
ok("dams: a new rating stops the run", "Excellent" in stops(nj.dams))
nj.NJ = real
ok("a download far from the last count stops the run", "Look before going on" in stops(lambda: nj.sized("dams.json", [0] * 100)) and nj.sized("dams.json", [0] * 232))

# ---- private wells by town
ok("wells: a number, too few wells, and a test the law doesn't ask for", [nj.result(x) for x in ("13.8%, 1,174 wells sampled", nj.FEW, nj.NOT_ASKED)] == [(13.8, 1174), None, None])
ok("wells: any other words stop the run", "About 3%" in stops(lambda: nj.result("About 3%")) and "None" in stops(lambda: nj.result(None)))
town = {"MUN_CODE": "0101", "MUN_LABEL": "Made Up  Borough", **dict.fromkeys(nj.TESTS, nj.FEW)}
ok("wells: a town with no number gets no line", nj.town_lines(town) is None)
en, es = nj.town_lines({**town, "ARSENIC": "20%, 50 wells sampled"})
ok("wells: a town with one number shows it with its count, in both languages", all("Made Up Borough" in x and "20%" in x and "50" in x for x in (en, es)))
ok("wells: tests with too few wells are named, never shown as zero", "Too few wells were tested to say" in en and " 0%" not in en)

# ---- the state's credit sentence, word for word
ok("the state's credit sentence is whole", nj.CREDIT == "This report was developed using New Jersey Department of Environmental Protection Geographic Information System digital data, but this secondary product has not been verified by NJDEP and is not state-authorized or endorsed.")

# ---- who has the most people
tie = lambda p, s: {"pwsid": p, "match": "overlap", "share": s}
ws = {"rows": [{"pwsid": p, "population": n, "boundary_type": t} for p, n, t in (("BIG", 900, "provided"), ("TOWN", 800, "provided"), ("GUESS", 50, "modeled"), ("SELLS", 0, "provided"))]}
Z = lambda *s: {"rows": [{"zcta": "07000", "systems": [dict(x) for x in s]}]}


def run(z, inside, total=1000):
    o = P.mark(z, ws, {"07000": inside}, {"07000": total})
    return o, {s["pwsid"]: (s.get("inside"), s.get("open")) for s in z["rows"][0]["systems"]}


o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 200, "TOWN": 700})
ok("people: each system gets its share, and a clear first one isn't open", o == {"07000": False} and s == {"BIG": (.2, None), "TOWN": (.7, None)})
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 400, "TOWN": 500})
ok("people: two close ones leave it open, marked on the first", o == {"07000": True} and s == {"BIG": (.4, None), "TOWN": (.5, True)})
o, s = run(Z(tie("GUESS", .9), tie("TOWN", .1)), {"GUESS": 700, "TOWN": 100})
ok("people: a guessed outline in first place leaves it open", s["GUESS"] == (.7, True))
o, s = run(Z(tie("SELLS", .9), tie("TOWN", .1)), {"SELLS": 990, "TOWN": 600})
ok("people: a system that only sells to others can't be the first or the next one", o == {"07000": False} and s["SELLS"] == (.99, None))
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {})
ok("people: nobody in any outline, so nothing is written", o == {} and s == {"BIG": (None, None), "TOWN": (None, None)})
z = Z(tie("BIG", .9), tie("TOWN", .1))
run(z, {"BIG": 400, "TOWN": 500}); once = repr(z); run(z, {"BIG": 400, "TOWN": 500})
ok("people: a second run changes nothing", repr(z) == once)

for raw, said in (("ROXBURY TWP W DEPT-SKY V", "ROXBURY TOWNSHIP WATER DEPARTMENT - SKYVIEW"), ("BRIDGETON CITY WATER DEPT", "BRIDGETON CITY WATER DEPARTMENT"), ("ESTAUGH CORP T/A MEDFORD LEAS", "MEDFORD LEAS"), ("EAST WINDSOR MUA", "EAST WINDSOR MUA")):
    ok(f"names: {raw}", nj_names.spelled(raw) == said and nj_names.spelled(said) == said)

fish = json.loads((HERE / "fish-zips.json").read_text())
ok("fish: nine waters, and every ZIP code is a New Jersey one", len(fish) == 9 and all(re.fullmatch(r"0[78]\d{3}", z) for v in fish.values() for z in v))

# ---- made from another state's script: none of that state's words or links may be left
left = [f"{p.name}: {x}" for p in sorted(HERE.glob("*.py")) if p.name != "test_nj.py" for x in ("Connecticut", "ct.gov", "Idaho", "idaho.gov", "Indiana") if x in p.read_text(encoding="utf-8")]
ok(f"no other state's name or link in these scripts {left or ''}", not left)

print(f"{len(bad)} wrong")
sys.exit(bool(bad))
