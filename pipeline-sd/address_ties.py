"""South Dakota's ties by address alone: EPA's record gives a system a ZIP code, and EPA's map doesn't show the system there.

usage: .venv/bin/python -B -I pipeline-sd/address_ties.py drop <data folder> [--write]            takes away the ones that are wrong
       .venv/bin/python -B -I pipeline-sd/address_ties.py rows <data folder> <out.csv> <day>      rows for pipeline-us/places/by_hand.csv, for the ones that stay

In this state's record the ZIP code is often an office or a mailing address: many small systems around Rapid City give the ZIP code of the company that runs them (57718),
two give one in Sioux Falls, 350 miles away. A look on December 29, 2026 found 149 ties like that.
drop: where EPA's map has the system's own outline and it lies more than FAR miles from the ZIP area, the tie goes. A system must keep another ZIP area, or the script stops.
rows: the others can be right, and nothing shows that they are. They stay, last in the list, and the report says that the ZIP code may only be the mailing address.
      Run it after sd_towns.py rows, whose own rows go first: a system that by_hand.csv has already is one that sd_towns.py leaves alone.
Run drop again each time sd.py app has copied the state's files, before by_hand.py. Without --write it only says what it would do.
"""
import csv, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "pipeline-us")]
MILE = 1609.344
FAR = 3
WORDS = ("in this ZIP code, which may only be its mailing address", "en este código postal, que puede ser solo su dirección postal")
FIELDS = ["state", "pwsid", "do", "zip", "places_en", "places_es", "basis", "people"]


def by_address(ties):
    return [(q, p) for q, s in sorted(ties.items()) for p, t in s.items() if t.get("match") == "zip_listed" and not t.get("places")]


def wrong(ties, areas, lines):
    """[(ZIP area, system, miles)]: the ties by address of a system whose outline lies more than FAR miles away."""
    got = [(q, p, areas[q].distance(lines[p]) / MILE) for q, p in by_address(ties) if p in lines]
    got = [x for x in got if x[2] > FAR]
    off = {(q, p) for q, p, _ in got}
    lost = sorted({p for _, p in off if not any(p in s and (q, p) not in off for q, s in ties.items())})
    if lost:
        raise ValueError(f"these would be left with no ZIP area: {' '.join(lost)}")
    return got


def keep_rows(ties, areas, lines, taken, day):
    """Rows for the ties that stay. taken: {(system, ZIP code)} that by_hand.csv has."""
    off, out = {(q, p) for q, p, _ in wrong(ties, areas, lines)}, []
    for q, p in by_address(ties):
        if (q, p) in off or (p, q) in taken:
            continue
        why = f"EPA's outline of it lies {areas[q].distance(lines[p]) / MILE:.1f} miles from this ZIP area" if p in lines else "EPA has no outline of it"
        out.append(dict(zip(FIELDS, ("SD", p, "tie", q, *WORDS, f"only EPA's record gives this ZIP code, and it can be a mailing address; {why} (read {day})", ""))))
    return out


def main(a):
    from sd_towns import load
    write, a = "--write" in a, [x for x in a if x != "--write"]
    if not (a[:1] == ["drop"] and len(a) == 2 or a[:1] == ["rows"] and len(a) == 4 and not write):
        sys.exit(__doc__)
    folder = Path(a[1])
    ws, z, _, _, lines, ties = load(folder)
    names, areas = {r["pwsid"]: r["name"] for r in ws}, dict(zip(z.zcta, z.geometry))
    try:
        got = wrong(ties, areas, lines)
    except ValueError as e:
        sys.exit(f"STOP: {e}. Nothing was written.")
    print(f"{len(by_address(ties))} ties by address alone; {len(got)} of them, for {len({p for _, p, _ in got})} systems, are more than {FAR} miles from the system's own outline")
    if a[0] == "drop":
        for q, p, m in got:
            print(f"  out {q}: {p} {names[p]}, {m:.0f} miles away; stays in {' '.join(x for x in sorted(ties) if p in ties[x] and (x, p) not in {(g[0], g[1]) for g in got})}")
        f = folder / "zcta-water.json"
        o, off = json.loads(f.read_text(encoding="utf-8")), {(q, p) for q, p, _ in got}
        for r in o["rows"]:
            r["systems"] = [s for s in r["systems"] if (r["zcta"], s["pwsid"]) not in off]
        empty = [r["zcta"] for r in o["rows"] if not r["systems"] and ties.get(r["zcta"])]
        o["rows"] = [r for r in o["rows"] if r["zcta"] not in empty]
        print("ZIP areas left with no system:", " ".join(empty) or "none")
        if got and write:
            f.write_text(json.dumps(o, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
        print("written" if got and write else "nothing written")
        return
    with open(HERE.parent / "pipeline-us" / "places" / "by_hand.csv", encoding="utf-8", newline="") as f:
        taken = {(r["pwsid"], r["zip"]) for r in csv.DictReader(f) if r["state"] == "SD"}
    if got:
        sys.exit("STOP: run drop --write first. Nothing was written.")
    rows = keep_rows(ties, areas, lines, taken, a[3])
    with open(a[2], "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows, for {len({r['pwsid'] for r in rows})} systems")


if __name__ == "__main__":
    main(sys.argv[1:])
