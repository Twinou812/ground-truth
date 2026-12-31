"""South Carolina: waters where the state's fish table says do not eat some or all kinds of fish, for everyone, and the ZIP code areas each one touches.
fetch  reads the state's own shapes of its advisory waters (S.C. Department of Environmental Services, FishAdvisories, layer 2). It asks for the water's name and nothing else.
zips   writes the ZIP codes to pipeline-sc/fish-zips.json: a ZIP code area is listed when the water's shape reaches into it, or comes within 100 m, over at least 400 m of river or 2 hectares of lake.
Which kinds of fish the state names for each water is not here. It was read by eye from the state's table, a PDF with no date printed on it, on December 30, 2026.
Run from the project's top folder: .venv/bin/python -B -I pipeline-sc/sc_fish.py fetch|zips"""
import json, sys, urllib.parse, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sc as s  # noqa: E402
R = Path(__file__).resolve().parent.parent
D = R / "data/raw/SC-local/2026-12-30"
U = "https://gis.des.sc.gov/gisserver/rest/services/water/FishAdvisories/MapServer/2/query"


def fetch():
    q = dict(f="geojson", where="1=1", outFields="NAME,ADVISORY,TYPE", outSR=4326, geometryPrecision=5)
    r = json.load(urllib.request.urlopen(urllib.request.Request(U, data=urllib.parse.urlencode(q).encode(), headers={"User-Agent": "Mozilla/5.0"}), timeout=120))
    assert "error" not in r and not r.get("exceededTransferLimit") and len(r["features"]) == 114, str(r)[:200]
    (D / "fish-waters.json").write_text(json.dumps(r["features"]))
    for f in sorted(r["features"], key=lambda f: f["properties"]["NAME"]):
        print(f["properties"])


# our short name: the state's names for it on the map. These are the ones with "do not eat any" for at least one kind of fish, for everyone.
WATERS = {
    "ashley": ["Ashley River"], "blackmingo": ["Black Mingo Creek"], "black": ["Black River"], "combahee": ["Combahee River"], "coosawhatchie": ["Coosawhatchie River"], "edisto": ["Edisto River"],
    "fourhole": ["Four Hole Swamp"], "conestee": ["Lake Conestee"], "robinson": ["Lake H.B. Robinson"], "hartwellall": ["Lake Hartwell-12 Mile Creek", "Lake Hartwell-Seneca River Arm"],
    "hartwell": ["Lake Hartwell-All Remaining", "Lake Hartwell-GA"], "wallace": ["Lake Wallace-Diversion Lake"], "langley": ["Langley Pond"], "littlepeedee": ["Little Pee Dee River"],
    "littlesalk": ["Little Salkehatchie River"], "lumber": ["Lumber River"], "lynches": ["Lynches River"], "new": ["New River"], "northedisto": ["North Fork Edisto River"], "penny": ["Penny Creek"],
    "pocotaligo": ["Pocotaligo River"], "russ": ["Russ Creek"], "salkehatchie": ["Salkehatchie River"], "savannahupper": ["Savannah River-S"], "savannahlower": ["Savannah River-119"],
    "sesqui": ["Sequicentennial State Park"], "southedisto": ["South Fork Edisto River"], "southsantee": ["South Santee River"], "waccamaw": ["Waccamaw River"],
}


def zips():
    import geopandas as gpd, shapely
    from shapely.geometry import shape
    rows = [f for f in json.loads((D / "fish-waters.json").read_text()) if f["properties"]["ADVISORY"] != "No Advisory"]
    names = {f["properties"]["NAME"].strip() for f in rows}
    put = lambda gs: gpd.GeoSeries(gs, crs=4326).to_crs(32617).buffer(0)
    Z = s.m.zones(s.SC)
    out = {}
    for k, want in WATERS.items():
        assert set(want) <= names, (k, want)
        mine = [f for f in rows if f["properties"]["NAME"].strip() in want]
        got = {}
        for g in put([shapely.make_valid(shape(f["geometry"])) for f in mine]):
            w = 2 * g.area / g.length                       # about how wide it is drawn: a river is a strip a few meters wide or less, a lake has its real shape
            for z, a in zip(Z.zcta, Z.geometry):
                p = g.intersection(a.buffer(100)).area
                if p:
                    size = p / w / 400 if w < 20 else p / 20_000
                    got[str(z)] = max(got.get(str(z), 0), size)
        out[k] = sorted(z for z, n in got.items() if n >= 1)
        assert out[k], k
        print(k, out[k], "left out", {z: round(n, 2) for z, n in got.items() if n < 1})
    (R / "pipeline-sc/fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    {"fetch": fetch, "zips": zips}[sys.argv[1]]()
