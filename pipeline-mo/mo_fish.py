"""Missouri: waters where the state says that no one should eat some fish or their eggs, and the ZIP code areas each one touches.
fetch  reads those waters' lines and the lake from USGS's map (NHD).
zips   writes the ZIP codes to pipeline-mo/fish-zips.json: 400 m or more of a river's middle line in the area or within 100 m of it, or 2 hectares of the lake (half of it, if it is smaller).
The waters are the five "Do not eat" rows for all consumers in the Department of Health and Senior Services' Missouri Fish Advisory, last updated March 2024, read on December 30, 2026
(reports-dec26/MO-research/04-fish.md has them word for word). The state gives no map of them, so the match with ZIP codes is Ground Truth's work, and the report says so:
- Big River in St. Francois and Jefferson Counties. It runs through Washington County between the two; the list doesn't name it there, so that part is left out.
- Flat River from Highway B to where it enters Big River, six miles. - Big Creek from Hogan to Chloride, near Glover, Iron County.
- Adair, Sweetwater and Logan Creeks "from Adair Creek to Susie Creek", Reynolds County. - Lake Buteo, Johnson County. - The Missouri and Mississippi Rivers (sturgeon eggs), Missouri's side only.
Run from the project's top folder: .venv/bin/python -B -I pipeline-mo/mo_fish.py fetch|zips"""
import json, sys, urllib.parse, urllib.request
import shapely.ops
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mo  # noqa: E402
m = mo.m
NHD = "https://hydro.nationalmap.gov/arcgis/rest/services/nhd/MapServer/"
# name: (USGS layer, its name there, box to ask in: west, south, east, north)
ASK = {
    "missouri": (4, "Missouri River", (-95.9, 38.4, -90.0, 40.7)), "mississippi": (4, "Mississippi River", (-91.8, 35.9, -89.0, 40.7)),
    "big": (6, "Big River", (-90.9, 37.6, -90.4, 38.5)), "flat": (6, "Flat River", (-90.7, 37.7, -90.4, 37.95)), "bigcreek": (6, "Big Creek", (-90.85, 37.2, -90.55, 37.65)),
    "adair": (6, "Adair Creek", (-91.35, 37.1, -90.8, 37.6)), "sweetwater": (6, "Sweetwater Creek", (-91.35, 37.1, -90.8, 37.6)), "logan": (6, "Logan Creek", (-91.35, 37.0, -90.7, 37.6)), "susie": (6, "Susie Creek", (-91.35, 37.0, -90.7, 37.6)),
    "buteo": (12, "%Buteo%", (-93.7, 38.7, -93.5, 38.85)),
}


def nhd(layer, name, box):
    out = []
    while True:
        q = dict(f="geojson", outSR=4326, where=f"gnis_name LIKE '{name}'", geometry=",".join(map(str, box)), geometryType="esriGeometryEnvelope", inSR=4326, spatialRel="esriSpatialRelIntersects",
                 outFields="gnis_name", geometryPrecision=5, maxAllowableOffset=0.0002, resultOffset=len(out), resultRecordCount=500)
        r = json.load(urllib.request.urlopen(urllib.request.Request(f"{NHD}{layer}/query", data=urllib.parse.urlencode(q).encode(), headers={"User-Agent": "Mozilla/5.0"}), timeout=60))
        if "error" in r:
            sys.exit(str(r)[:300])
        out += r["features"]
        if len(r["features"]) < 500:
            return out


def fetch():
    import concurrent.futures as c
    from shapely.geometry import shape
    with c.ThreadPoolExecutor(4) as e:
        got = dict(zip(ASK, e.map(lambda k: [shape(f["geometry"]).wkt for f in nhd(*ASK[k]) if f["geometry"]], ASK)))
    print({k: len(v) for k, v in got.items()})
    (mo.MO.day() / "fish-waters.json").write_text(json.dumps(got))


def zips():
    import geopandas as gpd, shapely
    from shapely.geometry import box
    root = Path(__file__).resolve().parent.parent
    raw = json.loads((mo.MO.day() / "fish-waters.json").read_text())
    got = {k: shapely.union_all(shapely.from_wkt(v)) for k, v in raw.items() if v}
    put = lambda g: gpd.GeoSeries([g], crs=4326).to_crs(32615).iloc[0]
    county = gpd.read_file("zip://" + str(sorted((root / "data/raw").glob("**/cb_20*_us_county_500k.zip"))[-1]))
    county = county[county.STATEFP == "29"].to_crs(32615)
    of = lambda *names: shapely.union_all([g for n, g in zip(county.NAME, county.geometry) if n in names])
    line = {k: put(g) for k, g in got.items()}
    line["big"] = line["big"].intersection(of("St. Francois", "Jefferson").buffer(200))          # the river is the line between counties in places
    line["bigcreek"] = put(got["bigcreek"].intersection(box(-91, 37.4606 - .003, -90, 37.5112 + .003)))          # Chloride to Hogan, by the federal list of place names
    flat = shapely.line_merge(line["flat"])
    end = shapely.Point(flat.coords[-1]) if flat.coords[-1][1] > flat.coords[0][1] else shapely.Point(flat.coords[0])          # its mouth, at the north end
    line["flat"] = shapely.ops.substring(flat, *sorted((flat.project(end), abs(flat.project(end) - 6 * mo.MILE))))
    line["reynolds"] = shapely.union_all([line["adair"], line["sweetwater"], put(got["logan"].intersection(box(-92, 36, -90, 37.36))).intersection(of("Reynolds"))])          # Susie Creek isn't on the federal map, so Logan Creek runs to the county line
    Z, out = m.zones(mo.MO), {}
    for k in ("missouri", "mississippi", "big", "flat", "bigcreek", "reynolds", "buteo"):
        g = line[k]
        if k == "buteo":
            n = {str(z): g.intersection(a.buffer(100)).area / min(20_000, g.area / 2) for z, a in zip(Z.zcta, Z.geometry)}
        else:
            n = {str(z): g.intersection(a.buffer(100)).length / 400 for z, a in zip(Z.zcta, Z.geometry)}
        out[k] = sorted(z for z, v in n.items() if v >= 1)
        print(k, f"{g.length / mo.MILE:.1f} mi" if k != "buteo" else f"{g.area / 4046.86:.0f} acres", len(out[k]), out[k], "left out", {z: round(v, 2) for z, v in n.items() if 0 < v < 1})
        assert out[k], k
    (Path(__file__).resolve().parent / "fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    {"fetch": fetch, "zips": zips}[sys.argv[1]]()
