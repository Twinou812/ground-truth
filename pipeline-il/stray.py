"""Illinois' stray pieces: spots in EPA's outlines that lie far from the rest of a system.

usage: .venv/bin/python -B -I pipeline-il/stray.py <data folder> <out.csv> <day>      all of Illinois' rows for pipeline-us/places/by_hand.csv

EPA built most of these outlines from addresses, and some were put in the wrong place. WRONG names each one, found by looking for pieces more than 8 miles from the rest and read on December 30, 2026: every piece of the system within a mile
of these points goes, and so does the tie to a ZIP code that only those pieces reach. The script stops where a line of the table no longer fits EPA's map.
It needs wy_towns.py in pipeline-wy/, which only reads the files.
"""
import collections, csv, os, sys
from pathlib import Path
os.environ["GT_STATE"] = "IL"
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "pipeline-us"), str(HERE.parent / "pipeline-wy")]
MILE = 1609.344
FAR = 5
# system: (what is wrong, miles from the right part that a group of pieces must have to go, ZIP codes whose tie goes with them, a ZIP code the right part is in when that isn't the largest part)
NUM = "the first digits of a system's number are its county, and "
WRONG = {
    "IL0490250": ("Effingham is in ZIP code 62401. These are small spots spread over the whole country, up to 1,732 miles away", 20, [], None),
    "IL0850150": ("Elizabeth is in ZIP code 61028, and this spot is 8 miles from it, near Savanna", 7, ["61074"], None),
    "IL1950550": ("Tampico is in ZIP code 61283, and this spot is 9 miles from it", 7, ["61346"], None),
    "IL0775420": (NUM + "this one's is Jackson. This spot is at the village of Buncombe, in Johnson County, which only has the same name", 10, ["62912"], "62958"),
}
# system: (what is wrong with the whole outline, the ZIP code of the place it serves, the place in English, the same in Spanish)
MOVED = {
    "IL0570050": (NUM + "Astoria is in Fulton County. The outline is in Mason County", "61501", "in Astoria", "en Astoria"),
    "IL1355100": (NUM + "this prison is in Hillsboro, in Montgomery County. The outline is in Macoupin County", "62049", "at the state prison in Hillsboro", "en la prisión estatal de Hillsboro"),
    "IL1977070": (NUM + "Lockport is in Will County. The outline is in Kankakee County", "60441", "near Lockport", "cerca de Lockport"),
}


def groups(g, miles):
    """The pieces of an outline, in groups that lie less than FAR miles apart: the largest first."""
    out = []
    for x in [x for x in getattr(g, "geoms", [g]) if x.geom_type == "Polygon"]:
        near = [c for c in out if min(x.distance(y) for y in c) < miles * MILE]
        for c in near:
            out.remove(c)
        out.append(sum(near, []) + [x])
    return sorted(out, key=lambda c: -sum(y.area for y in c))


def main(folder, out, day):
    import geopandas as gpd, shapely
    from common import ALBERS, WGS84
    from unsettled import FIELDS, listed
    from wy_towns import load
    ws, z, hit, pl, lines, ties = load(Path(folder))
    rows = []
    row = lambda p, do, q, en="", es="", basis="", people="": dict(zip(FIELDS, ("IL", p, do, q, en, es, basis, people)))
    area = {q: g for q, g in zip(z.zcta, z.geometry)}
    for p, (why, far, off, right) in WRONG.items():
        all_parts = groups(lines[p], FAR)
        first = next(c for c in all_parts if not right or any(x.intersects(area[right]) for x in c))
        rest = [c for c in all_parts if c is not first]
        main_part = shapely.union_all(first)
        gone = [x for c in rest if min(main_part.distance(y) for y in c) > far * MILE for x in c]
        if not gone:
            sys.exit(f"{p}: no piece lies more than {far} miles from the rest")
        stays = shapely.union_all([x for c in [first] + rest for x in c if not any(x is y for y in gone)])
        for x in gone:
            q = gpd.GeoSeries([x.representative_point()], crs=ALBERS).to_crs(WGS84).iloc[0]
            rows.append(row(p, "cut", "", f"{q.y:.5f},{q.x:.5f}", "", f"{why} (read {day})"))
        for q in off:
            if p not in ties.get(q, {}) or stays.intersects(area[q]):
                sys.exit(f"{p} {q}: the tie isn't there, or a piece that stays reaches it")
            rows.append(row(p, "untie", q, "", "", f"only a stray piece of its outline reaches this ZIP area: {why} (read {day})"))
        print(f"  {p}: {len(gone)} pieces go; no longer in {' '.join(off) or 'no ZIP area less'}")
    for p, (why, q, en, es) in MOVED.items():
        if q not in area or p in ties.get(q, {}):
            sys.exit(f"{p} {q}: no such ZIP area, or it is there already")
        rows += [row(p, "unmap", "", basis=f"{why} (read {day})"), row(p, "tie", q, en, es, f"{why} (read {day})")]
        print(f"  {p}: outline goes, tied to {q}")
    left = collections.Counter(p for s in listed(rows, ties).values() for p in s)
    lost = [p for p in {r["pwsid"] for r in rows} if not left[p]]
    if lost:
        sys.exit(f"left with no ZIP area: {lost}")
    rows.sort(key=lambda r: (r["pwsid"], r["do"] != "unmap", r["do"] != "cut", r["zip"], r["do"] == "tie"))
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"IL: {len(rows)} rows")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
