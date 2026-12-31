"""North Dakota: the waters the state's fish chart names, and the ZIP code areas each one touches.
fetch  downloads the Census Bureau's water maps (TIGER 2024).
zips   writes the ZIP codes to pipeline-nd/fish-zips.json: 2 hectares of a lake or wide river in the area or within 100 m of it, or 400 m or more of the Red River's line.
The chart ("A Guide to Safe Eating of Fish Caught in North Dakota", July 2003, read in full on December 30, 2026) names Devils Lake, the Red River, Lake Oahe with the Missouri River, and Lake Sakakawea. Every other water shares one line.
It is not a map, so the match with ZIP codes is Ground Truth's work, and the report says so. The Census map draws the old bed of the Missouri inside Lake Sakakawea, so the river counts as the lake from Garrison Dam west to about Williston,
and as the Missouri River below the dam and above Williston. Stump Lake, which high water has joined to Devils Lake, isn't in the chart by name and isn't counted as Devils Lake.
Run from the project's top folder: .venv/bin/python -B -I pipeline-nd/nd_fish.py fetch|zips"""
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import nd  # noqa: E402
m = nd.m
WIDE = "005 015 017 025 027 029 035 053 055 057 059 061 063 065 067 071 077 085 097 099 105".split()
RED = "017 035 067 077 097 099".split()


def folder():
    return nd.ND.day() / "tiger"


def fetch():
    folder().mkdir(exist_ok=True)
    for kind, cs in (("areawater", WIDE), ("linearwater", RED)):
        for c in cs:
            f = f"tl_2024_38{c}_{kind}.zip"
            if not (folder() / f).exists():
                subprocess.run(["curl", "-sS", "-f", "-m", "60", "-o", str(folder() / f), f"https://www2.census.gov/geo/tiger/TIGER2024/{kind.upper()}/{f}"], check=True)


def zips():
    import geopandas as gpd, shapely
    utm = 32614
    box = lambda *b: gpd.GeoSeries([shapely.box(*b)], crs=4326).to_crs(utm).iloc[0]

    def pick(kind, cs, *names):
        got = []
        for c in cs:
            t = gpd.read_file(f"zip://{folder()}/tl_2024_38{c}_{kind}.zip")[["FULLNAME", "geometry"]].to_crs(utm)
            got += list(t[t.FULLNAME.isin(names)].geometry.make_valid())
        assert got, (kind, cs, names)
        return shapely.union_all(got)
    missouri = pick("areawater", WIDE, "Missouri Riv")
    lake = box(-103.62, 47.3, -101.43, 48.3)
    parts = {
        "devils": [pick("areawater", WIDE, "Devils Lk", "East Devils Lk")],
        "red": [pick("areawater", RED, "Red Riv"), pick("linearwater", RED, "Red Riv", "Red River of the N", "Red River of the North")],
        "oahe": [shapely.union_all([pick("areawater", WIDE, "Lk Oahe", "Oahe Reservoir"), missouri.difference(lake)])],
        "sakakawea": [shapely.union_all([pick("areawater", WIDE, "Lk Sakakawea", "Lake Sakakawea Riv", "Garrison Reservoir", "Garrison Bay"), missouri.intersection(lake)])],
    }
    Z, out = m.zones(nd.ND).to_crs(utm), {}
    for k, gs in parts.items():
        v = {}
        for i, g in enumerate(gs):
            for z, a in zip(Z.zcta, Z.geometry):
                if a.distance(g) <= 100:
                    x = g.intersection(a.buffer(100))
                    v[str(z)] = max(v.get(str(z), 0), x.length / 400 if i else x.area / 20_000)
        out[k] = sorted(z for z, x in v.items() if x >= 1)
        print(k, f"{sum(g.area for g in gs) / 1e6:.0f} km2", len(out[k]), out[k], "left out", {z: round(x, 2) for z, x in v.items() if x < 1})
    (Path(__file__).resolve().parent / "fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    {"fetch": fetch, "zips": zips}[sys.argv[1]]()
