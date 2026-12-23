"""Shared paths and helpers for the Ground Truth Texas pipeline."""
import csv, datetime as dt, json, math, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
WORK = ROOT / "data" / "work"          # intermediate files shared between steps
OUT = ROOT / "site-data" / "TX"
for d in (WORK, OUT):
    d.mkdir(parents=True, exist_ok=True)

ALBERS = "EPSG:5070"    # NAD83 / Conus Albers, equal-area: used for all area math
WGS84 = "EPSG:4326"
TX_FIPS = "48"
ST, ST_FIPS, ST_NAME = "TX", TX_FIPS, "Texas"   # same names as pipeline-la/common.py, used by extras/publish
BUILT = dt.date.today().isoformat()


def manifest():
    with open(RAW / "MANIFEST.csv") as f:
        return [r for r in csv.DictReader(f) if r["status"] == "ok"]


def raw(name_part, source=None):
    """Newest manifest file whose path contains name_part. Returns (Path, manifest row)."""
    rows = [r for r in manifest() if name_part in r["file_path"] and (source is None or r["source"] == source)]
    if not rows:
        raise FileNotFoundError(f"no raw file matching {name_part!r} in MANIFEST.csv")
    r = sorted(rows, key=lambda r: r["date_pulled"])[-1]
    return ROOT / r["file_path"], r


def source_entry(row, name, extra=None):
    e = {"name": name, "page_url": row["page_url"], "file_url": row["file_url"],
         "file": row["file_path"], "date_pulled": row["date_pulled"],
         "sha256": row["sha256"], "license": row["license_note"]}
    if extra:
        e.update(extra)
    return e


def meta(title, sources, notes, **kw):
    return {"title": title, "state": "TX", "date_built": BUILT, "sources": sources,
            "notes": notes, **kw}


def _clean(o):
    """Replace NaN/inf with None so output is valid JSON."""
    if isinstance(o, float):
        return None if (math.isnan(o) or math.isinf(o)) else o
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    return o


def write_json(name, obj):
    p = OUT / name
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w") as f:
        json.dump(_clean(obj), f, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    print(f"  wrote {p.relative_to(ROOT)} ({p.stat().st_size/1e6:.2f} MB)")
    return p


def geojson_fc(gdf, meta_obj, precision=5):
    """GeoDataFrame (EPSG:4326) -> FeatureCollection dict with rounded coordinates and top-level meta."""
    import shapely
    g = gdf.copy()
    g["geometry"] = shapely.set_precision(g.geometry.values, 10 ** -precision)
    fc = json.loads(g.to_json(drop_id=True))
    return {"type": "FeatureCollection", "meta": meta_obj, "features": fc["features"]}


def zread(zip_path, member, **kw):
    import pandas as pd
    with zipfile.ZipFile(zip_path) as z:
        return pd.read_csv(z.open(member), **kw)


def r(x, n=2):
    try:
        return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), n)
    except (TypeError, ValueError):
        return None
