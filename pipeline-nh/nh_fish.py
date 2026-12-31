"""New Hampshire: waters named in the state's fish advice, and the ZIP code areas each one touches.
fetch  downloads the Census Bureau's maps (TIGER 2024): water for all ten counties, roads for Hillsborough County.
zips   writes the ZIP codes to pipeline-nh/fish-zips.json: 400 m or more of a stream in the area or within 100 m of it, or 2 hectares of a lake or reservoir in it or within 100 m of it.
The waters are in the state's sheet "New Hampshire Fish Consumption Guidelines" (ARD-EHP-25, dated 2021), which Jonathan saved by hand on December 30, 2026.
No script may ask a New Hampshire state site (nh.gov, nh.us) for anything. This one asks only www2.census.gov.
The sheet has no map, so the match with ZIP codes is Ground Truth's work, and the report says so.
- Androscoggin River "from Berlin to the Maine border": the river inside Berlin, Gorham and Shelburne, by the Census town lines.
- Souhegan River "between Riverway East and the Goldman Dam", in Milford: a box drawn by hand from the street Riverway E on the Census road map to the middle of town. The dam isn't on the Census map.
- Jackman Reservoir in Hillsborough is Franklin Pierce Lake on the Census map.
- Comerford Reservoir has no name on it: the Connecticut River inside a box drawn by hand above the dam.
- Names that repeat are told apart by county: Crystal Lake in Gilmanton (Belknap), Horseshoe Pond in Merrimack (Hillsborough).
Run from the project's top folder: .venv/bin/python -B -I pipeline-nh/nh_fish.py fetch|zips"""
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import nh  # noqa: E402
m = nh.m
COUNTIES = ("001", "003", "005", "007", "009", "011", "013", "015", "017", "019")
LAKES = {"ashuelot_pond": ("019", "Ashuelot Pond"), "may_pond": ("019", "May Pond"), "moore": ("007 009", "Moore Reservoir"), "crystal_gilmanton": ("001", "Crystal Lk"), "dubes": ("013 015", "Dubes Pond"),
         "jackman": ("011", "Franklin Pierce Lk"), "mascoma": ("009", "Mascoma Lk"), "tower_hill": ("015", "Tower Hill Pond"), "horseshoe_merrimack": ("011", "Horseshoe Pond"), "robinson": ("011", "Robinson Pond"),
         "beaver_derry": ("015", "Beaver Lk"), "cobbetts": ("015", "Cobbetts Pond"), "canobie": ("015", "Canobie Lk"), "squam": ("001 003 009", "Squam Lk"), "little_squam": ("009", "Little Squam Lk"), "country_pond": ("015", "Country Pond")}


def folder():
    return nh.NH.day() / "tiger"


def fetch():
    folder().mkdir(exist_ok=True)
    for kind, cs in (("areawater", COUNTIES), ("linearwater", COUNTIES), ("roads", ("011",))):
        for c in cs:
            f = f"tl_2024_33{c}_{kind}.zip"
            subprocess.run(["curl", "-sS", "-f", "-m", "60", "-o", str(folder() / f), f"https://www2.census.gov/geo/tiger/TIGER2024/{kind.upper()}/{f}"], check=True)


def zips():
    import geopandas as gpd, pandas as pd, shapely
    utm = 32619
    read = lambda kind: pd.concat([gpd.read_file(f"zip://{folder()}/tl_2024_33{c}_{kind}.zip")[["FULLNAME", "geometry"]].assign(c=c) for c in COUNTIES]).to_crs(utm)
    box = lambda *b: gpd.GeoSeries([shapely.box(*b)], crs=4326).to_crs(utm).iloc[0]
    A, B = read("areawater"), read("linearwater")
    pick = lambda T, cs, name: shapely.union_all(T[(T.FULLNAME == name) & T.c.isin(cs.split())].geometry.make_valid())
    towns = gpd.read_file(f"zip://{folder()}/tl_2024_33_cousub.zip").to_crs(utm)
    three = towns[(towns.COUNTYFP == "007") & towns.NAME.isin(["Berlin", "Gorham", "Shelburne"])]
    street = gpd.read_file(f"zip://{folder()}/tl_2024_33011_roads.zip").query("FULLNAME == 'Riverway E'")
    if len(three) != 3 or street.empty:
        sys.exit("a town or the street Riverway E is gone from the Census map")
    west = street.to_crs(4326).total_bounds[0]
    wide = {k: pick(A, *v) for k, v in LAKES.items()}
    wide["comerford"] = pick(A, "009", "Connecticut Riv").intersection(box(-72.0, 44.30, -71.873, 44.345))
    thin = {"androscoggin": pick(B, "007", "Androscoggin Riv").intersection(shapely.union_all(three.geometry)),
            "souhegan": pick(B, "011", "Souhegan Riv").intersection(box(west, 42.825, -71.645, 42.85))}
    Z, out = m.zones(nh.NH).to_crs(utm), {}
    for k, g in {**wide, **thin}.items():
        v = {} if g.is_empty else {str(z): (g.intersection(a.buffer(100)).area / 20_000 if k in wide else g.intersection(a.buffer(100)).length / 400) for z, a in zip(Z.zcta, Z.geometry)}
        out[k] = sorted(z for z, x in v.items() if x >= 1)
        print(k, len(out[k]), out[k], "left out", {z: round(x, 2) for z, x in v.items() if 0 < x < 1})
    if any(not v for v in out.values()):
        sys.exit(f"nothing for {[k for k, v in out.items() if not v]}")
    (Path(__file__).resolve().parent / "fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    {"fetch": fetch, "zips": zips}[sys.argv[1]]()
