"""Delaware: the waters in the state's fish chart, and the ZIP code areas each one touches.
fetch  downloads the Census Bureau's water maps (TIGER 2024).
zips   writes the ZIP codes to pipeline-de/fish-zips.json: 2 hectares of a wide river, lake or bay in the area or within 100 m of it, or 400 m or more of a creek's line.
The waters are the ones the report names one by one from DNREC's "Delaware Fish Consumption Advisories" (chart file dated August 27, 2025), read in full on December 30, 2026.
No row tells everyone to eat none. The report names the five stretches with one meal a year for everyone, and the waters where pregnant or breastfeeding people and children are told to eat none.
The chart has no map file of these stretches, so the match with ZIP codes is Ground Truth's work, and the report says so. Where a stretch ends at a road, it is cut at that road's crossing in the Census Bureau's own road file.
Run from the project's top folder: .venv/bin/python -B -I pipeline-de/de_fish.py fetch|zips"""
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import de  # noqa: E402
m = de.m
COUNTIES = ("001", "003", "005")


def folder():
    return de.DE.day() / "tiger"


def fetch():
    folder().mkdir(exist_ok=True)
    for kind, cs in (("areawater", COUNTIES), ("linearwater", COUNTIES), ("roads", ("003",))):
        for c in cs:
            f = f"tl_2024_10{c}_{kind}.zip"
            if not (folder() / f).exists():
                subprocess.run(["curl", "-sS", "-f", "-m", "60", "-o", str(folder() / f), f"https://www2.census.gov/geo/tiger/TIGER2024/{kind.upper()}/{f}"], check=True)


def zips():
    import geopandas as gpd, pandas as pd, shapely
    utm = 26918
    read = lambda kind, cs: pd.concat([gpd.read_file(f"zip://{folder()}/tl_2024_10{c}_{kind}.zip")[["FULLNAME", "HYDROID", "geometry"] if kind == "areawater" else ["FULLNAME", "geometry"]] for c in cs]).to_crs(utm)
    box = lambda *b: gpd.GeoSeries([shapely.box(*b)], crs=4326).to_crs(utm).iloc[0]
    A, B, D = read("areawater", COUNTIES), read("linearwater", COUNTIES), read("roads", ("003",))
    pick = lambda T, *names: shapely.union_all(T[T.FULLNAME.isin(names)].geometry.make_valid())

    def cross(line, road, lat, lon):      # where the creek meets the road, near the place we expect
        x = gpd.GeoSeries([pick(B, line).intersection(pick(D, *road))], crs=utm).to_crs(4326).explode(index_parts=False)
        x = [p for p in x.representative_point() if abs(p.y - lat) < .002 and abs(p.x - lon) < .002]
        assert x, (line, road)
        return x[0]
    shell = cross("Shellpot Crk", ("Governor Printz Blvd", "US Hwy 13"), 39.753, -75.516)
    clay = cross("White Clay Crk", ("Stanton Christiana Rd", "Ogletown Stanton Rd", "Stanton Rd"), 39.707, -75.6536)
    mill = cross("Little Mill Crk", ("Kirkwood Hwy",), 39.7384, -75.6077)
    i95 = cross("Christina Riv", ("I- 95", "I- 295"), 39.6945, -75.6225)
    christina = shapely.union_all(A[(A.FULLNAME == "Christina Riv") | (A.HYDROID == "110431780533")].geometry.make_valid())
    assert christina.area / 1e4 > 200, "the wide part of the Christina River"
    river, bay = pick(A, "Delaware Riv"), pick(A, "Delaware Bay")
    wide = {"christina": christina.intersection(box(i95.x, 39.6, -75.4, 39.8)), "canal": pick(A, "Chesapeake and Delaware Cnl"), "river_upper": river.intersection(box(-75.7, 39.56, -75.3, 39.9)),
            "river_bay": shapely.union_all([river.intersection(box(-75.7, 39.3, -75.3, 39.56)), bay]), "inland": pick(A, "Rehoboth Bay", "Indian Riv", "Indian River Bay", "Little Assawoman Bay", "Assawoman Bay")}
    thin = {"shellpot": pick(B, "Shellpot Crk").intersection(box(-75.6, 39.7, -75.4, shell.y)), "white_clay": pick(B, "White Clay Crk").intersection(box(clay.x, 39.6, -75.5, 39.75)), "little_mill": pick(B, "Little Mill Crk").intersection(box(-75.63, 39.7, -75.5, mill.y))}
    Z, out = m.zones(de.DE).to_crs(utm), {}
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
