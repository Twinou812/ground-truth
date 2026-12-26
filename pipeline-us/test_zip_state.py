"""Does zip_state.py give people to the right side of a state line? Small made-up maps and the cases that went wrong on Dec 25, 2026.

usage: .venv/bin/python -I pipeline-us/test_zip_state.py      (needs no data)
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import geopandas as gpd
from shapely.geometry import box
import zip_state as z

KM = 1000
def layer(d):
    return gpd.GeoDataFrame({"GEOID": list(d)}, geometry=[box(*(v * KM for v in b)) for b in d.values()], crs=z.CRS)

# Like Cheyenne and Carpenter: a full city tract, and a wide one with 1,500 people where the city has taken in 60 empty square km. 40 km east is Carpenter.
tr = layer({"56021000100": (0, 0, 10, 10), "56021000200": (10, 0, 80, 40)})
pl = layer({"5613900": (0, 0, 16, 10)})
pop = {"56021000100": 60000, "56021000200": 1500, "5613900": 60600}
zips = layer({"82054": (50, 0, 80, 30)})       # touches only the wide tract
near, towns = z.near_line(zips, tr, pl)
assert len(near) == 2, "the city's other tract has to be there too"
parts = z.share_out(near, towns, pop)
far = gpd.overlay(zips, parts, how="intersection")
n = (far.people * far.area / far.whole).sum()
assert 300 < n < 700, f"the far end of the wide tract gets {n:.0f} people, about 500 expected"
total = parts.groupby("tract").people.sum()
assert all(v <= pop[t] + 1 for t, v in total.items()), total.to_dict()
assert abs(total["56021000200"] - 1500) < 1

d = z.decide
assert d("WY", "WY", {"WY": 99, "CO": 1}, {"WY": 870}) == "stays"                                    # 82054 moved on 0.4 people
assert d("UT", "CO", {"UT": 60, "CO": 40}, {}).startswith("stays with its land")                      # nobody there
assert d("UT", "CO", {"UT": 60, "CO": 40}, {"UT": 1, "CO": 40}).startswith("stays with its land")     # too few people
assert d("UT", "WY", {"UT": 70, "WY": 30}, {"UT": 127, "WY": 14000}) == "moves"                       # 82930, Evanston, Wyoming
assert d("ME", "NH", {"ME": 58, "NH": 42}, {"ME": 90, "NH": 340}) == "moves"                          # 03579, Errol, New Hampshire
assert d("ND", "ND", {"ND": 63, "SD": 37}, {"ND": 182, "SD": 263}) == "stays"                         # 58439, Forbes, North Dakota
assert d("AZ", "NM", {"AZ": 39, "NM": 61}, {"AZ": 653, "NM": 3364}) == "moves"                        # 87328, Navajo, New Mexico
assert d("NM", "TX", {"NM": 82, "TX": 18}, {"NM": 890, "TX": 135}) == "stays, its people live there"
assert d("WY", "ID", {"WY": 999, "ID": 1}, {"WY": 500, "ID": 0}) == "stays"                           # 83414, Alta, Wyoming
assert d("CA", "OR", {"CA": 97, "OR": 3}, {"CA": 10, "OR": 200}) == "moves"                           # little land, nearly all the people
assert d("CO", "CO", {"CO": 60, "WY": 40}, {"CO": 100, "WY": 900}).startswith("look at it")
print("zip_state.py: all tests pass")
