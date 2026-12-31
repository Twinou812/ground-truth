"""Georgia: waters where the state says that no one should eat some fish or shellfish, and the ZIP code areas each one touches.
fetch  downloads the Census Bureau's water maps (TIGER 2024) for the counties around them.
zips   writes the ZIP codes to pipeline-ga/fish-zips.json: 400 m or more of a river's line in the area or within 100 m of it, or 2 hectares of a lake or a wide river.
The waters are the "Do Not Eat" rows of the Environmental Protection Division's "Guidelines For Eating Fish From Georgia Waters 2023", every page read by eye on December 30, 2026
(reports-dec26/GA-research/04-fish.md). The booklet has no map to download, so the match with ZIP codes is Ground Truth's work, and the report says so:
- Lake Allatoona. - Lake Hartwell, Georgia's side. - Spirit Creek above Richmond Factory Pond, Richmond County.
- Tallapoosa River "at Ga Hwy 27": shown along the river in Haralson County, where that road crosses it.
- The Turtle River system near Brunswick: Turtle, Buffalo, South Brunswick and Back Rivers, Purvis, Gibson, Terry and Dupree Creeks, St. Simons Sound. Purvis Creek has no name on the Census map; it joins the Turtle River next to Gibson Creek.
- King mackerel off the coast: the six counties on the ocean.
USGS's own map (NHD), used for other states, did not answer that day.
Run from the project's top folder: .venv/bin/python -B -I pipeline-ga/ga_fish.py fetch|zips"""
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ga  # noqa: E402
m = ga.m
AREA = ("015", "057", "067", "147", "119", "257", "127", "245", "143", "045")
LINE = ("127", "245", "143", "045")
COAST = ("Bryan", "Camden", "Chatham", "Glynn", "Liberty", "McIntosh")


def folder():
    return ga.GA.day() / "tiger"


def fetch():
    folder().mkdir(exist_ok=True)
    for kind, cs in (("areawater", AREA), ("linearwater", LINE)):
        for c in cs:
            f = f"tl_2024_13{c}_{kind}.zip"
            subprocess.run(["curl", "-sS", "-f", "-m", "60", "-o", str(folder() / f), f"https://www2.census.gov/geo/tiger/TIGER2024/{kind.upper()}/{f}"], check=True)


def zips():
    import geopandas as gpd, pandas as pd, shapely
    root = Path(__file__).resolve().parent.parent
    read = lambda kind, cs: pd.concat([gpd.read_file(f"zip://{folder()}/tl_2024_13{c}_{kind}.zip")[["FULLNAME", "geometry"]].assign(c=c) for c in cs]).to_crs(26917)
    A, B = read("areawater", AREA), read("linearwater", LINE)
    pick = lambda T, c, names: shapely.union_all(T[T.c.isin(c) & T.FULLNAME.isin(names)].geometry)
    lakes = {"allatoona": pick(A, ("015", "057", "067"), ("Allatoona Lk", "Allatoona Reservoir")), "hartwell": pick(A, ("147", "119", "257"), ("Hartwell Lk", "Hartwell Reservoir", "Lk Hartwell"))}
    pond = pick(A, ("245",), ("Richmond Factory Pond",))
    spirit = pick(B, ("245",), ("Spirit Crk",))
    lines = {"spirit": spirit.intersection(shapely.box(0, 0, pond.centroid.x, 9e6)), "tallapoosa": pick(B, ("143",), ("Tallapoosa Riv",))}          # upstream is west
    T = ("Turtle Riv", "Buffalo Riv", "South Brunswick Riv", "Back Riv", "Terry Crk", "Dupree Crk", "Gibson Crk", "St Simons Sound", "Brunswick Riv")
    lakes["turtle"] = shapely.union_all([pick(A, ("127",), T), pick(B, ("127",), T).buffer(25)])
    Z, out = m.zones(ga.GA).to_crs(26917), {}
    for k, g in {**lakes, **lines}.items():
        assert not g.is_empty, k
        v = {str(z): (g.intersection(a.buffer(100)).area / 20_000 if k in lakes else g.intersection(a.buffer(100)).length / 400) for z, a in zip(Z.zcta, Z.geometry)}
        out[k] = sorted(z for z, x in v.items() if x >= 1)
        print(k, len(out[k]), out[k], "left out", {z: round(x, 2) for z, x in v.items() if 0 < x < 1})
        assert out[k], k
    out["coast_counties"] = list(COAST)
    (Path(__file__).resolve().parent / "fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    {"fetch": fetch, "zips": zips}[sys.argv[1]]()
