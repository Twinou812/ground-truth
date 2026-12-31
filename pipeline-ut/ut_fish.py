"""Utah: waters where the state tells some people to eat none of a kind of fish, and the ZIP code areas each one touches.
zips   writes the ZIP codes to pipeline-ut/fish-zips.json: 2 hectares or more of the water in the area or within 100 m of it.
The waters come from the state's own page of fish advice, read by eye on December 30, 2026 (https://deq.utah.gov/dwq/fish-advisories). The table itself is not copied, because
Utah.gov's terms allow copies only of whole, unchanged documents. The match with ZIP codes is Ground Truth's work, and the report says so. What was matched, in degrees:
- ashley: the drainage area around Ashley Creek from the Green River up toward Vernal (unit UT14060010-001_00 in the state's 2026 water report). The state's fish page only says "Lower Ashley Creek Drainage",
  so taking the two to be the same is our reading. An area counts when 5 or more square km of the ZIP code is inside it.
- stewart: Stewart Lake, by Jensen. newcastle: Newcastle Reservoir. recapture: Recapture Reservoir (Recapture Creek). utahlake: Utah Lake.
The water maps are the Census Bureau's TIGER 2024, one file for each county, in data/raw/UT-local/2026-12-30/tiger. Lake outlines TIGER lacks come from EPA's copy of the state's 2026 water report.
Run from the project's top folder: .venv/bin/python -B -I pipeline-ut/ut_fish.py zips"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ut  # noqa: E402
m = ut.m
LAKES = {"stewart": "UT-L-14060010-009_00", "newcastle": "UT-L-16030006-008_00", "recapture": "UT-L-14080201-007_00", "ashley": "UT14060010-001_00"}


def zips():
    import geopandas as gpd, pandas as pd, shapely
    utm = 32612
    files = sorted((ut.UT.day() / "tiger").glob("*_areawater.zip"))
    A = pd.concat([gpd.read_file(f"zip://{f}")[["FULLNAME", "geometry"]].assign(c=f.name[10:13]) for f in files]).to_crs(utm); A["geometry"] = A.geometry.make_valid()
    unit = {}
    for r in ut.UT.raw_json("areas.json"):
        unit.setdefault(r["assessmentunitidentifier"], []).append(shapely.make_valid(shapely.from_wkt(r["g"])))
    onmap = lambda g: gpd.GeoSeries([g], crs=4326).to_crs(utm).iloc[0]
    W = {k: onmap(shapely.union_all(unit[u])) for k, u in LAKES.items()}
    W["utahlake"] = shapely.union_all(A[A.FULLNAME == "Utah Lk"].geometry)
    Z, out = m.zones(ut.UT).to_crs(utm), {}
    for k, g in W.items():
        assert not g.is_empty, k
        v = {str(z): g.intersection(a.buffer(100)).area / 20_000 for z, a in zip(Z.zcta, Z.geometry) if a.distance(g) < 100}
        need = 250 if k == "ashley" else 1
        out[k] = sorted(z for z, x in v.items() if x >= need)
        print(k, round(g.area / 1e6, 2), "km2", len(out[k]), out[k], "left out", {z: round(x, 2) for z, x in v.items() if x < need})
    (Path(__file__).resolve().parent / "fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    {"zips": zips}[sys.argv[1]]()
