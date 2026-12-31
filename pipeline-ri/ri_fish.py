"""Rhode Island: the ZIP code areas touched by the three waters in the state's fish table.

The table (health.ri.gov/mercury-poisoning/fish, updated August 6, 2026, read on December 30, 2026) names places in words and has no map. So the match with ZIP codes is Ground Truth's work, and the report says so.
- Woonasquatucket River below the dam at Cricket Field: from the Johnston and Smithfield line (RIDOH: the line is close to the dam) to Providence. The shapes are the state's own stretches 10C and 10D, from EPA's map.
- Pawcatuck River downstream of Burdickville Road: the state's stretches 18C (only the part west of the road's bridge), 18D and 18E, to where the river turns tidal. The bridge is from the Census Bureau's roads.
- Grills Preserve Pond has no shape on EPA's map. RIDOH puts it beside the old Bradford mill in Westerly, so it goes with the ZIP code areas of both Bradford (02808) and Westerly (02891).
A ZIP code area is listed when at least 400 meters of the water lie within 100 meters of it. Connecticut's bank of the Pawcatuck has Connecticut's own advice.

Run from the project's top folder: .venv/bin/python -B -I pipeline-ri/ri_fish.py     writes pipeline-ri/fish-zips.json"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ri  # noqa: E402
R = Path(__file__).resolve().parent.parent
RIVER = {"woonasquatucket": ["RI0002007R-10C", "RI0002007R-10D"], "pawcatuck": ["RI0008039R-18C", "RI0008039R-18D", "RI0008039R-18E"]}


def main():
    import geopandas as gpd, shapely
    ids = [u for v in RIVER.values() for u in v]
    got = {a["assessmentunitidentifier"]: g for a, g in ri.lines(ri.STREAMS, ["assessmentunitidentifier"], "assessmentunitidentifier IN ('" + "','".join(ids) + "')", 200)}
    assert set(got) == set(ids), got.keys()
    roads = gpd.read_file(f"zip://{sorted((R / 'data/raw/RI-local').glob('*/tl_2020_44009_roads.zip'))[-1]}")
    road = shapely.union_all(list(roads[roads.FULLNAME == "Burdickville Rd"].to_crs(4326).geometry))
    at = got["RI0008039R-18C"].intersection(road)
    assert not at.is_empty, "the road doesn't cross the river"
    west = max(p.x for p in shapely.get_parts(at))          # the road crosses twice; the one farther up the river, so nothing is missed
    print("bridge", [(round(p.y, 4), round(p.x, 4)) for p in shapely.get_parts(at)])
    got["RI0008039R-18C"] = got["RI0008039R-18C"].intersection(shapely.box(-72, 41, west, 42))
    z, out = ri.m.zones(ri.RI), {"grills": ["02808", "02891"]}
    for k, units in RIVER.items():
        g = gpd.GeoSeries([shapely.union_all([got[u] for u in units])], crs=4326).to_crs(ri.RI.epsg).iloc[0]
        part = {str(c): g.intersection(a.buffer(100)).length for c, a in zip(z.zcta, z.geometry)}
        out[k] = sorted(c for c, n in part.items() if n >= 400)
        print(k, out[k], "left out", {c: round(n) for c, n in part.items() if 0 < n < 400})
    (R / "pipeline-ri/fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    main()
