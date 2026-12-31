"""Maine: waters where the state says that no one should eat the fish, and the ZIP code areas each one touches.
fetch  downloads the Census Bureau's water maps (TIGER 2024) for the counties around them.
zips   writes the ZIP codes to pipeline-me/fish-zips.json: 400 m or more of a stream in the area or within 100 m of it, or 2 hectares of a wide river.
The waters are the "do not eat" rows for everyone on the Maine CDC's "Fish and Seafood" page, read in a browser on December 30, 2026 (www.maine.gov refuses scripts).
The page has no map to download, so the match with ZIP codes is Ground Truth's work, and the report says so:
- By the Census map: Mere Brook (Brunswick); Fish Brook (Fairfield); Limestone Stream; Greenlaw Brook; the Presumpscot River between Little Falls Dam (South Windham, Gorham)
  and Mallison Falls Dam; the Kennebec River from the dam site in Augusta (44.32 N) to the Chops (43.98 N).
- With no name on the Census map, so by the town the page gives: Merriconeag Stream, Picnic Pond and Site 8 Stream (the former air station, Brunswick); the PAL Ponds (Fairfield);
  Durepo Pond (Limestone); Green Pond and Chapman Pit (the former Loring base, Limestone and Caribou).
- Sandy Stream: only the part from Stevens Road in Unity to Halfmoon Stream, so Unity only, not Freedom or Thorndike upstream.
- Little Madawaska River: only from Madawaska Dam to Grimes Mill Road, so Caribou only, not New Sweden or Stockholm upstream.
Run from the project's top folder: .venv/bin/python -B -I pipeline-me/me_fish.py fetch|zips"""
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import me  # noqa: E402
m = me.m
AREA, LINE = ("011", "015", "023"), ("003", "005", "025", "027")
TOWN = {"brunswick": ["04011"], "fairfield": ["04937"], "sandy": ["04988"], "madawaska": ["04736"]}


def folder():
    return me.ME.day() / "tiger"


def fetch():
    folder().mkdir(exist_ok=True)
    for kind, cs in (("areawater", AREA), ("linearwater", LINE)):
        for c in cs:
            f = f"tl_2024_23{c}_{kind}.zip"
            subprocess.run(["curl", "-sS", "-f", "-m", "60", "-o", str(folder() / f), f"https://www2.census.gov/geo/tiger/TIGER2024/{kind.upper()}/{f}"], check=True)


def zips():
    import geopandas as gpd, pandas as pd, shapely
    utm = 26919
    read = lambda kind, cs: pd.concat([gpd.read_file(f"zip://{folder()}/tl_2024_23{c}_{kind}.zip")[["FULLNAME", "geometry"]].assign(c=c) for c in cs]).to_crs(utm)
    box = lambda *b: gpd.GeoSeries([shapely.box(*b)], crs=4326).to_crs(utm).iloc[0]
    A, B = read("areawater", AREA), read("linearwater", LINE)
    pick = lambda T, c, names: shapely.union_all(T[T.c.isin(c) & T.FULLNAME.isin(names)].geometry)
    wide = {"kennebec": pick(A, AREA, ("Kennebec Riv",)).intersection(box(-70, 43.98, -69.5, 44.325))}
    thin = {"brunswick": pick(B, ("005",), ("Mere Brk",)), "fairfield": pick(B, ("025",), ("Fish Brk",)).intersection(box(-69.7, 44.55, -69.55, 44.7)),
            "limestone": pick(B, ("003",), ("Limestone Strm", "Durepo Brk")), "greenlaw": pick(B, ("003",), ("Greenlaw Brk",)), "presumpscot": pick(B, ("005",), ("Presumpscot Riv",)).intersection(box(-70.47, 43.70, -70.40, 43.74))}
    Z, out = m.zones(me.ME).to_crs(utm), {}
    for k, g in {**wide, **thin}.items():
        v = {} if g.is_empty else {str(z): (g.intersection(a.buffer(100)).area / 20_000 if k in wide else g.intersection(a.buffer(100)).length / 400) for z, a in zip(Z.zcta, Z.geometry)}
        out[k] = sorted(z for z, x in v.items() if x >= 1)
        print(k, len(out[k]), out[k], "left out", {z: round(x, 2) for z, x in v.items() if 0 < x < 1})
    for k, z in TOWN.items():
        if out.get(k, z) != z:
            sys.exit(f"{k}: the map says {out[k]}, the town {z}")
        out[k] = z
    if not out["presumpscot"]:          # the Census map has this part of the river without a line: both dams stand between Windham and Gorham
        out["presumpscot"] = ["04038", "04062"]
    if any(not v for v in out.values()):
        sys.exit(f"nothing for {[k for k, v in out.items() if not v]}")
    (Path(__file__).resolve().parent / "fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")
    print(out)


if __name__ == "__main__":
    {"fetch": fetch, "zips": zips}[sys.argv[1]]()
