"""Massachusetts: waters where the state says that no one should eat a fish, or no one should eat one kind of it, and the ZIP code areas each one touches.
fetch  reads the shapes: the state's own stretches and lakes on EPA's map (ATTAINS), and USGS's map (NHD) for the few that aren't there.
zips   writes the ZIP codes to pipeline-ma/fish-zips.json: 400 m or more of a river's middle line in the area or within 100 m of it, or 2 hectares of a lake (half of it, where the lake is smaller).
The waters and their towns are the ones in the Department of Public Health's Freshwater Fish Consumption Advisory Lookup Table, all 292 rows, read by eye on December 30, 2026. Only the rows for everyone are here.
A shape is cut to the towns the table names for it, because the state's stretches on EPA's map can start or end somewhere else. New Bedford Harbor inside the hurricane barrier comes from the state's page on eating fish.
Run from the project's top folder: .venv/bin/python -B -I pipeline-ma/ma_fish.py fetch|zips"""
import json, sys, urllib.parse, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import massachusetts as ma  # noqa: E402
m = ma.m
NHD = "https://hydro.nationalmap.gov/arcgis/rest/services/nhd/MapServer/"
# name: (numbers on EPA's map, towns). ANY: no one should eat any fish. SOME: no one should eat the kinds the note names.
ANY = {
    "ashumet": ("MA96004", "Mashpee,Falmouth"), "framingham": ("MA82044 MA82045", "Framingham"), "norton": ("MA62134 MA62-62 MA62-63", "Foxborough,Mansfield,Norton"),
    "chadwicks": ("MA84006", "Boxford,Haverhill"), "chicopee": ("MA36033", "Chicopee"), "claypit": ("MA71011", "Belmont"), "copicut": ("MA95175", "Dartmouth,Fall River"),
    "northriver": ("MA94-21 MA94-22 MA94-04 MA94-05 MA94175", "Hanson,Hanover,Norwell,Pembroke"), "wellfleet": ("MA96068 MA96070 MA96114 MA96115 MA96117 MA96179", "Wellfleet"),
    "pittsfield": ("MA21042 MA21071 MA21097", "Pittsfield"), "ayer": ("MA81053 MA81103", "Ayer"), "heard": ("MA82058", "Wayland"), "hocomonco": ("MA82060", "Westborough"), "hoosic": ("MA11-04 MA11-05", "North Adams,Williamstown"),
    "housatonic": ("MA21-02 MA21-04 MA21-19 MA21-20", "Dalton,Pittsfield,Lenox,Lee,Stockbridge,Great Barrington,Sheffield"), "haverhill": ("MA84028 MA84051", "Haverhill"), "malden": ("MA71-05", "Everett,Malden,Medford"),
    "mystic": ("MA71-02", "Arlington,Everett,Medford,Somerville"), "puffer": ("MA82092", "Maynard,Sudbury"), "truro": ("MA96260 MA96268", "Truro"),
    "sudburyriver": ("MA82A-25 MA82A-26 MA82A-03 MA82A-04", "Ashland,Framingham,Wayland,Sudbury,Lincoln,Concord"), "winthrop": ("MA72140", "Holliston"), "newbedford": ("MA95-42", "New Bedford,Fairhaven,Acushnet")}
SOME = {
    "aaron": ("MA94178", "Cohasset,Hingham,Scituate"), "ashfield": ("MA33001", "Ashfield"), "attitash": ("MA84002", "Amesbury,Merrimac"), "baldpate": ("MA91001", "Boxford"), "bigpond": ("MA31004", "Otis"),
    "buckley": ("MA32013", "Becket"), "charles": ("MA72-06 MA72-07 MA72-36 MA72-38", ""), "cochato": ("MA74-06 MA74021", "Randolph,Holbrook,Braintree"), "cochituate": ("MA82020 MA82125 MA82126 MA82127", "Framingham,Natick,Wayland"),
    "concordriver": ("MA82A-07 MA82A-08 MA82A-09", "Bedford,Billerica,Carlisle,Chelmsford,Concord,Lowell"), "connecticut": ("MA34-01 MA34-02 MA34-03 MA34-04 MA34-05", ""), "copicutriver": ("MA95-43 MA95031", "Dartmouth,Fall River"),
    "canton": ("MA73-05", "Canton"), "crystal": ("MA84010", "Haverhill"), "echo": ("MA72035", "Hopkinton,Milford"), "flax": ("MA93023", "Lynn"), "flint": ("MA84012", "Tyngsborough"), "foster": ("MA93026", "Swampscott"), "french": ("MA42-03 MA42-04", "Oxford,Webster"),
    "haggetts": ("MA84022", "Andover"), "hood": ("MA92025", "Topsfield,Ipswich"), "johns": ("MA96157", "Mashpee"), "lowe": ("MA92034", "Boxford"), "lowell": ("MA84A-29", "Lowell"), "lowermystic": ("MA71027", "Arlington,Medford"),
    "miacomet": ("MA97055", "Nantucket"), "suasco": ("MA82004", "Westborough"), "millers": ("MA35-01 MA35-02 MA35-03 MA35-04 MA35-05 MA35-20 MA35-21 MA35-14 MA35-11 MA35-29 MA35-30", ""),
    "millvale": ("MA84041", "Haverhill"), "motherbrook": ("MA73-28", "Boston"), "muddy": ("MA72-11", "Boston,Brookline"), "neponset": ("MA73-01 MA73-02 MA73-03", "Boston,Canton,Dedham,Milton,Norwood,Sharon,Walpole,Westwood"),
    "nippenicket": ("MA62131", "Bridgewater,Raynham"), "noquochoke": ("MA95113 MA95170 MA95171", "Dartmouth"), "otter": ("MA35-08", "Templeton,Winchendon"), "pentucketpond": ("MA91010", "Georgetown"), "pepperell": ("MA81-06", "Pepperell,Groton"),
    "pomps": ("MA83014", "Andover"), "quabbin": ("MA36129", ""), "wachusett": ("MA81147", ""), "quaboag": ("MA36130", "Brookfield,East Brookfield"), "ricecity": ("MA51-04 MA51-06", "Northbridge,Uxbridge"), "rollingdam": ("MA51-06", "Blackstone"),
    "rock": ("MA91012", "Georgetown"), "sherman": ("MA33018", "Rowe,Monroe"), "slough": ("MA96298", "Truro"), "snake": ("MA96302", "Sandwich"), "spy": ("MA71040", "Arlington"), "sudburyres": ("MA82106", "Marlborough,Southborough"),
    "naukeag": ("MA35090", "Ashburnham"), "upperres": ("MA35091", "Westminster"), "waite": ("MA51170", "Leicester"), "wenham": ("MA92073", "Beverly,Wenham"), "whitehall": ("MA82120", "Hopkinton"), "whitmans": ("MA74025", "Weymouth"),
    "whitney": ("MA35101", "Winchendon"), "windsor": ("MA32076", "Windsor")}
# on USGS's map only: (its names there, towns)
USGS = {"badluck": ("Badluck %", "Douglas"), "norton": ("Fulton Pond,Kingman Pond", "Foxborough,Mansfield,Norton"), "box": ("Box Pond", "Bellingham,Mendon"), "leverett": ("Leverett Pond", "Boston,Brookline")}


def towns(names):
    import shapely
    have = {r["TOWN"].title(): r["g"] for r in ma.MA.raw_json("wells.json")}
    want = [n for n in names.split(",") if n]
    if gone := [n for n in want if n not in have]:
        sys.exit(f"no such town: {gone}")
    return shapely.union_all([shapely.make_valid(shapely.from_wkt(have[n])) for n in want]) if want else None


def nhd(layer, name, box):
    q = dict(f="geojson", outSR=4326, where=f"gnis_name LIKE '{name}'", geometry=",".join(map(str, box)), geometryType="esriGeometryEnvelope", inSR=4326, spatialRel="esriSpatialRelIntersects", outFields="gnis_name", geometryPrecision=5)
    r = json.load(urllib.request.urlopen(urllib.request.Request(f"{NHD}{layer}/query", data=urllib.parse.urlencode(q).encode(), headers={"User-Agent": "Mozilla/5.0"}), timeout=60))
    assert "error" not in r and not r.get("exceededTransferLimit"), str(r)[:200]
    return r["features"]


def fetch():
    out, ids = {}, sorted({i for t in (ANY, SOME) for v, _ in t.values() for i in v.split()})
    for a in range(0, len(ids), 40):
        where = "state='MA' AND assessmentunitidentifier IN (" + ",".join(f"'{i}'" for i in ids[a:a + 40]) + ")"
        for r in [{**x, "g": g.wkt} for x, g in ma.lines(ma.STREAMS, ["assessmentunitidentifier"], where, 50)] + m.as_wkt(m.rows_of(ma.AREAS, ["assessmentunitidentifier"], where, page=10, coarse=0.0001)):
            out.setdefault(r["assessmentunitidentifier"], []).append(r["g"])
    if gone := set(ids) - set(out):
        sys.exit(f"not on EPA's map: {gone}")
    us = {}
    for k, (names, where) in USGS.items():
        for n in names.split(","):
            f = [x for layer in ((6,) if "River" in n else (12, 9)) for x in nhd(layer, n, towns(where).bounds)]
            print(k, n, len(f), {x["properties"].get("gnis_name") or x["properties"].get("GNIS_NAME") for x in f})
            us.setdefault(k, []).extend(x["geometry"] for x in f)
    (ma.MA.day() / "fish-waters.json").write_text(json.dumps({"epa": out, "usgs": us}))


def zips():
    import geopandas as gpd, shapely
    from shapely.geometry import shape
    D, Z, out = json.loads((ma.MA.day() / "fish-waters.json").read_text()), m.zones(ma.MA), {}
    put = lambda g: gpd.GeoSeries([shapely.make_valid(g)], crs=4326).to_crs(26986).iloc[0]
    for k in dict.fromkeys([*ANY, *SOME, *USGS]):
        got = {}
        for ids, where, geos in ((*(ANY.get(k) or SOME.get(k) or ("", "")), None), ("", (USGS.get(k) or ("", ""))[1], D["usgs"].get(k))):
            shapes = [shapely.from_wkt(w) for i in ids.split() for w in D["epa"][i]] if geos is None else [shape(g) for g in geos]
            if not shapes:
                continue
            clip = put(towns(where)).buffer(300) if where else None
            for one in ([shapely.union_all([shapely.make_valid(s) for s in shapes])] if geos is None else [shapely.make_valid(s) for s in shapes]):
                g = put(one)
                g = g.intersection(clip) if clip else g
                parts = shapely.get_parts(shapely.get_parts(g))
                line, lake = (shapely.union_all([p for p in parts if t in p.geom_type]) for t in ("Line", "Polygon"))
                for z, s in zip(Z.zcta, Z.geometry):
                    near = s.buffer(100)
                    a = line.intersection(near).length
                    b = max((p.intersection(near).area / min(20000, .5 * p.area) for p in shapely.get_parts(lake) if p.area > 1000), default=0)
                    if a >= 400 or b >= 1:
                        got[str(z)] = 1
        out[k] = sorted(got)
        print(k, " ".join(out[k]) or "NOTHING")
    (Path(__file__).resolve().parent / "fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    {"fetch": fetch, "zips": zips}[sys.argv[1]]()
