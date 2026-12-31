"""South Carolina: how many of each ZIP code area's people live inside each water system's outline.

usage: .venv/bin/python -B -I pipeline-sc/sc_people.py count <data folder> <out.json>       the counts, from the 2020 Census's blocks
       .venv/bin/python -B -I pipeline-sc/sc_people.py write <data folder> <count.json>      puts them in the folder's zcta-water.json. A second run changes nothing

EPA's map marks only 46 of the 559 systems' outlines as given to it. It worked out 439 by computer, and 74 systems have none. So for most of South Carolina the records can't settle who serves the most
homes, and the report says so (open, below). People are still a better measure than land, where a system that covers a lot of farmland comes before the town's. The Census Bureau counted the people of every block in 2020. A block is put inside an outline when its
own middle point (the Bureau's) is. That says nothing about how many homes in an outline are really connected: some still use a well.
inside: the share of the ZIP code area's people who live inside that system's outline. Every system EPA's map puts in that area gets one, 0 too, and the app orders them by it.
        An area where nobody lives inside any of the outlines gets none, and keeps the order by land.
open:   on the first system only, where the records don't settle who serves the most homes: the next one holds at least four fifths as many people, or the first one's outline is only
        a computer's guess. There the report says that other systems may also serve homes and that the records don't show which one serves the most.
"""
import json, os, sys
from pathlib import Path
os.environ["GT_STATE"] = "SC"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "pipeline-us"))
CLOSE = .8
NOTE = " inside: the share of the ZIP area's people (2020 Census blocks) who live inside that system's outline, worked out by Ground Truth. open: the records don't settle which system serves the most homes there."


def count(folder, out):
    import geopandas as gpd, pyogrio, shapely
    from common import ALBERS, WGS84, raw
    from own_towns import outlines
    folder = Path(folder)
    read = lambda n: json.loads((folder / n).read_text(encoding="utf-8"))
    known = {r["zcta"] for r in read("zcta.json")["rows"]}
    blocks = sorted((ROOT / "data/raw/SC-local").glob("*/tl_2020_45_tabblock20.zip"))[-1]
    b = pyogrio.read_dataframe(f"zip://{blocks}", columns=["GEOID20", "POP20", "INTPTLAT20", "INTPTLON20"], read_geometry=False)
    assert int(b.POP20.sum()) == 5118425, int(b.POP20.sum())          # South Carolina's count in the 2020 Census
    b = b[b.POP20 > 0]
    pts = gpd.GeoSeries(gpd.points_from_xy(b.INTPTLON20.astype(float), b.INTPTLAT20.astype(float)), crs=WGS84).to_crs(ALBERS).values
    pop = b.POP20.to_numpy()
    z = gpd.read_file(f"zip://{raw('cb_2020_us_zcta520_500k')[0]}")
    z = z[z.GEOID20.isin(known)].to_crs(ALBERS).reset_index(drop=True)
    tree = shapely.STRtree(pts)
    at = {}
    for code, g in zip(z.GEOID20, z.geometry):
        for i in tree.query(g, predicate="contains"):
            at[int(i)] = code
    total = dict.fromkeys(known, 0)
    for i, c in at.items():
        total[c] += int(pop[i])
    flat = outlines(read("water-boundaries.json"))
    lines = gpd.GeoSeries(list(flat.values()), crs=WGS84).to_crs(ALBERS).make_valid()
    got, anyone = {}, {}
    seen = set()
    for p, g in zip(flat, lines):
        for i in tree.query(g, predicate="contains"):
            i = int(i)
            if i in at:
                d = got.setdefault(at[i], {})
                d[p] = d.get(p, 0) + int(pop[i])
                if i not in seen:
                    seen.add(i)
                    anyone[at[i]] = anyone.get(at[i], 0) + int(pop[i])
    json.dump({"total": total, "in": got, "any": anyone}, open(out, "w"), indent=0)
    print(f"{len(b):,} blocks with people, {len(at):,} in a ZIP code area; {sum(total.values()):,} people, {sum(anyone.values()):,} inside at least one outline")


def mark(zw, ws, got, total):
    """Changes the rows of zcta-water.json in place. Returns {ZIP area: is it open?} for the areas that have a count."""
    known, done = {r["pwsid"]: r for r in ws["rows"]}, {}
    for r in zw["rows"]:
        q = r["zcta"]
        mapped = [s for s in r["systems"] if s.get("match") == "overlap"]
        for s in mapped:
            s.pop("inside", None), s.pop("open", None)
        here = got.get(q, {})
        if not total.get(q) or not any(here.get(s["pwsid"]) for s in mapped):
            continue
        for s in mapped:
            s["inside"] = min(1, round(here.get(s["pwsid"], 0) / total[q], 3))
        # As the app does: systems that serve nobody themselves come last, so they can't be the first or the next one.
        order = sorted((s for s in mapped if known[s["pwsid"]]["population"]), key=lambda s: -s["inside"])
        if len(order) > 1 and (order[1]["inside"] >= CLOSE * order[0]["inside"] or known[order[0]["pwsid"]].get("boundary_type") != "provided"):
            order[0]["open"] = True
        done[q] = any("open" in s for s in mapped)
    return done


def write(folder, counted):
    folder, c = Path(folder), json.loads(Path(counted).read_text(encoding="utf-8"))
    read = lambda n: json.loads((folder / n).read_text(encoding="utf-8"))
    zw = read("zcta-water.json")
    done = mark(zw, read("water-systems.json"), c["in"], c["total"])
    if NOTE not in zw["meta"]["notes"]:
        zw["meta"]["notes"] += NOTE
    (folder / "zcta-water.json").write_text(json.dumps(zw, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(f"{len(done):,} ZIP code areas have the share of people, {sum(done.values())} of them open: {' '.join(q for q, o in done.items() if o)}")


if __name__ == "__main__":
    {"count": count, "write": write}[sys.argv[1]](*sys.argv[2:])
