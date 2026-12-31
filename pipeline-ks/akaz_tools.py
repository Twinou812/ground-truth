"""Shared by ak.py and az.py: downloads that check their own count, ZIP outlines, points to ZIPs, words. Standard library and geopandas only."""
import csv, datetime as dt, io, json, math, os, re, sys, time, urllib.parse, urllib.request, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (compatible; ground-truth-data-pull)"
AQS_YEAR = 2025
AQS = f"https://aqs.epa.gov/aqsweb/airdata/annual_conc_by_monitor_{AQS_YEAR}.zip"
AQS_PAGE = "https://aqs.epa.gov/aqsweb/airdata/download_files.html"
MONTHS_EN = "January February March April May June July August September October November December".split()
MONTHS_ES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


class State:
    """Where one state's files are. GT_SITE: the shared build's files (read only). GT_OUT: where local-facts.json and local-sites.json go."""
    def __init__(self, st, epsg):
        self.st, self.epsg = st, epsg
        self.raw = HERE / "data" / "raw" / f"{st}-local"
        self.site = Path(os.environ.get("GT_SITE") or HERE / "site-data" / st / "site")
        self.out = Path(os.environ.get("GT_OUT") or HERE / "site-data" / st / "local")

    def day(self):
        days = sorted(p for p in self.raw.glob("20*") if p.is_dir())
        if not days:
            sys.exit("nothing downloaded yet: run fetch first")
        return days[-1]

    def load(self, name):
        return json.loads((self.site / name).read_text(encoding="utf-8"))

    def raw_json(self, name):
        return json.loads((self.day() / name).read_text(encoding="utf-8"))

    def save(self, name, obj):
        self.out.mkdir(parents=True, exist_ok=True)
        (self.out / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
        print(f"  {name}: {(self.out / name).stat().st_size:,} bytes")


def get(url, tries=4):
    for a in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=600) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            if a == tries - 1:
                raise
            print("  trying again:", type(e).__name__)
            time.sleep(10 * (a + 1))


def ask(layer, **q):
    j = json.loads(get(layer + "/query?" + urllib.parse.urlencode({"where": "1=1", "f": "json", **q})))
    if "error" in j:
        sys.exit(f"{layer}: the server said {j['error']}")
    return j


def layer(url, fields, oid, where="1=1", page=1000, geometry=None):
    """Every row of a map server layer, in pages. Stops unless the server's own count and the row numbers agree.
    geometry: None for no shapes, or the number of decimals to keep."""
    want = ask(url, where=where, returnCountOnly="true")["count"]
    rows, shape = [], ({"returnGeometry": "false"} if geometry is None else {"returnGeometry": "true", "outSR": 4326, "geometryPrecision": geometry})
    while len(rows) < want:
        got = ask(url, where=where, outFields=",".join([oid, *fields]), orderByFields=oid, resultOffset=len(rows), resultRecordCount=page, **shape)["features"]
        if not got:
            break
        rows += got
    ids = [r["attributes"][oid] for r in rows]
    if len(rows) != want or len(set(ids)) != want:
        sys.exit(f"{url}: the server counts {want}, sent {len(rows)}, {len(set(ids))} of them different")
    return rows


def fetch(state, files):
    """files: {name: function that gives bytes or something JSON can hold}. The folder gets its real name when all are in."""
    today = dt.date.today().isoformat()
    done, part = state.raw / today, state.raw / f"part-{today}"
    have = {n for n in files if (done / n).exists()}
    if have:  # a second run on the same day only asks for what isn't there yet
        print(f"  already here: {sorted(have)}")
        files = {n: f for n, f in files.items() if n not in have}
    if not files:
        return
    part.mkdir(parents=True, exist_ok=True)
    for name, f in files.items():
        x = f()
        b = x if isinstance(x, bytes) else json.dumps(x, ensure_ascii=False).encode()
        (part / name).write_bytes(b)
        print(f"  {name}: {len(b):,} bytes" + (f", {len(x):,} rows" if isinstance(x, list) else ""))
    done.mkdir(exist_ok=True)
    for name in files:
        (part / name).rename(done / name)
    part.rmdir()
    print("in", done)


def aqs(state_code):
    """EPA's yearly monitor file, only this state's rows, without street addresses."""
    b = get(AQS)
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        name = next(n for n in z.namelist() if n.endswith(".csv"))
        rd = csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8", errors="replace"))
        rows = [{k: v for k, v in r.items() if k not in ("Address",)} for r in rd if r["State Code"].zfill(2) == state_code]
    if not rows:
        sys.exit(f"the monitor file has no rows for state {state_code}")
    return rows


def miles(a, b, c, d):
    p = math.pi / 180
    h = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 2 * 3958.8 * math.asin(math.sqrt(h))


# What each number is called in the file. "Primary Exceedance Count" is the number of days over that standard's daily level.
AIR = {
    "pm25_mean": ("88101", "PM25 Annual", "Arithmetic Mean"),
    "pm25_days": ("88101", "PM25 24-hour", "Primary Exceedance Count"),
    "pm10_days": ("81102", "PM10 24-hour", "Primary Exceedance Count"),
    "ozone_days": ("44201", "Ozone 8-hour 2015", "Primary Exceedance Count"),
}


def monitors(rows, what):
    """{site: (lat, lon, value)} for monitors with a full year. Days that EPA may later set aside, like smoke or dust days, are left in:
    people breathed that air. With two instruments at one site the higher number counts."""
    code, std, col = AIR[what]
    out, tally = {}, {}
    for r in rows:
        if r["Parameter Code"] != code or not r["Pollutant Standard"].startswith(std):
            continue
        k = (r["Pollutant Standard"], r["Event Type"], r["Completeness Indicator"])
        tally[k] = tally.get(k, 0) + 1
        if r["Completeness Indicator"] != "Y" or r["Event Type"] not in ("No Events", "Events Included") or r[col] in ("", None):
            continue
        site = (r["County Code"], r["Site Num"])
        v = float(r[col])
        if site not in out or v > out[site][2]:
            out[site] = (float(r["Latitude"]), float(r["Longitude"]), v)
    print(f"{what}: {len(out)} monitors with a full year. Rows by standard, event type and complete or not: {tally}")
    return out


def nearest(zs, mon, reach):
    """{zip: value of the closest monitor within reach miles}"""
    out = {}
    for z in zs:
        d = min(((miles(z["lat"], z["lon"], a, b), v) for a, b, v in mon.values()), default=(1e9, 0))
        if d[0] <= reach:
            out[z["zcta"]] = d[1]
    return out


def odd(rings):
    """Rings laid over each other: a place is inside when an odd number of them go around it, as in inside(). make_valid() alone fills a hole that shares a
    side with the edge, or a pocket whose mouth has shrunk to a line. The lines themselves stay in, since a distance is measured to them too."""
    import shapely
    lines = [shapely.LineString(r) for r in rings]
    faces = shapely.get_parts(shapely.polygonize([shapely.union_all(lines)])).tolist()
    return shapely.union_all([*(f for f in faces if inside([rings], (q := f.representative_point()).y, q.x)), *lines])


def _part(rings):
    """One part of an outline: its edge, then its holes."""
    import shapely
    p = shapely.Polygon(rings[0], rings[1:])
    return p if shapely.is_valid(p) else odd(rings)


def outlines(state):
    """The app's own ZIP outlines (TopoJSON or GeoJSON), as shapes in degrees."""
    import geopandas as gpd, shapely
    t = state.load("zcta-shapes.json")
    if t.get("type") != "Topology":
        g = gpd.GeoDataFrame.from_features(t["features"], crs=4326)
        return g[["zcta", "geometry"]].assign(zcta=lambda d: d.zcta.astype(str))
    tr = t.get("transform")
    arcs = []
    for a in t["arcs"]:
        x = y = 0
        pts = []
        for p in a:
            if tr:
                x, y = x + p[0], y + p[1]
                pts.append((x * tr["scale"][0] + tr["translate"][0], y * tr["scale"][1] + tr["translate"][1]))
            else:
                pts.append(tuple(p[:2]))
        arcs.append(pts)

    def ring(ix):
        out = []
        for i in ix:
            a = arcs[i] if i >= 0 else arcs[~i][::-1]
            out += a[1:] if out else a
        return out
    rows = []
    for o in t["objects"]["zcta"]["geometries"]:
        polys = [o["arcs"]] if o["type"] == "Polygon" else o["arcs"] if o["type"] == "MultiPolygon" else []
        g = shapely.make_valid(shapely.unary_union([_part([ring(p[0]), *(ring(h) for h in p[1:] if len(ring(h)) > 3)]) for p in polys if len(ring(p[0])) > 3]))
        rows.append({"zcta": str(o["properties"]["zcta"]), "geometry": g})
    return gpd.GeoDataFrame(rows, crs=4326)


def zip_of(state, pts, reach):
    """pts: [(id, lat, lon)]. {id: zip}: the outline it is in, or the closest one within reach miles (a dock or an airport can sit just outside)."""
    import geopandas as gpd
    if not pts:
        return {}
    g = gpd.GeoDataFrame({"id": [p[0] for p in pts]}, geometry=gpd.points_from_xy([p[2] for p in pts], [p[1] for p in pts]), crs=4326).to_crs(state.epsg)
    j = gpd.sjoin_nearest(g, outlines(state).to_crs(state.epsg), max_distance=reach * 1609.344)
    return {str(i): z for i, z in sorted(zip(j["id"], j["zcta"]), reverse=True)}  # on a tie, the lower ZIP


def zips_at(state, pts):
    """The ZIP code areas a system's own points are in. When none is, the closest one, looking 2, 10 and then 40 miles out: a dock,
    a lodge or a campground can stand on land that has no ZIP code area. Gives (zips, miles looked)."""
    for reach in (2, 10, 40):
        if z := set(zip_of(state, [(i, *p) for i, p in enumerate(sorted(pts))], reach).values()):
            return z, reach
    return set(), 0


def zips_near(state, shapes, reach):
    """shapes: GeoDataFrame in degrees with a column id. {id: {zips whose outline is within reach miles}}"""
    import geopandas as gpd
    z = outlines(state).to_crs(state.epsg)
    j = gpd.sjoin(shapes.to_crs(state.epsg), z, predicate="dwithin", distance=reach * 1609.344)
    out = {}
    for i, c in zip(j["id"], j["zcta"]):
        out.setdefault(i, set()).add(c)
    return out


def points(rows):
    """[(id, lat, lon)] as shapes"""
    import geopandas as gpd
    return gpd.GeoDataFrame({"id": [r[0] for r in rows]}, geometry=gpd.points_from_xy([r[2] for r in rows], [r[1] for r in rows]), crs=4326)


def once(rows, key, oid="OBJECTID"):
    """One row for each number in key. A row that repeats another in every field we read is dropped; two that differ stop the run."""
    out, again = {}, 0
    for r in rows:
        r = {k: v for k, v in r.items() if k != oid}
        if r[key] in out:
            if out[r[key]] != r:
                sys.exit(f"{key} {r[key]} is listed twice, and the two rows differ: {out[r[key]]} and {r}")
            again += 1
        out[r[key]] = r
    if again:
        print(f"  {again} rows repeat another one exactly and count once: {len(rows)} rows, {len(out)} different")
    return list(out.values())


# The app's own niceName (src/lib/names.ts), so a system reads the same in these lines as in the rest of the report, plus the short
# forms Arizona's names use (DWID: domestic water improvement district).
KEEP = set("WSC SUD MUD WCID FWSD PUD UD WSD MWD RV LLC LP LLP II III IV USA US TX ISD HOA POA WS WSA SSUD RUD MHP MHC RVP WTP MDWCA MDWC MDWUA MDW MSWA MSW SWA WUA NTUA BIA NAPI AFB NMSU RWA DWID WID EPCOR".split())
SMALL_WORDS = set("OF THE AND AT IN ON FOR DE DEL LA LAS LOS EL Y".split())
ENGLISH_SMALL, SPANISH_START = set("OF THE AND AT IN ON FOR".split()), set("DE DEL LA LAS LOS EL".split())


def nice_name(name):
    """A WATER SYSTEM'S NAME IN CAPITALS as a person would write it: "SAN LUIS CITY OF" is City of San Luis. A name that has small letters stays as it is."""
    name = " ".join(name.split())
    if re.search("[a-z]", name):
        return name
    if m := re.match(r"(.+?),? \(?THE\)?$", name):
        name = f"THE {m[1]}"
    elif m := re.match(r"(.+?),? \(?((?:CITY|TOWN|VILLAGE|TOWNSHIP|BOROUGH) OF)\)?$", name):
        name = f"{m[2]} {m[1]}"
    parts, out, prev = re.split(r"(\s+|-|/)", name), [], ""
    for i, w in enumerate(parts):
        if not w or re.fullmatch(r"\s+|-|/", w):
            out.append(w)
            continue
        bare, before = re.sub("[^A-Z0-9]", "", w), prev
        prev = bare
        if bare in KEEP or w[0].isdigit():
            out.append(w)
        elif w == "ST" and any(re.search("[A-Z]", x) for x in parts[i + 1:]):
            out.append("St.")
        elif i and bare in SMALL_WORDS and not (bare in SPANISH_START and before in ENGLISH_SMALL):
            out.append(w.lower())
        elif not re.search("[AEIOUY]", bare) and len(bare) <= 4:  # letters with no vowels are an abbreviation
            out.append(w)
        else:
            out.append(re.sub(r"^(\w')(\w)", lambda m: m[1] + m[2].upper(), w[0] + w[1:].lower()))
    return "".join(out)


def day_en(d):
    return f"{MONTHS_EN[d.month - 1]} {d.day}, {d.year}"


def day_es(d):
    return f"{'1.º' if d.day == 1 else d.day} de {MONTHS_ES[d.month - 1]} de {d.year}"


def and_en(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else f"{xs[0]} and {xs[1]}" if len(xs) == 2 else ", ".join(xs[:-1]) + f", and {xs[-1]}"


def and_es(xs):
    xs = list(xs)
    if len(xs) == 1:
        return xs[0]
    e = "e" if xs[-1].lower().startswith(("i", "hi")) and not xs[-1].lower().startswith(("hie", "ia", "io")) else "y"
    return ", ".join(xs[:-1]) + f" {e} {xs[-1]}"


def parts(*fs):
    """Runs every part, so one run shows every stop there is, and writes nothing if any part stopped."""
    out, stopped = [], []
    for f in fs:
        try:
            out.append(f())
        except SystemExit as e:
            stopped.append(f"STOPPED in {f.__name__}: {e}")
        except Exception as e:  # noqa: BLE001
            import traceback
            stopped.append(f"STOPPED in {f.__name__}: {type(e).__name__}: {e}\n{traceback.format_exc(limit=-2)}")
    if stopped:
        sys.exit("\n".join(["Nothing written.", *stopped]))
    return out


def fact(key, section, url, zips, en, es):
    """en and es: (line or {zero, one, many}, note, source). A plain line is the same whatever the number."""
    def side(x):
        line, note, source = x
        d = dict(line) if isinstance(line, dict) else {"one": line, "many": line}
        return {**d, **({"note": note} if note else {}), "source": source}
    return {"key": key, "section": section, "url": url, "en": side(en), "es": side(es), "zips": dict(sorted(zips.items()))}


def add_places(table, new):
    """Adds rows (number, kind, Census id, name, ZIPs, English, Spanish, basis) to the shared build's places table, leaving out systems it already has."""
    table = Path(table)
    raw = table.read_bytes()
    have = {r["pwsid"] for r in csv.DictReader(io.StringIO(raw.decode("utf-8")))}
    new = [r for r in new if r[0] not in have]
    out = io.StringIO()
    csv.writer(out, lineterminator="\r\n" if b"\r\n" in raw else "\n").writerows(new)
    table.write_bytes(raw + (b"" if raw.endswith(b"\n") else b"\n") + out.getvalue().encode("utf-8"))
    print(f"added to {table}: {len(new)}")
    for r in new:
        print("  " + " | ".join(r))


def to_app(state, dest, mines=None):
    """Puts a state's shared files and its own into the app's data folder. `mines` names a file of ours that goes into facilities.json."""
    root = state.site.parents[2]
    files = {p.name: p for p in sorted(state.site.glob("*.json"))}
    own = {p.name: p for p in sorted(state.out.glob("*.json")) if p.name != mines}
    if twice := set(files) & set(own):
        sys.exit(f"both the shared build and {state.st}'s own scripts made {sorted(twice)}")
    files |= own
    if (near := root / "us-results" / "neighbors" / f"{state.st}.json").exists():
        files["neighbors.json"] = near
    data = {n: p.read_bytes() for n, p in files.items()}
    if mines:
        m, fac = json.loads((state.out / mines).read_text(encoding="utf-8")), json.loads(data["facilities.json"])
        if fac.get("uranium_mines"):
            sys.exit("facilities.json has uranium_mines already: nothing was written")
        fac["uranium_mines"] = m["rows"]
        fac["meta"]["sources"].append(m["source"])
        data["facilities.json"] = json.dumps(fac, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    dest = Path(dest) / state.st
    dest.mkdir(parents=True, exist_ok=True)
    if left := {p.name for p in dest.iterdir()} - set(data):
        sys.exit(f"{dest} holds files nobody made this time: {sorted(left)}. Nothing was written")
    for n, b in sorted(data.items()):
        json.loads(b)
        (dest / n).write_bytes(b)
        print(f"  {n}: {len(b):,} bytes" + ("  OVER 5 MB" if len(b) > 5_000_000 else ""))
    print(f"{state.st}: {len(data)} files in {dest}")


def served(state):
    """{system: {zips}}, {system: name as a person would write it}: what the shared build ties each system to."""
    to = {}
    for r in state.load("zcta-water.json")["rows"]:
        for s in r["systems"]:
            to.setdefault(s["pwsid"], set()).add(r["zcta"])
    return to, {r["pwsid"]: nice_name(r["name"]) for r in state.load("water-systems.json")["rows"]}


# ---- For check(): none of this is used by build() ----

def rings(state):
    """{zip: [polygon as list of rings]} read straight from the file, without a map library."""
    t = state.load("zcta-shapes.json")
    out = {}
    if t.get("type") != "Topology":
        for f in t["features"]:
            c = f["geometry"]["coordinates"]
            out[str(f["properties"]["zcta"])] = [c] if f["geometry"]["type"] == "Polygon" else c
        return out
    s, o = t["transform"]["scale"], t["transform"]["translate"]
    arcs = []
    for a in t["arcs"]:
        x = y = 0
        line = []
        for dx, dy, *_ in a:
            x += dx
            y += dy
            line.append((x * s[0] + o[0], y * s[1] + o[1]))
        arcs.append(line)
    def walk(r):
        pts = []
        for i in r:
            seg = arcs[i] if i >= 0 else list(reversed(arcs[-i - 1]))
            pts.extend(seg if not pts else seg[1:])
        return pts
    for g in t["objects"]["zcta"]["geometries"]:
        p = [g["arcs"]] if g["type"] == "Polygon" else g.get("arcs", [])
        out[str(g["properties"]["zcta"])] = [[walk(r) for r in poly] for poly in p]
    return out


def inside(polys, y, x):
    for poly in polys:
        hit = False
        for ring in poly:
            for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
                if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                    hit = not hit
        if hit:
            return True
    return False


def edge_miles(polys, y, x):
    """Distance from a point to a set of outlines, 0 if inside. Flat-earth over a few miles is good to well under 1%."""
    if inside(polys, y, x):
        return 0.0
    kx, ky, best = 69.172 * math.cos(math.radians(y)), 69.0, 1e9
    for poly in polys:
        for ring in poly:
            for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
                ax, ay, bx, by = (x1 - x) * kx, (y1 - y) * ky, (x2 - x) * kx, (y2 - y) * ky
                l2 = (bx - ax) ** 2 + (by - ay) ** 2
                u = 0 if l2 == 0 else max(0, min(1, -(ax * (bx - ax) + ay * (by - ay)) / l2))
                best = min(best, math.hypot(ax + u * (bx - ax), ay + u * (by - ay)))
    return best


# Every field the files may have. A field name that isn't here means a row of somebody's data got written out as it came.
FIELDS = {
    "local-facts.json": "meta sources name url pulled built notes facts key section en es zips zero one many note source",
    "local-sites.json": "meta sources name url pulled built notes groups key section miles en es title item note source sites lat lon",
    "uranium-mines.json": "source name url pulled rows id kind land last_year lat lon",
}


def odd_fields(x, allowed, at=""):
    """Paths of fields that aren't allowed, and of lists of bare values, which is how a map shape looks."""
    if isinstance(x, dict):
        for k, v in x.items():
            zip_count = at.endswith(".zips") and re.fullmatch(r"\d{5}", k) and type(v) in (int, float)
            if not zip_count and (at.endswith(".zips") or k not in allowed):
                yield f"{at}.{k}"
            yield from odd_fields(v, allowed, f"{at}.{k}")
    elif isinstance(x, list):
        for v in x:
            if not isinstance(v, dict):
                yield f"{at}[a bare {type(v).__name__}]"
                break
            yield from odd_fields(v, allowed, at + "[]")


def plain_checks(state, forbidden=()):
    """What must hold for any state's local files. forbidden: a source's own words that must never be written out. Gives a list of what is wrong."""
    bad, zips = [], {r["zcta"] for r in state.load("zcta.json")["rows"]}
    f = json.loads((state.out / "local-facts.json").read_text(encoding="utf-8"))
    keys = [x["key"] for x in f["facts"]]
    if len(keys) != len(set(keys)):
        bad.append("two facts with one key")
    for x in f["facts"]:
        if not x["zips"] or set(x["zips"]) - zips:
            bad.append(f"{x['key']}: no ZIP codes, or one that isn't in zcta.json")
        for l in ("en", "es"):
            t = " ".join(x[l].values())
            if not all(x[l].get(k) for k in ("one", "many", "source")) or "{" in t.replace("{n}", "") or "None" in t or "nan" in t.split():
                bad.append(f"{x['key']}: a missing or broken {l} line")
            if "—" in t or "–" in t:
                bad.append(f"{x['key']}: a dash in the {l} line")
            if shout := re.search(r"\b[A-ZÑ]{4,} [A-ZÑ]{4,}\b", x[l].get("many", "")):
                bad.append(f"{x['key']}: a name still in capitals in the {l} line: {shout[0]}")
        if any(v == 0 for v in x["zips"].values()) and not (x["en"].get("zero") and x["es"].get("zero")):
            bad.append(f"{x['key']}: a 0 with no line for it")
    for p in sorted(p for p in state.out.iterdir() if p.is_file()):
        if p.name not in FIELDS:
            bad.append(f"{p.name}: a file nobody expects")
            continue
        text = p.read_text(encoding="utf-8")
        if odd := sorted(set(odd_fields(json.loads(text), set(FIELDS[p.name].split())))):
            bad.append(f"{p.name}: fields that must not be there: {odd[:10]}")
        for w in ("@", *(["Residence"] if p.name.startswith("local-") else []), *forbidden):
            if w in text:
                bad.append(f"'{w}' is in {p.name}")
        if re.search(r"\b\d{3}[-.]\d{3}[-.]\d{4}\b", text):
            bad.append(f"a phone number is in {p.name}")
    return bad, {x["key"]: x for x in f["facts"]}
