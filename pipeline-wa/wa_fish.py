"""Washington: waters where the state Department of Health tells everyone to eat none of some kind of fish or shellfish, and the ZIP code areas each one touches.
zips   writes the ZIP codes to pipeline-wa/fish-zips.json: 2 hectares or more of the water in the area or within 100 m of it.
The waters come from the department's own fact sheets, read by eye on December 30, 2026 (their numbers are beside each one below). Its map table was not used: it
stands on a host whose terms forbid collecting what is in the service. The state has no file of these stretches we may use, so the match is Ground Truth's work, and the
report says so. Where a stretch starts and ends, in degrees:
- duwamish (333-084, 334-139): the Census Bureau's Duwamish Waterway, and the Duwamish River north of 47.50, about river mile 5.
- washington (334-263): Lake Washington. The ship canal and Lake Union aren't in it.
- wenatchee (334-131): the river as the Census Bureau draws it wide, from Lake Wenatchee to the Columbia.
- spokane_up (334-164): Upriver Dam (117.328 west) to the Idaho line. spokane_mid: Nine Mile Dam (117.545 west, 47.775 north) to Upriver Dam.
- hanford (334-410): the Columbia from McNary Dam (119.298 west) to Interstate 90 near Vantage (46.948 north). The Snake River isn't in it.
- middle (334-338): the Columbia from Ruckel Creek and Fort Raines, just above Bonneville Dam (121.92 west), to McNary Dam.
- roosevelt (334-305): Lake Roosevelt and the Columbia from Grand Coulee Dam (118.982 west) to Canada, without the Spokane arm above 118.2 west.
- ozette (334-373): the lake. pend (334-306): the Pend Oreille River in Washington.
The water maps are the Census Bureau's TIGER 2024, one file for each county, in data/raw/WA-local/2026-12-30/tiger.
Run from the project's top folder: .venv/bin/python -B -I pipeline-wa/wa_fish.py zips"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import wa  # noqa: E402
m = wa.m


def zips():
    import geopandas as gpd, pandas as pd, shapely
    utm = 32610
    files = sorted((wa.WA.day() / "tiger").glob("*_areawater.zip"))
    read = lambda f: gpd.read_file(f"zip://{f}")[["FULLNAME", "geometry"]].assign(c=f.name[10:13])
    A = pd.concat([read(f) for f in files]).to_crs(utm); A["geometry"] = A.geometry.make_valid()
    box = lambda *b: gpd.GeoSeries([shapely.box(*b).segmentize(.02)], crs=4326).to_crs(utm).iloc[0]
    def pick(names, clip, counties=None):
        t = A[A.FULLNAME.isin(names) & (A.c.isin(counties) if counties else True)]
        assert set(t.FULLNAME) == set(names), names
        return shapely.union_all(t.geometry).intersection(box(*clip))
    COL = ["Columbia Riv"]
    W = {"duwamish": pick(["Duwamish Waterway", "Duwamish Riv"], (-122.5, 47.50, -122.2, 47.62)),
         "washington": pick(["Lk Washington"], (-122.4, 47.4, -122.1, 47.8)),
         "wenatchee": pick(["Wenatchee Riv"], (-121, 47.3, -120.2, 47.95)),
         "spokane_up": pick(["Spokane Riv"], (-117.328, 47.5, -117.0, 47.8)),
         "spokane_mid": pick(["Spokane Riv"], (-117.6, 47.5, -117.328, 47.775)),
         "hanford": pick(COL + ["Lk Wallula", "Wanapum Lk"], (-120.2, 45.9, -118.8, 46.948)).difference(box(-120.2, 45.9, -119.298, 46.1)),
         "middle": pick(COL + ["Lk Umatilla"], (-121.92, 45.5, -119.298, 46.0)),
         "roosevelt": pick(COL + ["Franklin D Roosevelt Lk"], (-118.982, 47.7, -117.5, 49.01), ["019", "043", "047", "065"]).difference(box(-118.2, 47.7, -117.5, 47.95)),
         "ozette": pick(["Ozette Lk"], (-124.8, 48.0, -124.5, 48.2)), "pend": pick(["Pend Oreille Riv"], (-117.7, 48.0, -117.0, 49.01))}
    Z, out = m.zones(wa.WA).to_crs(utm), {}
    for k, g in W.items():
        assert not g.is_empty, k
        v = {str(z): g.intersection(a.buffer(100)).area / 20_000 for z, a in zip(Z.zcta, Z.geometry) if a.distance(g) < 100}
        out[k] = sorted(z for z, x in v.items() if x >= 1)
        print(k, round(g.area / 1e6, 1), "km2", len(out[k]), out[k], "left out", {z: round(x, 2) for z, x in v.items() if x < 1})
        assert out[k], k
    (Path(__file__).resolve().parent / "fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    {"zips": zips}[sys.argv[1]]()
