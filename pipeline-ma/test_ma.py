"""Tests for massachusetts.py, ma_people.py and ma_names.py on made-up rows. Asks no server, changes nothing.

usage: .venv/bin/python -B -I pipeline-ma/test_ma.py
"""
import io, sys
from contextlib import redirect_stdout
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "pipeline-us")]
import massachusetts as ma, ma_names, ma_people as P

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


# ---- the state's test records
ok("tests: ND is zero and a number is itself", [ma.measured(x) for x in ("ND", "", None, "4.88")] == [0, 0, 0, 4.88])
ok("tests: a new word stops the run", "<2" in stops(lambda: ma.measured("<2")))
ok("average: each quarter counts once, however many tests it has", ma.yearly([("2026-01-05", 10), ("2026-04-01", 20), ("2026-04-09", 40)]) == 20)
ok("average: only the last four quarters, up to the newest test", ma.yearly([("2025-01-05", 900), ("2026-01-05", 10), ("2026-04-01", 20), ("2026-07-01", 30), ("2026-10-01", 40)]) == 25)
r = lambda d, v, c="1": {"p": "MA1", "code": c, "place": "PLANT", "day": d, "v": v}
got = ma.places([r("2026-10-01", 10), r("2026-10-01", 20), r("2020-01-01", 99, "2")], "2026-12-30")
ok("places: two results on one day count as their mean, and a place nobody has tested in two years is left out", dict(got) == {"MA1": [(15.0, 15.0, "2026-10-01")]})
ok("a new word stops the run", "Paused" in stops(lambda: ma.known("sites", {"Paused"}, {"Open"})))
ok("fish: only a stretch that fails for eating the fish counts, never one nobody checked", [ma.fish({"fishconsumption_use": u}) for u in ("Not Supporting", "Not Assessed", "Insufficient Information", "Fully Supporting")] == [True, False, False, False])
ok("streams: under a quarter mile is left out, and the least shown is one", ma.whole_miles({"a": .2, "b": .3, "c": 7.6}) == {"b": 1, "c": 8})

# ---- who has the most people
tie = lambda p, s: {"pwsid": p, "match": "overlap", "share": s}
ws = {"rows": [{"pwsid": p, "population": n, "boundary_type": t} for p, n, t in (("BIG", 900, "provided"), ("TOWN", 800, "provided"), ("GUESS", 50, "modeled"), ("SELLS", 0, "provided"))]}
Z = lambda *s: {"rows": [{"zcta": "01000", "systems": [dict(x) for x in s]}]}


def run(z, inside, total=1000):
    o = P.mark(z, ws, {"01000": inside}, {"01000": total})
    return o, {s["pwsid"]: (s.get("inside"), s.get("open")) for s in z["rows"][0]["systems"]}


o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 200, "TOWN": 700})
ok("people: each system gets its share, and a clear first one isn't open", o == {"01000": False} and s == {"BIG": (.2, None), "TOWN": (.7, None)})
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 400, "TOWN": 500})
ok("people: two close ones leave it open, marked on the first", o == {"01000": True} and s == {"BIG": (.4, None), "TOWN": (.5, True)})
o, s = run(Z(tie("GUESS", .9), tie("TOWN", .1)), {"GUESS": 700, "TOWN": 100})
ok("people: a guessed outline in first place leaves it open", s["GUESS"] == (.7, True))
o, s = run(Z(tie("SELLS", .9), tie("TOWN", .1)), {"SELLS": 990, "TOWN": 600})
ok("people: a system that only sells to others can't be the first or the next one", o == {"01000": False} and s["SELLS"] == (.99, None))
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {})
ok("people: nobody in any outline, so nothing is written", o == {} and s == {"BIG": (None, None), "TOWN": (None, None)})
z = Z(tie("BIG", .9), {"pwsid": "TOWN", "match": "community"})
o, s = run(z, {"BIG": 400, "TOWN": 500})
ok("people: a system tied by its town's name gets no share", s == {"BIG": (.4, None), "TOWN": (None, None)})
once = repr(z)
run(z, {"BIG": 400, "TOWN": 500})
ok("people: a second run changes nothing", repr(z) == once)

for raw, said in (("CHELSEA WATER DEPT. (MWRA)", "CHELSEA WATER DEPARTMENT (MWRA)"), ("SOUTH HADLEY FD #1 (MWRA)", "SOUTH HADLEY FIRE DISTRICT NO. 1 (MWRA)"), ("JAKES PATH PWS", "JAKES PATH"), ("RAYNHAM CENTER WATER DISTRICT", "RAYNHAM CENTER WATER DISTRICT")):
    ok(f"names: {raw}", ma_names.spelled(raw) == said and ma_names.spelled(said) == said)

# ---- made from other states' scripts: none of their words or links may be left
left = [f"{p.name}: {x}" for p in sorted(HERE.glob("*.py")) if p.name != "test_ma.py" for x in ("Connecticut", "ct.gov", "Illinois", "illinois.gov") if x in p.read_text(encoding="utf-8")]
ok(f"no other state's name or link in these scripts {left or ''}", not left)

print(f"{len(bad)} wrong")
sys.exit(bool(bad))
