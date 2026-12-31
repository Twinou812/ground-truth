"""FEMA's ratings for heat, floods, hurricanes and wildfire, from where a ZIP code area's people live and not from its empty land.

usage, from the project's folder:  .venv/bin/python -I pipeline-us/risk_by_people.py release/public/data <state> [<state> ...] [--write] [--count] [--keep-high]

FEMA rates Census tracts. The builds gave a ZIP code area the rating of the tract with most of its land. 85338 (Goodyear, Arizona) is a suburb of Phoenix and a
stretch of desert where hardly anyone lives, and by land it got the desert's "Very Low" for heat waves. FEMA's index is about expected losses to people, homes and
crops, so an empty tract rates low wherever it is.
Now a ZIP code area gets the middle rating of its people: at least half of them live under it or a higher one, and at least half under it or a lower one (people
are the Census survey's count for each town and tract, shared out by land: by_people.py). The score is weighted by people. Not the rating with the most people:
where 40% live under Low, 30% under High and 30% under Very High, that would say Low.
Floods and wildfire go by where in the ZIP code area a home stands, so for these "people" gives the share of all its people under each of FEMA's five ratings, lowest
first, wherever some live under a higher rating than the one shown. The app says so. 85345 (Peoria, Arizona) is Moderate, and about 4 in 10 of its people live
under High or Very High.
Two exceptions:
- fewer than FEWEST people: it stays as it was, by land, and "nri_by_land" says so.
  The survey also counts each ZIP area by itself. One that is tiny and full, like a campus or a prison, can get fewer than FEWEST of its tract's people by land. Where
  the survey counts MANY or more in it, "LOOK" names it, because the app then says that hardly anyone lives there. With --count it goes by its tracts' people instead.
  States that came in before December 28, 2026 were made without --count.
- FEMA gives some of its tracts no rating for a hazard, like coastal floods away from the coast. Where at least SOME of the people live in rated tracts, the rating
  comes from those, so a risk to a part of town isn't hidden. Otherwise it says that there is none.
With --keep-high (New Jersey, December 29, 2026) a flood or wildfire rating that is high or very high by land stays as it is where a few people still live under one,
but too few for the app to name them (under SAID). Without it such a ZIP code area would lose the rating without a word. "ratings_by_people" lists the ones kept.
Only "nri" and "nri_by_land" in zcta-hazards.json change. Without --write it only prints. Running it again changes nothing. scripts/check-data.mjs asks for it.
How it checks itself: it first works the ratings out by land from the same files. If fewer than SAME of them are what the file says, it stops: then the file comes from
other data. Then it counts, for floods and wildfire, the people whose own tract is rated high or very high while the report says nothing of it. If there are more
of them by people than by land, it stops. It can't run on a file it has changed, so the old ratings are kept in us-results/risk-by-land-<state>.json, and it reads those.
"""
import json, os, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pandas as pd

HAZ = {"heat_wave": "HWAV", "riverine_flooding": "IFLD", "coastal_flooding": "CFLD", "hurricane": "HRCN", "wildfire": "WFIR"}
ORDER = ["Very Low", "Relatively Low", "Relatively Moderate", "Relatively High", "Very High"]
HIGH = ORDER[3:]
PARTS = ("riverine_flooding", "coastal_flooding", "wildfire")
FEWEST, SOME, SAME = 50, .25, .95
MANY = 500
SAID = .02              # the app names the higher part from here (src/lib/ratings.ts)
NOTE = (" FEMA ratings by people (pipeline-us/risk_by_people.py): the middle rating of the ZIP area's people, and the score weighted by people, not by land as said above. "
        "For floods and wildfire, people is the share of its people under each rating from Very Low to Very High, given where some live under a higher one. With fewer than 50 people it stays by land (nri_by_land). Where at least a quarter of the people live in tracts FEMA rates for a hazard, the rating comes from those tracts.")


def by_land(d, col):
    """The rating of the tract with most of the land, as the builds took it. d: tract, land and ratings of one ZIP area."""
    d = d.dropna(subset=[col])
    return None if d.empty else d[col].loc[d.land.idxmax()]


def by_people(d, col):
    """The middle rating: at least half of the people in rated tracts live under it or a higher one, and at least half under it or a lower one."""
    d = d.dropna(subset=[col])
    n = d.people.groupby(d[col]).sum()
    if n.empty or not n.sum():
        return None
    real = n[n.index.isin(ORDER)]
    if len(real) and real.sum() / n.sum() >= SOME:
        return next(x for x in reversed(ORDER) if sum(real.get(y, 0) for y in ORDER[ORDER.index(x):]) >= real.sum() / 2 - 1e-6)
    return n[~n.index.isin(ORDER)].idxmax()


def shares(d, col):
    """Of all the people, the share under each of the five ratings, lowest first. It adds up to less than 1 where FEMA gives some tracts none."""
    n = d.people.groupby(d[col]).sum()
    return [round(float(n.get(x, 0) / d.people.sum()), 2) for x in ORDER]


def higher(v):
    """The share of the people who live under a higher rating than the one shown, as the app says it. 0 where it says nothing."""
    p = v.get("people")
    x = sum(p[ORDER.index(v["rating"]) + 1 if v["rating"] in ORDER else 0:]) if p else 0
    return x if x >= SAID - 1e-9 else 0


def unsaid(d, col, v):
    """How many people live in a tract FEMA rates high or very high, while the report shows less and says nothing of a higher part."""
    return 0 if v.get("rating") in HIGH or higher(v) else float(d.people[d[col].isin(HIGH)].sum())


def score(d, col):
    d = d.dropna(subset=[col])
    return round(float((d[col] * d.people).sum() / d.people.sum()), 1) if d.people.sum() else None


words = lambda x: "No Rating" if x == "Not Applicable" else x


def change(rows, parts, nri, full=(), keep_high=None):
    """rows: the file's rows with the ratings by land. parts: zcta, tract, people, land. nri: FEMA's table by tract.
    Returns the new {zcta: nri}, how many ratings by land were the same as the file's, how many there were, the changes (with the share now under high or very high),
    the ZIP areas that stay by land (never one in full), and for PARTS the people in high tracts who aren't told: {hazard: [by land, by people]}.
    keep_high: a list that gets [zcta, hazard] for each high rating kept by land, or None to keep none."""
    d = parts.join(nri, on="tract")
    by = dict(tuple(d.groupby("zcta")))
    out, same, all_, moved, stay, quiet = {}, 0, 0, [], set(), {k: [0, 0] for k in PARTS}
    for r in rows:
        g, old = by.get(r["zcta"]), r.get("nri") or {}
        if g is None or not old:
            continue
        new, few = {}, g.people.sum() < FEWEST and r["zcta"] not in full
        if few:
            stay.add(r["zcta"])
        for k, v in old.items():
            c = HAZ[k]
            if v.get("rating") is not None or by_land(g, f"{c}_RISKR") is not None:
                all_ += 1
                same += words(by_land(g, f"{c}_RISKR")) == v.get("rating")
            new[k] = v
            if not few and (x := by_people(g, f"{c}_RISKR")) is not None:
                new[k] = {**v, "rating": words(x), "score": score(g, f"{c}_RISKS")}
                p = shares(g, f"{c}_RISKR")
                if k in PARTS and sum(p[ORDER.index(x) + 1 if x in ORDER else 0:]) > 0:
                    new[k]["people"] = p
                if keep_high is not None and k in PARTS and v.get("rating") in HIGH and unsaid(g, f"{c}_RISKR", new[k]):
                    keep_high.append([r["zcta"], k])
                    new[k] = v
                if new[k]["rating"] != v.get("rating"):
                    moved.append((r["zcta"], round(float(g.people.sum())), k, v.get("rating"), new[k]["rating"], sum(p[3:])))
            if k in PARTS:
                quiet[k][0] += unsaid(g, f"{c}_RISKR", v)
                quiet[k][1] += unsaid(g, f"{c}_RISKR", new[k])
        out[r["zcta"]] = new
    return out, same, all_, moved, stay, quiet


def one(folder, st, write, count=False, keep_high=False):
    import geopandas as gpd
    from by_people import pieces, sources
    from common import ALBERS, ROOT, counties, raw, raw_or_none, zread
    p, keep = folder / st / "zcta-hazards.json", ROOT / "us-results" / f"risk-by-land-{st}.json"
    j = json.loads(p.read_text(encoding="utf-8"))
    done = j["meta"].get("ratings_by_people")
    if done:
        land = json.loads(keep.read_text(encoding="utf-8"))
        for r in j["rows"]:
            r.pop("nri_by_land", None)
            if r["zcta"] in land:
                r["nri"] = land[r["zcta"]]
    z = gpd.read_file(f"zip://{raw('cb_2020_us_zcta520_500k')[0]}")
    z = z[z.GEOID20.isin({r["zcta"] for r in j["rows"]})].to_crs(ALBERS)[["GEOID20", "geometry"]].rename(columns={"GEOID20": "zcta"}).reset_index(drop=True)
    z["geometry"] = z.make_valid()
    tr, pl, pop = sources(z, counties()[0], ALBERS)
    hit = pieces(z, tr, pl, pop)
    hit["land"] = hit.area
    parts = hit.groupby(["zcta", "tract"], as_index=False).agg(people=("n", "sum"), land=("land", "sum"))
    parts = parts[parts.land / parts.groupby("zcta").land.transform("sum") >= .001]
    path, src = raw("NRI_Table_CensusTracts.zip")
    cols = {f"{h}_RISK{x}" for h in HAZ.values() for x in "RS"}
    nri = zread(path, "NRI_Table_CensusTracts.csv", dtype={"TRACTFIPS": str}, low_memory=False, usecols=lambda c: c == "TRACTFIPS" or c in cols)
    nri = nri.assign(TRACTFIPS=nri.TRACTFIPS.str.zfill(11)).set_index("TRACTFIPS")
    found = parts.tract.isin(nri.index).mean()
    here = parts.groupby("zcta").people.sum()
    full = {q: float(here.get(q, 0)) for q in z.zcta if here.get(q, 0) < FEWEST and pop.get(q, 0) >= MANY}
    if full:
        print(f"  {'Tiny and full, so by their tracts' if count else 'LOOK: these stay by land, and the app will say that hardly anyone lives there'}: " + ", ".join(f"{q} (the survey counts {pop[q]:,}, placed here {n:.1f})" for q, n in full.items()))
    if count and not all(full.values()):
        sys.exit(f"STOP {st}: nothing was written. No one was placed in {', '.join(q for q, n in full.items() if not n)}, though the survey counts people there")
    new, same, all_, moved, stay, quiet = change(j["rows"], parts, nri, full if count else (), kept := [] if keep_high else None)
    print(f"{st}: {len(j['rows']):,} ZIP areas, {found:.1%} of their tracts are in FEMA's table. By land, {same:,} of {all_:,} ratings are what the file says. By people, {len(moved):,} change in {len({m[0] for m in moved}):,} ZIP areas. {len(stay):,} stay by land")
    if found < .95 or all_ and same / all_ < SAME:
        sys.exit(f"STOP {st}: nothing was written. This file doesn't come from the same tracts or the same FEMA table")
    if kept:
        print("  high ratings kept by land, because too few people live under one for the report to say so: " + ", ".join(f"{q} {k}" for q, k in kept))
    for k in HAZ:
        m = [x for x in moved if x[2] == k]
        if m:
            up = [x for x in m if x[3] in ORDER and x[4] in ORDER and ORDER.index(x[4]) > ORDER.index(x[3])]
            high = set(HIGH)
            print(f"  {k}: {len(m):,} change, {len(up):,} of them up. Now high or very high and not before: {sum(x[4] in high and x[3] not in high for x in m):,}; the other way: {sum(x[3] in high and x[4] not in high for x in m):,}. "
                  "Most people: " + "; ".join(f"{q} ({n:,}) {a} -> {b}" for q, n, _, a, b, _ in sorted(m, key=lambda x: -x[1])[:6]))
    for k in PARTS:
        part = [higher(v) for q in new if (v := new[q].get(k))]
        lost = [x for x in moved if x[2] == k and x[3] in HIGH and x[4] not in HIGH]
        if any(quiet[k]) or any(part):
            print(f"  {k}: {sum(x > 0 for x in part):,} reports name a higher part. People in tracts rated high or very high who aren't told: {quiet[k][0]:,.0f} by land, {quiet[k][1]:,.0f} now")
        if lost:
            print("    no longer high or very high, with the share of their people who still live under one: " + ", ".join(f"{x[0]} {x[5]:.0%}" for x in sorted(lost, key=lambda x: -x[5])))
        if quiet[k][1] > quiet[k][0]:
            sys.exit(f"STOP {st}: nothing was written. For {k}, more people in high tracts would go without a word than by land")
        if any(x[5] >= SAID and not higher(new[x[0]][k]) for x in lost):
            sys.exit(f"STOP {st}: nothing was written. A ZIP area loses a high rating for {k}, and its report wouldn't say that part of it still has one")
    pm, _ = raw_or_none(f"pm25_tract_annual_{st}")                  # only for information: fine particles are still weighed by land
    if pm:
        t = pd.read_csv(pm, dtype={"ctfips": str})
        t = t[t.year == t.year.max()].assign(ctfips=lambda x: x.ctfips.str.zfill(11)).set_index("ctfips").pm25_mean
        d = parts.assign(v=parts.tract.map(t)).dropna(subset=["v"])
        d = d[d.groupby("zcta").people.transform("sum") >= FEWEST]
        w = lambda c: (d.v * d[c]).groupby(d.zcta).sum() / d[c].groupby(d.zcta).sum()
        a, b = w("land"), w("people")
        print(f"  Fine particles, only counted: by people, {int(((a - b).abs() >= .5).sum()):,} ZIP areas would move by 0.5 or more, the most by {(a - b).abs().max():.1f}; {int(((a > 9) != (b > 9)).sum()):,} would cross the yearly standard of 9")
    if not write:
        return
    keep.parent.mkdir(exist_ok=True)                                # a ZIP area that came in since the last run is still by land here
    keep.write_text(json.dumps({r["zcta"]: r["nri"] for r in j["rows"] if "nri" in r}, separators=(",", ":")), encoding="utf-8")
    for r in j["rows"]:
        if r["zcta"] in new:
            r["nri"] = new[r["zcta"]]
        if r["zcta"] in stay:
            r["nri_by_land"] = True
    j["meta"]["ratings_by_people"] = {"fema_table_pulled": src["date_pulled"][:10], **({"high_kept_by_land": kept} if kept else {})}
    if NOTE not in j["meta"].get("notes", ""):
        j["meta"]["notes"] = j["meta"].get("notes", "") + NOTE
    tmp = p.with_name(p.name + ".new")
    tmp.write_text(json.dumps(j, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
    os.replace(tmp, p)
    print(f"  wrote {st}/{p.name}")


def main(argv):
    if argv[:1] == ["--one"]:
        return one(Path(argv[1]), argv[2], "--write" in argv[3:], "--count" in argv[3:], "--keep-high" in argv[3:])
    how = [a for a in ("--write", "--count", "--keep-high") if a in argv]
    argv = [a for a in argv if a not in how]
    if len(argv) < 2:
        sys.exit(__doc__)
    for st in argv[1:]:                                             # one at a time, because the projection goes by GT_STATE
        rc = subprocess.run([sys.executable, "-I", str(Path(__file__).resolve()), "--one", str(Path(argv[0]).resolve()), st, *how], env={**os.environ, "GT_STATE": st}).returncode
        if rc:
            sys.exit(rc)


if __name__ == "__main__":
    main(sys.argv[1:])
