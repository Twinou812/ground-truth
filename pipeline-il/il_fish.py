"""Illinois: waters where the state's fish advisory says that no one should eat some fish, and the ZIP code areas each one touches.
fetch  reads those waters from EPA's map of the state's own report (ATTAINS), by the state's number for each stretch.
zips   writes the ZIP codes to pipeline-il/fish-zips.json: 400 m or more of the river's middle line in the area or within 100 m of it, or a lake that lies in the area or within 200 m of it.
The waters are the 13 rows marked "Do Not Eat" in the Illinois Department of Public Health's April 2026 tables, read by eye on December 30, 2026. Two rows are for Lake Michigan. The Des Plaines River is cut
to the stretch the table names, Lockport to the Kankakee River. The tables' Chicago River has the North and South Branches, the North Shore Channel and the Sanitary and Ship Canal; its Calumet River has the
Cal Sag Channel and the Little Calumet between the two. The two small forks of the North Branch aren't named in the table, so they are left out.
Run from the project's top folder: .venv/bin/python -B -I pipeline-il/il_fish.py fetch|zips"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import illinois as il  # noqa: E402
m = il.m
RIVERS = {"calumet": ["IL_HAA-01", "IL_HAA-03", "IL_H-01", "IL_H-02", "IL_HA-04", "IL_HA-05"],
          "chicago": ["IL_HCB-01", "IL_HC-01", "IL_HCC-02", "IL_HCC-07", "IL_HCC-08", "IL_HCCA-02", "IL_HCCA-04", "IL_GI-02", "IL_GI-03", "IL_GI-06"],
          "desplaines": ["IL_G-" + n for n in ("03 07 08 11 12 15 22 23 24 25 26 28 30 32 35 36 39").split()], "galena": ["IL_MQ-01", "IL_MQ-02"], "franklin": ["IL_PK-01"]}
LAKES = {"campus": "IL_RNZH", "herrin": "IL_RNZD", "depue": "IL_RDU", "michigan": "IL_QLM-01", "lincolntrail": "IL_RBG", "millcreek": "IL_RBW", "monee": "IL_RFH"}
SOUTH_OF = {"desplaines": 41.60}      # Lockport


def fetch():
    out = {}
    for layer, ids, get in ((1, sum(RIVERS.values(), []), il.lines), (2, list(LAKES.values()), None)):
        where = "state='IL' AND assessmentunitidentifier IN (" + ",".join(f"'{i}'" for i in ids) + ")"
        rows = get(il.EPA + "/1", ["assessmentunitidentifier"], where, 50) if get else m.rows_of(il.EPA + "/2", ["assessmentunitidentifier"], where, page=10, coarse=0.0001)
        rows = m.as_wkt(rows)
        for r in rows:
            out.setdefault(r["assessmentunitidentifier"], []).append(r["g"])
        assert set(ids) <= set(out), set(ids) - set(out)
    (il.IL.day() / "fish-waters.json").write_text(json.dumps(out))
    print({k: len(v) for k, v in out.items()})


def zips():
    import geopandas as gpd, shapely
    from shapely.geometry import box
    U = json.loads((il.IL.day() / "fish-waters.json").read_text())
    Z = m.zones(il.IL)
    put = lambda g: gpd.GeoSeries([g], crs=4326).to_crs(32616).iloc[0]
    out = {}
    for k, ids in {**RIVERS, **LAKES}.items():
        g = shapely.union_all(shapely.make_valid(shapely.from_wkt(sum((U[i] for i in ([ids] if isinstance(ids, str) else ids)), []))))
        if k in SOUTH_OF:
            g = g.intersection(box(-89, 40, -87, SOUTH_OF[k]))
        g = put(g)
        if k in RIVERS:
            got = {str(z): round(g.intersection(s.buffer(100)).length) for z, s in zip(Z.zcta, Z.geometry)}
            out[k] = sorted(z for z, n in got.items() if n >= 400)
        else:
            out[k] = sorted(str(z) for z, s in zip(Z.zcta, Z.geometry) if s.distance(g) <= 200)
        print(k, out[k])
    (Path(__file__).resolve().parent / "fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    {"fetch": fetch, "zips": zips}[sys.argv[1]]()
