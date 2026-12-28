"""Water systems placed by hand, one at a time, each from its source: put into a state's files after they are built. places/by_hand.csv has them, for every state.

usage: .venv/bin/python -I pipeline-us/by_hand.py <public/data> <XX ...> [--write]      a folder holds zcta.json, water-systems.json, zcta-water.json, water-boundaries.json
       .venv/bin/python -I pipeline-us/by_hand.py --site <folder> <XX> [--write]        one state's folder itself, like site-data/WV/site

EPA's service map is a computer model for most rural systems. It draws many as one small spot, so the ZIP code next door named other systems or none.
do=tie     the system also serves this ZIP area: match=zip_listed, with places ("in Lena"). The report says that EPA's map doesn't show it there, or only in part.
           people: only for a town's own system, the share of the ZIP area's people who live in that town (own_towns.py). The app orders the list by it.
do=untie   it doesn't serve this ZIP area, though EPA's outline reaches into it: that tie goes, the outline stays.
do=unmap   EPA draws it somewhere it isn't: its outline, the word on who drew it and its ties by that outline go. Give it a tie row, or a county row.
do=county  nothing says in which ZIP area it is, only the county: the county's reports name it apart.
Run it after a state's data is built or fetched again: the release check stops when a row isn't in the data. Without --write it only says what it would do.
A second run changes nothing. No other system, tie or outline changes: it checks that itself.
"""
import copy, csv, json, sys
from pathlib import Path

dump = lambda o: json.dumps(o, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
NAMES = ("water-systems.json", "zcta-water.json", "water-boundaries.json")
NOTE = " zip_listed with places: tied by hand (pipeline-us/places/by_hand.csv), because EPA's map doesn't show the system there, or only in part."


def flat(a):
    return [a] if isinstance(a, int) else [y for x in a for y in flat(x)]


def renumber(a, new):
    return [renumber(x, new) for x in a] if isinstance(a, list) else new[a] if a >= 0 else ~new[~a]


def lines(topo):
    """Every outline written out in full, so that two files can be compared whatever the numbers of their arcs are."""
    full = lambda a: [full(x) for x in a] if isinstance(a, list) else (topo["arcs"][a] if a >= 0 else ["back", topo["arcs"][~a]])
    return [(g["properties"]["pwsid"], g["type"], dump(full(g.get("arcs", [])))) for g in topo["objects"]["water"]["geometries"]]


def apply(rows, ws, zw, wb, areas):
    """Changes the three files in place. Returns what it did, one line each. Raises ValueError when a row can't be right."""
    known, said = {r["pwsid"]: r for r in ws["rows"]}, []
    for r in rows:
        if r["pwsid"] not in known or r["do"] not in ("tie", "untie", "unmap", "county"):
            raise ValueError(f"{r['pwsid']} {r['do']}: not one of this state's systems, or a word this script doesn't know")
        if r["do"] == "tie" and (r["zip"] not in areas or not r["places_en"] or not r["places_es"]):
            raise ValueError(f"{r['pwsid']} {r['zip']}: no such ZIP area here, or its place isn't given in both languages")
        if r["do"] == "untie" and r["zip"] not in areas:
            raise ValueError(f"{r['pwsid']} {r['zip']}: no such ZIP area here")
        if not r["basis"]:
            raise ValueError(f"{r['pwsid']}: how we know is missing")
        if r.get("people") and not (r["do"] == "tie" and 0 < float(r["people"]) <= 1):
            raise ValueError(f"{r['pwsid']} {r['zip']}: the share of people must be a number from 0 to 1, and only on a tie")
    who = lambda p: f"{p} {known[p]['name']} ({known[p]['population']:,} people)"
    off = {r["pwsid"] for r in rows if r["do"] == "unmap"}
    if off - {r["pwsid"] for r in rows if r["do"] in ("tie", "county")}:
        raise ValueError(f"{sorted(off)}: a system taken off the map needs a tie or a county")
    shapes = wb["objects"]["water"]["geometries"]
    keep = [g for g in shapes if g["properties"]["pwsid"] not in off]
    if len(keep) < len(shapes):
        used = sorted({i if i >= 0 else ~i for g in keep for i in flat(g.get("arcs", []))})
        new = {i: k for k, i in enumerate(used)}
        for g in keep:
            if "arcs" in g:
                g["arcs"] = renumber(g["arcs"], new)
        wb["arcs"], wb["objects"]["water"]["geometries"] = [wb["arcs"][i] for i in used], keep
        said += [f"off the map: {who(g['properties']['pwsid'])}" for g in shapes if g["properties"]["pwsid"] in off]
    for p in sorted(off):
        known[p].pop("boundary_type", None)
    zips = {r["zcta"]: r for r in zw["rows"]}
    before = {q: [s["pwsid"] for s in r["systems"]] for q, r in zips.items()}
    loose = {(r["pwsid"], r["zip"]) for r in rows if r["do"] == "untie"}
    for q, r in zips.items():
        for s in [s for s in r["systems"] if (s["pwsid"] in off or (s["pwsid"], q) in loose) and s.get("match") == "overlap"]:
            r["systems"].remove(s)
            said.append(f"out {q}: {who(s['pwsid'])}, share was {s.get('share')}")
    for r in rows:
        if r["do"] == "county" and known[r["pwsid"]].get("counties_served") != [r["places_en"]]:
            known[r["pwsid"]]["counties_served"] = [r["places_en"]]
            said.append(f"county {r['places_en']}: {who(r['pwsid'])}")
        if r["do"] != "tie":
            continue
        q, p = r["zip"], r["pwsid"]
        want = {"pwsid": p, "match": "zip_listed", "places": [r["places_en"]], "places_es": [r["places_es"]], **({"people": float(r["people"])} if r.get("people") else {})}
        if q not in zips:                  # in the order of the numbers; the rows that are there keep theirs
            zips[q] = {"zcta": q, "systems": []}
            zw["rows"].insert(next((i for i, x in enumerate(zw["rows"]) if x["zcta"] > q), len(zw["rows"])), zips[q])
        at = zips[q]["systems"]
        have = next((s for s in at if s["pwsid"] == p), None)
        by_name = have and have.get("match") == "community" and "people" in want       # by_town.py had it here by the town's name, with no share to order it by
        if have and not by_name and (have.get("match") != "zip_listed" or have == want):      # the map reaches it now, or an earlier run did it
            continue
        if have:
            at[at.index(have)] = want
        else:
            at.append(want)
        said.append(f"in  {q}: {who(p)}, {r['places_en']}. Before: {', '.join(before.get(q, [])) or 'no system'}")
    zw["rows"] = [r for r in zw["rows"] if r["systems"] or not before.get(r["zcta"])]
    if any(r["do"] == "tie" for r in rows) and NOTE not in zw["meta"]["notes"]:
        zw["meta"]["notes"] += NOTE
    return said


def main(argv):
    write, argv = "--write" in argv, [a for a in argv if a != "--write"]
    one = argv[:1] == ["--site"]
    argv = argv[1:] if one else argv
    if len(argv) < 2 or (one and len(argv) != 2):
        sys.exit(__doc__)
    with open(Path(__file__).resolve().parent / "places" / "by_hand.csv", encoding="utf-8", newline="") as f:
        table = list(csv.DictReader(f))
    for st in argv[1:]:
        site, rows = Path(argv[0]) if one else Path(argv[0]) / st, [r for r in table if r["state"] == st]
        if not rows:
            print(f"{st}: no row in by_hand.csv")
            continue
        text = {n: (site / n).read_text(encoding="utf-8") for n in NAMES}
        files = [json.loads(text[n]) for n in NAMES]
        for n, o in zip(NAMES, files):
            if dump(o) != text[n]:
                sys.exit(f"STOP {st}/{n} isn't written the way the pipeline writes it. Nothing was written for {st}.")
        old = copy.deepcopy(files)
        areas = {r["zcta"] for r in json.loads((site / "zcta.json").read_text(encoding="utf-8"))["rows"]}
        try:
            said = apply(rows, *files, areas)
        except ValueError as e:
            sys.exit(f"STOP {st}: {e}. Nothing was written for {st}.")
        mine, off = {r["pwsid"] for r in rows}, {r["pwsid"] for r in rows if r["do"] == "unmap"}
        others = lambda o: [r for r in o["rows"] if r["pwsid"] not in mine]
        ties = lambda o: [(r["zcta"], dump(s)) for r in o["rows"] for s in r["systems"] if s["pwsid"] not in mine]
        assert others(old[0]) == others(files[0]) and [r["pwsid"] for r in old[0]["rows"]] == [r["pwsid"] for r in files[0]["rows"]], "another system changed"
        assert ties(old[1]) == ties(files[1]), "another system's tie changed"
        assert [x for x in lines(old[2]) if x[0] not in off] == lines(files[2]), "another system's outline changed"
        changed = [n for n, o in zip(NAMES, files) if dump(o) != text[n]]
        print(f"{st}: {len(rows)} rows, {len(said)} changes" + (f" in {', '.join(changed)}" if changed else ", nothing to do"))
        for x in said:
            print("  " + x)
        if write:
            for n, o in zip(NAMES, files):
                if n in changed:
                    (site / n).write_text(dump(o), encoding="utf-8")
        elif changed:
            print("  nothing written (no --write)")


if __name__ == "__main__":
    main(sys.argv[1:])
