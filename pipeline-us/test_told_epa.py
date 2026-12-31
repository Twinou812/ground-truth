"""Run: .venv/bin/python -B -I pipeline-us/test_told_epa.py      made-up land and people, no files and no network"""
import collections, copy, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import by_hand
import told_epa as t

n = 0


def is_(a, b, what):
    global n
    if a != b:
        sys.exit(f"FAIL {what}: {a!r}, not {b!r}")
    n += 1


# whose own system
P = {"MADISON", "FAIRHOPE", "PELL CITY", "YORK", "SAINT FLORIAN", "UNIONTOWN", "ANNISTON", "JACKSON", "ANDALUSIA"}
is_([t.town_in(x, P) for x in ("MADISON, THE W & WW BOARD OF THE CITY OF", "CITY OF FAIRHOPE", "PELL CITY, CITY OF", "PELL CITY WATER WORKS", "YORK WATER SYSTEM/CITY OF YORK", "ST. FLORIAN WATER SYSTEM",
     "THE WW & SB OF THE CITY OF UNIONTOWN", "ANNISTON ALABAMA, THE WWSB OF THE CITY O", "JACKSON WATER CO")], ["MADISON", "FAIRHOPE", "PELL CITY", "PELL CITY", "YORK", "SAINT FLORIAN", "UNIONTOWN", "ANNISTON", "JACKSON"], "the town in a name")
is_([t.town_in(x, P) in P for x in ("MADISON COUNTY WATER DEPARTMENT", "MADISON CO WATER", "WEST JACKSON WATER AUTHORITY", "BUHL ELROD & HOLMAN WATER AUTHORITY")], [False] * 4, "a county's or another system isn't a town's")
S = lambda name, people, kind="modeled": {"name": name, "population": people, "boundary_type": kind}
places = {"PINE": [("01A", "Pine"), ("01B", "Pine")], "OAK": [("01C", "Oak")], "POST": [("01D", "Post")]}
far = {("w1", "01A"): 90, ("w1", "01B"): 1, ("w2", "01C"): 2, ("w3", "01C"): 0, ("w4", "01C"): 0, ("w5", "01A"): 40, ("w5", "01B"): 30, ("w6", "01D"): 0}
table, said = t.own_table({"w1": S("PINE WATER WORKS", 900), "w2": S("OAK WATER AUTHORITY", 9000), "w3": S("OAK, THE WWB OF THE CITY OF", 4000), "w4": S("OAK, UTILITIES BOARD OF THE CITY OF", 32), "w5": S("PINE WATER SYSTEM", 500), "w6": S("US ARMY GARRISON", 20000)},
                          places, lambda p, x: far.get((p, x)), [{"pwsid": "w6", "name": "", "town": "Fort Post|Post", "zip": "", "why": "x"}])
is_(table, {"w1": ("01B", "Pine"), "w3": ("01C", "Oak"), "w6": ("01D", "Post")}, "the nearest town of that name, one system to a town, and a row of own.csv by the first name that is on the map")
is_(sum(x.startswith("LOOK another Pine?") for x in said) + sum("two for Oak" in x for x in said), 2, "a town of the same name elsewhere, and a second system, are said")

# how many people each may serve
people, in_town = {"1": 10000, "2": 10000, "3": 4000}, {("01A", "1"): 6000, ("01X", "2"): 5000}
sys_ = {"town": S("PINE", 7000), "county": S("X COUNTY", 6000)}
got = t.served(sys_, {"town": {"1"}, "county": {"1", "2", "3"}}, lambda p, q: {"1": 0, "2": 0, "3": 6}[q], people, in_town, {"town": ("01A", "Pine")}, {})
is_(got["town", "1"], (.6, .7), "the town's people there, and the system's other people beside them")
is_([round(got["county", q][1], 3) for q in "123"], [.15, .375, .188], "a county system's people go where people live outside such towns; a town with no system of its own counts as open land, and a ZIP area 6 miles off counts half")
is_(t.served({"a": S("A", 99999)}, {"a": {"1"}}, lambda p, q: 0, people, in_town, {"town": ("01A", "Pine")}, {})["a", "1"], (0, .4), "never more than the people outside the towns")

# the order
is_(t.ranks({"town": .3, "county": .59}, {"town": .3}), ["county", "town"], "a town's own first, when another may serve less than twice as many")
is_(t.ranks({"town": .3, "county": .61}, {"town": .3}), ["town", "county"], "but not when it may serve more than that")
old, new = (lambda s, p: max(s, p)), (lambda s, p: 1 + p if p >= .5 else max(s, p))
for may, own, land in (({"town": .8, "county": .2, "third": .1}, {"town": .8}, {"county": .9, "third": .05}), ({"a": .5, "b": .4, "c": .3}, {}, {"a": .1, "b": .6, "c": .7}), ({"a": .02, "b": .01}, {}, {"b": .97})):
    v = t.numbers(may, own, land)
    want = t.ranks(may, own)[::-1]
    for f in (old, new):
        is_(sorted(may, key=lambda p: -f(land.get(p, 0), v[p])), want, "by the app's rule and by South Dakota's, whatever the land says")
is_((t.in_order({"a": .5, "b": .2}, {}, {"a": .6, "b": .1}), t.in_order({"a": .5, "b": .2}, {}, {"b": .6}), t.in_order({"a": .5, "b": .2}, {}, {"a": .1, "b": .6})), (True, True, False), "is a row needed for the order?")

# the rows. ZIP 1 and 2 as Andalusia: the town's own on 3 percent of the land. 4 is an Army post, 5 is across the river from it.
zips = {q: (33, -87) for q in "123456"}
people = {"1": 16000, "2": 5000, "3": 3000, "4": 900, "5": 4000, "6": 2500}
in_town = {("01A", "1"): 8000, ("01A", "2"): 500, ("01P", "4"): 850}
systems = {"w1": {"pwsid": "w1", **S("ANDALUSIA, UTILITIES BOARD OF", 10000)}, "w2": {"pwsid": "w2", **S("COVINGTON COUNTY WATER AUTHORITY", 13224)}, "w3": {"pwsid": "w3", **S("US ARMY GARRISON", 20000)},
           "w4": {"pwsid": "w4", **S("HALE COUNTY WATER AUTHORITY", 9000)}, "w5": {"pwsid": "w5", **S("SPOT WATER", 4000)}, "w6": {"pwsid": "w6", **S("MAPPED COUNTY", 3000, "state_mapped")}, "w7": {"pwsid": "w7", **S("TINY", 0)}}
O = lambda p, s: {p: {"pwsid": p, "share": s, "match": "overlap"}}
ties = {"1": {**O("w1", .03), **O("w2", .004)}, "4": {**O("w3", .02)}, "5": {**O("w3", .01), **O("w6", .4)}, "6": {**O("w4", .005), **O("w5", .006)}}
size = {"w1": 5, "w2": .5, "w3": .3, "w4": .2, "w5": .1, "w6": 90}
lists = {"w1": {"1", "2"}, "w2": {"1", "2", "3"}, "w4": {"3"}}
found = {"w4": {"pwsid": "w4", "kind": "add", "zips": "6", "serves_en": "the Sawyerville area", "serves_es": "la zona de Sawyerville", "basis": "a news story"}}
table = {"w1": ("01A", "Andalusia"), "w3": ("01P", "Army Post")}
run = lambda **k: t.rows_for("AL", systems, ties, zips, size, lambda p, q: 0, k.get("lists", lists), k.get("found", found), k.get("skip", set()), "Dec 29, 2026", table, k.get("town_rows", []), people, in_town, {})
rows, said, got, cnt = run()
key = sorted((r["pwsid"], r["do"], r["zip"]) for r in rows)
is_([k for k in key if k[0] == "w2"], [("w2", "tie", "1"), ("w2", "tie", "2"), ("w2", "tie", "3"), ("w2", "untie", "1")], "a spot is replaced by the system's own list")
is_([k for k in key if k[0] == "w4"], [("w4", "tie", "3"), ("w4", "tie", "6"), ("w4", "untie", "6")], "found.csv's 'add' stands beside the list, and takes the place of less than 1 percent")
is_([k for k in key if k[0] == "w3"], [k for k in key if k[0] == "w3" and k[2] == "4"], "a post's own system that gave no list isn't put across the river by its spot")
is_([k for k in key if k[0] == "w5"], [("w5", "tie", "6"), ("w5", "untie", "6")], "another one with no list is said to be only a spot there")
is_(all(r["basis"] and (r["do"] != "tie" or r["places_en"] and r["places_es"] and 0 < r["people"] <= 1) and r["state"] == "AL" for r in rows), True, "every row says how we know, in both languages, and every tie has its number")
is_(max(collections.Counter((r["pwsid"], r["do"], r["zip"]) for r in rows).values()), 1, "no row comes twice")


def through(rows):
    """by_hand.py takes the rows: the list of each ZIP area as the app then orders it."""
    ws = {"rows": [copy.deepcopy(s) for s in systems.values()]}
    zw = {"meta": {"notes": ""}, "rows": [{"zcta": q, "systems": copy.deepcopy(list(s.values()))} for q, s in sorted(ties.items())]}
    wb = {"arcs": [], "objects": {"water": {"geometries": []}}}
    text = [{k: str(v) for k, v in r.items()} for r in rows]
    by_hand.apply(text, ws, zw, wb, set(zips))
    is_(by_hand.apply(text, ws, zw, wb, set(zips)), [], "a second run of by_hand.py changes nothing")
    return [{r["zcta"]: [s["pwsid"] for s in sorted(r["systems"], key=lambda s: -f(s.get("share") or 0, s.get("people") or 0))] for r in zw["rows"]} for f in (old, new)]


for z in through(rows):
    is_((z["1"], z["2"][0], z["4"], z["5"]), (["w1", "w2"], "w2", ["w3"], ["w6", "w3"]), "the town's own first in its town, the county's first in the country, nothing new across the river")
moved = [{"state": "MS", "pwsid": "w1", "do": "untie", "zip": "1", "places_en": "", "places_es": "", "basis": "b", "people": ""},
         {"state": "MS", "pwsid": "w1", "do": "tie", "zip": "1", "places_en": "in Andalusia", "places_es": "en Andalusia", "basis": "the town's own system", "people": .5},
         {"state": "MS", "pwsid": "w1", "do": "tie", "zip": "2", "places_en": "in Andalusia", "places_es": "en Andalusia", "basis": "EPA's outline has the town ... only for the order of the list", "people": .1}]
rows, *_ = run(town_rows=moved)
is_([r["places_en"] for r in rows if r["pwsid"] == "w1" and r["do"] == "tie"], ["in Andalusia", t.SAID[0]], "own_towns.py's rows stay, and one that is only for the order is made again")
is_(max(collections.Counter((r["pwsid"], r["do"], r["zip"]) for r in rows).values()), 1, "and none comes twice")
is_(through(rows)[0]["1"], ["w1", "w2"], "with the same order")
is_([r for r in run(skip=set(systems))[0]], [], "by_hand.csv's own systems are left alone")
whole = {**ties, "1": {**O("w1", .03), **O("w2", 1.0)}}
rows, said, *_ = t.rows_for("AL", systems, whole, zips, size, lambda p, q: 0, {}, {}, set(), "Dec 29, 2026", {"w1": ("01A", "Andalusia")}, [], people, in_town, {})
is_([(r["pwsid"], r["people"]) for r in rows if r["zip"] == "1" and r["do"] == "tie"], [("w1", 1)], "where the map gives another one all of the land, only the town's own gets a number")

def order(rows, ties, near={}):
    """The list of ZIP area 1 with these rows, by both of the app's rules. The app puts the next state's systems first where two are alike."""
    left = dict(near)
    val = {p: (s, 0) for p, s in left.items()} | {p: (s.get("share") or 0, 0) for p, s in ties["1"].items()}
    for r in rows:
        if r["zip"] == "1" and r["do"] == "untie":
            val.pop(r["pwsid"])
    for r in rows:
        if r["zip"] == "1" and r["do"] == "tie":
            val[r["pwsid"]] = (val.get(r["pwsid"], (0, 0))[0], r["people"])
    return [sorted(val, key=lambda p: (f(*val[p]), val[p][1]), reverse=True) for f in (old, new)]


go = lambda ties, table, in_town, lists={}, found={}, near=None, town_rows=[]: t.rows_for("AL", systems, ties, zips, size, lambda p, q: 0, lists, found, set(), "Dec 29, 2026", table, town_rows, people, in_town, {}, near)
fay, belk = ("01F", "Fayette"), ("01B", "Belk")
small = {"1": {**O("w1", .03), **O("w5", 0.0)}}
rows, *_ = go(small, {"w1": fay, "w5": belk}, {("01F", "1"): 7600, ("01B", "1"): 1100})
is_(order(rows, small), [["w1", "w5"]] * 2, "a small town's system that is lifted from under 1 percent of the land doesn't pass the main town's own")
zero = {"3": {**O("w4", 0.0)}, "6": {**O("w4", 0.0)}}
rows, *_ = go(zero, {}, {}, {}, found)
is_(sorted((r["do"], r["zip"]) for r in rows if r["pwsid"] == "w4"), [("tie", "6"), ("untie", "6")], "the files say 0.0 for less than half a percent, and found.csv's 'add' knows it")
full = {"1": {**O("w2", 1.0), **O("w1", .05)}}
rows, *_ = go(full, {"w1": ("01A", "Andalusia")}, {("01A", "1"): 9600}, {"w5": {"1"}})
is_([x[0] for x in order(rows, full)], ["w1", "w1"], "three systems, one with all of the land: the town's own is still first")
near = {"1": {"GA1": .75}}
rows, *_ = go({"1": O("w1", .05)}, {"w1": ("01A", "Andalusia")}, {("01A", "1"): 9600}, near=near)
is_(order(rows, {"1": O("w1", .05)}, near["1"]), [["w1", "GA1"]] * 2, "a system from across the state line with more of the land doesn't stand above the town's own")
rows, *_ = go({"1": O("w1", .05)}, {"w1": ("01A", "Andalusia")}, {("01A", "1"): 900}, near=near)
is_(order(rows, {"1": O("w1", .05)}, near["1"])[0][0], "GA1", "but does where few people live in the town")
rows, said, *_ = go({"1": {**O("w1", .05), "w5": {"pwsid": "w5", "match": "community", "places": ["X"]}}}, {"w1": ("01A", "Andalusia")}, {("01A", "1"): 900})
is_((any(r["pwsid"] == "w5" for r in rows), sum("by its town's name only" in x for x in said)), (False, 1), "one that is there by its town's name gets no number, and is said")
off_rows = [{"state": "MS", "pwsid": "w1", "do": "unmap", "zip": "", "places_en": "", "places_es": "", "basis": "b", "people": ""}, {"state": "MS", "pwsid": "w1", "do": "tie", "zip": "1", "places_en": "in Andalusia", "places_es": "en Andalusia", "basis": "b", "people": .5}]
rows, said, *_ = go({"1": O("w2", .3), "3": O("w1", .3)}, {"w1": ("01A", "Andalusia")}, {("01A", "1"): 9600}, town_rows=off_rows)
is_(sum("goes out of 3 (0.3)" in x for x in said), 1, "what an outline in the wrong place takes away is said")
# a list that leaves the ZIP area out
D = lambda here, listed, out, live={}, land={}, modeled="abc", may=None: t.doubts(list(here), set(listed), set(out), live, may or {p: .5 for p in here}, land, set(modeled))
is_(D("ab", "b", "a"), {"a": {"b"}}, "the one whose list leaves it out stands behind the one that lists it")
is_(D("ab", "b", "a", {"a": .06}), {}, "not where its own town's people live")
is_(D("ab", "b", "a", {"a": .06, "b": .2}), {"a": {"b"}}, "but there too behind one that lists it and has more people in its own town")
is_(D("ab", "", "a", {"a": .06, "b": .2}), {}, "which needs the list")
is_(D("ab", "", "a", {"b": .06}), {"a": {"b"}}, "a town's own with no list stands before it too")
is_(D("ab", "", "a", {"b": .04}), {}, "but not where next to nobody lives in the town")
is_(D("ab", "b", "a", {}, {"a": .2}, "b"), {}, "a map that a utility drew counts more than its list")
is_(D("ab", "b", "a", {}, {"a": .02}, "b"), {"a": {"b"}}, "but not a sliver of one")
is_(D("ab", "b", "a", may={"a": .9, "b": .04}), {}, "one that may serve next to nobody puts none behind it")
base, W = {"base": .97, "arab": .36, "union": .11}, {"base": {"arab"}}
is_(t.ranks(base, {}, W), ["union", "base", "arab"], "however large it is, and it stays before the ones with no list")
for land in ({}, {"base": .03}, {"base": 1, "union": .06}, {"base": .5, "arab": .1}):
    v = t.numbers(base, {}, land, W)
    is_(sorted(base, key=lambda p: max(v[p], land.get(p, 0))) if land.get("base") != 1 else sorted(base, key=lambda p: v[p])[:2], t.ranks(base, {}, W) if land.get("base") != 1 else ["union", "base"], f"the numbers put them so with the land {land}")
H = lambda may, home="b", away="a", **k: t.doubts(["a", "b"], {"a", "b"}, set(), k.get("live", {}), may, k.get("land", {}), k.get("modeled", {"a", "b"}), set(home), set(away))
is_(H({"a": .36, "b": .19}), {"a": {"b"}}, "of two that list it, the one from the county stands first")
is_(H({"a": .40, "b": .19}), {}, "not when the other one may serve twice as many")
is_(H({"a": .36, "b": .19}, live={"a": .1}), {}, "nor where the other one's own town's people live")
is_(H({"a": .36, "b": .19}, land={"a": .4}, modeled={"b"}), {}, "nor where a utility's own map shows it")
print(f"told_epa: {n} passed")
