"""Iowa: the two waters the state's fish page names for everyone, and the ZIP code areas each one touches.
zips   writes the ZIP codes to pipeline-ia/fish-zips.json: 2 hectares of the water in the area or within 100 m of it.
The page ("Fish Consumption & Safety", Iowa DNR, saved by hand on December 30, 2026) names McKinley Lake in Union County, and Pool 15 of the Mississippi River at Davenport, in Scott County. Pool 15 is the river between
Lock and Dam 14, at Pleasant Valley, and Lock and Dam 15, at Davenport. The water is the Census Bureau's map (TIGER 2024 area water, counties 163 and 175), and the match with ZIP codes is Ground Truth's work.
Run from the project's top folder: .venv/bin/python -B -I pipeline-ia/ia_fish.py zips"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ia  # noqa: E402
m = ia.m
POOL15 = (-90.568, 41.45, -90.403, 41.62)      # from Lock and Dam 15 (longitude -90.568) to Lock and Dam 14 (-90.403)


def zips():
    import geopandas as gpd, shapely
    utm, tiger = 32615, ia.IA.day() / "tiger"
    water = lambda c, n: shapely.union_all(list((lambda t: t[t.FULLNAME == n])(gpd.read_file(f"zip://{tiger}/tl_2024_19{c}_areawater.zip").to_crs(utm)).geometry.make_valid()))
    box = gpd.GeoSeries([shapely.box(*POOL15)], crs=4326).to_crs(utm).iloc[0]
    parts = {"mckinley": water("175", "Lk Mc Kinley"), "pool15": water("163", "Mississippi Riv").intersection(box)}
    Z, out = m.zones(ia.IA).to_crs(utm), {}
    for k, g in parts.items():
        assert g.area > 100_000, k
        v = {str(z): g.intersection(a.buffer(100)).area / 20_000 for z, a in zip(Z.zcta, Z.geometry) if a.distance(g) <= 100}
        out[k] = sorted(z for z, x in v.items() if x >= 1)
        print(k, f"{g.area / 1e6:.2f} km2", out[k], "left out", {z: round(x, 2) for z, x in v.items() if x < 1})
    (Path(__file__).resolve().parent / "fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    {"zips": zips}[sys.argv[1]]()
