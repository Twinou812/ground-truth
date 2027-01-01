"""Which state a ZIP code area at a state line goes to: the one its mail goes to, unless two thirds of its people live in the other one.

usage: .venv/bin/python -I pipeline-us/zip_state.py [ZIP codes to print]      (once, after zip_parts.py and before build.py; no downloads)

By land alone, 82930 (Evanston, Wyoming) opens Utah's report and 42223 (Fort Campbell, Kentucky) Tennessee's. People there write Wyoming and Kentucky.
- The mail's state is the state of most ZIP areas with the same first three digits, which is how the Postal Service hands them out. A few ZIP codes
  break that pattern (83414 is Alta, Wyoming), so where that state has less than 5 of 100 of the land, two thirds of the people have to live there.
- People by state are the 2020 Census's own count of the ZIP area on each side of the line (zip_parts.py). Until Dec 25, 2026 they were an estimate
  from tracts and land. It was fine for big ZIP areas and ran high for small ones: a tract's people live near its towns and roads, and the end at the
  state line is the empty end. Errol, New Hampshire (431 people) got 1,561, and before that five empty ZIP areas changed state on 0.3 people.
- With fewer than 50 people in all, a ZIP area stays with its land.
Nothing ever moves to a state that isn't the mail's. A move that touches a state in the app (HELD below) waits, and is
printed first, until its ZIP code is in places/zip_go.csv: line_zips.py then changes the live files.
Writes data/work/US/_split/zip-moves.json (geography.py reads it) and us-results/zip-by-people.csv, every ZIP area with land in two states.
"""
import collections, csv, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import geopandas as gpd, pandas as pd, shapely
from common import *
from states import BY_FIPS

CRS = "EPSG:5070"
STRONG = 2 / 3          # so many of the people have to live there for a ZIP area to stay in a state its mail doesn't go to
LAND = 0.05
GO = HERE / "places" / "zip_go.csv"      # ZIP areas of a live state whose move goes on: zcta, day, why
HELD = {*LIVE, "OK", "AK", "AZ", "AR", "WV", "OR", "NV", "KY", "CA", "NY", "MS", "SD", "AL", "WY", "PA", "NC", "CT", "ID", "NJ", "MT", "OH", "IL", "MA", "SC", "WI", "TN", "RI", "CO", "MO", "GA", "ME", "FL", "VT", "MD", "KS", "WA", "UT", "NH", "DE", "MN", "ND", "IA"}      # states whose files are in the app: a ZIP area moves in or out of them only with a row in zip_go.csv
FEWEST = 50             # people in the whole ZIP area


def layer(name):
    g = gpd.read_file(f"zip://{raw(name)[0]}").to_crs(CRS)
    g["geometry"] = g.make_valid()
    return g


def near_line(z, tr, pl):
    """The tracts these ZIP areas touch, the towns in those tracts, and every other tract of those towns, so a town's people can go to all of the town."""
    at = tr[tr.GEOID.isin(gpd.sjoin(tr, z[["geometry"]], predicate="intersects").GEOID)]
    pl = pl[pl.GEOID.isin(gpd.sjoin(pl, at[["geometry"]], predicate="intersects").GEOID)].reset_index(drop=True)
    more = gpd.sjoin(tr, pl[["geometry"]], predicate="intersects").GEOID
    return tr[tr.GEOID.isin(at.GEOID) | tr.GEOID.isin(more)].reset_index(drop=True), pl


def share_out(tr, pl, pop):
    """The land of these tracts in pieces (each town in each tract, then the rest of the tract), with the people of each piece."""
    tr, pl = tr[["GEOID", "geometry"]], pl[["GEOID", "geometry"]]
    # people of towns, then the rest of each tract
    town = gpd.overlay(tr.rename(columns={"GEOID": "tract"}), pl.rename(columns={"GEOID": "place"}), how="intersection", keep_geom_type=True)
    # A town's people go to its pieces by land and by how full the tract is that each piece is in, and no tract gets more people than it has. By land
    # alone, an empty edge that a city has taken in gets more people than its whole tract has, and nobody is left for the rest of the tract, 40 km away.
    size = dict(zip(tr.GEOID, tr.area))
    town["w"] = [a * pop.get(t, 0) / size[t] for t, a in zip(town.tract, town.area)]
    share = town.w / town.groupby("place").w.transform("sum")
    town["people"] = [pop.get(p, 0) * s_ if s_ == s_ else 0 for p, s_ in zip(town.place, share)]
    intown = town.groupby("tract").people.sum()
    cap = {t: min(1, pop.get(t, 0) / v) if v else 1 for t, v in intown.items()}
    town["people"] = [n_ * cap[t] for n_, t in zip(town.people, town.tract)]
    intown = town.groupby("tract").people.sum()
    bare = gpd.overlay(tr, pl[["geometry"]], how="difference", keep_geom_type=True) if len(pl) else tr.copy()
    bare["people"] = [max(0, pop.get(t, 0) - intown.get(t, 0)) for t in bare.GEOID]
    left = pd.Series(bare.area.values, index=bare.index).groupby(bare.GEOID).transform("sum")       # difference can cut a tract in pieces
    bare["people"] = bare.people * bare.area / left
    parts = pd.concat([town[["tract", "people", "geometry"]], bare.rename(columns={"GEOID": "tract"})[["tract", "people", "geometry"]]], ignore_index=True)
    parts["whole"] = parts.area
    parts = parts[parts.whole > 0]
    return parts


def decide(now, mail, land, ppl):
    """What happens to a ZIP area. now: the state it goes to by land; land and ppl: land and counted people per state."""
    tot = sum(ppl.values())
    share = lambda st: ppl.get(st, 0) / tot if tot else 0
    if mail == now:
        most = max(ppl, key=ppl.get, default=now)
        return "look at it: two thirds of the people live across the line" if tot >= FEWEST and most != now and share(most) >= STRONG else "stays"
    if not land.get(mail) or land[mail] < LAND * sum(land.values()) and share(mail) < STRONG:
        return "stays"
    if tot < FEWEST:
        return f"stays with its land: fewer than {FEWEST} people"
    return "stays, its people live there" if share(now) >= STRONG else "moves"


def main(show):
    pop = {}
    with open(raw("acsdt5y2024-b01003.dat")[0], encoding="utf-8", newline="") as f:
        for r_ in csv.DictReader(f, delimiter="|"):
            if r_["GEO_ID"][:9] in ("1400000US", "1600000US") or r_["GEO_ID"].startswith("860Z200US"):
                pop[r_["GEO_ID"][9:]] = max(0, int(float(r_["B01003_E001"] or 0)))
    assert any(len(k) == 11 for k in pop) and any(len(k) == 7 for k in pop) and any(len(k) == 5 for k in pop), "the survey file has no tracts, no towns or no ZIP areas"
    counted = collections.defaultdict(dict)
    with open(raw("zcta-by-state-2020.csv")[0], encoding="utf-8", newline="") as f:
        for r_ in csv.DictReader(f):
            if r_["state"] in BY_FIPS:
                counted[r_["zcta"]][BY_FIPS[r_["state"]]] = int(r_["people"])
    assert len(counted) > .9 * sum(len(k) == 5 for k in pop), "the count of people by ZIP area and state isn't whole"
    lower = {v["fips"] for v in INFO.values() if v["crs"] == CRS}
    cty = layer("cb_2024_us_county_500k")
    st = cty[cty.STATEFP.isin(lower)].dissolve("STATEFP").geometry
    z = layer("cb_2020_us_zcta520_500k")[["GEOID20", "geometry"]].rename(columns={"GEOID20": "zcta"})
    pts = gpd.sjoin(gpd.GeoDataFrame({"zcta": z.zcta}, geometry=z.representative_point(), crs=CRS), gpd.GeoDataFrame({"st": st.index}, geometry=st.values, crs=CRS), predicate="within")
    mail = pts.assign(z3=pts.zcta.str[:3]).groupby("z3").st.agg(lambda v: BY_FIPS[v.value_counts().index[0]]).to_dict()
    j = gpd.sjoin(z, gpd.GeoDataFrame({"st": st.index}, geometry=st.values, crs=CRS), predicate="intersects")
    n = j.groupby("zcta").st.nunique()
    z = z[z.zcta.isin(n[n > 1].index)].reset_index(drop=True)
    print(f"  {len(z):,} ZIP areas touch two states or more")
    tr = layer("cb_2024_us_tract_500k")[["GEOID", "STATEFP", "geometry"]]
    pl = layer("cb_2024_us_place_500k")[["GEOID", "STATEFP", "geometry"]]
    tr = tr[tr.STATEFP.isin(lower)]
    parts = share_out(*near_line(z, tr, pl), pop)
    hit = gpd.overlay(z, parts, how="intersection", keep_geom_type=True)
    hit["n"] = hit.people * hit.area / hit.whole
    hit["st"] = [BY_FIPS[t[:2]] for t in hit.tract]
    hit["land"] = hit.area
    hit["cty"] = [t[:5] for t in hit.tract]
    go = {r_["zcta"] for r_ in csv.DictReader(open(GO, encoding="utf-8", newline=""))}
    rows, moves = [], {}
    for q, d in hit.groupby("zcta"):
        land = d.groupby("st").land.sum()
        if len(land) < 2 or not land.sum():
            continue
        now = BY_FIPS[d.groupby("cty").land.sum().idxmax()[:2]]       # what geography.py does without this file: the county with most of the land
        m, c20 = mail.get(q[:3], now), counted.get(q, {})
        what = decide(now, m, land.to_dict(), c20)
        tot, most = sum(c20.values()), max(c20, key=c20.get, default="")
        if what == "moves" and {now, m} & HELD and q not in go:
            what = "would move, waits: a live state's file has it"
        rows.append({"zcta": q, "by_land": now, "land_share": round(land[now] / land.sum(), 3), "mail": m, "by_people": most if tot else "", "people_share": round(c20[most] / tot, 3) if tot else 0, "people_2020": tot,
                     "survey_count": pop.get(q, 0), "what": what, "people_by_state": "; ".join(f"{s} {v:,}" for s, v in sorted(c20.items(), key=lambda x: -x[1]))})
        if what == "moves":
            # the point on the map: in that state, in the piece of a town or tract where the most of them should live
            c = gpd.GeoSeries([d[d.st == m].sort_values("n").geometry.iloc[-1].representative_point()], crs=CRS).to_crs(WGS84).iloc[0]
            moves[q] = {"from": now, "to": m, "lat": round(c.y, 5), "lon": round(c.x, 5)}
    rows.sort(key=lambda r_: (r_["what"] == "stays", not {r_["by_land"], r_["mail"]} & HELD, r_["what"], -r_["people_2020"]))
    before = json.loads((SPLIT / "zip-moves.json").read_text()) if (SPLIT / "zip-moves.json").exists() else {}
    (SPLIT / "zip-moves.json").write_text(json.dumps(moves, indent=1))
    res = ROOT / "us-results"
    res.mkdir(exist_ok=True)
    with open(res / "zip-by-people.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["zcta"])
        w.writeheader()
        w.writerows(rows)
    print(f"  {len(rows):,} have land in two states: " + ", ".join(f"{k} {v}" for k, v in collections.Counter(r_["what"] for r_ in rows).items()))
    for r_ in rows:
        if r_["what"] != "stays" or r_["zcta"] in show:
            live = "TOUCHES A LIVE STATE " if {r_["by_land"], r_["mail"]} & HELD and r_["what"] != "stays" else ""
            print(f"  {live}{r_['zcta']}: {r_['by_land']} by land ({r_['land_share']:.0%}), mail {r_['mail']}, 2020 Census {r_['people_by_state'] or 'nobody'} (survey since: {r_['survey_count']:,}): {r_['what']}")
    # The test: no move without the mail's state, and none on fewer than 50 counted people or against two thirds of them.
    for q, v in moves.items():
        c = counted[q]
        assert v["to"] == mail[q[:3]] and sum(c.values()) >= FEWEST and c.get(v["from"], 0) < STRONG * sum(c.values()), f"{q} moves to {v['to']} against the count {c}"
    where = lambda v: v and (v["to"], v["lat"], v["lon"])
    changed = {q for q in moves.keys() | before.keys() if where(moves.get(q)) != where(before.get(q))}
    again = sorted({v[k] for m_ in (moves, before) for v in m_.values() for k in ("from", "to")}) if changed else []
    unused = go - moves.keys()
    if unused:
        print(f"  in places/zip_go.csv, but not moving: {' '.join(sorted(unused))}")
    print(f"  changed since the last time (the state, or only the point on the map): {len(changed)} ZIP areas ({' '.join(sorted(changed)) or 'none'}). Build these states again: {' '.join(again) or 'none'}")
    for q in show:
        if q not in {r_["zcta"] for r_ in rows}:
            print(f"  {q}: not a ZIP area with land in two states")


if __name__ == "__main__":
    main(sys.argv[1:])
