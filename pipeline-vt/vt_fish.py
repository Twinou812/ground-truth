"""Vermont: waters named in the state's fish advice, and the ZIP code areas each one touches.
fetch  downloads the Census Bureau's water maps (TIGER 2024) for the counties around them.
zips   writes the ZIP codes to pipeline-vt/fish-zips.json: 400 m or more of a stream in the area or within 100 m of it, or 2 hectares of a lake or reservoir in it or within 100 m of it.
The waters are on the Vermont Department of Health's page "Mercury in Fish", read on December 30, 2026:
- Hoosic River: no one should eat any fish (PCBs). The page doesn't say whether that takes in the North Branch, a separate stream through Stamford, so it is counted apart.
- Lake Champlain (lake trout), the Deerfield chain (Grout Pond, Somerset, Harriman, Sherman and Searsburg reservoirs) and the Connecticut River's Comerford and Moore reservoirs: limits by group.
The page has no map to download, so the match with ZIP codes is Ground Truth's work, and the report says so.
Searsburg and Comerford reservoirs have no name on the Census map. Searsburg Reservoir isn't measured: it is in ZIP code area 05363, which the other lakes of that chain bring in already. Comerford is the part of the Census map's Connecticut River inside a box drawn by hand above the dam.
Run from the project's top folder: .venv/bin/python -B -I pipeline-vt/vt_fish.py fetch|zips"""
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import vt  # noqa: E402
m = vt.m
AREA = ("001", "003", "005", "007", "009", "011", "013", "021", "025")


def folder():
    return vt.VT.day() / "tiger"


def fetch():
    folder().mkdir(exist_ok=True)
    for kind, cs in (("areawater", AREA), ("linearwater", ("003",))):
        for c in cs:
            f = f"tl_2024_50{c}_{kind}.zip"
            subprocess.run(["curl", "-sS", "-f", "-m", "60", "-o", str(folder() / f), f"https://www2.census.gov/geo/tiger/TIGER2024/{kind.upper()}/{f}"], check=True)


def zips():
    import geopandas as gpd, pandas as pd, shapely
    utm = 26918
    read = lambda kind, cs: pd.concat([gpd.read_file(f"zip://{folder()}/tl_2024_50{c}_{kind}.zip")[["FULLNAME", "geometry"]] for c in cs]).to_crs(utm)
    box = lambda *b: gpd.GeoSeries([shapely.box(*b)], crs=4326).to_crs(utm).iloc[0]
    A, B = read("areawater", AREA), read("linearwater", ("003",))
    pick = lambda T, *names: shapely.union_all(T[T.FULLNAME.isin(names)].geometry.make_valid())
    river = pick(A, "Connecticut Riv")
    wide = {"champlain": pick(A, "Lk Champlain", "Missisquoi Bay"), "deerfield": pick(A, "Grout Pond", "Somerset Reservoir", "Harriman Reservoir", "Sherman Reservoir"),
            "moore": pick(A, "Moore Reservoir"), "comerford": river.intersection(box(-72.0, 44.30, -71.873, 44.345))}
    thin = {"hoosic": pick(B, "Hoosic Riv"), "north_branch": pick(B, "North Branch Hoosic Riv")}
    Z, out = m.zones(vt.VT).to_crs(utm), {}
    for k, g in {**wide, **thin}.items():
        v = {} if g.is_empty else {str(z): (g.intersection(a.buffer(100)).area / 20_000 if k in wide else g.intersection(a.buffer(100)).length / 400) for z, a in zip(Z.zcta, Z.geometry)}
        out[k] = sorted(z for z, x in v.items() if x >= 1)
        print(k, len(out[k]), out[k], "left out", {z: round(x, 2) for z, x in v.items() if 0 < x < 1})
    if any(not v for v in out.values()):
        sys.exit(f"nothing for {[k for k, v in out.items() if not v]}")
    (Path(__file__).resolve().parent / "fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    {"fetch": fetch, "zips": zips}[sys.argv[1]]()
