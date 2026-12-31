"""Maryland: waters where the state says that no one should eat some fish, and the ZIP code areas each one touches.
fetch  downloads the Census Bureau's water maps (TIGER 2024).
zips   writes the ZIP codes to pipeline-md/fish-zips.json: 2 hectares of a wide river or lake in the area or within 100 m of it, or 400 m or more of a creek's line.
The waters are the 26 rows with "Avoid" in all three columns (everyone, women, children) of the Maryland Department of the Environment's
"Maryland Fish Consumption Advisories, Statewide, Fresh Water, Estuarine, and Marine Waters" (May 18, 2026), all 11 pages read by eye on December 30, 2026.
The state has no file of these stretches to download, so the match with ZIP codes is Ground Truth's work, and the report says so. What isn't plain from the name:
- Patapsco River and Baltimore Harbor: the tidal part only, cut at 76.64 degrees west, with Curtis Creek.
- Potomac River: the table splits it at the Route 301 bridge (76.99 degrees west) and ends the upper part at the D.C. line (38.80 degrees north).
- Susquehanna River: below Conowingo Dam, cut at 39.66 degrees north.
- Anacostia River: the part in Maryland, below where its two branches meet. The branches aren't counted.
- Piscataway Creek: the table has one row for the creek above the tide and one for the head of the tidal part. Both are on the creek's one line here. Tinkers Creek isn't counted.
- Atlantic Ocean: areas that touch it or come within 500 m of it.
Run from the project's top folder: .venv/bin/python -B -I pipeline-md/md_fish.py fetch|zips"""
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import md  # noqa: E402
m = md.m
WIDE = ("003", "005", "015", "017", "025", "033", "037", "039", "045", "047", "510")


def folder():
    return md.MD.day() / "tiger"


def fetch():
    folder().mkdir(exist_ok=True)
    for kind, cs in (("areawater", WIDE), ("linearwater", ("033",))):
        for c in cs:
            f = f"tl_2024_24{c}_{kind}.zip"
            subprocess.run(["curl", "-sS", "-f", "-m", "60", "-o", str(folder() / f), f"https://www2.census.gov/geo/tiger/TIGER2024/{kind.upper()}/{f}"], check=True)


def zips():
    import geopandas as gpd, pandas as pd, shapely
    utm = 32618
    read = lambda kind, cs: pd.concat([gpd.read_file(f"zip://{folder()}/tl_2024_24{c}_{kind}.zip")[["FULLNAME", "geometry"]] for c in cs]).to_crs(utm)
    box = lambda *b: gpd.GeoSeries([shapely.box(*b)], crs=4326).to_crs(utm).iloc[0]
    A, B = read("areawater", WIDE), read("linearwater", ("033",))
    pick = lambda T, *names: shapely.union_all(T[T.FULLNAME.isin(names)].geometry.make_valid())
    potomac = pick(A, "Potomac Riv")
    wide = {"anacostia": pick(A, "Anacostia Riv"), "back": pick(A, "Back Riv"), "middle": pick(A, "Middle Riv"), "bird": pick(A, "Bird Riv"), "elk": pick(A, "Elk Riv"), "johnson": pick(A, "Johnson Pond"),
            "mattawoman": pick(A, "Mattawoman Crk"), "patapsco": pick(A, "Patapsco Riv", "Curtis Crk").intersection(box(-76.64, 39.1, -76.3, 39.35)), "susquehanna": pick(A, "Susquehanna Riv").intersection(box(-76.3, 39.4, -76.0, 39.66)),
            "potomac_upper": potomac.intersection(box(-77.4, 38.2, -76.99, 38.80)), "potomac_lower": potomac.intersection(box(-76.99, 37.8, -76.1, 38.45))}
    thin = {"piscataway": pick(B, "Piscataway Crk")}
    Z, out = m.zones(md.MD).to_crs(utm), {}
    for k, g in {**wide, **thin}.items():
        assert not g.is_empty, k
        v = {str(z): (g.intersection(a.buffer(100)).area / 20_000 if k in wide else g.intersection(a.buffer(100)).length / 400) for z, a in zip(Z.zcta, Z.geometry)}
        out[k] = sorted(z for z, x in v.items() if x >= 1)
        print(k, len(out[k]), out[k], "left out", {z: round(x, 2) for z, x in v.items() if 0 < x < 1})
        assert out[k], k
    sea = pick(A, "Atlantic Ocean")
    out["ocean"] = sorted(str(z) for z, a in zip(Z.zcta, Z.geometry) if a.distance(sea) <= 500)
    print("ocean", out["ocean"])
    (Path(__file__).resolve().parent / "fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    {"fetch": fetch, "zips": zips}[sys.argv[1]]()
