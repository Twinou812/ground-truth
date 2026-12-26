"""Shared paths and helpers. The state comes from the GT_STATE environment variable (build.py sets it for each state).

Outputs go to site-data/<state>/, in-between files to data/work/US/<state>/. Texas, Louisiana and New Mexico are live from their own
builds, so here they are only built to compare: their outputs go to us-compare/<state>/ and never touch site-data/TX, LA or NM.
GT_BUILT pins the build date, so a comparison covers the same five years as the live files.
"""
import csv, datetime as dt, json, math, os, re, unicodedata, zipfile
from pathlib import Path
from states import INFO, LIVE, CRS_NAME, TOWNSHIPS, CONUS
from fetch import ROOT, RAW, find

ST = os.environ.get("GT_STATE", "OK")
ST_FIPS, ST_NAME, TZ, ALBERS = (INFO[ST][k] for k in ("fips", "name", "tz", "crs"))
BUILT = os.environ.get("GT_BUILT") or dt.date.today().isoformat()
USWORK = ROOT / "data" / "work" / "US"
WORK = USWORK / ST
OUT = (ROOT / "us-compare" / ST) if ST in LIVE else (ROOT / "site-data" / ST)
SITE = OUT / "site"
SPLIT = USWORK / "_split"
HERE = Path(__file__).resolve().parent
WGS84 = "EPSG:4326"
for _d in (WORK, SITE):
    _d.mkdir(parents=True, exist_ok=True)
csv.field_size_limit(10**9)


def raw(name_part, source=None):
    """(Path, list row) of the newest file on this machine whose path holds name_part."""
    r = find(name_part, source)
    if not r:
        raise FileNotFoundError(f"no raw file matching {name_part!r}")
    return ROOT / r["file_path"], r


def raw_or_none(name_part, source=None):
    try:
        return raw(name_part, source)
    except FileNotFoundError:
        return None, None


def assignment():
    """{system number: state} for every system whose number doesn't start with a state's letters (split.py)."""
    with open(SPLIT / "tribal-assign.csv", encoding="utf-8", newline="") as f:
        return {r["pwsid"]: r["state"] for r in csv.DictReader(f)}


def is_tribal(pwsid):
    return not pwsid[:2].isalpha() or pwsid[:2] == "NN"


COUNTY_WORDS = re.compile(r" (CITY AND BOROUGH|CENSUS AREA|BOROUGH|MUNICIPALITY|COUNTY|PARISH|MUNICIPIO)$")
COUNTY_NOW = {"VALDEZCORDOVA": ("CHUGACH", "COPPERRIVER"), "WADEHAMPTON": ("KUSILVAK",), "PRINCEOFWALESOUTERKETCHIKAN": ("PRINCEOFWALESHYDER", "KETCHIKANGATEWAY"), "SKAGWAYHOONAHANGOON": ("SKAGWAY", "HOONAHANGOON"),
              "WRANGELLPETERSBURG": ("WRANGELL", "PETERSBURG"), "SHANNON": ("OGLALALAKOTA",)}      # counties the Census Bureau has split or renamed since EPA's records were written


def county_key(s):
    """A county's name without its kind, accents or spaces: 'Anchorage Municipality' and 'Anchorage' are one, and so are 'De Kalb County' and 'DeKalb'."""
    s = re.sub(r"[^A-Z0-9 ]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().upper().replace("-", " ").replace("&", " AND "))
    return COUNTY_WORDS.sub("", " ".join(re.sub(r"\bSAINT\b", "ST", s).split())).replace(" ", "")


def county_keys(s, known):
    """Which of a state's counties (their keys) a county in EPA's record is: the same name, today's names for one that was split, or a city that is its own
    county and that EPA writes with 'City' where the Census Bureau doesn't, or the other way round. Fairfax and Fairfax city stay two."""
    k = county_key(s)
    for t in ((k,), COUNTY_NOW.get(k, ()), (k + "CITY",), (k[:-4],) if k.endswith("CITY") else ()):
        if any(x in known for x in t):
            return {x for x in t if x in known}
    return set()


def split_csv(name):
    """This state's rows of one of EPA's national files."""
    return SPLIT / ST / name


def source_entry(row, name, extra=None):
    e = {"name": name, "page_url": row["page_url"], "file_url": row["file_url"], "file": row["file_path"], "date_pulled": row["date_pulled"],
         "sha256": row["sha256"], "license": row["license_note"]}
    e.update(extra or {})
    return e


def meta(title, sources, notes, **kw):
    return {"title": title, "state": ST, "date_built": BUILT, "sources": sources, "notes": notes, **kw}


def _clean(o):
    if isinstance(o, float):
        return None if (math.isnan(o) or math.isinf(o)) else o
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    return o


def write_json(name, obj):
    p = OUT / name
    with open(p, "w") as f:
        json.dump(_clean(obj), f, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    print(f"  wrote {p.relative_to(ROOT)} ({p.stat().st_size/1e6:.2f} MB)")
    return p


def homes():
    """{ZIP area: the part most of its people live in}, for the few whose land is mostly far away (by_people.py). What is weighed by land goes by that part."""
    import geopandas as gpd
    p = WORK / "zcta_home.gpkg"
    return dict(zip((g := gpd.read_file(p)).zcta, g.geometry)) if p.exists() else {}


def geojson_fc(gdf, meta_obj, precision=5):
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


def years_before(d, n):
    try:
        return d.replace(year=d.year - n)
    except ValueError:
        return d.replace(year=d.year - n, day=28)


def one_side(gdf):
    """Alaska's Aleutians cross the 180th meridian. A ring that comes back from the state projection with some corners at +179 and some
    at -179 would wrap round the world, so its far corners are put on the side most of it lies on."""
    import numpy as np, shapely
    def fix(g):
        if g is None or g.is_empty or g.bounds[2] - g.bounds[0] < 180:
            return g
        out = []
        for q in (g.geoms if hasattr(g, "geoms") else [g]):
            if q.bounds[2] - q.bounds[0] >= 180:
                west = np.median(shapely.get_coordinates(q)[:, 0]) < 0
                q = shapely.transform(q, lambda a: np.column_stack([np.where(a[:, 0] > 0, -180.0, a[:, 0]) if west else np.where(a[:, 0] < 0, 180.0, a[:, 0]), a[:, 1]]))
                q = shapely.make_valid(q)
            out.append(q)
        return shapely.unary_union(out)
    g = gdf.copy()
    g["geometry"] = [fix(x) for x in g.geometry]
    return g


def near_state(gdf, box, pad=0.5):
    """Rows of a national layer near this state (in the layer's own degrees), so the rest is never reprojected."""
    x0, y0, x1, y1 = box
    return gdf.cx[x0 - pad:x1 + pad, y0 - pad:y1 + pad]


def counties():
    """County outlines near the state, in the state's projection: GEOID, NAME, STATEFP. Connecticut's planning regions replaced its
    counties in Census files in 2022, but people, EPA's records and older data still go by county, so its eight counties are used."""
    import geopandas as gpd, pandas as pd, subprocess
    p, row = raw("cb_2024_us_county_500k")
    c = gpd.read_file(f"zip://{p}")
    mine = c[c.STATEFP == ST_FIPS]
    if mine.empty:
        raise SystemExit(f"{ST}: the Census county file has no counties for this state")
    # A place that isn't a county says what it is, because the app adds the word County to every other name: 'Bethel Census Area', 'Baltimore city'.
    if ST not in LIVE and "NAMELSAD" in c:
        c["NAME"] = [n if re.search(r" (County|Parish)$", full or "") or not full else full for n, full in zip(c.NAME, c.NAMELSAD)]
    c = near_state(c, mine.total_bounds, 1.5)[["GEOID", "NAME", "STATEFP", "geometry"]]
    if "09" in set(c.STATEFP):
        js = USWORK / "ct-counties.json"
        if not js.exists():
            tmp = js.with_suffix(f".{os.getpid()}")
            subprocess.run(["node", str(HERE / "atlas_counties.mjs"), "09", str(tmp)], check=True, env={**os.environ, "GT_ROOT": str(ROOT)})
            os.replace(tmp, js)
        old = gpd.read_file(js).set_crs(c.crs, allow_override=True)
        old = gpd.GeoDataFrame({"GEOID": old["fips"].values, "NAME": old["name"].values, "STATEFP": "09"}, geometry=old.geometry.values, crs=c.crs)
        c = pd.concat([c[c.STATEFP != "09"], old], ignore_index=True)
    c = c.to_crs(ALBERS)
    if ALBERS != CONUS:
        c["geometry"] = c.make_valid()
    return c, row


def state_shape(c=None):
    c = counties()[0] if c is None else c
    return c[c.STATEFP == ST_FIPS].union_all()
