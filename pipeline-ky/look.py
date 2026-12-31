"""Reads only. What changed in Kentucky's own files between two builds, ZIP code area by ZIP code area, and whether each change has a reason: an outline or a
saved shape that the mended tools read differently (California's 95206 came out 7 percent too large on December 27, 2026, with a hole filled in).
  .venv/bin/python -B -I pipeline-ky/look.py <folder with the old pipeline-ky> <folder with the old site-data/KY/local>
Ends with EVERY CHANGE HAS A REASON, or names the ones that have none."""
import importlib.util, json, sys
from pathlib import Path
old_tools, old = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(Path(__file__).resolve().parent))
import shapely  # noqa: E402
import ky_tools as m, akaz_tools as t  # noqa: E402
from ky import KY  # noqa: E402
spec = importlib.util.spec_from_file_location("old_tools", old_tools / "akaz_tools.py")
o = importlib.util.module_from_spec(spec); spec.loader.exec_module(o)
read = lambda folder, name: json.loads((folder / name).read_text(encoding="utf-8"))
flat = lambda g: m.only(shapely.make_valid(g), "Polygon") or shapely.Polygon()

now = m.zones(KY)
was = o.outlines(KY).to_crs(KY.epsg)
was = {z: flat(g) for z, g in zip(was.zcta, was.geometry)}
outline, spots = {}, []        # spots: where the two readings differ
for z, g in zip(now.zcta, now.geometry):
    if (d := was[z].symmetric_difference(g)).area > 1:      # over one square meter
        outline[z] = round(100 * (was[z].area / g.area - 1), 2); spots.append(d)
print(f"{len(now):,} outlines, {len(outline)} read differently now. How much too large each was, in percent: {outline or 'none'}")
for name in ("permits.json", "easy.json", "mined.json"):
    shapes = [s for s in shapely.from_wkt([r["g"] for r in KY.raw_json(name) if r["g"]]) if s.geom_type in ("Polygon", "MultiPolygon")]
    broken = [s for s in shapes if not shapely.is_valid(s)]
    diff = [d for s in broken if (d := flat(s).symmetric_difference(m.whole(s))).area > 1e-10]      # about a square meter, in degrees
    print(f"{name}: {len(shapes):,} shapes, {len(broken)} not valid once saved, {len(diff)} of those read differently now")
    if diff:
        import geopandas as gpd
        spots += list(gpd.GeoSeries(diff, crs=4326).to_crs(KY.epsg))
tree = shapely.STRtree(now.geometry.values)
near = set(outline) | {now.zcta.iloc[i] for s in spots for i in tree.query(s, predicate="dwithin", distance=0.51 * 1609.344)}      # a point can go to the closest area within half a mile
print(f"ZIP code areas at or within half a mile of one of those places, the only ones that may change: {sorted(near) or 'none'}")

def counts(folder):
    out = {("oil and gas wells", r["zcta"]): r["wells"] for r in read(folder, "oil-gas.json")["rows"]}
    for f in read(folder, "local-facts.json")["facts"]:
        out |= {(f["key"].replace("_only", ""), z): n for z, n in f["zips"].items()}      # one line in the old build, two in the new
    return out
a, b = counts(old), counts(KY.out)
changed = {k: (a.get(k, 0), b.get(k, 0)) for k in sorted({*a, *b}) if a.get(k, 0) != b.get(k, 0)}
for (key, z), (x, y) in changed.items():
    print(f"  {z} {key}: {x} before, {y} now" + ("" if z in near else "  <- NO REASON FOUND"))
same = lambda name: {k: v for k, v in read(old, name).items() if k != "meta"} == {k: v for k, v in read(KY.out, name).items() if k != "meta"}
other = [n for n in ("oil-gas-points.json", "local-sites.json") if not same(n)]
none = [k for k in changed if k[1] not in near]
print(f"{len(a):,} numbers before, {len(b):,} now, {len(changed)} of them changed")
print("EVERY CHANGE HAS A REASON" if not none and not other else f"NO REASON: {none} {other}")
sys.exit(1 if none or other else 0)
