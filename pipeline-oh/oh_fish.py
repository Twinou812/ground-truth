"""Ohio: waters where the state's fish advisory says do not eat, or do not wade or swim, and the ZIP code areas each one touches.
fetch  reads those rivers from USGS's map of streams (NHD).
zips   writes the ZIP codes to pipeline-oh/fish-zips.json: 400 m or more of the river's middle line in the area or within 100 m of it (700 m for the Ohio River, because the state's line runs along its bank).
The waters are the ones in the Ohio Department of Health's 2026 booklet, read by eye on December 30, 2026. The ends of each stretch are the roads and the lock the booklet names, found on the Census Bureau's road map:
Little Scioto, State Route 739 to Holland Road; Tuscarawas, Massillon to State Route 416 in New Philadelphia; Great Miami, Monument Avenue to Main Street in Moraine; Mahoning, NW Bridge Road to the
Pennsylvania line; Dicks Creek, its last 4.1 miles; Ottawa River, all of it in Lucas County; Ohio River, the Pennsylvania line to Belleville Lock.
Run from the project's top folder: .venv/bin/python -B -I pipeline-oh/oh_fish.py fetch|zips"""
import json, sys, urllib.parse, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ohio as oh  # noqa: E402
R = Path(__file__).resolve().parent.parent
D = R / "data/raw/OH-local/2026-12-30"
NHD = "https://hydro.nationalmap.gov/arcgis/rest/services/nhd/MapServer/6/query"
LINES = {"littlescioto": ("Little Scioto River", (-83.25, 40.5543, -83.10, 40.5932)), "ohio": ("Ohio River", (-82.0, 39.119, -80.519, 40.66)), "tuscarawas": ("Tuscarawas River", (-81.65, 40.4808, -81.30, 40.815)),
         "greatmiami": ("Great Miami River", (-84.30, 39.6876, -84.10, 39.7655)), "ottawa": ("Ottawa River", (-83.88, 41.60, -83.40, 41.7325)), "mahoning": ("Mahoning River", (-80.8365, 40.95, -80.519, 41.2592)),
         "dicks": ("Dicks Creek", (-84.45, 39.44, -84.20, 39.53))}
NEAR = {"ohio": 700}
LAST = {"dicks": 4.1 * 1609.344}  # only this much of it, measured from its mouth


def ask(name, b):
    q = dict(f="geojson", outSR=4326, where=f"gnis_name = '{name}'", geometry=",".join(map(str, b)), geometryType="esriGeometryEnvelope", inSR=4326,
             spatialRel="esriSpatialRelIntersects", outFields="gnis_name,ftype", geometryPrecision=5)
    r = json.load(urllib.request.urlopen(urllib.request.Request(NHD, data=urllib.parse.urlencode(q).encode(), headers={"User-Agent": "Mozilla/5.0"}), timeout=60))
    assert "error" not in r and not r.get("exceededTransferLimit"), str(r)[:200]
    return r["features"]


def fetch():
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as ex:
        out = dict(zip(LINES, ex.map(lambda v: ask(*v), LINES.values())))
    for k, v in out.items():
        print(k, len(v))
        assert v, k
    (D / "fish-usgs.json").write_text(json.dumps(out))


def zips():
    import geopandas as gpd, shapely
    from shapely.geometry import box, shape
    from shapely.ops import linemerge, substring
    U = json.loads((D / "fish-usgs.json").read_text())
    put = lambda g: gpd.GeoSeries([g], crs=4326).to_crs(32617).iloc[0]
    Z = oh.m.zones(oh.OH)
    out = {}
    for k in LINES:
        g = put(shapely.union_all([shapely.make_valid(shape(f["geometry"])) for f in U[k]]).intersection(box(*LINES[k][1])))
        if k in LAST:
            one = max(getattr(linemerge(g), "geoms", [linemerge(g)]), key=lambda x: x.length)
            ends = sorted([one, one.reverse()], key=lambda x: x.coords[0][0])   # Dicks Creek runs west, to the Great Miami
            g = substring(ends[0], 0, LAST[k])
        got = {str(z): round(g.intersection(s.buffer(NEAR.get(k, 100))).length) for z, s in zip(Z.zcta, Z.geometry)}
        out[k] = sorted(z for z, n in got.items() if n >= 400)
        print(k, round(g.length / 1609.344, 1), "miles", {z: n for z, n in got.items() if n})
    (R / "pipeline-oh/fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    {"fetch": fetch, "zips": zips}[sys.argv[1]]()
