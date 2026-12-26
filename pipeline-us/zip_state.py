"""Which state a ZIP code area at a state line goes to: the one where most of its people live, not the one with most of its land.

usage: .venv/bin/python -I pipeline-us/zip_state.py [ZIP codes to print]      (once, before build.py; no downloads)

82930 is Evanston, Wyoming, and mostly empty land in Utah. By land it would open Utah's report, with Utah's phone numbers.
The Census Bureau has no count of people by ZIP area and state, so it is worked out from two things it does have, both from the 2020 to 2024 survey: the
people of each town, spread over the town's outline, and the other people of each tract (tracts never cross a state line), spread over the rest of it.
A ZIP area moves only when at least 55 of 100 of its people live in the other state. Where Texas, Louisiana, New Mexico or Oklahoma is one of
the two states nothing moves here: those are live or about to be, from files of their own, so the case is only listed.
Writes data/work/US/_split/zip-moves.json (geography.py reads it) and us-results/zip-by-people.csv, every ZIP area with land in two states.
"""
import collections, csv, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import geopandas as gpd, pandas as pd, shapely
from common import *
from states import BY_FIPS

CRS = "EPSG:5070"
SHARE = 0.55
HELD = {*LIVE, "OK"}          # live, or about to be, from files of their own


def layer(name):
    g = gpd.read_file(f"zip://{raw(name)[0]}").to_crs(CRS)
    g["geometry"] = g.make_valid()
    return g


def main(show):
    pop = {}
    with open(raw("acsdt5y2024-b01003.dat")[0], encoding="utf-8", newline="") as f:
        for r_ in csv.DictReader(f, delimiter="|"):
            if r_["GEO_ID"][:9] in ("1400000US", "1600000US"):
                pop[r_["GEO_ID"][9:]] = max(0, int(float(r_["B01003_E001"] or 0)))
    assert any(len(k) == 11 for k in pop) and any(len(k) == 7 for k in pop), "the survey file has no tracts or no towns"
    lower = {v["fips"] for v in INFO.values() if v["crs"] == CRS}
    cty = layer("cb_2024_us_county_500k")
    st = cty[cty.STATEFP.isin(lower)].dissolve("STATEFP").geometry
    z = layer("cb_2020_us_zcta520_500k")[["GEOID20", "geometry"]].rename(columns={"GEOID20": "zcta"})
    j = gpd.sjoin(z, gpd.GeoDataFrame({"st": st.index}, geometry=st.values, crs=CRS), predicate="intersects")
    n = j.groupby("zcta").st.nunique()
    z = z[z.zcta.isin(n[n > 1].index)].reset_index(drop=True)
    print(f"  {len(z):,} ZIP areas touch two states or more")
    tr = layer("cb_2024_us_tract_500k")[["GEOID", "STATEFP", "geometry"]]
    pl = layer("cb_2024_us_place_500k")[["GEOID", "STATEFP", "geometry"]]
    tr = tr[tr.STATEFP.isin(lower)]
    tr = tr[tr.GEOID.isin(gpd.sjoin(tr, z, predicate="intersects").GEOID)].reset_index(drop=True)
    pl = pl[pl.GEOID.isin(gpd.sjoin(pl, tr[["geometry"]], predicate="intersects").GEOID)].reset_index(drop=True)
    pl["parea"] = pl.area
    # people of towns, then the rest of each tract
    town = gpd.overlay(tr.drop(columns="STATEFP").rename(columns={"GEOID": "tract"}), pl.drop(columns="STATEFP").rename(columns={"GEOID": "place"}), how="intersection", keep_geom_type=True)
    town["people"] = [pop.get(p, 0) * a / t for p, a, t in zip(town.place, town.area, town.parea)]
    intown = town.groupby("tract").people.sum()
    bare = gpd.overlay(tr, pl[["geometry"]], how="difference", keep_geom_type=True) if len(pl) else tr.copy()
    bare["people"] = [max(0, pop.get(t, 0) - intown.get(t, 0)) for t in bare.GEOID]
    parts = pd.concat([town[["tract", "people", "geometry"]], bare.rename(columns={"GEOID": "tract"})[["tract", "people", "geometry"]]], ignore_index=True)
    parts["whole"] = parts.area
    parts = parts[parts.whole > 0]
    hit = gpd.overlay(z, parts, how="intersection", keep_geom_type=True)
    hit["n"] = hit.people * hit.area / hit.whole
    hit["st"] = [BY_FIPS[t[:2]] for t in hit.tract]
    hit["land"] = hit.area
    rows, moves = [], {}
    for q, d in hit.groupby("zcta"):
        land, ppl = d.groupby("st").land.sum(), d.groupby("st").n.sum()
        if len(land) < 2 or not land.sum():
            continue
        a, b, tot = land.idxmax(), ppl.idxmax(), ppl.sum()
        share = ppl[b] / tot if tot else 0
        what = "stays" if a == b or not tot else "too close to call, stays" if share < SHARE else "live state, not moved here" if {a, b} & HELD else "moves"
        rows.append({"zcta": q, "by_land": a, "land_share": round(land[a] / land.sum(), 3), "by_people": b, "people_share": round(share, 3), "people": round(tot), "what": what,
                     "people_by_state": "; ".join(f"{s} {round(v):,}" for s, v in ppl.sort_values(ascending=False).items())})
        if what == "moves":
            c = gpd.GeoSeries([d[d.st == b].sort_values("n").geometry.iloc[-1].representative_point()], crs=CRS).to_crs(WGS84).iloc[0]
            moves[q] = {"from": a, "to": b, "people_share": round(share, 3), "lat": round(c.y, 5), "lon": round(c.x, 5)}
    rows.sort(key=lambda r_: ({"moves": 0, "live state, not moved here": 1, "too close to call, stays": 2}.get(r_["what"], 3), -r_["people"]))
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
            print(f"  {r_['zcta']}: land {r_['by_land']} {r_['land_share']:.0%}, people {r_['by_people']} {r_['people_share']:.0%} ({r_['people_by_state']}): {r_['what']}")
    for q in show:
        if q not in {r_["zcta"] for r_ in rows}:
            print(f"  {q}: not a ZIP area with land in two states")


if __name__ == "__main__":
    main(sys.argv[1:])
