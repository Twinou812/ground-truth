"""usage: python -I pipeline-us/test_facilities.py     (made-up rows, and the real table)"""
import csv, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from facilities import OFF, miles, right_place
from facility_check import reasons

table = list(csv.DictReader(open(Path(__file__).resolve().parent / "places" / "facility_points.csv", encoding="utf-8")))
at = {x["name"]: (float(x["lat"]), float(x["lon"])) for x in table if x["lat"]}
JUNEAU = (58.30, -134.42)
assert 38 < miles(*JUNEAU, *at["Kensington gold mine"]) < 50 and 14 < miles(*JUNEAU, *at["Greens Creek mine"]) < 21
assert 70 < miles(66.90, -162.60, *at["Red Dog mine"]) < 92 and 15 < miles(64.84, -147.72, *at["Fort Knox mine"]) < 27
assert 28 < miles(64.04, -145.73, *at["Pogo mine"]) < 40 and 8 < miles(63.34, -142.99, *at["Manh Choh mine"]) < 14
assert 4 < miles(57.79, -152.407, *at["Coast Guard Base Kodiak"]) < 7 and 4 < miles(63.857, -148.966, *at["Usibelli coal mine"]) < 8
assert len({x["id"] for x in table}) == len(table) and all(x["basis"] and bool(x["lat"]) == bool(x["lon"]) for x in table)
print("ok each site in the table stands as far from its town as the state says, and names its source")

tri = [{"id": "99801CRLSK331CL", "lat": 58.37, "lon": -134.58}, {"id": "99737PGMNX38MIL", "lat": 64.45, "lon": -144.91}, {"id": "OTHER", "lat": 58.37, "lon": -134.58}]
moved, out = right_place(tri, table)
assert not out and [m[0] for m in moved] == ["99801CRLSK331CL"] and (tri[0]["lat"], tri[0]["lon"]) == at["Kensington gold mine"] and moved[0][2] > OFF
assert tri[1]["lat"] == 64.45 and tri[2] == {"id": "OTHER", "lat": 58.37, "lon": -134.58}
print("ok a mine at its office moves to the mine; one that is right, and any that isn't in the table, stay")

tri = [{"id": "LOST", "lat": 58.37, "lon": -134.58}, {"id": "OTHER", "lat": 58.37, "lon": -134.58}]
moved, out = right_place(tri, [*table, {"id": "LOST", "name": "A lost mine", "lat": "", "lon": "", "basis": "made up"}])
assert out == [("LOST", "A lost mine")] and not moved and [x["id"] for x in tri] == ["OTHER"]
print("ok one that nothing shows is left out and named")

f = {"industry": "Chemicals"}
assert reasons(f, {"STREET ADDRESS": "100 MAIN ST SUITE 200"}, 0, 2) and reasons(f, {"STREET ADDRESS": "PO BOX 12"}, None, None) and reasons({"industry": "Metal Mining"}, {"STREET ADDRESS": "1 MINE RD"}, 0, 2)
assert reasons(f, {"STREET ADDRESS": "1 PLANT RD"}, 30, 2) and reasons(f, {"STREET ADDRESS": "1 PLANT RD"}, 0, 40)
assert not reasons(f, {"STREET ADDRESS": "500 STEEL PLANT RD"}, 0, 3) and not reasons(f, {}, None, None)
print("ok offices, mines, other counties and other towns are listed, an ordinary plant isn't")
print("facilities: 4 passed")
