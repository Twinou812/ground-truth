"""Minnesota: the waters with the strictest fish advice, and the ZIP code areas each one touches.
fetch  downloads the Census Bureau's water maps (TIGER 2024), and two reservoirs by Duluth from the USGS water map (NHD), because the Census map has no name for them.
zips   writes the ZIP codes to pipeline-mn/fish-zips.json: 2 hectares of a lake or wide river in the area or within 100 m of it (or a third of a small lake), or 400 m or more of a creek's line.
The waters are the ones the report names one by one from the health department's two files, "Waterbody Specific Guidelines: Rivers" (March 2026) and the table for other waters (April 18, 2025), read in full on December 30, 2026.
Raleigh Creek has no name on either map, so it goes by the three towns the state names with it (RALEIGH). The state's files are not maps, so the match with ZIP codes is Ground Truth's work, and the report says so.
Lakes with advice only in the DNR's LakeFinder are not here: its robots.txt closes it to scripts.
Run from the project's top folder: .venv/bin/python -B -I pipeline-mn/mn_fish.py fetch|zips"""
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mn  # noqa: E402
m = mn.m
COUNTIES = "019 027 037 041 049 053 069 085 089 091 107 119 123 137 157 163 167 169".split()
NHD = ("https://hydro.nationalmap.gov/arcgis/rest/services/nhd/MapServer/12/query?geometry=-92.35,46.80,-92.05,47.05&geometryType=esriGeometryEnvelope&inSR=4326&spatialRel=esriSpatialRelIntersects"
       "&outFields=gnis_name,areasqkm,ftype&where=areasqkm%3E1&returnGeometry=true&outSR=4326&f=geojson")
RALEIGH = ("Oakdale", "Lake Elmo", "Stillwater")


def folder():
    return mn.MN.day() / "tiger"


def fetch():
    folder().mkdir(exist_ok=True)
    get = lambda f, u: (folder() / f).exists() or subprocess.run(["curl", "-sS", "-f", "-m", "60", "-o", str(folder() / f), u], check=True)
    for kind in ("areawater", "linearwater"):
        for c in COUNTIES:
            f = f"tl_2024_27{c}_{kind}.zip"
            get(f, f"https://www2.census.gov/geo/tiger/TIGER2024/{kind.upper()}/{f}")
    get("tl_2024_27_place.zip", "https://www2.census.gov/geo/tiger/TIGER2024/PLACE/tl_2024_27_place.zip")
    get("nhd-duluth-lakes.json", NHD)


def zips():
    import geopandas as gpd, shapely
    utm = 26915
    box = lambda *b: gpd.GeoSeries([shapely.box(*b)], crs=4326).to_crs(utm).iloc[0]
    have = {}

    def pick(kind, cs, *names):
        got = []
        for c in cs.split():
            if (kind, c) not in have:
                have[kind, c] = gpd.read_file(f"zip://{folder()}/tl_2024_27{c}_{kind}.zip")[["FULLNAME", "geometry"]].to_crs(utm)
            t = have[kind, c]
            got += list(t[t.FULLNAME.isin(names)].geometry.make_valid())
        assert got, (kind, cs, names)
        return shapely.union_all(got)
    A = lambda cs, *n: pick("areawater", cs, *n)
    B = lambda cs, *n: pick("linearwater", cs, *n)
    nhd = gpd.read_file(folder() / "nhd-duluth-lakes.json").to_crs(utm)
    big = lambda n: shapely.union_all(nhd[nhd.GNIS_NAME == n].geometry.make_valid())
    river = A("037 049 053 123 157 163", "Mississippi Riv", "Lk Pepin").difference(box(-93.6, 44.916, -93.17, 45.4)).intersection(box(-93.25, 44.325, -91.9, 45.0))      # Ford Dam in St. Paul to the dam by Kellogg
    metro = box(-93.4, 45.0, -93.3, 45.08)
    wide = {
        "crow_south": A("019", "S Fork Crow Riv"), "crow_otter": A("085", "Otter Lk"),
        "bloomington": A("053", "Long Meadow Lk"), "mooney": A("053", "Mooney Lk"), "george": A("091", "Lk George"),
        "mississippi": river,
        "alexandria": A("041", "Lk Agnes", "Lk Henry", "Lk Winona"), "minneapolis": A("053", "Lk Calhoun", "Lk Harriet"), "minneapolis_month": A("053", "Cedar Lk", "Lk Hiawatha", "Lk of Isles", "Lk Nokomis").intersection(box(-93.35, 44.88, -93.2, 44.98)),
        "robbinsdale": A("053", "Crystal Lk", "Twin Lks", "Lower Twin Lk").intersection(metro),
        "ramsey": A("123", "Lk Johanna", "Little Johanna Lk", "Gervais Lk", "Keller Lk", "Lk Josephine", "Lk Phalen", "Lk McCarrons", "McCarrons Lk", "Lk McCarron"),
        "duluth": shapely.union_all([big("Fish Lake Reservoir"), big("Wild Rice Lake Reservoir")]), "forest_lake": A("163", "Clear Lk", "Mud Lk").intersection(box(-93.03, 45.2, -92.85, 45.3)), "tanners": A("163", "Tanners Lk"),
        "red_wide": A("069 089 107 119", "Red Riv"), "roseau_wide": A("069", "Roseau Riv"),
    }
    thin = {
        "crow_line": B("019 085", "South Fork Crow Riv", "S Fork Crow Riv", "McCuen Crk"), "vermillion": B("037 049", "Vermillion Riv", "North Branch Vermillion Riv", "S Branch Vermillion Riv"),
        "minnehaha": B("053", "Minnehaha Crk").intersection(box(-93.31, 44.88, -93.18, 44.95)), "battle": B("163", "Battle Crk"), "beaver_duluth": B("137", "Beaver Riv"), "miller": B("137", "Miller Crk"),
        "red_line": B("027 107 119 167", "Red Riv", "Red River of the N", "Red River of the North"), "roseau_line": B("069", "Roseau Riv"), "sturgeon": B("137", "Sturgeon Riv"),
    }
    Z, out = m.zones(mn.MN).to_crs(utm), {}
    for k, g in {**wide, **thin}.items():
        assert not g.is_empty, k
        need = min(20_000, g.area / 3) if k in wide else 400
        size = lambda x: (x.area if k in wide else x.length) / need
        v = {str(z): size(g.intersection(a.buffer(100))) for z, a in zip(Z.zcta, Z.geometry) if a.distance(g) <= 100}
        out[k] = sorted(z for z, x in v.items() if x >= 1)
        print(k, f"{g.area / 1e4:.0f} ha {g.length / 1000:.0f} km", len(out[k]), out[k], "left out", {z: round(x, 2) for z, x in v.items() if x < 1})
        assert out[k], k
    P = gpd.read_file(f"zip://{folder()}/tl_2024_27_place.zip").to_crs(utm)
    for n in RALEIGH:
        t = P[P.NAME == n].geometry.make_valid().iloc[0]
        s = {str(z): round(a.intersection(t).area / t.area, 2) for z, a in zip(Z.zcta, Z.geometry) if a.intersects(t)}
        print("town", n, s)
        out.setdefault("raleigh", []).extend(z for z, x in s.items() if x >= .1)
    out["raleigh"] = sorted(set(out["raleigh"]))
    # The state names "other unnamed ponds" in the refuge in Bloomington. The refuge runs along the Minnesota River there, so: the city's ZIP areas that touch the river.
    t = P[P.NAME == "Bloomington"].geometry.make_valid().iloc[0]
    r = A("053", "Minnesota Riv").intersection(t)
    more = [str(z) for z, a in zip(Z.zcta, Z.geometry) if a.intersection(t).distance(r) <= 100]
    print("Bloomington by the Minnesota River", more)
    out["bloomington"] = sorted({*out["bloomington"], *more})
    join = lambda n, *ks: out.update({n: sorted(set().union(*(out.pop(k) for k in ks)))})
    join("crow", "crow_south", "crow_otter", "crow_line"), join("red", "red_wide", "red_line"), join("roseau", "roseau_wide", "roseau_line")
    print({k: len(v) for k, v in out.items()}, out["raleigh"])
    (Path(__file__).resolve().parent / "fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    {"fetch": fetch, "zips": zips}[sys.argv[1]]()
