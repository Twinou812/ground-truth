"""New Jersey: waters where the state says no one should eat a fish or crab, and the ZIP code areas each one touches.
fetch  reads those rivers and lakes from USGS's map of streams and lakes (NHD).
zips   writes the ZIP codes to pipeline-nj/fish-zips.json: 400 m or more of a river's middle line in the area or near it, or 2 hectares of a lake (half of it, where the lake is smaller).
The waters are the ones where the state's 2026 guide says "do not eat" for everyone. The hundreds of rows that say it only for the high-risk group aren't here: the note for the whole state tells of them.
"Near" is 100 m for a small stream and more for wide water, where the middle line is far from the bank (NEAR). The tidal ends are the first dams: Dundee Dam on the Passaic, Oradell Dam on the Hackensack, and Route 1 on the Raritan.
Named tidal streams that run into them aren't matched, and the note says that the advice covers them too.
Run from the project's top folder: .venv/bin/python -B -I pipeline-nj/nj_fish.py fetch|zips"""
import json, sys, urllib.parse, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import newjersey as nj  # noqa: E402
R = Path(__file__).resolve().parent.parent
D = R / "data/raw/NJ-local/2026-12-29"
NHD = "https://hydro.nationalmap.gov/arcgis/rest/services/nhd/MapServer/"
LINES = {"passaic": ("Passaic River", (-74.175, 40.705, -74.095, 40.8845)), "hackensack": ("Hackensack River", (-74.14, 40.70, -73.98, 40.957)), "arthur": ("Arthur Kill", (-74.30, 40.48, -74.13, 40.66)),
         "vankull": ("Kill Van Kull", (-74.17, 40.62, -74.05, 40.67)), "hudson": ("Hudson River", (-74.05, 40.64, -73.88, 41.00)), "raritan": ("Raritan River", (-74.43, 40.46, -74.25, 40.53)),
         "boundbrook": ("Bound Brook", (-74.55, 40.53, -74.36, 40.63))}
LAKES = {"raritanbay": ("Raritan Bay", (-74.32, 40.42, -74.00, 40.53)), "springlake": ("Spring Lake", (-74.45, 40.56, -74.40, 40.61)),
         "acres": ("Atlantic City Reservoir", (-74.56, 39.43, -74.47, 39.50)), "manahawkin": ("Manahawkin Lake", (-74.32, 39.66, -74.22, 39.73)), "strawbridge": ("Strawbridge Lake", (-75.00, 39.93, -74.92, 39.99)), "wilson": ("Wilson Lake", (-75.10, 39.60, -75.00, 39.70))}
BAY = [(-74.1455, 40.648), (-74.139, 40.672), (-74.119, 40.705)]     # USGS has no shape named Newark Bay, so this is its middle line, drawn by us
NEAR = {"newarkbay": 1300, "hudson": 1500, "arthur": 500, "vankull": 500, "raritan": 400, "hackensack": 400, "passaic": 200}


def ask(layer, name, b):
    q = dict(f="geojson", outSR=4326, where=f"gnis_name LIKE '{name}'", geometry=",".join(map(str, b)), geometryType="esriGeometryEnvelope", inSR=4326,
             spatialRel="esriSpatialRelIntersects", outFields="gnis_name,ftype", geometryPrecision=5)
    r = json.load(urllib.request.urlopen(urllib.request.Request(f"{NHD}{layer}/query", data=urllib.parse.urlencode(q).encode(), headers={"User-Agent": "Mozilla/5.0"}), timeout=60))
    assert "error" not in r and not r.get("exceededTransferLimit"), str(r)[:200]
    return r["features"]


def fetch():
    out = {k: ask(6, n, b) for k, (n, b) in LINES.items()}
    for k, (n, b) in LAKES.items():
        out[k] = ask(12, n, b) or ask(9, n, b)
    for k, v in out.items():
        print(k, len(v), sorted({str(f["properties"].get("gnis_name") or f["properties"].get("GNIS_NAME")) for f in v})[:9])
    (D / "fish-usgs.json").write_text(json.dumps(out))


def zips():
    import geopandas as gpd, shapely
    from shapely.geometry import box, shape
    U = json.loads((D / "fish-usgs.json").read_text())
    put = lambda g: gpd.GeoSeries([g], crs=4326).to_crs(32618).iloc[0]
    Z = nj.m.zones(nj.NJ)
    out = {}
    for k, fs in {**U, "newarkbay": []}.items():
        clip = box(*{**LINES, **LAKES, "newarkbay": ("", (-75, 40, -74, 41))}[k][1])
        g = put(shapely.union_all([shapely.make_valid(shape(f["geometry"])) for f in fs]).intersection(clip) if k in LINES else shapely.LineString(BAY) if k == "newarkbay" else shapely.union_all([shapely.make_valid(shape(f["geometry"])) for f in fs]))
        got = {}
        for z, s in zip(Z.zcta, Z.geometry):
            hit = g.intersection(s.buffer(NEAR.get(k, 100)))
            if k not in LAKES and hit.length >= 400 or k in LAKES and hit.area >= min(20000, .5 * g.area):
                got[str(z)] = round(hit.length if k not in LAKES else hit.area / 1e4)
        out[k] = sorted(got)
        print(k, round(g.length) if k not in LAKES else round(g.area / 1e4, 1), got)
    (D / "fish-zips-all.json").write_text(json.dumps(out))
    j = lambda *ks: sorted({z for k in ks for z in out[k]})
    (R / "pipeline-nj/fish-zips.json").write_text(json.dumps({"passaic": out["passaic"], "newark_bay": j("newarkbay", "hackensack", "arthur", "vankull"), "hudson": out["hudson"], "raritan": j("raritan", "raritanbay"),
        "bound_brook": j("boundbrook", "springlake"), "atlantic_city": out["acres"], "manahawkin": out["manahawkin"], "strawbridge": out["strawbridge"], "wilson": out["wilson"]}, indent=0) + "\n")


if __name__ == "__main__":
    {"fetch": fetch, "zips": zips}[sys.argv[1]]()
