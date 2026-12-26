"""usage: python -I pipeline-us/test_box_zips.py     (made-up rows after real cases; no files read)"""
import sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from box_zips import judge

Z3 = {"754": "TX", "786": "TX", "780": "TX", "772": "TX", "996": "AK", "874": "NM", "665": "KS", "877": "NM"}
def place(name="Town", people=5000, near3=0, speaks=9, heard=10, away=None, zips=((1.0, "11111"),)):
    return {"name": name, "people": people, "near3": near3, "speaks": speaks, "heard": heard, "away": away, "zips": [[*z, *(0, 5000)[len(z) - 2:]] for z in zips]}
def ask(q, st, places, area=None, cities=None):
    return judge(q, st, Counter(cities or {"TOWN": 10}), Z3, places, area)
n = 0
def ok(said, got, want):
    global n
    assert got == want, (said, got)
    n += 1
    print("ok", said)

nik = place("Nikiski", 4500, away=10, zips=((.97, "99611"),))
ok("99635: nearly nobody in its area, and the town in one other", ask("99635", "AK", [nik], 24)[0], {"town": "Nikiski", "to": "99611"})
ok("an area with people in it keeps its own report", ask("99635", "AK", [nik], 400)[0], None)
ok("so does one whose town is far off", ask("78055", "TX", [place("Medina", 4000, away=188)], 20)[0], None)
ok("and one that is where its town is", ask("99635", "AK", [place(away=1)], 24), (None, "fits"))
geo = [(.35, "78626"), (.34, "78628"), (.31, "78633"), (.001, "78665")]
ok("78627: no area, and the town has three", ask("78627", "TX", [place("Georgetown", 90000, zips=geo)])[0], {"town": "Georgetown", "zips": ["78626", "78628", "78633"]})
ok("a big city's own list is too long to show", ask("77210", "TX", [place("Houston", 2300000, near3=None, speaks=1, zips=[(.05, f"770{i:02d}") for i in range(20)])])[0], {"town": "Houston"})
phx = [(.09, "85085", .9, 30000), (.07, "85086", .6, 40000), *[(.03, f"850{i:02d}", 1, 30000) for i in range(3, 33)]]
ok("a big city whose middle is made of small areas gets no list, not its two largest", ask("77210", "TX", [place("Phoenix", 1600000, zips=phx)])[0], {"town": "Phoenix"})
ok("a small area that lies in the town is on the list", ask("78627", "TX", [place(zips=[(.6, "78601"), (.37, "78602"), (.02, "78603", .98, 900), (.01, "78604", .1, 900)])])[0], {"town": "Town", "zips": ["78601", "78602", "78603"]})
ok("an airport isn't", ask("78627", "TX", [place(zips=[(.5, "78601"), (.4, "78602"), (.1, "75261", .1, 0)])])[0], {"town": "Town", "zips": ["78601", "78602"]})
ok("areas that leave out much of the town are no list", ask("78627", "TX", [place(zips=[(.3, "78601"), (.3, "78602"), *[(.04, f"7861{i}", .2) for i in range(10)]])])[0], {"town": "Town"})
ok("75447: the only Ivanhoe on the map is among other numbers", ask("75447", "TX", [place("Ivanhoe", 900, near3=140)])[0], None)
ok("one address is not enough", ask("78627", "TX", [place()], cities={"TOWN": 1})[0], None)
ok("nor are addresses that name several towns", ask("78627", "TX", [place()], cities={"TOWN": 3, "OTHER": 2})[0], None)
ok("another state's numbers", ask("66516", "AK", [place()])[0], None)
ok("a small town whose addresses belong to places far away", ask("78627", "TX", [place(speaks=1)])[0], None)
ok("or to nowhere we know", ask("78627", "TX", [place(speaks=0, heard=0)])[0], None)
two = [place("Oak Hill", 800, speaks=0), place("Oak Hill", 900, speaks=10, zips=((.95, "78610"),))]
ok("two towns of one name: the one its addresses speak for", ask("78627", "TX", two)[0], {"town": "Oak Hill", "to": "78610"})
ok("two that they both speak for", ask("78627", "TX", [two[1], two[1]])[0], None)
ok("a town the Census doesn't list", ask("78627", "TX", [])[0], None)
print(f"box zips: {n} passed")
