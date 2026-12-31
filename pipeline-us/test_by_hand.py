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
f = files(); f[1]["rows"][0]["systems"][0] = {"pwsid": "LA0000001", "match": "community", "places": ["Town"]}
apply(town[:1], *f, areas)
ok("a tie by name alone can be taken away too", [s["pwsid"] for s in f[1]["rows"][0]["systems"]] == ["LA0000002"])
f = files()
apply([row("LA0000002", "unmap"), row("LA0000002", "county", en="Orleans")], *f, areas)
ok("one that only a county is known for", f[0]["rows"][1]["counties_served"] == ["Orleans"] and not any(s["pwsid"] == "LA0000002" for r in f[1]["rows"] for s in r["systems"]))
# Three squares of 1 degree at 30 north: LA0000002 has the ones at 90 and 95 west, LA0000001 the one at 92.
sq = lambda x: [[x, 30], [1, 0], [0, 1], [-1, 0], [0, -1]]
def drawn():
    o = files()
    o[2] = {"transform": {"scale": [1, 1], "translate": [0, 0]}, "arcs": [sq(-92), sq(-90), sq(-95), sq(-80)], "objects": {"water": {"geometries": [
        {"type": "Polygon", "properties": {"pwsid": "LA0000001"}, "arcs": [[0]]}, {"type": "MultiPolygon", "properties": {"pwsid": "LA0000002"}, "arcs": [[[1]], [[~2]]]},
        {"type": "Polygon", "properties": {"pwsid": "LA0000003"}, "arcs": [[3]]}]}}}
    return o
f = drawn(); was = lines(f[2])
cut = [row("LA0000002", "cut", en="30.5,-94.5"), row("LA0000002", "untie", "70004")]
said = apply(cut, *f, areas)
ok("one piece of an outline goes, with its arc, and the rest stays", [len(x) for x in lines(f[2])[1:2]] == [3] and f[2]["objects"]["water"]["geometries"][1]["arcs"] == [[[1]]] and len(f[2]["arcs"]) == 3 and [lines(f[2])[0], lines(f[2])[2]] == [was[0], was[2]] and "boundary_type" in f[0]["rows"][1] and [r["zcta"] for r in f[1]["rows"]] == ["70001"] and any("piece gone" in x for x in said))
g = copy.deepcopy(f)
ok("and a second run of that changes nothing", apply(cut, *f, areas) == [] and f == g)
f = drawn(); f[0]["rows"][2]["boundary_type"] = "state_mapped"; f[1]["rows"][1]["systems"].append({"pwsid": "LA0000003", "share": .2, "match": "overlap"})
give = [row("LA0000002", "give", en="LA0000003"), row("LA0000002", "tie", "70001", "at the school", "en la escuela")]
apply(give, *f, areas)
ok("an outline and its ties go to the system they belong to", [x[0] for x in lines(f[2])] == ["LA0000001", "LA0000003"] and len(f[2]["arcs"]) == 3 and f[0]["rows"][2]["boundary_type"] == "modeled" and "boundary_type" not in f[0]["rows"][1]
   and [[(s["pwsid"], s.get("share")) for s in r["systems"]] for r in f[1]["rows"]] == [[("LA0000001", .5), ("LA0000003", .1), ("LA0000002", None)], [("LA0000003", .1)]])
g = copy.deepcopy(f)
ok("and a second run of that changes nothing, too", apply(give, *f, areas) == [] and f == g)
f = files()
more = [{**row("LA0000002", "tie", "70001", "in Town", "en Town"), "people": "0.6"}]
apply(more, *f, areas)
ok("where the map has the town, only its share of the people is added", f[1]["rows"][0]["systems"][1] == {"pwsid": "LA0000002", "share": .1, "match": "overlap", "people": .6})
g = copy.deepcopy(f)
ok("once", apply(more, *f, areas) == [] and f == g)
for name, rows in (("a cut with no point", [row("LA0000002", "cut", en="70004")]), ("a cut of a whole outline", [row("LA0000001", "cut", en="30.5,-91.5")]), ("an outline given with nothing left for the one that had it", [row("LA0000002", "give", en="LA0000003")]), ("an outline given to one that isn't there", [row("LA0000002", "give", en="LA0000009"), row("LA0000002", "tie", "70001", "a", "b")])):
    try:
        apply(rows, *drawn(), areas)
    except ValueError:
        ok(f"{name} stops it", True)
    else:
        ok(f"{name} stops it", False)
for name, rows in (("a system that isn't there", [row("LA0000009", "tie", "70002", "a", "b")]), ("a ZIP code with no area", [row("LA0000001", "tie", "79999", "a", "b")]), ("a place in one language", [row("LA0000001", "tie", "70002", "a")]), ("one off the map with nowhere to go", [row("LA0000002", "unmap")]), ("a share of people over 1", [{**row("LA0000001", "tie", "70002", "a", "b"), "people": "98"}])):
    try:
        apply(rows, *files(), areas)
    except ValueError:
        ok(f"{name} stops it", True)
    else:
        ok(f"{name} stops it", False)
print(f"{n} tests passed")
