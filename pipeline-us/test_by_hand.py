"""Run: .venv/bin/python -I pipeline-us/test_by_hand.py"""
import copy, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from by_hand import NOTE, apply, lines

n = 0
def ok(name, x):
    global n
    assert x, name
    n += 1
    print("ok", name)

def files():
    sysm = lambda p, **k: {"pwsid": p, "name": p, "population": 100, "boundary_type": "modeled", **k}
    g = lambda p, i: {"type": "Polygon", "properties": {"pwsid": p}, "arcs": [[i]]}
    return [{"rows": [sysm("LA0000001"), sysm("LA0000002"), sysm("LA0000003")]},
            {"meta": {"notes": "x"}, "rows": [{"zcta": "70001", "systems": [{"pwsid": "LA0000001", "share": .5, "match": "overlap"}, {"pwsid": "LA0000002", "share": .1, "match": "overlap"}]}, {"zcta": "70004", "systems": [{"pwsid": "LA0000002", "share": .1, "match": "overlap"}]}]},
            {"arcs": [["a"], ["b"], ["c"]], "objects": {"water": {"geometries": [g("LA0000001", 0), g("LA0000002", 1), g("LA0000003", ~2)]}}}]
row = lambda p, do, z="", en="", es="": {"state": "LA", "pwsid": p, "do": do, "zip": z, "places_en": en, "places_es": es, "basis": "read"}
areas = {"70001", "70002", "70003", "70004"}

f = files()
said = apply([row("LA0000001", "tie", "70002", "Town", "el pueblo")], *f, areas)
ok("a tie goes in, in order, with its place", f[1]["rows"][1] == {"zcta": "70002", "systems": [{"pwsid": "LA0000001", "match": "zip_listed", "places": ["Town"], "places_es": ["el pueblo"]}]} and len(said) == 1 and f[1]["meta"]["notes"] == "x" + NOTE)
g = copy.deepcopy(f)
ok("a second run changes nothing", apply([row("LA0000001", "tie", "70002", "Town", "el pueblo")], *f, areas) == [] and f == g)
f = files()
apply([row("LA0000001", "tie", "70001", "Town", "el pueblo")], *f, areas)
ok("where the map reaches, the map's tie stays", f[1]["rows"][0]["systems"][0] == {"pwsid": "LA0000001", "share": .5, "match": "overlap"})
f = files(); was = lines(f[2])
apply([row("LA0000002", "unmap"), row("LA0000002", "tie", "70003", "Home", "su casa")], *f, areas)
ok("one off the map loses its outline and its ties by it, and no other does", [r["zcta"] for r in f[1]["rows"]] == ["70001", "70003"] and len(f[1]["rows"][0]["systems"]) == 1 and lines(f[2]) == [was[0], was[2]] and len(f[2]["arcs"]) == 2 and "boundary_type" not in f[0]["rows"][1] and "boundary_type" in f[0]["rows"][2])
f = files(); was = lines(f[2])
apply([row("LA0000002", "untie", "70001")], *f, areas)
ok("a tie goes from one ZIP code, and the outline stays", [len(r["systems"]) for r in f[1]["rows"]] == [1, 1] and f[1]["rows"][1]["zcta"] == "70004" and lines(f[2]) == was and "boundary_type" in f[0]["rows"][1])
f = files()
town = [row("LA0000001", "untie", "70001"), {**row("LA0000001", "tie", "70001", "in Town", "en Town"), "people": "0.98"}]
apply(town, *f, areas)
ok("a town's own system takes the place of its small share of the land", f[1]["rows"][0]["systems"] == [{"pwsid": "LA0000002", "share": .1, "match": "overlap"}, {"pwsid": "LA0000001", "match": "zip_listed", "places": ["in Town"], "places_es": ["en Town"], "people": .98}] and "boundary_type" in f[0]["rows"][0])
g = copy.deepcopy(f)
ok("and a second run of that changes nothing", apply(town, *f, areas) == [] and f == g)
f = files(); f[1]["rows"][0]["systems"][0] = {"pwsid": "LA0000001", "match": "community", "places": ["Town"]}
apply(town[1:], *f, areas)
ok("and the place of its tie by name alone", [s["match"] for s in f[1]["rows"][0]["systems"]] == ["zip_listed", "overlap"])
f = files()
apply([row("LA0000002", "unmap"), row("LA0000002", "county", en="Orleans")], *f, areas)
ok("one that only a county is known for", f[0]["rows"][1]["counties_served"] == ["Orleans"] and not any(s["pwsid"] == "LA0000002" for r in f[1]["rows"] for s in r["systems"]))
for name, rows in (("a system that isn't there", [row("LA0000009", "tie", "70002", "a", "b")]), ("a ZIP code with no area", [row("LA0000001", "tie", "79999", "a", "b")]), ("a place in one language", [row("LA0000001", "tie", "70002", "a")]), ("one off the map with nowhere to go", [row("LA0000002", "unmap")]), ("a share of people over 1", [{**row("LA0000001", "tie", "70002", "a", "b"), "people": "98"}])):
    try:
        apply(rows, *files(), areas)
    except ValueError:
        ok(f"{name} stops it", True)
    else:
        ok(f"{name} stops it", False)
print(f"{n} tests passed")
