"""ZIP codes whose post office town isn't where the Census Bureau draws the ZIP area, and ZIP codes with no area at all. Only a list: no file of a state changes.

usage: .venv/bin/python -I pipeline-us/post_towns.py            (every state; no downloads)

99635 is Nikiski, Alaska. Most of its mail goes to post office boxes, and the Census Bureau's area with that number is empty land 27 miles north, with 24 people. Someone who
types it gets a report without a water system. 78627 is for boxes in Georgetown, Texas, and has no area: the app says "We don't have that ZIP code. Check the numbers".

Which town a ZIP code belongs to comes from the addresses in EPA's own files that are here already: every water system (with the closed ones, and wells of schools and
stores) and every factory in the release file. Those two addresses say town, state and ZIP code. Only those three columns are read: no names, streets, phones or mail addresses.
A ZIP code counts when at least two thirds of its addresses name the same town and that town is a Census place in the same state. One address is enough for a list, not for the app
(FEWEST). This finds most ZIP codes of small towns, not all of them: a ZIP code that no water system or factory uses is missing here.
Writes us-results/zip-post-towns.csv.
"""
import collections, csv, io, re, sys, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

FAR = 3              # miles from a ZIP area's outline to the town's
SAME = 2 / 3         # so many of the addresses name one town
FEWEST = 2           # addresses that the app would need
WHOLE = .9           # a town is as good as in one ZIP area with this much of its land
MILE = 1609.344
SHORT = {"ST": "SAINT", "STE": "SAINTE", "FT": "FORT", "MT": "MOUNT", "MTN": "MOUNTAIN", "SPGS": "SPRINGS", "SPG": "SPRING", "HTS": "HEIGHTS", "N": "NORTH", "S": "SOUTH", "E": "EAST", "W": "WEST", "PT": "POINT",
         "BCH": "BEACH", "LK": "LAKE", "VLY": "VALLEY", "CTR": "CENTER", "JCT": "JUNCTION", "IS": "ISLAND", "VLG": "VILLAGE", "HBR": "HARBOR", "FLS": "FALLS", "CK": "CREEK", "CRK": "CREEK"}


def key(name):
    """'Ft. Worth' and 'FORT WORTH' are one town. A name in brackets or after a comma is left out."""
    import unicodedata
    s = unicodedata.normalize("NFKD", re.split(r"[,(/]", name or "")[0]).encode("ascii", "ignore").decode().upper()
    w = re.sub(r"[^A-Z0-9 ]", "", s.replace("-", " ").replace("&", " AND ")).split()
    return "".join(SHORT.get(x, x) for x in w)


def town_of(cities):
    """cities: a Counter of town keys at one ZIP code. The town most of them name, or None."""
    n = sum(cities.values())
    if not n:
        return None
    top, k = cities.most_common(1)[0]
    return top if k / n >= SAME else None


def what(area_miles, whole):
    """area_miles: from the ZIP area to the town, None with no area. whole: the ZIP area that holds the town, or None when it lies in several."""
    if area_miles is not None and area_miles <= FAR:
        return "fits"
    a = "no area" if area_miles is None else "area is elsewhere"
    return f"{a}: send to {whole}" if whole else f"{a}: the town has several ZIP codes"


def addresses(raw):
    """{(state, zip): Counter of towns}, and how the town is written."""
    got, said = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    def put(st, z, c):
        z, c = (z or "").strip()[:5], (c or "").strip()
        if re.fullmatch(r"\d{5}", z) and z != "00000" and key(c):
            got[(st or "").strip().upper(), z][key(c)] += 1
            said[key(c)][c.title()] += 1
    z = zipfile.ZipFile(raw("SDWA_latest_downloads.zip")[0])
    for r in csv.DictReader(io.TextIOWrapper(z.open("SDWA_PUB_WATER_SYSTEMS.csv"), encoding="latin-1", newline="")):
        put(r["STATE_CODE"], r["ZIP_CODE"], r["CITY_NAME"])
    a = sum(sum(c.values()) for c in got.values())
    with open(raw("tri_basic_", source="us_epa_tri")[0], encoding="latin-1", newline="") as f:
        rd = csv.DictReader(f)
        col = {re.sub(r"^\d+\. ", "", c): c for c in rd.fieldnames}
        for r in rd:
            put(r[col["ST"]], r[col["ZIP"]].zfill(5), r[col["CITY"]])
    b = sum(sum(c.values()) for c in got.values()) - a
    print(f"  {a:,} addresses of water systems and {b:,} of factories, {len(got):,} ZIP codes")
    assert a > 100_000 and b > 10_000, "too few addresses: a column or a file has changed"
    return got


def main():
    from common import ROOT, raw
    from states import INFO
    import geopandas as gpd, shapely
    got = addresses(raw)
    pop = {}
    with open(raw("acsdt5y2024-b01003.dat")[0], encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="|"):
            if r["GEO_ID"].startswith("860Z200US") or r["GEO_ID"][:9] == "1600000US":
                pop[r["GEO_ID"][9:]] = max(0, int(float(r["B01003_E001"] or 0)))
    z0 = gpd.read_file(f"zip://{raw('cb_2020_us_zcta520_500k')[0]}")[["GEOID20", "geometry"]].rename(columns={"GEOID20": "zcta"})
    p0 = gpd.read_file(f"zip://{raw('cb_2024_us_place_500k')[0]}")[["GEOID", "STATEFP", "NAME", "geometry"]]
    live = {d.name for d in (ROOT / "release/public/data").iterdir() if (d / "zcta.json").exists()} if (ROOT / "release/public/data").exists() else set()
    rows, count = [], collections.defaultdict(collections.Counter)
    for st, info in INFO.items():
        mine = {q: c for (s, q), c in got.items() if s == st}
        p = p0[p0.STATEFP == info["fips"]].to_crs(info["crs"]).reset_index(drop=True)
        if not mine or not len(p):
            count[st]["no places or addresses"] += 1
            continue
        p["geometry"] = p.make_valid()
        names = collections.defaultdict(list)
        for i, n in enumerate(p.NAME):
            names[key(n)].append(i)
        want = set(mine)
        box = p.to_crs(z0.crs).total_bounds
        z = z0[z0.zcta.isin(want) | z0.index.isin(z0.cx[box[0]:box[2], box[1]:box[3]].index)].to_crs(info["crs"])
        z["geometry"] = z.make_valid()
        area = dict(zip(z.zcta, z.geometry))
        tree, zs = shapely.STRtree(z.geometry.values), z.zcta.values
        for q, c in sorted(mine.items()):
            t = town_of(c)
            hits = names.get(t, []) if t else []
            if not hits:
                count[st]["no one town" if not t else "town isn't a Census place"] += 1
                continue
            if len(hits) > 1 and q not in area:      # two places of one name and nothing to choose by
                count[st]["two towns of that name"] += 1
                continue
            i = min(hits, key=lambda i: area[q].distance(p.geometry[i])) if q in area else hits[0]
            g = p.geometry[i]
            miles = round(area[q].distance(g) / MILE, 1) if q in area else None
            inside = sorted(((g.intersection(z.geometry.values[k]).area / g.area, zs[k]) for k in tree.query(g, predicate="intersects")), reverse=True)
            share, top = inside[0] if inside else (0, "")
            w = what(miles, top if share >= WHOLE else None)
            count[st][w.split(":")[0]] += 1
            if w != "fits":
                rows.append({"zip": q, "state": st, "live": "yes" if st in live else "", "town": p.NAME[i], "what": w, "miles": "" if miles is None else miles, "people_in_its_area": pop.get(q, "") if q in area else "",
                             "people_in_town": pop.get(p.GEOID[i], ""), "addresses": sum(c.values()), "naming_the_town": c[t], "town_zips": " ".join(f"{b} {a:.0%}" for a, b in inside[:4] if a >= .02),
                             "enough": "yes" if c[t] >= FEWEST else ""})
    rows.sort(key=lambda r: (r["live"] != "yes", not r["what"].startswith("area"), r["state"], r["zip"]))
    out = ROOT / "us-results/zip-post-towns.csv"
    out.parent.mkdir(exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    kinds = ["fits", "area is elsewhere", "no area", "no one town", "town isn't a Census place", "two towns of that name", "no places or addresses"]
    print("  state | " + " | ".join(kinds))
    for st in INFO:
        print(f"  {st} | " + " | ".join(str(count[st][k]) for k in kinds))
    far = [r for r in rows if r["what"].startswith("area")]
    print(f"  {len(far)} ZIP codes whose area is elsewhere, {len(rows) - len(far)} with no area. Those with an area elsewhere:")
    for r in sorted(far, key=lambda r: (r["live"] != "yes", -(r["people_in_town"] or 0))):
        print("   ", " | ".join(str(r[k]) for k in ("zip", "state", "live", "town", "miles", "people_in_its_area", "people_in_town", "addresses", "naming_the_town", "town_zips")))
    print("  wrote", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
