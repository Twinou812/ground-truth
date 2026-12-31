"""Montana: waters where the state's fish guide says no one should eat a fish or shellfish, and the ZIP code areas each one touches.
fetch  reads those rivers and lakes from USGS's map of streams and lakes (NHD).
zips   writes the ZIP codes to pipeline-mt/fish-zips.json: 400 m or more of a river's middle line in the area or within 100 m of it, or 2 hectares of a lake (half of it, where the lake is smaller).
The waters are the ones where the guide of April 21, 2026 says "avoid" in both columns, the one for men and the one for women of childbearing age and children. The chart is a picture. It was read
twice, once by machine and once by eye, and the two agreed on every cell. Rows that say "avoid" only for women and children aren't here: a note for the whole state tells of them.
USGS's map has no line named Browns Gulch (near Rocker), so its ZIP code area, 59701, was set by hand from points along it (BY_HAND).
Some rows are for one size of fish only, and the note says which. The Fifth Street ponds in Libby (59923) and the Firehole River (in Wyoming, told of in 59758) were set by hand.
Run from the project's top folder: .venv/bin/python -B -I pipeline-mt/mt_fish.py fetch|zips"""
import json, sys, urllib.parse, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import montana as mt  # noqa: E402
R = Path(__file__).resolve().parent.parent
D = R / "data/raw/MT-local/2026-12-29"
NHD = "https://hydro.nationalmap.gov/arcgis/rest/services/nhd/MapServer/"
LINES = {"clarkfork": ("Clark Fork%", (-115.25, 46.84, -114.1175, 47.3665)), "snow": ("Snow Creek", (-110.80, 46.93, -110.62, 47.02)), "carpenter": ("Carpenter Creek", (-110.80, 46.93, -110.62, 47.02)),
         "dryfork": ("Dry Fork Belt Creek", (-110.90, 46.90, -110.45, 47.15)), "blackeagle": ("Missouri River", (-111.36, 47.48, -111.18, 47.57)), "bitterroot": ("Bitterroot River", (-114.35, 45.85, -113.9, 46.90)),
         "silver": ("Silver Creek", (-112.30, 46.62, -111.90, 46.82))}
LAKES = {"bighorn": ("Bighorn Lake", (-108.4, 44.7, -107.8, 45.35)), "cabinet": ("Cabinet Gorge Res%", (-116.10, 47.95, -115.70, 48.20)), "flathead": ("Flathead Lake", (-114.45, 47.6, -113.9, 48.2)),
         "frances": ("Lake Frances", (-112.40, 48.2, -112.0, 48.4)), "helena": ("Lake Helena", (-112.05, 46.62, -111.80, 46.78)), "willow": ("Lower Willow Creek Res%", (-113.6, 46.3, -113.0, 46.75)),
         "noxon": ("Noxon%Res%", (-115.95, 47.5, -115.2, 48.05)), "sandstone": ("%Sandstone%", (-104.9, 46.1, -103.9, 46.8)), "tiber": ("Lake Elwell", (-111.6, 48.15, -110.8, 48.5))}

# Read by a person: Browns Gulch by Rocker, the ponds on Fifth Street in Libby, and the Firehole River, which is in Wyoming (West Yellowstone is the Montana town by that gate).
BY_HAND = {"browns": ["59701"], "libby": ["59923"], "firehole": ["59758"]}


def ask(layer, name, b):
    q = dict(f="geojson", outSR=4326, where=f"gnis_name LIKE '{name}'", geometry=",".join(map(str, b)), geometryType="esriGeometryEnvelope", inSR=4326,
             spatialRel="esriSpatialRelIntersects", outFields="gnis_name,ftype", geometryPrecision=5)
    r = json.load(urllib.request.urlopen(urllib.request.Request(f"{NHD}{layer}/query", data=urllib.parse.urlencode(q).encode(), headers={"User-Agent": "Mozilla/5.0"}), timeout=60))
    assert "error" not in r and not r.get("exceededTransferLimit"), str(r)[:200]
    return r["features"]


def fetch():
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as ex:
        a = {k: ex.submit(ask, 6, *v) for k, v in LINES.items()}
        b = {k: ex.submit(lambda v: ask(12, *v) or ask(9, *v), v) for k, v in LAKES.items()}
        out = {k: f.result() for k, f in {**a, **b}.items()}
    for k, v in out.items():
        print(k, len(v), sorted({str(f["properties"].get("gnis_name") or f["properties"].get("GNIS_NAME")) for f in v})[:9])
    (D / "fish-usgs.json").write_text(json.dumps(out))


def zips():
    import geopandas as gpd, shapely
    from shapely.geometry import box, shape
    U = json.loads((D / "fish-usgs.json").read_text())
    put = lambda g: gpd.GeoSeries([g], crs=4326).to_crs(32612).iloc[0]
    Z = mt.m.zones(mt.MT)
    out = {}
    for k, fs in ((k, U[k]) for k in (*LINES, *LAKES)):
        g = shapely.union_all([shapely.make_valid(shape(f["geometry"])) for f in fs])
        g = put(g.intersection(box(*LINES[k][1])) if k in LINES else g)
        got = {}
        for z, s in zip(Z.zcta, Z.geometry):
            hit = g.intersection(s.buffer(100))
            if k in LINES and hit.length >= 400 or k in LAKES and hit.area >= min(20000, .5 * g.area) and hit.area:
                got[str(z)] = round(hit.length if k in LINES else hit.area / 1e4)
        out[k] = sorted(got)
        c = gpd.GeoSeries([g.centroid], crs=32612).to_crs(4326).iloc[0] if not g.is_empty else None
        print(k, round(g.length) if k in LINES else round(g.area / 1e4, 1), c and (round(c.y, 3), round(c.x, 3)), got)
    (R / "pipeline-mt/fish-zips.json").write_text(json.dumps({**out, **BY_HAND}, indent=0) + "\n")


if __name__ == "__main__":
    {"fetch": fetch, "zips": zips}[sys.argv[1]]()
