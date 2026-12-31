"""Wyoming's stray pieces: spots in EPA's outlines that lie far from the rest of a system, and the ZIP codes where the records don't show who serves the most homes.

usage: .venv/bin/python -B -I pipeline-wy/stray.py <data folder> <towns' rows.csv> <out.csv> <day>      all of Wyoming's rows for pipeline-us/places/by_hand.csv

EPA built these outlines from addresses. Some addresses were put in the wrong place: Bear River's system, at Evanston, has 20 spots around Jackson, 124 miles away, and two towns
275 miles apart share one spot in the middle of the state. WRONG names each one, read by a person on December 29, 2026: every piece of the system within a mile of these points goes,
and so does the tie to a ZIP code that only those pieces reach. OPEN names the ZIP codes where the first system of the list isn't known to serve the most homes.
The script stops where a line of either table no longer fits EPA's map.
"""
import collections, csv, os, sys
from pathlib import Path
os.environ["GT_STATE"] = "WY"
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "pipeline-us")]
MILE = 1609.344
FAR = 5
# system: (what is wrong, miles from the main part that a group of pieces must have to go, ZIP codes whose tie goes with them)
WRONG = {
    "WY5601019": ("Bear River's system is at Evanston, and EPA's record gives it only Evanston and Uinta County", 100, ["83001"]),
    "WY5600044": ("Ranchester is north of Sheridan, and these spots are south of it, by Banner and Story", 15, ["82801", "82832"]),
    "WY5601739": ("this subdivision is south of Gillette, and this spot is near the Montana line", 50, ["82731"]),
    "WY5600109": ("Lance Creek is north of Lusk, and this spot is 29 miles southwest of it", 25, ["82227"]),
    "WY5600055": ("Sundance is in Crook County, and these spots are 90 miles and more away", 80, []),
    "WY5600032": ("Lusk is in Niobrara County, and this spot is 159 miles away", 100, []),
    "WY5600187": ("Wheatland is in Platte County, and this spot is 146 miles away", 100, []),
    "WY5600133": ("the district is by Newcastle, and this spot is 163 miles away", 100, []),
    "WY5601699": ("the club is south of Jackson, and this spot is 175 miles away", 100, []),
    "WY5601454": ("the system is in Big Horn County, and this spot is 159 miles away, by Rawlins", 100, []),
    "WY5600073": ("the district is west of Casper, and this spot is 65 miles north", 50, []),
}
# ZIP code: why the records don't settle the order. The first system by its number must be the one named.
OPEN = {
    "82510": ("085690002", "more than half of the ZIP area's people live in the Census Bureau's Ethete, but the Arapahoe system says it serves more people, and EPA's map shows only small parts of both"),
    "82933": ("WY5600757", "the board sells water to the towns, and EPA's map shows only small parts of it and of Mountain View's system"),
    "83013": ("WY5680103", "EPA counts a park system's visitors, and the map says nothing about homes"),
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


def main(folder, towns, out, day):
    import geopandas as gpd, shapely
    from common import ALBERS, WGS84
    from unsettled import FIELDS, WORDS, listed, number
    from wy_towns import load
    ws, z, hit, pl, lines, ties = load(Path(folder))
    rows = list(csv.DictReader(open(towns)))
    row = lambda p, do, q, en="", es="", basis="", people="": dict(zip(FIELDS, ("WY", p, do, q, en, es, basis, people)))
    area = {q: g for q, g in zip(z.zcta, z.geometry)}
    for p, (why, far, off) in WRONG.items():
        first, *rest = groups(lines[p], FAR)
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
    for q, (p, why) in OPEN.items():
        here = sorted(listed(rows, ties)[q].items(), key=lambda x: -number(x[1]))
        if here[0][0] != p or len(here) < 2:
            sys.exit(f"{q}: the first of the list is {here[0][0]}, not {p}")
        n = here[0][1].get("people") or here[0][1].get("share") or 0
        n = n or max(.0001, round(lines[p].intersection(area[q]).area / area[q].area, 4))
        rows = [r for r in rows if (r["pwsid"], r["zip"]) != (p, q)]
        rows += [row(p, "untie", q, basis=f"EPA's computer drew it here; its tie says more than the share of the land (worked out {day})"),
                 row(p, "tie", q, *WORDS, f"the first of the list, but the records don't settle it: {why} (worked out {day})", n)]
        print(f"  open {q}: {p} stays first of {len(here)}")
    left = collections.Counter(p for s in listed(rows, ties).values() for p in s)
    lost = [p for p in {r["pwsid"] for r in rows} if not left[p]]
    if lost:
        sys.exit(f"left with no ZIP area: {lost}")
    rows.sort(key=lambda r: (r["pwsid"], r["do"] != "unmap", r["do"] != "cut", r["zip"], r["do"] == "tie"))
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"WY: {len(rows)} rows")


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    main(*sys.argv[1:])
