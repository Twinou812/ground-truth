"""One readable page from us-results/CANT-SHOW.md: what no state shows, what some states can't show, and one line a state.

usage: .venv/bin/python -I pipeline-us/cant_show.py [folder with CANT-SHOW.md]      (after summary.py)
Writes WHAT-EACH-STATE-CANT-SHOW.md beside it.
"""
import collections, json, os, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from states import INFO

d = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ.get("GT_ROOT") or HERE.parent) / "us-results"
some, rows = collections.defaultdict(list), []
num = lambda s: int(s.replace(",", ""))
for b in (d / "CANT-SHOW.md").read_text(encoding="utf-8").split("\n## ")[1:]:
    st, lines = b[:2], [x[2:] for x in b.split("\n")[1:] if x.startswith("- ")]
    r = {"st": st, "sys": 0, "ppl": 0, "of": 0, "tribal": 0, "empty": 0, "zips": 0, "age": 0}
    for x in lines:
        if m := re.match(r"([\d,]+) of ([\d,]+) water systems \(([\d,]+) people\)", x):
            r.update(sys=num(m[1]), of=num(m[2]), ppl=num(m[3]))
            t = re.search(r"(\d+) of them on tribal land", x)
            r["tribal"] = int(t[1]) if t else 0
        elif m := re.match(r"([\d,]+) of ([\d,]+) ZIP code areas have no", x):
            r.update(empty=num(m[1]), zips=num(m[2]))
        elif m := re.match(r"Home age is missing for ([\d,]+)", x):
            r["age"] = num(m[1])
        elif m := re.match(r"FEMA gives no (\w+(?: flood)?) rating here", x):
            some["fema " + m[1]].append(st)
        elif x.startswith("Well tests: only"):
            some["wells"].append((st, int(re.search(r"only (\d+)", x)[1])))
        elif x.startswith("Fine particles (soot"):
            some["air"].append(st)
        elif x.startswith("Fine particles are missing"):
            some["air some"].append((st, int(re.search(r"for (\d+)", x)[1])))
        elif x.startswith("Home age (lead"):
            some["age"].append(st)
        elif x.startswith("PFAS:"):
            some["pfas"].append(st)
        elif x.startswith("Flood insurance claims"):
            some["claims"].append(st)
        elif m := re.match(r"(\d+) factories and (\d+) Superfund sites have no", x):
            some["places"].append((st, int(m[1]), int(m[2])))
        elif x.startswith("EPA's service map has no"):
            some["map"].append(st)
        elif not x.startswith(("Not in this shared build", "Chance of arsenic")):
            some["other"].append((st, x))
    rows.append(r)
name = lambda s: INFO[s]["name"]
land = [s for s in some["fema coastal flood"] if s not in some["fema heat"]]
names = lambda ss: ", ".join(name(s) for s in ss)
T = lambda k: sum(r[k] for r in rows)
bl = d / "border-links.json"
line = []
if bl.exists():
    n = len(json.loads(bl.read_text(encoding="utf-8"))["zctas"])
    line = [f"- A ZIP code area that crosses a state line goes to one state, as a rule the one its mail goes to, unless most of its people live in the other. In {n:,} of them a water system from the other state serves some homes too."]
o = ["# What each state can't show", "",
     f"From the shared data for {len(rows)} states and territories. Each gap below is in the public records themselves. The numbers come from the build and change with it.", "",
     "## Missing everywhere until a state's own work is added",
     "- The state's own boil water notices and water use limits.", "- The state's own PFAS tests. EPA's 2023 to 2025 tests are in.",
     "- Oil and gas wells, and old mines.", "- Any grade the state gives its water systems.", "",
     "Texas, Louisiana, New Mexico and Oklahoma have work of their own on top of this.", "",
     "## Limits of the sources, wherever you are",
     f"- {T('sys'):,} of 49,342 community water systems, serving {T('ppl'):,} people, aren't on EPA's map in a way we can trust, and nothing in EPA's records ties them to one ZIP code. A report names each of them in its county, or in the state when EPA gives no county. Most are small." if len(rows) == 56 else f"- {T('sys'):,} community water systems, serving {T('ppl'):,} people, can't be tied to one ZIP code. A report names each of them in its county.",
     f"- {T('empty'):,} ZIP code areas have no community water system on EPA's map. Most homes there likely use wells or haul water, or their system is one of those above.",
     "- A private well shows up only as tests of other wells nearby. Nobody has tested yours unless you did.",
     "- EPA's map shows where a system says it serves, not where its pipes run.", *line, "",
     "## Missing in some places"]
if some["air"]:
    o.append(f"- **Soot and smoke in the air:** nothing for {names(some['air'])}. CDC's estimates stop at the lower 48 states.")
    o.append(f"- **Chance of arsenic in a private well:** nothing for the same places. The USGS model stops there too.")
if some["age"]:
    o.append(f"- **Age of homes, for lead paint and pipes:** nothing for {names(some['age'])}. The yearly Census survey doesn't go there.")
if some["map"]:
    o.append(f"- **EPA's map of water systems:** nothing for {names(some['map'])}. Systems there are placed by island, town or county.")
if some["pfas"]:
    o.append(f"- **PFAS:** EPA's 2023 to 2025 tests have no results for {names(some['pfas'])}.")
if some["wells"]:
    o.append("- **Well tests:** very few areas have three or more tested wells in the national database in " + ", ".join(f"{name(s)} ({n})" for s, n in some["wells"] if s not in ("TX",)) + ".")
allf = [s for s in some["fema heat"] if s in some["fema wildfire"]]
if allf:
    o.append(f"- **FEMA's ratings for heat, floods, hurricanes and wildfire:** none for {names(allf)}. FEMA says it has too little data.")
h = [s for s in some["fema heat"] if s not in allf]
if h:
    o.append(f"- **FEMA's heat rating:** none for {names(h)}.")
if land:
    o.append(f"- **Coastal flood and hurricane ratings:** FEMA gives none where they don't apply. {len(land)} states have no coastal flood rating, and {len([s for s in some['fema hurricane'] if s not in allf])} have no hurricane rating.")
if some["claims"]:
    o.append(f"- **Flood insurance claims:** none on record for {names(some['claims'])}.")
if some["places"]:
    o.append(f"- **Factories and Superfund sites:** {sum(a for _, a, _ in some['places'])} factories and {sum(b for *_, b in some['places'])} Superfund sites have no location in EPA's files, so they can't show near a home: " + ", ".join(name(s) for s, *_ in some["places"]) + ".")
if some["air some"]:
    o.append("- **Soot and smoke, a few ZIP code areas missing:** " + ", ".join(f"{name(s)} ({n})" for s, n in some["air some"]) + ".")
o += [f"- **{name(s)}:** {x}" for s, x in some["other"]]
o += ["", "## State by state", "| State | Water systems with no ZIP code | People they serve | ZIP code areas with no system on the map | ZIP code areas with no home age |", "|---|---|---|---|---|"]
for r in sorted(rows, key=lambda r: name(r["st"])):
    o.append(f"| {name(r['st'])} | {r['sys']:,}" + (f" of {r['of']:,}" if r["of"] else "") + (f", {r['tribal']} on tribal land" if r["tribal"] else "") + f" | {r['ppl']:,} | {r['empty']:,}" + (f" of {r['zips']:,}" if r["zips"] else "") + f" | {'all' if r['st'] in some['age'] else format(r['age'], ',')} |")
(d / "WHAT-EACH-STATE-CANT-SHOW.md").write_text("\n".join(o) + "\n", encoding="utf-8")
print(f"WHAT-EACH-STATE-CANT-SHOW.md: {len(rows)} states, {len(o)} lines")
