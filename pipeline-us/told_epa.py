"""Puts a water system in the ZIP codes it told EPA it serves, where EPA's service map draws it far too small, and keeps the list of each ZIP code in the order of its people.

usage: .venv/bin/python -B -I pipeline-us/told_epa.py <data folder> <XX> <ucmr_zips.csv> <out.csv> "<day, like Dec 29, 2026>" <found.csv> <own.csv>
       changes no state's files: it writes rows for places/by_hand.csv, says what they would do, and <out.csv>.order.csv has the numbers behind the order

For Alabama nearly every outline is EPA's own computer model. It puts a town's system at the town, about right. But it draws many county and rural authorities as a tiny
spot: Butler County's 14,052 people on 3.9 square km, and Madison's 54,114 on 0.1. The ZIP codes around it then named other systems, or none.
A system in EPA's PFAS testing (UCMR 5, 2023 to 2025) told EPA which ZIP codes it serves. Tried on systems that have a map, that list agreed for 97.7 of 100 (test_rules.py).
WHERE. 1. A town's own system (own_table below) is named in the ZIP areas where the town's people live, by own_towns.py's rule for Mississippi.
2. A modeled system gets a tie in each ZIP area of its own list where the map doesn't have it. Not where the ZIP area's middle is more than FAR miles from the outline:
   that is only named, for a person to look at.
3. Where the map gives it only a sliver (under SLIVER of the land) of a ZIP area on its list, and the outline is far too small for its people (over CROWDED to a square
   mile), the share of the land says something false. That tie goes, and one by the list comes.
4. found.csv (places/found-XX.csv, made by a person from the systems' own pages) is used for a system that gave EPA no list. kind "add" puts its ZIP codes beside the list.
5. A system drawn far too small that gave no list, and that is no town's own, stays where its spot is, with a tie that says so in place of the share.
ORDER. The app puts a ZIP code's list in order by the share of the land or, where a row gives it, the share of the people ("people"), whichever is larger. In every ZIP area where
a row comes in, and in every one with a town's own system, each system gets that number the same way (served below):
   the people of its own town who live there, by the Census survey, and its other people shared out over its ZIP areas: by how many people live there outside the towns that
   have their own system, and by how near its outline is. Never more than those people outside the towns.
It is an estimate, and only for the order: no report shows it. The list then stands from the system that may serve the most people of the ZIP area down. A town's own comes first
unless another may serve OWN times as many people there as live in the town. "people" holds that number, or a bit more than the land share of the ones that may serve fewer, so that land without homes doesn't
turn the order round. Systems that the map has get a row for this only where the order would be another one without it.
A LIST THAT LEAVES IT OUT. A system that gave EPA a list without this ZIP area, and that is here only by EPA's computer or by a sliver of land, stands behind every system that has
the ZIP area on its own list and behind a town's own (doubts below), however large it is. Where its own town's people live, only behind one that lists it and has more people in its own town. EPA put Redstone Arsenal's spot in Laceys Spring, across the river, and its 44,472 people
stood first there. Tried on the states with maps that utilities drew: of 3,258 ZIP areas with one that lists it and one whose list leaves it out, the one that lists it has more of
the land in 85 of 100, in 81 where the other one's list is too small for its people, and in 77 where the other one has ten times the people. A system that gave no list at all isn't
put behind: there it was about even.
Of two that both list the ZIP area, the one that EPA's record puts in its county stands before one from another county, unless that one may serve OWN times as many. Tried the same
way: under twice as many, the one from the county has more of the land in 73 to 79 of 100; from there on it is only about 60, so the number decides.
Systems from across the state line (neighbors.json, where the folder has one) count too, by their share of the land.
Nothing is taken off the map but a town's own system that stands miles from its town (own_towns.py). A system that by_hand.csv has already is left alone.
"""
import collections, csv, json, math, os, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAR, SLIVER, CROWDED = 25, .10, 1800
NEAR, HOME, LEAST, OWN = 6, 3, .01, 2      # NEAR: miles from its outline at which a ZIP area counts half. HOME: how much more its own post office's ZIP area counts
LIVES, SOME = .05, .05      # LIVES: from this share of a ZIP area's people on, a town is really there. SOME: a system that may serve less than this puts no other one behind it
REACH = 8                                              # miles from a town to the outline of a system with the town's name. Farther away it is another place of that name
FIELDS = ["state", "pwsid", "do", "zip", "places_en", "places_es", "basis", "people"]
SPOT = ("in this ZIP code, where EPA's map has only a small spot for it", "en este código postal, donde el mapa de la EPA solo tiene un punto pequeño para él")
SAID = ("in this ZIP code, on the list that the system itself gave EPA", "en este código postal, en la lista que el propio sistema dio a la EPA")
TAIL = re.compile(r"(?:^|[\s,.&-])(?:THE|OF|AND|&|CITY|TOWN|0F|TE|WATER|WATERWORKS|WTR|W|WW|WS|WORKS|WKS|SYSTEM|SYSTEMS|SYS|SEWER|SEWERAGE|S|SB|GAS|ELECTRIC|BOARD|BOAD|BD|WWB|WWSB|WSB|UB|UTILITY|UTILITIES|UTILLITIES|UTILIIES|UTITLIES|UTIL|"
                  r"MUNICIPAL|DEPARTMENT|DEPT|SERVICE|SERVICES|COMMISSION|COMMISSIONERS|COMM|AUTHORITY|AUTH|WA|INC|LLC|CO|COMPANY|CORP|FIRE|PROTECTION|PROT|PRO|F|P|A|FPA|FPD|DISTRICT|O|DB|ALABAMA|W&S|S&W|WS&FPA)\.?$")
OURS = re.compile(r"\b(?:CITY|TOWN) (?:OF|0F|O)\b|\bOF (?:THE )?(?:CITY|TOWN)\b|\bBOARD\b|\bBD\b|\bWWS?B\b|\bUB\b")


def under(tie, limit):
    """Is this a tie by EPA's map with less than that share of the land? The files round it to two places, so 0.0 is one, and none at all isn't."""
    return bool(tie) and tie.get("match") == "overlap" and tie.get("share") is not None and tie["share"] < limit


def told(folder, path, systems):
    got = collections.defaultdict(set)
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["PWSID"] in systems:
                got[r["PWSID"]].add(r["ZIP"])
    return got


def town_in(name, places=()):
    """The place in a system's name: GREENVILLE of "GREENVILLE, THE WWB OF THE CITY OF", FAIRHOPE of "CITY OF FAIRHOPE", PELL CITY of "PELL CITY WATER WORKS". The longest one
    that is among places, or what is left when every word like WATER or BOARD is off, which can be no town at all."""
    n = " ".join(name.upper().replace("(", ",").split())
    n = re.sub(r"^(?:THE )?(?:W(?:ATER)? ?(?:W(?:ORKS)?)?[A-Z &]*? OF (?:THE )?)?(?:CITY|TOWN) OF ", "", n)
    n = re.sub(r"^(?:THE )", "", n).split(",")[0].split("/")[0]
    n = re.sub(r"^(ST|MT)\.? ", lambda m: {"ST": "SAINT ", "MT": "MOUNT "}[m[1]], n).strip(" .")
    if re.search(r"\b(?:COUNTY|CO\.?)(?: |$)(?!$)", n) and not re.search(r"WATER CO\.?$", n):
        return ""                                  # MADISON CO WATER is the county's, not Madison's
    while n not in places and (m := TAIL.search(n)) and m.start():
        n = n[:m.start()].strip(" .,&-")
    return n


def own_table(systems, places, away, hand):
    """{system: (town's id, name)}: whose own system is it? places: {NAME: [(id, name)]}. away(p, id): miles from its outline or its ZIP areas to the town, None if it has neither.
    hand: rows of own.csv: pwsid or name, town ("" for none; "A|B" for the first that is on the map), why. One system to a town: a city's or town's by its name first, then
    a board's, then the largest. Returns the table and what to say."""
    table, said, by = {}, [], collections.defaultdict(list)
    fixed = {}
    for h in hand:
        for p, r in systems.items():
            if h["pwsid"] == p or not h["pwsid"] and " ".join(r["name"].upper().split()).startswith(h["name"]):
                fixed[p] = h
    for p, r in sorted(systems.items()):
        n = town_in(r["name"], places)
        if p in fixed:
            n = next((x.upper() for x in fixed[p]["town"].split("|") if x.upper() in places), "")
            if fixed[p]["town"] and not n:
                said.append(f"LOOK {p} {r['name']}: no place on the Census map is named {fixed[p]['town']}")
        if n not in places:
            continue
        gap = sorted((m, i) for i, m in ((i, away(p, t[0])) for i, t in enumerate(places[n])) if m is not None)
        if not gap or gap[0][0] > REACH:
            said.append(f"LOOK another {n.title()}? {p} {r['name']} ({r.get('population') or 0:,} people) is " + (f"{gap[0][0]:.0f} miles from the town" if gap else "in no place we know") + ", so it isn't taken for the town's own")
            continue
        t = places[n][gap[0][1]]
        up = r["name"].upper()
        rank = 0 if p in fixed else 1 if re.search(r"\b(?:CITY|TOWN) (?:OF|0F|O)\b|\bOF (?:THE )?(?:CITY|TOWN)\b", up) else 2 if OURS.search(up) else 3 if "AUTH" not in up else 4
        by[t].append((-1 if (r.get("population") or 0) >= 100 else 0, rank, -(r.get("population") or 0), p))
    for t, ps in sorted(by.items(), key=lambda x: x[0][1]):
        ps.sort()
        table[ps[0][3]] = t
        if len(ps) > 1:
            said.append(f"two for {t[1]}: {ps[0][3]} {systems[ps[0][3]]['name']} is taken, and not " + ", ".join(f"{x[3]} {systems[x[3]]['name']} ({-x[2]:,})" for x in ps[1:]))
    return table, said


def served(systems, reach, gap, people, in_town, table, home):
    """{(system, ZIP area): (share of its people that live in the system's own town, share it may serve)}. reach: {system: ZIP areas}. gap(p, q): miles from the outline.
    people: {ZIP area: people}. in_town: {(town, ZIP area): people}. home: {system: ZIP area of the post office it is named for}."""
    owned, rest = {t[0] for t in table.values()}, dict(people)
    for (t, q), n in in_town.items():
        if t in owned:
            rest[q] = rest.get(q, 0) - n
    out = {}
    for p, zs in reach.items():
        t = table[p][0] if p in table else None
        mine = {q: in_town.get((t, q), 0) for q in zs}
        left = max(0, (systems[p].get("population") or 0) - sum(n for (x, _), n in in_town.items() if x == t))
        w = {q: max(0, rest.get(q, 0)) * (HOME if home.get(p) == q else 1) / (1 + (gap(p, q) / NEAR) ** 2) for q in zs}
        all_ = sum(w.values())
        for q in zs:
            n = people.get(q, 0)
            if n:
                more = min(max(0, rest.get(q, 0)), left * w[q] / all_ if all_ else 0)
                out[p, q] = (min(1, mine[q] / n), min(1, (mine[q] + more) / n))
    return out


def doubts(here, listed, left_out, live, may, land, modeled, at_home=(), abroad=()):
    """{system: the ones it must stand behind} in one ZIP area, for each system whose own list leaves it out and that only EPA's computer, or a sliver of land, puts there.
    It stands behind those with the ZIP area on their own list, and behind a town's own where LIVES or more of the people live in the town. If LIVES or more live in its own town,
    then only behind one that lists the ZIP area and has more of the people in its town.
    at_home, abroad: the ones that EPA's record puts in this ZIP area's county, and only in others. Of two that both list it, one from abroad stands behind one at home, unless it may
    serve OWN times as many. here: the systems. listed, left_out: which of them have a list with it, and without it.
    live, may, land: as in numbers()."""
    out = {p for p in here if p in left_out and (p in modeled or land.get(p, 0) < SLIVER)}
    town = {p for p in here if live.get(p, 0) >= LIVES}
    sure = {p for p in here if may.get(p, 0) >= SOME and (p in listed or p in town)}
    wait = {p: {x for x in sure & set(listed) if live.get(x, 0) > live[p]} if p in town else sure - {p} for p in out}
    for p in sorted(sure & set(listed) & set(abroad)):
        if p not in town and (p in modeled or land.get(p, 0) < SLIVER):
            wait[p] = {x for x in sure & set(listed) & set(at_home) if may[p] < OWN * may[x]}
    return {p: w for p, w in wait.items() if w}


def ranks(may, own, doubt=None):
    """The systems of one ZIP area from the last to the first. doubt: what doubts() returns. may: {system: share of the people it may serve}. own: {system: share that live in its own town}: that is a count, and
    may an estimate that doesn't know who has a well. So a town's own goes by OWN times its count where that is more."""
    left, out, doubt = sorted(may, key=lambda p: (max(may[p], OWN * own.get(p, 0)), own.get(p, 0), may[p], p)), [], doubt or {}
    while left:
        out.append(left.pop(max(i for i, p in enumerate(left) if not doubt.get(p, set()) & set(left))))
    return out[::-1]


def numbers(may, own, land, doubt=None):
    """Returns {system: what goes in the column "people"}, so that the larger of it and the land puts them in the order of ranks(), and "people" alone does too.
    land: {system: share of the land by the map}, only the ones it has."""
    out, top = {}, 0
    for p in ranks(may, own, doubt):
        out[p] = top = round(min(1, max(.98 * may[p], land.get(p, 0), top + .001)), 4)
    return out


def in_order(may, own, land, doubt=None):
    """Do they stand so already, with a number only for those without land? By both rules the app has had: the larger number, or half of the people first."""
    v = {p: x for p, x in numbers(may, own, land, doubt).items() if p not in land}
    up = ranks(may, own, doubt)
    for part in (lambda p: max(land.get(p, 0), v.get(p, 0)), lambda p: 1 + v[p] if v.get(p, 0) >= .5 else max(land.get(p, 0), v.get(p, 0))):
        if any(part(a) >= part(b) for a, b in zip(up, up[1:])):
            return False
    return True


def rows_for(st, systems, ties, zips, size, gap, lists, found, skip, day, table, town_rows, people, in_town, home, next_door=None, county=None, counties_of=None):
    """county: {ZIP area: its county}. counties_of: {system: the counties in EPA's record}. next_door: {ZIP area: {system of the next state: share of the land}}. size: {system: square miles of its outline}. gap(p, q): miles from its outline to the ZIP area's middle. town_rows: own_towns.py's rows. The rest as in served().
    Returns the rows, what to say, the numbers and a count."""
    rows, said, n = [], [], collections.Counter()
    row = lambda p, do, q, en="", es="", basis="": rows.append(dict(zip(FIELDS, (st, p, do, q, en, es, basis, ""))))
    for r in town_rows:
        # a row that only gives the order comes again below, with everybody's number
        if r["do"] != "tie" or "only for the order" not in r["basis"]:
            rows.append({**{k: "" for k in FIELDS}, **r, "state": st, "people": ""})
    n["rows for towns' own systems"] = len(rows)
    off = {r["pwsid"] for r in rows if r["do"] == "unmap"}
    where = collections.defaultdict(dict)
    for q, s in ties.items():
        for p, t in s.items():
            if not (p in off and t.get("match") == "overlap"):
                where[p][q] = t
    done = {(r["pwsid"], r["zip"]) for r in rows}
    now = {p: set(where[p]) for p in systems}
    for r in rows:
        if r["do"] == "untie":
            now[r["pwsid"]].discard(r["zip"])
    for r in rows:
        if r["do"] == "tie":
            now[r["pwsid"]].add(r["zip"])
    for p, r in sorted(systems.items(), key=lambda x: -(x[1].get("population") or 0)):
        if p in skip:
            n["left alone, by_hand.csv has them"] += 1
            continue
        pop, f = r.get("population") or 0, found.get(p)
        hand = [q for q in (f or {}).get("zips", "").split() if q in zips] if f and f["kind"] in ("zip", "add") else []
        mine = {q for q in lists.get(p, ()) if q in zips}
        drawn = p in size and r.get("boundary_type") == "modeled"
        crowd = pop / max(size.get(p, 0), .02) > CROWDED
        name = f"{p} {r['name']} ({pop:,} people)"
        new, small, far = [], [], []
        if mine and drawn:
            for q in sorted(mine):
                have = where[p].get(q)
                if (p, q) in done:
                    continue
                if have is None:
                    g = gap(p, q)
                    (far if g > FAR else new).append((q, g))
                elif under(have, SLIVER) and crowd:
                    small.append((q, have.get("share") or 0))
            for q, _ in small:
                row(p, "untie", q, basis=f"EPA's computer drew {pop:,} people on {size[p]:.1f} square miles, so its share of the land says too little; the system's own list takes its place (worked out {day})")
            for q in sorted([q for q, _ in new] + [q for q, _ in small]):
                row(p, "tie", q, *SAID, f"on the list of ZIP codes the system gave EPA for its PFAS tests (UCMR 5); EPA's computer drew its {pop:,} people on {size[p]:.1f} square miles (worked out {day})")
                now[p].add(q)
            if new or small:
                n["systems with a row by their list"] += 1
                said.append(f"{name}, {size[p]:.1f} sq mi: new in {' '.join(f'{q} ({g:.0f} mi)' for q, g in new) or 'none'}" + (f"; by its list in place of a sliver in {' '.join(q for q, _ in small)}" if small else "") + f"; before in {' '.join(sorted(where[p])) or 'none'}")
            for q, g in far:
                said.append(f"LOOK left out, {g:.0f} miles from its outline: {q} for {name}")
        if hand and (f["kind"] == "add" or not mine):
            more = [q for q in hand if q not in now[p] or f["kind"] == "add" and under(where[p].get(q), LEAST) and (p, q) not in done and q not in mine]
            for q in more:
                if q in where[p]:
                    row(p, "untie", q, basis=f"EPA's map has less than 1 percent of this ZIP area for it, and its own pages or records place it here (worked out {day})")
                row(p, "tie", q, "in " + f["serves_en"], "en " + f["serves_es"], f["basis"])
                now[p].add(q)
            if more:
                n["placed by found.csv"] += 1
                said.append(f"by hand: {name} in {' '.join(more)} ({f['serves_en']}); before in {' '.join(sorted(where[p])) or 'none'}")
        if drawn and not mine and crowd and pop >= 500 and not hand and p not in table:
            here = {q: t.get("share") or 0 for q, t in where[p].items() if under(t, SLIVER)}
            here = {q: v for q, v in here.items() if len(where[p]) == len(here) and v >= max(here.values()) / 2}
            for q in sorted(here):
                row(p, "untie", q, basis=f"EPA's computer drew {pop:,} people on {size[p]:.2f} square miles, so its share of the land says too little (worked out {day})")
                row(p, "tie", q, *SPOT, f"it gave EPA no list of ZIP codes, and EPA's computer drew its {pop:,} people on {size[p]:.2f} square miles here (worked out {day})")
            n["drawn too small, with no list"] += 1
            said.append(f"drawn too small and gave no list: {name}, {size[p]:.2f} sq mi, " + (f"said so in {' '.join(sorted(here))}" if here else f"LOOK left as it is in {' '.join(sorted(where[p])) or 'none'}"))
        if not now[p] and pop:
            said.append(f"still in no ZIP area: {name}")
    # the order: everybody's number, in every ZIP area that a row or a town's own system touches
    tied = {(r["pwsid"], r["zip"]): r for r in rows if r["do"] == "tie"}
    full = {p: {q for q in now[p] if (p, q) in tied or not under(where[p].get(q), LEAST)} | ({q for q in now[p] if in_town.get((table[p][0], q))} if p in table else set()) for p in systems}
    # a town's own system with no list: only the ZIP areas of its town get its other people
    for p in set(table) - set(lists):
        full[p] = {q for q in full[p] if in_town.get((table[p][0], q), 0) >= .05 * people.get(q, 0)} or full[p]
    got = served(systems, full, gap, people, in_town, table, home)
    touched = {q for _, q in tied} | {q for p in table for q in now[p] if in_town.get((table[p][0], q))}
    owned, wild = {t[0] for t in table.values()}, dict(people)
    for (t, q), m in in_town.items():
        if t in owned:
            wild[q] = wild.get(q, 0) - m
    modeled = {p for p, r in systems.items() if r.get("boundary_type") == "modeled"}
    has = lambda p, q: q in lists.get(p, ()) or q in (found.get(p) or {}).get("zips", "").split()
    counties_of, county = counties_of or {}, county or {}
    homes = lambda q, here: ({p for p in here if county.get(q) in counties_of.get(p, ())}, {p for p in here if counties_of.get(p) and county.get(q) not in counties_of[p]})
    doubt_in = lambda q, here, live, may, land: doubts(here, {p for p in here if has(p, q)}, {p for p in here if lists.get(p) and not has(p, q)}, live, may, land, modeled, *homes(q, here))
    # a ZIP area that no row touches keeps the map's order, but not where the first one there stands behind another by the lists
    for q in set(zips) - touched:
        land = {p: where[p][q].get("share") or 0 for p in systems if q in now[p] and p not in skip and where[p][q].get("match") == "overlap"}
        g = {p: got.get((p, q), (0, 0)) for p in land}
        if land and max(land, key=land.get) in doubt_in(q, land, {p: x[0] for p, x in g.items()}, {p: x[1] for p, x in g.items()}, land):
            touched.add(q)
    for q in sorted(touched):
        here = []
        for p in sorted(systems):
            if q in now[p] and p not in skip:
                if (p, q) not in tied and where[p][q].get("match") == "community":
                    said.append(f"LOOK {q}: {p} {systems[p]['name']} is there by its town's name only, so the app puts it after the ones on the map; it may serve {got.get((p, q), (0, 0))[1]:.0%}")
                else:
                    here.append(p)
        may = {p: got.get((p, q), (0, 0))[1] for p in here}
        live = {p: got.get((p, q), (0, 0))[0] for p in here}
        land = {p: where[p][q].get("share") or 0 for p in here if (p, q) not in tied and where[p][q].get("match") == "overlap"}
        # systems across the state line: the app puts them in by their share of the land, and no row of ours can change that. We take the land for the share of the people outside the towns
        for p, share in (next_door or {}).get(q, {}).items():
            land[p], live[p] = share, 0
            may[p] = min(1, share * max(0, wild.get(q, 0)) / people[q]) if people.get(q) else 0
        # one under 1 percent of the land gets a tie of its own in place of the share, or the app would only name it under the list
        lifted = {p for p in here if p in land and land[p] < LEAST and may[p] >= .05}
        doubt = doubt_in(q, here, live, may, land)
        fine, v = in_order(may, live, {p: x for p, x in land.items() if p not in lifted}, doubt), numbers(may, live, land, doubt)
        up = [p for p in ranks(may, live, doubt) if p in here]
        plain = [p for p in ranks(may, live) if p in here]
        if up and up[-1] != plain[-1]:
            said.append(f"by the lists, {q}: {up[-1]} {systems[up[-1]]['name']} ({may[up[-1]]:.0%}) comes first and not {plain[-1]} {systems[plain[-1]]['name']} ({may[plain[-1]]:.0%}), by its own list or its county")
        # the first one of ours has the 1 for itself. One that the map gives all of the land gets no number of its own: JOB141 has the app go by the people where two are alike
        whole = [p for p in up[:-1] if v[p] == 1 and p in land]
        for p in up[:-1]:
            if v[p] == 1 and p not in land:
                v[p] = .999
        if whole:
            said.append(f"LOOK {q}: the map gives all of the land to {' and '.join(whole)}, and {up[-1]} comes first, because it may serve more people there")
        for p in here:
            if p in whole:
                continue
            if (p, q) in tied:
                tied[p, q]["people"] = max(.001, v[p])
            elif p in land and (not fine or p in lifted):
                if p in lifted:
                    row(p, "untie", q, basis=f"its share of the land here is under 1 percent, so the report would only name it under the list (worked out {day})")
                place = (f"in {table[p][1]}", f"en {table[p][1]}") if p in table and in_town.get((table[p][0], q)) else SPOT
                row(p, "tie", q, *place, f"EPA's map has it here. By our estimate it may serve about {may[p]:.0%} of this ZIP area's people: only for the order of the list (worked out {day})")
                rows[-1]["people"] = max(.001, v[p])
                n["rows only for the order"] += 1
    for p in sorted(off):
        lost = sorted(q for q, s in ties.items() if p in s and q not in now[p])
        if lost:
            said.append(f"LOOK {p} {systems[p]['name']} is off the map, and with its outline it goes out of " + " ".join(f"{q} ({ties[q][p].get('share')})" for q in lost))
    return rows, said, got, n


def outline_size(lines):
    from own_towns import MILE
    return {p: g.area / MILE ** 2 for p, g in lines.items()}


def main(argv):
    if len(argv) != 7:
        sys.exit(__doc__)
    folder, st, day = Path(argv[0]), argv[1], argv[4]
    os.environ["GT_STATE"] = st
    sys.path.insert(0, str(HERE))
    import geopandas as gpd, shapely
    from by_people import pieces, sources
    from common import ALBERS, WGS84, counties, raw
    from own_towns import FAR as TOWN_FAR, MILE, outlines, rows_for as town_rows_for
    from states import INFO
    read = lambda f: json.loads((folder / f).read_text(encoding="utf-8"))
    table_of = lambda f: list(csv.DictReader(open(f, encoding="utf-8", newline="")))
    systems = {r["pwsid"]: r for r in read("water-systems.json")["rows"]}
    ties = {r["zcta"]: {s["pwsid"]: s for s in r["systems"]} for r in read("zcta-water.json")["rows"]}
    zips = {r["zcta"]: (r["lat"], r["lon"]) for r in read("zcta.json")["rows"]}
    lists = told(folder, argv[2], systems)
    if len(lists) < 50:
        sys.exit(f"STOP: only {len(lists)} systems of {st} have a list")
    found = {r["pwsid"]: r for r in table_of(argv[5])}
    for p in sorted(set(found) - set(systems)):
        print(f"  LOOK {p} of found.csv isn't among this state's systems")
    hand = table_of(HERE / "places" / "by_hand.csv")
    if list(hand[0]) != FIELDS:
        sys.exit(f"STOP: by_hand.csv has other columns: {list(hand[0])}")
    skip = {r["pwsid"] for r in hand if r["state"] == st}
    z = gpd.read_file(f"zip://{raw('cb_2020_us_zcta520_500k')[0]}")
    z = z[z.GEOID20.isin(zips)].to_crs(ALBERS)[["GEOID20", "geometry"]].rename(columns={"GEOID20": "zcta"}).reset_index(drop=True)
    z["geometry"] = z.make_valid()
    if set(z.zcta) != set(zips):
        sys.exit(f"STOP: not on the Census map: {sorted(set(zips) - set(z.zcta))[:20]}")
    tr, pl, pop = sources(z, counties()[0], ALBERS)
    hit = pieces(z, tr, pl, pop)
    people = hit.groupby("zcta").n.sum().to_dict()
    in_town = {k: float(v) for k, v in hit[hit.town.notna()].groupby(["town", "zcta"]).n.sum().items() if v >= 1}
    flat = outlines(read("water-boundaries.json"))
    lines = dict(zip(flat, gpd.GeoSeries(list(flat.values()), crs=WGS84).to_crs(ALBERS).make_valid()))
    at = dict(zip(zips, gpd.GeoSeries(gpd.points_from_xy([v[1] for v in zips.values()], [v[0] for v in zips.values()]), crs=WGS84).to_crs(ALBERS)))
    area, town = dict(zip(z.zcta, z.geometry)), dict(zip(pl.GEOID, pl.geometry))
    memo = {}

    stray = {}                   # {system whose outline is in the wrong place: its town}

    def gap(p, q):
        if (p, q) not in memo:
            memo[p, q] = (town[stray[p]] if p in stray else lines[p]).distance(at[q]) / MILE if p in lines else 0
        return memo[p, q]
    on = {p: {q for q in lists.get(p, ()) if q in zips} | {q for q, s in ties.items() if p in s} | set((found.get(p) or {}).get("zips", "").split()) & set(zips) for p in systems}

    def away(p, t):
        near = [lines[p].distance(town[t]) / MILE] if p in lines else []
        near += [0 if in_town.get((t, q), 0) >= 1 else area[q].distance(town[t]) / MILE for q in lists.get(p, ()) if q in zips] or [area[q].distance(town[t]) / MILE for q in on[p]]
        return min(near) if near else None
    places = collections.defaultdict(list)
    for g, m in zip(pl.GEOID, pl.NAME):
        if g[:2] == INFO[st]["fips"]:
            places[re.sub(r"^(ST|MT)\.? ", lambda k: {"ST": "SAINT ", "MT": "MOUNT "}[k[1]], m.upper())].append((g, m))
    own = table_of(argv[6])
    table, said0 = own_table(systems, places, away, own)
    home = {p: h["zip"] for h in own if h["zip"] for p, r in systems.items() if h["pwsid"] == p or not h["pwsid"] and " ".join(r["name"].upper().split()).startswith(h["name"])}
    modeled = {p for p, r in systems.items() if r.get("boundary_type") == "modeled"}
    for p in [p for p in table if p in lines and p not in modeled]:
        if (m := lines[p].distance(town[table[p][0]]) / MILE) > TOWN_FAR:        # own_towns.py would take it off the map
            said0.append(f"LOOK {p} {systems[p]['name']}: not EPA's computer but the utility or the state drew it {m:.0f} miles from {table[p][1]}, so it isn't taken for the town's own")
            del table[p]
    town_rows, said1 = town_rows_for(table, hit, z, town, lines, {}, ties, skip, day, {}, modeled)
    stray.update({r["pwsid"]: table[r["pwsid"]][0] for r in town_rows if r["do"] == "unmap"})
    next_door = {}
    if (folder / "neighbors.json").exists():
        next_door = {r["zcta"]: {s["pwsid"]: s.get("share") or 0 for s in r["systems"]} for r in read("neighbors.json").get("zctas", [])}
    print(f"{len(next_door)} ZIP areas have systems from across the state line")
    flat_name = lambda x: re.sub(r"[^A-Z]", "", re.sub(r"^ST\.? ", "SAINT ", x.upper()))
    county, counties_of = {r["zcta"]: flat_name(r["county_name"]) for r in read("zcta.json")["rows"]}, collections.defaultdict(set)
    for r in table_of(Path(argv[2]).with_name("geo.csv")):           # EPA's record of the places a system serves, beside its lists
        if r["COUNTY_SERVED"]:
            counties_of[r["PWSID"]].add(flat_name(r["COUNTY_SERVED"]))
    odd = {c for p in systems for c in counties_of.get(p, ())} - set(county.values())
    if odd:
        print(f"  LOOK counties in EPA's record that no ZIP area has: {sorted(odd)}")
    rows, said, got, n = rows_for(st, systems, ties, zips, outline_size(lines), gap, lists, found, skip, day, table, town_rows, people, in_town, home, next_door, county, counties_of)
    print(f"{len(table)} systems are a town's own: " + ", ".join(f"{systems[p]['name']} = {t[1]}" for p, t in sorted(table.items(), key=lambda x: x[1][1])))
    rest = [r for p, r in sorted(systems.items(), key=lambda x: x[1]["name"]) if p not in table]
    print(f"{len(rest)} aren't taken for one: " + ", ".join(f"{r['name']} ({r.get('population') or 0:,})" for r in rest))
    for x in said0 + said1 + said:
        print("  " + x)
    rows.sort(key=lambda r: (r["pwsid"], r["do"] != "unmap", r["zip"], r["do"] == "tie"))
    with open(argv[3], "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    with open(argv[3] + ".order.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["zip", "pwsid", "town", "in_town", "may_serve", "people_in_zip"])
        for (p, q), (a, b) in sorted(got.items(), key=lambda x: (x[0][1], -x[1][1])):
            w.writerow([q, p, table[p][1] if p in table and in_town.get((table[p][0], q)) else "", round(a, 3), round(b, 3), round(people.get(q, 0))])
    do = collections.Counter(r["do"] for r in rows)
    print(f"{st}: {len(lists)} systems gave a list. {len(rows)} rows: {do['tie']} ties, {do['untie']} unties, {do['unmap']} off the map. " + "; ".join(f"{k}: {v:,}" for k, v in n.items()))
    empty = [q for q in zips if not ties.get(q)]
    filled = {r["zip"] for r in rows if r["do"] == "tie"} & set(empty)
    print(f"{st}: {len(empty)} ZIP areas had no system, {len(filled)} of them get one, {len(empty) - len(filled)} still have none")


if __name__ == "__main__":
    main(sys.argv[1:])
