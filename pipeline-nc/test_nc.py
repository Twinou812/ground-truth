"""Tests for nc.py, nc_people.py and nc_names.py on made-up rows. Asks no server, changes nothing.

usage: .venv/bin/python -B -I pipeline-nc/test_nc.py
"""
import io, sys, zipfile
from contextlib import redirect_stdout
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "pipeline-us")]
import nc, nc_names, nc_people as P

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


real = nc.NC
at = {"lat": 35.5, "lon": -78.0}
# ---- the state's list of animal farms, a workbook with names in it
S = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


def book(title, *rows):
    words, out = [], []
    for n, r in enumerate([{"A": title}, *rows], 1):
        cells = ""
        for col, v in r.items():
            if isinstance(v, str):
                words.append(v)
                cells += f'<c r="{col}{n}" t="s"><v>{len(words) - 1}</v></c>'
            else:
                cells += f'<c r="{col}{n}"><v>{v}</v></c>'
        out.append(f'<row r="{n}">{cells}</row>')
    f = io.BytesIO()
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("xl/sharedStrings.xml", f'<sst xmlns="{S}">' + "".join(f"<si><t>{w}</t></si>" for w in words) + "</sst>")
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{S}"><sheetData>{"".join(out)}</sheetData></worksheet>')
    return f.getvalue()


day = "List of Permitted Animal Facilities: April 23, 2026"
head = {"A": "Permit Number", "B": "Farm Name", "F": "Regulated Activity", "G": "Allowable Count", "H": "Number Of Lagoons", "N": "Location Lat Num", "O": "Location Long Num"}
farm = {"A": "AWS310001", "B": "A FAMILY NAME", "F": "Swine - Feeder to Finish", "G": 3000, "H": 2, "N": 35.1, "O": -77.9}
got = nc.farm_rows(book(day, head, farm, {**farm, "A": "AWS310002", "N": 0}))
ok("farms: only the wanted columns are read, and never a name", got[0] == {"permit": "AWS310001", "animals": "Swine - Feeder to Finish", "allowed": "3000", "lagoons": "2", "lat": 35.1, "lon": -77.9} and "FAMILY" not in repr(got))
ok("farms: another list stops the run", "another list" in stops(lambda: nc.farm_rows(book(day.replace("2026", "2027"), head, farm))))
ok("farms: a moved column stops the run", "other columns" in stops(lambda: nc.farm_rows(book(day, {**head, "F": "Owner"}, farm))))
nc.NC = Raw(farms=[{"permit": "1", "animals": "Ostrich - Big", **at}])
ok("farms: a new animal stops the run", "Ostrich" in stops(nc.animals))
# ---- a new word stops the run
w = {"reportingcycle": 2022, "pathogens": "Cause", "assessmentunitidentifier": "NC1", "g": None}
nc.NC = Raw(streams=[{**w, "reportingcycle": 2024}], areas=[])
ok("waters: another report year stops the run", "2024" in stops(nc.waters))
nc.NC = Raw(streams=[], areas=[{**w, "pathogens": "Maybe"}])
ok("waters: a new word stops the run", "Maybe" in stops(nc.waters))
nc.NC = Raw(dams=[{"STATE_ID": "X-001", "CONDITION_ASSESSMENT": "Excellent", **at}], ash=[])
ok("dams: a new rating stops the run", "Excellent" in stops(nc.dams))
nc.NC = Raw(dams=[], ash=[{"Location_ID": "CCB1", "Status": "Open", **at}])
ok("coal ash: a new status stops the run", "Open" in stops(nc.dams))
nc.NC = Raw(tanks=[{"Incident_Number": "1", "Status": "Closed", **at}])
ok("tanks: a leak that isn't open stops the run", "Closed" in stops(nc.land))
c = lambda i, t, s: {"Site_ID": i, "LocType": t, "Status": s}
nc.NC = Raw(cleaners=[c("1", "Contaminated", "NFA"), c("2", "Contaminated", "Certified"), c("3", "Not A Site", "Active"), c("4", "Contaminated", "Active")])
ok("dry cleaners: only ones with pollution that the state isn't finished with", [r["Site_ID"] for r in nc.shop_rows()] == ["4"])
nc.NC = real
ok("streams: under a quarter mile is left out, and the least shown is one", nc.whole_miles({"a": .2, "b": .3, "c": 7.6}) == {"b": 1, "c": 8})
ok("a download far from the last count stops the run", "Look before going on" in stops(lambda: nc.sized("dams.json", [0] * 300)) and nc.sized("dams.json", [0] * 1555))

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

for raw, said in (("HOLLOW S/D", "HOLLOW SUBDIVISION"), ("MICRO, TOWN OF (COUNTY LINE)", "TOWN OF MICRO (COUNTY LINE)"), ("GREENSBORO, CITY OF", "CITY OF GREENSBORO"), ("CIRCLE H MHP", "CIRCLE H MOBILE HOME PARK"),
                  ("MCBRIDE`S MHP", "MCBRIDE'S MOBILE HOME PARK")):
    ok(f"names: {raw}", nc_names.spelled(raw) == said and nc_names.spelled(said) == said)

print(f"{len(bad)} wrong")
sys.exit(bool(bad))
