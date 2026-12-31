"""Florida: waters where the state says that no one should eat some fish, and the ZIP code areas each one touches.
fetch  downloads the Census Bureau's water maps (TIGER 2024) for the counties around them.
zips   writes the ZIP codes to pipeline-fl/fish-zips.json: 400 m or more of a creek's line in the area or within 100 m of it, or 2 hectares of a lake or a wide river.
The waters are the 19 rows with DO NOT EAT in both columns (women of childbearing age and young children, and everyone else) of the Florida Department of Health's
"Your Guide to Eating Fish Caught in Florida" (June 2021), all 83 pages read by script and the pages of three rows seen as pictures on December 30, 2026.
The state has a map to search, but no file of it to download, so the match with ZIP codes is Ground Truth's work, and the report says so. What isn't plain from the name:
- Otter Creek: the booklet has two. This is the one it calls "tributary to the Choctawhatchee", in Bay County.
- Woodbine Spring Lake, Santa Rosa County, has no name on the Census map. It is the water where the state's own list of waters draws "WOODBINE SPRINGS LAKE".
- St. Johns River in Jacksonville, from just north of the Mathews Bridge (Route 115) to south of East 21st Street: cut at 30.324 and 30.358 degrees north.
- Wagner Creek in Miami is mostly under streets, so 100 m of what the map shows is enough, or a tenth of the area the state draws for it.
- The coast (king mackerel, sharks): areas that touch the Gulf, the ocean, a bay or a lagoon, or come within 500 m of one.
- Puffer fish: the five counties the state names, whole.
Run from the project's top folder: .venv/bin/python -B -I pipeline-fl/fl_fish.py fetch|zips"""
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fl  # noqa: E402
m = fl.m
COAST = "005 009 011 015 017 021 023 029 031 033 035 037 045 051 053 057 061 065 071 075 081 085 086 087 089 091 099 101 103 109 111 113 115 123 127 129 131 133".split()
LAKES = {"brick": ("097", "Brick Lk"), "crescent": ("033", "Crescent Lk"), "higginbotham": ("107", "Higginbotham Lk"), "hunters": ("053", "Hunters Lk"), "annie": ("055", "Lk Annie"),
         "disston": ("035", "Lk Disston"), "margaret": ("107", "Lk Margaret"), "octahatchee": ("047", "Lk Octahatchee"), "pate": ("133", "Pate Lk")}
LINES = {"fisheating": (("043", "055"), ("Fisheating Crk",)), "otter": (("005",), ("Otter Crk",)), "wagner": (("086",), ("Wagner Crk", "Wagner Creek Cnl"))}
PUFFER = ("Brevard", "Indian River", "Martin", "St. Lucie", "Volusia")


def folder():
    return fl.FL.day() / "tiger"


def fetch():
    folder().mkdir(exist_ok=True)
    for kind, cs in (("areawater", {*COAST, *(c for c, _ in LAKES.values())}), ("linearwater", {c for cs, _ in LINES.values() for c in cs})):
        for c in sorted(cs):
            f = f"tl_2024_12{c}_{kind}.zip"
            subprocess.run(["curl", "-sS", "-f", "-m", "60", "-o", str(folder() / f), f"https://www2.census.gov/geo/tiger/TIGER2024/{kind.upper()}/{f}"], check=True)


def zips():
    import geopandas as gpd, shapely
    read = lambda kind, c: gpd.read_file(f"zip://{folder()}/tl_2024_12{c}_{kind}.zip")[["FULLNAME", "MTFCC", "geometry"]].to_crs(32617)
    A, B = {}, {}
    area = lambda c: A.setdefault(c, read("areawater", c)) if c not in A else A[c]
    line = lambda c: B.setdefault(c, read("linearwater", c)) if c not in B else B[c]
    pick = lambda t, names: shapely.union_all(t[t.FULLNAME.isin(names)].geometry)
    lakes = {k: pick(area(c), (n,)) for k, (c, n) in LAKES.items()}
    cut = gpd.GeoSeries([shapely.box(-81.66, 30.324, -81.59, 30.358)], crs=4326).to_crs(32617).iloc[0]
    lakes["stjohns"] = pick(area("031"), ("St Johns Riv",)).intersection(cut)
    state = lambda name: gpd.GeoSeries([fl.pieces()[next(r["assessmentunitidentifier"] for r in fl.FL.raw_json("areas.json") if r["assessmentunitname"] == name)]], crs=4326).to_crs(32617).iloc[0]
    lakes["woodbine"] = state("WOODBINE SPRINGS LAKE")
    lines = {k: shapely.union_all([pick(line(c), ns) for c in cs]) for k, (cs, ns) in LINES.items()}
    Z, out = m.zones(fl.FL).to_crs(32617), {}
    for k, g in {**lakes, **lines}.items():
        assert not g.is_empty, k
        need = 20_000 if k in lakes else 100 if k == "wagner" else 400
        v = {str(z): (g.intersection(a.buffer(100)).area if k in lakes else g.intersection(a.buffer(100)).length) / need for z, a in zip(Z.zcta, Z.geometry)}
        out[k] = sorted(z for z, x in v.items() if x >= 1)
        if k == "wagner":
            w = state("WAGNER CREEK")
            out[k] = sorted({*out[k], *(str(z) for z, a in zip(Z.zcta, Z.geometry) if a.intersection(w).area >= .1 * w.area)})
        print(k, len(out[k]), out[k], "left out", {z: round(x, 2) for z, x in v.items() if 0 < x < 1})
        assert out[k], k
    sea = [g for c in COAST for g in area(c)[area(c).MTFCC.isin(["H2051", "H2053"])].geometry]
    tree = shapely.STRtree(sea)
    out["coast"] = sorted(str(z) for z, a in zip(Z.zcta, Z.geometry) if len(tree.query(a, predicate="dwithin", distance=500)))
    print("coast", len(out["coast"]), "of", len(Z))
    out["puffer_counties"] = list(PUFFER)
    (Path(__file__).resolve().parent / "fish-zips.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    {"fetch": fetch, "zips": zips}[sys.argv[1]]()
