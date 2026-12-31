"""Tests for me_people.py and me_names.py on made-up rows. Asks no server, changes nothing.

usage: .venv/bin/python -B -I pipeline-me/test_me.py
"""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "pipeline-us")]
import me_names, me_people as P

bad = []


def ok(name, x):
    print(("ok    " if x else "WRONG ") + name)
    if not x:
        bad.append(name)


# ---- who has the most people
tie = lambda p, s: {"pwsid": p, "match": "overlap", "share": s}
ws = {"rows": [{"pwsid": p, "population": n, "boundary_type": b} for p, n, b in (("BIG", 900, "provided"), ("TOWN", 800, "provided"), ("GUESS", 50, "modeled"))]}
Z = lambda *s: {"rows": [{"zcta": "04000", "systems": [dict(x) for x in s]}]}


def run(z, inside, total=1000):
    o = P.mark(z, ws, {"04000": inside}, {"04000": total})
    return o, {s["pwsid"]: (s.get("inside"), s.get("open")) for s in z["rows"][0]["systems"]}


o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 200, "TOWN": 700})
ok("people: each system gets its share, and a clear first one isn't open", o == {"04000": False} and s == {"BIG": (.2, None), "TOWN": (.7, None)})
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {"BIG": 400, "TOWN": 500})
ok("people: two close ones leave it open, marked on the first", o == {"04000": True} and s == {"BIG": (.4, None), "TOWN": (.5, True)})
o, s = run(Z(tie("BIG", .9), tie("TOWN", .1)), {})
ok("people: nobody in any outline, so nothing is written", o == {} and s == {"BIG": (None, None), "TOWN": (None, None)})

for raw, said in (("SAMPLE TP", "SAMPLE TRAILER PARK"), ("SAMPLE MHP LLC", "SAMPLE MOBILE HOME PARK LLC"), ("SAMPLE M H COMMUNITY", "SAMPLE MOBILE HOME COMMUNITY"), ("SAMPLE UTILITY  DISTRICT", "SAMPLE UTILITY DISTRICT"),
                  ("SAMPLE HEIGHTS- EAST", "SAMPLE HEIGHTS - EAST"), ("SAMPLE ESTATES #2", "SAMPLE ESTATES 2"), ("SAMPLE FALLS STD WATER DIST", "SAMPLE FALLS STANDARD WATER DISTRICT"), ("SAMPLE W & W DEPARTMENT", "SAMPLE W & W DEPARTMENT")):
    ok(f"names: {raw}", me_names.spelled(raw) == said and me_names.spelled(said) == said)

print(f"{len(bad)} wrong")
sys.exit(bool(bad))
