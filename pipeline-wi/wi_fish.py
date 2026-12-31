"""Wisconsin: waters where the state says no one should eat some or all kinds of fish, and the ZIP code areas each one touches.
fetch  reads the state's own shapes of its advisory waters (Department of Natural Resources, "Site Specific Consumption Advisories"), with the advice in them.
zips   writes the ZIP codes to pipeline-wi/fish-zips.json: a ZIP code area is listed when the water's shape reaches into it, or comes within 100 m, over at least 400 m of river or 2 hectares of lake.
Which kinds of fish the state names is not in fish-zips.json. It was read by eye on December 30, 2026 from the state's booklet Choose Wisely 2026-2028 (PUB-FH-824, last revised November 2026), and
zips stops if the map no longer says "do not eat" for everyone at the same waters. The two differ in three places:
- La Crosse River: the booklet adds white bass.
- Silver Creek at Fort McCoy: in the booklet, not on the map. Its ZIP code is given by hand below.
- Lower Scott Flowage: the map says no one should eat lake sturgeon. The booklet has no line on it there, only just upstream.
Run from the project's top folder: .venv/bin/python -B -I pipeline-wi/wi_fish.py fetch|zips"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import wi as s  # noqa: E402
R = Path(__file__).resolve().parent.parent
D = R / "data/raw/WI-local/2026-12-30"
U = "https://dnrmaps.wi.gov/arcgis2/rest/services/FM_WFF/FM_FISH_CONSUMPTION_ADVISORIES_WTM_EXT/MapServer/0"


def ask(**q):
    for i in range(12):                                # the server fails about half the time, see wi.py
        try:
            return s.m.t.ask(U, **q)
        except SystemExit:
            if i == 11:
                raise
            time.sleep(3)


def fetch():
    n, rows = ask(returnCountOnly="true")["count"], []
    while len(rows) < n:
        rows += ask(outFields="ID,WATERBODY_NAME,CONSUMPTION_JSON", orderByFields="ID", resultOffset=len(rows), resultRecordCount=40, outSR=4326, geometryPrecision=5, maxAllowableOffset=0.0001)["features"]
    assert len({r["attributes"]["ID"] for r in rows}) == len(rows) == n, (len(rows), n)
    (D / "fish-waters.json").write_text(json.dumps(rows))
    print(n, "waters")


# our short name: the state's number for the water on its map
WATERS = {"cedar": 18850, "foxupper": 18857, "foxlower": 18858, "greenbay": 18862, "scott": 18899, "manitowoclower": 19459, "menominee": 19460, "root": 19466, "sheboygan": 19467, "nekoosa": 19471,
          "milwaukeeupper": 22196, "petenwell": 23114, "milwaukeelower": 23192, "manitowocmiddle": 24179, "manitowocsouth": 24192, "twin": 24318, "lakemichigan": 25404, "madison": 476497, "biron": 483201,
          "mohawksin": 504017, "lacrosse": 520642, "moen": 534081, "snowden": 584695}
BY_HAND = {"silver": ["54656"]}             # Silver Creek, from East Silver Lake Dam to Angelo Pond: both ends are in this ZIP code area


def zips():
    import geopandas as gpd, shapely
    rows = {r["attributes"]["ID"]: r for r in json.loads((D / "fish-waters.json").read_text())}
    everyone = {i for i, r in rows.items() if any(g["group_type"] == "O" and g["do_not_eat"] for g in json.loads(r["attributes"]["CONSUMPTION_JSON"]))}
    assert everyone == set(WATERS.values()), everyone ^ set(WATERS.values())
    Z = s.m.zones(s.WI)
    out = {}
    for k, i in WATERS.items():
        g = shapely.union_all([shapely.make_valid(shapely.Polygon(q)) for q in rows[i]["geometry"]["rings"] if len(q) > 3])
        g = gpd.GeoSeries([g], crs=4326).to_crs(32616).buffer(0).iloc[0]
        w = 2 * g.area / g.length                       # about how wide it is drawn: a river is a strip, a lake has its real shape
        got = {}
        for z, a in zip(Z.zcta, Z.geometry):
            p = g.intersection(a.buffer(100)).area
            if p:
                got[str(z)] = p / w / 400 if w < 60 else p / 20_000
        out[k] = sorted(z for z, n in got.items() if n >= 1)
        assert out[k], k
        print(k, rows[i]["attributes"]["WATERBODY_NAME"][:50], f"width {w:.0f} m", len(out[k]), out[k][:40], "left out", {z: round(n, 2) for z, n in got.items() if n < 1})
    out |= BY_HAND
    (R / "pipeline-wi/fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    {"fetch": fetch, "zips": zips}[sys.argv[1]]()
