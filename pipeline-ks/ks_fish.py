"""Kansas: waters where the state says that no one should eat some or all of the fish, shellfish or other animals, and the ZIP code areas each one touches.
fetch  downloads the Census Bureau's water maps, roads and landmarks (TIGER 2024).
zips   writes the ZIP codes to pipeline-ks/fish-zips.json: 2 hectares of a wide river in the area or within 100 m of it, or 400 m or more of a creek's line.
The waters are the seven entries under "not eating" in "Kansas Issues Revised Fish Consumption Advisories" (Kansas Department of Health and Environment and
Kansas Department of Wildlife and Parks, January 13, 2026), read by eye on December 30, 2026 from a PDF of the page.
The state has no file of these stretches to download, so the match with ZIP codes is Ground Truth's work, and the report says so. What isn't plain from the name:
- Arkansas River: from Lincoln Street in Wichita (37.6717 degrees north, where the street meets the river) to the mouth of Cowskin Creek (37.367 degrees north).
- Kansas River: from Bowersock Dam in Lawrence (95.2365 degrees west, by the Massachusetts Street bridge) to the mouth of the Wakarusa River (95.085 degrees west).
- Mill Creek: from 18th Road by Washington (97.0812 degrees west) to the Little Blue River.
- Shoal Creek: from the Missouri line to Empire Lake. The lake itself isn't in the entry.
- Spring River: from the mouth of Center Creek (37.151 degrees north, on the Missouri line) to the Oklahoma line.
- Antioch Park Lake South and the Arkalon Park Lakes: the Census maps have no water by these names. The park lakes in Antioch Park, and the Census landmark for Arkalon Park with 500 m around it, stand in for them.
Run from the project's top folder: .venv/bin/python -B -I pipeline-ks/ks_fish.py fetch|zips"""
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ks  # noqa: E402
m = ks.m
FILES = [f"tl_2024_20{c}_areawater" for c in ("021", "045", "091", "103", "173", "191")] + [f"tl_2024_20{c}_linearwater" for c in ("021", "201")] + ["tl_2024_20_pointlm"]


def folder():
    return ks.KS.day() / "tiger"


def fetch():
    folder().mkdir(exist_ok=True)
    for f in FILES:
        subprocess.run(["curl", "-sS", "-f", "-m", "60", "-o", str(folder() / f"{f}.zip"), f"https://www2.census.gov/geo/tiger/TIGER2024/{f.split('_')[-1].upper()}/{f}.zip"], check=True)


def zips():
    import geopandas as gpd, pandas as pd, shapely
    utm = 32614
    read = lambda kind: pd.concat([gpd.read_file(f"zip://{folder()}/{f}.zip")[["FULLNAME", "geometry"]] for f in FILES if f.endswith(kind)]).to_crs(utm)
    box = lambda *b: gpd.GeoSeries([shapely.box(*b)], crs=4326).to_crs(utm).iloc[0]
    A, B, P = read("areawater"), read("linearwater"), read("pointlm")
    pick = lambda T, *names: shapely.union_all(T[T.FULLNAME.isin(names)].geometry.make_valid())
    wide = {"arkansas": pick(A, "Arkansas Riv").intersection(box(-97.45, 37.3667, -97.0, 37.6717)), "kansas": pick(A, "Kansas Riv").intersection(box(-95.2365, 38.9, -95.085, 39.05)),
            "spring": pick(A, "Spring Riv", "Spring River Lk").intersection(box(-94.9, 36.99, -94.6, 37.1512))}
    thin = {"mill": pick(B, "Mill Crk").intersection(box(-97.0812, 39.7, -96.8, 40.0)), "shoal": pick(B, "Shoal Crk")}
    park = box(-94.692, 39.003, -94.6785, 39.015)
    spots = {"antioch": shapely.union_all([g for g in A.geometry.make_valid() if g.within(park)]), "arkalon": pick(P, "Arkalon Park").buffer(500)}
    Z, out = m.zones(ks.KS).to_crs(utm), {}
    for k, g in {**wide, **thin, **spots}.items():
        assert not g.is_empty, k
        near = lambda a: g.intersection(a.buffer(100))
        v = {str(z): near(a).area / 20_000 if k in wide else near(a).length / 400 if k in thin else float(g.intersects(a)) for z, a in zip(Z.zcta, Z.geometry)}
        out[k] = sorted(z for z, x in v.items() if x >= 1)
        print(k, len(out[k]), out[k], "left out", {z: round(x, 2) for z, x in v.items() if 0 < x < 1})
        assert out[k], k
    (Path(__file__).resolve().parent / "fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    {"fetch": fetch, "zips": zips}[sys.argv[1]]()
