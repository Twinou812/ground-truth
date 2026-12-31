"""Connecticut: waters where the state says no one should eat a fish, and the ZIP code areas each one touches.
fetch  reads the shapes of those rivers and lakes: the state's own stretches, on EPA's map (ATTAINS).
zips   writes the ZIP codes to pipeline-ct/fish-zips.json: 400 m or more of a river in the area or within 100 m of it, or 2 hectares of a lake (all but a tenth for Brewster Pond, which is small).
The waters and their ends are the ones in the state's fish guide of December 2026 (footnotes h, i and j). The state's stretches end at the same places, but for the Shetucket, cut here half a mile
below where it starts. Mercury and PCB limits that aren't "do not eat" for everyone, and the ones for the whole coast, are in the notes, not here.
Run from the project's top folder: .venv/bin/python -B -I pipeline-ct/ct_fish.py fetch|zips"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import connecticut as ct  # noqa: E402
R = Path(__file__).resolve().parent.parent
D = R / "data/raw/CT-local/2026-12-29"
UNITS = {
    "housatonic": [f"CT6000-00_0{i}" for i in (3, 4, 5, 6, 7)],
    "lillinonah": ["CT6000-00-5+L1_01"], "zoar": ["CT6000-00-5+L2_01", "CT6000-00-5+L2_02"], "lakeh": ["CT6000-00-5+L4_01"],
    "sprague": ["CT3805-00-3-L6_01", "CT3805-00-3-L7_01", "CT3805-00_02"], "brewster": ["CT6000-88-1-L1_01"], "union": ["CT4500-00-3-L3_01"],
    "natchaug": ["CT3200-00_01"], "willimantic": ["CT3100-00_01"], "shetucket": ["CT3800-00_05"],
    "hockanum_up": ["CT4500-00-3-L3_01", *(f"CT4500-00_0{i}" for i in ("4a", "4b", "5", "6a", "6b", "7", "8"))], "tankerhoosen": ["CT4503-00_01"],
    "hockanum_low": [f"CT4500-00_0{i}" for i in (1, 2, 3)]}


def fetch():
    want = sorted({u for v in UNITS.values() for u in v})
    where = "state='CT' AND assessmentunitidentifier IN (" + ",".join(f"'{u}'" for u in want) + ")"
    f = ["assessmentunitidentifier", "assessmentunitname", "reportingcycle", "fishconsumption_use"]
    rows = [{**a, "g": g.wkt} for a, g in ct.lines(ct.STREAMS, f, where, 200)] + ct.m.as_wkt(ct.m.rows_of(ct.AREAS, f, where, page=50, coarse=0.0001))
    if gone := set(want) - {r["assessmentunitidentifier"] for r in rows}:
        sys.exit(f"not on EPA's map: {gone}")
    if odd := [r["assessmentunitname"] for r in rows if r["fishconsumption_use"] != "Not Supporting"]:
        sys.exit(f"the state's report doesn't fail these for eating the fish: {odd}")
    (D / "fish-units.json").write_text(json.dumps(rows))
    print(len(rows), "rows for", len(want), "stretches")


def zips():
    import geopandas as gpd, shapely
    rows = json.loads((D / "fish-units.json").read_text())
    put = lambda g: gpd.GeoSeries([shapely.make_valid(g)], crs=4326).to_crs(32618).iloc[0]
    G = {k: put(shapely.union_all([shapely.make_valid(shapely.from_wkt(r["g"])) for r in rows if r["assessmentunitidentifier"] in v])) for k, v in UNITS.items()}
    top = min(shapely.get_coordinates(G["shetucket"]), key=lambda p: G["natchaug"].distance(shapely.Point(p)) + G["willimantic"].distance(shapely.Point(p)))
    G["shetucket"] = G["shetucket"].intersection(shapely.Point(top).buffer(805))
    Z = ct.m.zones(ct.CT)
    out = {}
    for k, g in G.items():
        parts = shapely.get_parts(g)
        line = shapely.union_all([p for p in parts if "Line" in p.geom_type]); lake = shapely.union_all([p for p in parts if "Polygon" in p.geom_type])
        got = {}
        for z, s in zip(Z.zcta, Z.geometry):
            near = s.buffer(100)
            a, b = line.intersection(near).length, lake.intersection(near).area
            if a >= 400 or b >= min(20000, .9 * (lake.area or 1e9)):
                got[str(z)] = (round(a), round(b))
        out[k] = sorted(got)
        print(k, round(line.length), "m,", round(lake.area / 1e4, 1), "ha", got)
    (R / "pipeline-ct/fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    {"fetch": fetch, "zips": zips}[sys.argv[1]]()
