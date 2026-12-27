"""Oklahoma's own layers, from Oklahoma's and USGS's records. Run after the shared build has made site-data/OK/site/.

  .venv/bin/python -I pipeline-ok/local.py fetch     # three downloads into data/raw/OK-local/<date>/
  .venv/bin/python -I pipeline-ok/local.py build     # writes the files below into site-data/OK/site/ (or the folder in GT_SITE)
  .venv/bin/python -I pipeline-ok/local.py check     # counts everything again another way

- oil-gas.json, oil-gas-points.json: wells the Oklahoma Corporation Commission's list shows as not plugged.
- local-facts.json: orphan wells in each ZIP code area, and earthquakes of magnitude 3 or more within 25 miles of its middle.
- local-sites.json: lead and zinc mine waste areas around Tar Creek, as DEQ mapped them in 2012.

The Commission has no oil and gas jurisdiction in Osage County, so nothing is counted there and the file says so
(meta.unknown_counties, and meta.unknown_zips for the ZIP code areas that reach into it). Its status AC means drilled and not
plugged. It doesn't mean the well is producing.
"""
import collections, csv, datetime as dt, json, math, os, sys, time, urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
RAW = HERE / "data" / "raw" / "OK-local"
# GT_SITE: another folder that holds the state's built files, such as public/data/OK of this repo
SITE = Path(os.environ.get("GT_SITE") or HERE / "site-data" / "OK" / "site")
UA = "Mozilla/5.0 (compatible; ground-truth-data-pull)"
WELLS_PAGE = "https://oklahoma.gov/occ/divisions/oil-gas/oil-gas-data.html"
WELLS_URL = "https://oklahoma.gov/content/dam/ok/en/occ/documents/og/ogdatafiles/rbdms-wells.csv"
WASTE_URL = "https://gis.deq.ok.gov/server/rest/services/TarCreek/MapServer/5"
QUAKES = "https://earthquake.usgs.gov/fdsnws/event/1/"
SINCE = "2009-01-01"
MILES = 25
EARTH = 3958.8  # its mean radius in miles
# The Commission's own status words (STATUS_PAGE, read Dec 25, 2026). A status that is in none of these lists stops the build.
NOT_PLUGGED = {"AC": "drilled, not plugged", "ACRT": "red tagged", "TA": "temporarily abandoned, not plugged", "TM": "ended order, not plugged"}
ORPHAN = {"OR": "orphan", "STFD": "state plugging fund", "SFFO": "state plugging fund", "SFAW": "state plugging fund", "SIFORDER": "state plugging fund"}
LEFT_OUT = {"PA", "EX", "NE", "ND", "SP"}  # plugged (PA and everything starting PA), expired permit not drilled, no evidence of a well, new drill, drilling begun
# SIFORDER isn't on that page. The Commission's own map puts every well that has it under STATE_FUNDS_PLUGGING, so it counts as that here.
# Rows with no status aren't counted; the file says how many there are.
NOT_EXPLAINED = {""}
STATUS_PAGE = "https://oklahoma.gov/occ/divisions/oil-gas/oil-and-gas-faq/well-status-definition.html"
# Less of a ZIP code area's land than this in Osage County isn't said: the app's outlines are simplified, and can be off by that.
LAND = 0.01
BOX = (33.5, 37.1, -103.1, -94.3)  # south, north, west, east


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


def day():
    days = sorted(p for p in RAW.glob("20*") if p.is_dir())
    if not days:
        sys.exit("nothing downloaded yet: run fetch first")
    return days[-1]


def fetch():
    done = RAW / dt.date.today().isoformat()
    if done.exists():
        sys.exit(f"{done} is already here")
    d = RAW / f"part-{dt.date.today().isoformat()}"  # gets its real name when all three files are in
    d.mkdir(parents=True, exist_ok=True)
    b = get(WELLS_URL)
    if len(b) < 5_000_000 or b[:200].lstrip().startswith(b"<"):
        sys.exit(f"the well list is only {len(b):,} bytes, or is a web page: not the file")
    (d / "rbdms-wells.csv").write_bytes(b)
    want = json.loads(get(WASTE_URL + "/query?where=1%3D1&returnCountOnly=true&f=json"))["count"]
    # Not PRPs: that field names responsible parties, and nothing here needs it.
    g = json.loads(get(WASTE_URL + "/query?" + urllib.parse.urlencode({"where": "1=1", "outFields": "Waste_ID,WasteType,Name,Year", "outSR": 4326, "f": "geojson"})))
    ids = [f["properties"]["Waste_ID"] for f in g["features"]]
    if len(ids) != want:
        sys.exit(f"mine waste areas: the server counts {want} and sent {len(ids)}")
    (d / "tar-creek-waste-2012.geojson").write_text(json.dumps(g))
    # A wider box than the state, so a ZIP code near the line counts what is just over it.
    q = {"starttime": SINCE, "endtime": dt.date.today().isoformat(), "minmagnitude": 3, "minlatitude": 33.1, "maxlatitude": 37.5, "minlongitude": -103.6, "maxlongitude": -93.9}
    n = int(get(QUAKES + "count?" + urllib.parse.urlencode({**q, "format": "text"})).strip() or 0)
    if n >= 20000:
        sys.exit("more earthquakes than one answer can hold")
    t = get(QUAKES + "query?" + urllib.parse.urlencode({**q, "format": "text"})).decode()
    if len(t.strip().splitlines()) - 1 != n:
        sys.exit(f"earthquakes: the server counts {n} and sent {len(t.strip().splitlines()) - 1}")
    (d / "quakes.txt").write_text(t)
    d.rename(done)
    print(f"{done}: well list {len(b):,} bytes, {want} mine waste areas, {n:,} earthquakes of magnitude 3 or more since {SINCE}")


def miles(a, b, c, d):
    p = math.pi / 180
    h = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 2 * EARTH * math.asin(math.sqrt(h))


def well_rows():
    """The list as (api, status, type, lat, lon, county), one per row of the file. A row cut short has blanks."""
    csv.field_size_limit(10**7)
    with open(day() / "rbdms-wells.csv", encoding="utf-8-sig", errors="replace", newline="") as f:
        rd = csv.reader(f)
        head = [c.strip().lower().replace(" ", "_") for c in next(rd)]
        def col(*names):
            for n in names:
                if n in head:
                    return head.index(n)
            sys.exit(f"no column like {names[0]}. The file has: {', '.join(head)}")
        ix = [col("api", "api_number"), col("wellstatus", "well_status", "status"), col("welltype", "well_type", "type"),
              col("sh_lat", "surf_lat", "latitude", "lat"), col("sh_lon", "surf_lon", "longitude", "lon", "long"), col("county", "county_name")]
        for r in rd:
            yield [r[i].strip() if i < len(r) else "" for i in ix]


def place(lat, lon):
    try:
        y, x = float(lat), float(lon)
    except ValueError:
        return None
    return (y, x) if BOX[0] < y < BOX[1] and BOX[2] < x < BOX[3] else None


def wells():
    """[(api, lat, lon, status, county)] of the wells that aren't plugged, outside Osage County. A number with several rows is one well:
    waiting for the state wins over not plugged, and not plugged over plugged or never drilled."""
    odd, tally, types = collections.Counter(), collections.Counter(), collections.Counter()
    by, n = {}, 0
    for api, s, ty, la, lo, co in well_rows():
        n += 1
        s = s.upper()
        tally[s] += 1
        if s in ORPHAN:
            rank = 2
        elif s in NOT_PLUGGED:
            rank = 1
        elif s in LEFT_OUT or s in NOT_EXPLAINED or s.startswith("PA"):
            rank = 0
        else:
            odd[s] += 1
            continue
        w = by.setdefault(api or f"row {n}", {"rank": -1, "at": None, "co": "", "all": set()})
        w["all"].add(rank)
        if rank > w["rank"]:
            w.update(rank=rank, s=s, ty=ty)
        w["at"], w["co"] = w["at"] or place(la, lo), w["co"] or co
    out, osage, noplace, mixed = [], 0, 0, 0
    for k, w in by.items():
        mixed += len(w["all"]) > 1
        if w["rank"] < 1:
            continue
        if "OSAGE" in w["co"].upper():
            osage += 1
            continue
        types[w["ty"]] += 1
        if not w["at"]:
            noplace += 1
            continue
        out.append((k, *w["at"], w["s"], w["co"]))
    return out, dict(status=tally, unknown=odd, types=types, osage=osage, noplace=noplace, rows=n, wells=len(by), mixed=mixed)


def quakes():
    rows = list(csv.reader((day() / "quakes.txt").read_text().splitlines(), delimiter="|"))
    h = {c.strip("#"): i for i, c in enumerate(rows[0])}
    return [(float(r[h["Latitude"]]), float(r[h["Longitude"]]), r[h["Time"]][:10]) for r in rows[1:]]


def zips():
    return json.loads((SITE / "zcta.json").read_text())["rows"]


def osage_zips(zs, shapes, county):
    """The ZIP code areas with land in Osage County, whatever county each is named for: 74003 is named for Washington County, where
    most of its people live, and 84% of its land is in Osage County. {ZIP code: share of its land there}"""
    import geopandas as gpd
    flat = shapes[shapes.zcta.isin([z["zcta"] for z in zs])].set_index("zcta").geometry.to_crs(5070)
    share = flat.intersection(gpd.GeoSeries([county], crs=4326).to_crs(5070).iloc[0]).area / flat.area
    return {z: float(s) for z, s in share.items() if s >= LAND}


def save(name, obj):
    (SITE / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    print(f"  {name}: {(SITE / name).stat().st_size:,} bytes")


def build():
    import geopandas as gpd, shapely
    built, pulled = dt.date.today().isoformat(), day().name
    occ = {"name": "Oklahoma Corporation Commission well list (RBDMS)", "url": WELLS_PAGE, "pulled": pulled}
    ws, q = wells()
    print(f"{q['rows']:,} rows, {q['wells']:,} wells, {q['mixed']:,} of them with rows that don't agree on whether it's plugged")
    print("well statuses in the file:", dict(q["status"].most_common()))
    print("kinds of the wells kept:", dict(q["types"].most_common(25)))
    print(f"left out: {q['osage']} in Osage County, {q['noplace']} with no usable location")
    if q["unknown"]:
        sys.exit(f"statuses nobody has read the meaning of: {dict(q['unknown'])}. Look them up on {STATUS_PAGE} before counting or leaving them out.")
    shapes = zcta_outlines()
    pts = gpd.GeoDataFrame({"api": [w[0] for w in ws], "s": [w[3] for w in ws]}, geometry=gpd.points_from_xy([w[2] for w in ws], [w[1] for w in ws]), crs=4326)
    j = gpd.sjoin(pts, shapes, predicate="within").drop_duplicates("api")
    zs = zips()
    # A ZIP code area can lie on both sides of Osage County's line, like Bartlesville's 74003. The Commission does have the wells
    # on the other side, so they are counted, and the report says that the count is only for that part. One the list puts in another
    # county but more than a mile inside Osage has a wrong place or a wrong county, and isn't counted for such a ZIP code area. (The
    # app's county line is simplified, so it gets that mile.)
    osage = next(shapely.geometry.shape(f["geometry"]) for f in json.loads((SITE / "counties.json").read_text())["features"] if f["properties"]["name"] == "Osage")
    line = osage_zips(zs, shapes, osage)
    deep = gpd.GeoSeries([osage], crs=4326).to_crs(5070).iloc[0].buffer(-1609.344)
    wrong = j.zcta.isin(list(line)) & j.geometry.to_crs(5070).within(deep)
    print(f"{int(wrong.sum()):,} wells the list puts in another county are more than a mile inside Osage County: not counted for its ZIP code areas")
    j = j[~wrong]
    n, orphans = j.groupby("zcta").size().to_dict(), j[j.s.isin(list(ORPHAN))].groupby("zcta").size().to_dict()
    known = [z["zcta"] for z in zs]
    print("ZIP code areas with land in Osage County and wells past its line:", ", ".join(f"{z} {line[z]:.0%} of its land there, {n[z]:,} wells ({orphans.get(z, 0):,} orphans)" for z in sorted(line) if n.get(z)) or "none")
    note = ("Wells the Commission's list shows as not plugged (" + ", ".join(f"{k}: {v}" for k, v in {**NOT_PLUGGED, **ORPHAN}.items()) + "). Not plugged doesn't mean producing. "
            "The Commission has no oil and gas jurisdiction in Osage County, so nothing is counted there. A ZIP code area that reaches past its line has a count for the other side. "
            f"Left out: {sum(q['status'][s] for s in NOT_EXPLAINED):,} rows with no status, and {q['noplace']:,} wells not plugged that have no usable location.")
    meta = lambda src, notes, **k: {"sources": src, "built": built, "notes": notes, **k}
    save("oil-gas.json", {"meta": meta([occ], note, unknown_counties=["Osage"], unknown_zips={z: "Osage" for z in sorted(line)}), "rows": [{"zcta": z, "wells": int(n.get(z, 0))} for z in known if n.get(z, 0)]})
    o = sorted((round(w[1] * 1e4), round(w[2] * 1e4)) for w in ws)
    save("oil-gas-points.json", {"meta": meta([occ], note + " Degrees x 10,000, sorted by latitude."), "lat": [a for a, _ in o], "lon": [b for _, b in o]})

    qs = quakes()
    near = {z["zcta"]: sum(miles(z["lat"], z["lon"], a, b) <= MILES for a, b, _ in qs) for z in zs}
    years = collections.Counter(t[:4] for *_, t in qs)
    print("earthquakes by year in the box:", dict(sorted(years.items())))
    if max(years, key=years.get) != "2015":
        sys.exit("2015 isn't the year with the most earthquakes, so the line below would be wrong")
    if max((years[str(y)] for y in range(int(pulled[:4]) - 2, int(pulled[:4]) + 1)), default=0) * 4 > years["2015"]:
        sys.exit("a recent year has more than a quarter of 2015's earthquakes, so 'far fewer now' would be wrong")
    usgs = {"name": "USGS earthquake catalog (ANSS ComCat)", "url": "https://earthquake.usgs.gov/earthquakes/search/", "pulled": pulled}
    facts = [
        {"key": "orphan_wells", "section": "nearby", "url": WELLS_PAGE,
         "en": {"part_one": "This count is only for the part of this ZIP code area outside Osage County: the state lists 1 orphan well there, an old oil or gas well that nobody is left to plug, so it waits for the state to do it.",
                "part_many": "This count is only for the part of this ZIP code area outside Osage County: the state lists {n} orphan wells there, old oil and gas wells that nobody is left to plug, so they wait for the state to do it.",
                "one": "The state lists 1 orphan well in this ZIP code area: an old oil or gas well that nobody is left to plug, so it waits for the state to do it.",
                "many": "The state lists {n} orphan wells in this ZIP code area: old oil and gas wells that nobody is left to plug, so they wait for the state to do it.",
                "note": "Stay off old well sites. The state says there are more of these wells than its list has.",
                "source": "Worked out by Ground Truth from the Oklahoma Corporation Commission's well list."},
         "es": {"part_one": "Este número es solo para la parte de la zona de este código postal que está fuera del condado de Osage: ahí el estado tiene en su lista 1 pozo huérfano, un pozo viejo de petróleo o gas que ya no tiene quien lo selle, así que espera a que lo haga el estado.",
                "part_many": "Este número es solo para la parte de la zona de este código postal que está fuera del condado de Osage: ahí el estado tiene en su lista {n} pozos huérfanos, pozos viejos de petróleo y gas que ya no tienen quien los selle, así que esperan a que lo haga el estado.",
                "one": "El estado tiene en su lista 1 pozo huérfano en la zona de este código postal: un pozo viejo de petróleo o gas que ya no tiene quien lo selle, así que espera a que lo haga el estado.",
                "many": "El estado tiene en su lista {n} pozos huérfanos en la zona de este código postal: pozos viejos de petróleo y gas que ya no tienen quien los selle, así que esperan a que lo haga el estado.",
                "note": "No se acerque a los sitios de pozos viejos. El estado dice que hay más de estos pozos que los que tiene en su lista.",
                "source": "Calculado por Ground Truth con la lista de pozos de la Oklahoma Corporation Commission."},
         "zips": {z: int(v) for z, v in sorted(orphans.items()) if z in set(known)},
         "part": sorted(set(line) & set(orphans))},
        {"key": "quakes", "section": "nearby", "url": "https://earthquake.usgs.gov/earthquakes/search/",
         "en": {"zero": "No earthquake of magnitude 3 or more has been centered within 25 miles of the middle of this ZIP code area since 2009.",
                "one": "1 earthquake of magnitude 3 or more has been centered within 25 miles of the middle of this ZIP code area since 2009.",
                "many": "{n} earthquakes of magnitude 3 or more have been centered within 25 miles of the middle of this ZIP code area since 2009.",
                "note": "People can usually feel one that strong. In Oklahoma they peaked in 2015, and there are far fewer now.",
                "source": "Worked out by Ground Truth from the USGS earthquake catalog."},
         "es": {"zero": "Desde 2009, ningún terremoto de magnitud 3 o más ha tenido su centro a 25 millas o menos del medio de la zona de este código postal.",
                "one": "Desde 2009, 1 terremoto de magnitud 3 o más ha tenido su centro a 25 millas o menos del medio de la zona de este código postal.",
                "many": "Desde 2009, {n} terremotos de magnitud 3 o más han tenido su centro a 25 millas o menos del medio de la zona de este código postal.",
                "note": "Por lo general, la gente siente uno de esa fuerza. En Oklahoma hubo más que nunca en 2015, y ahora hay muchos menos.",
                "source": "Calculado por Ground Truth con el catálogo de terremotos del USGS."},
         "zips": near},
    ]
    save("local-facts.json", {"meta": meta([occ, usgs], note), "facts": facts})

    g = gpd.read_file(day() / "tar-creek-waste-2012.geojson").set_crs(4326, allow_override=True)
    m = g.to_crs(5070)
    c, r = m.geometry.representative_point().to_crs(4326), (m.area / math.pi) ** 0.5 / 1609.344
    print(f"mine waste areas: {len(g)}, {m.area.sum() / 4046.856:,.0f} acres in all")
    # The ZIP code areas each one reaches into, so a ZIP code's report lists them however far they are from its middle.
    hit = gpd.sjoin(g.assign(at=range(len(g)), geometry=g.geometry.make_valid())[["at", "geometry"]], shapes, predicate="intersects").groupby("at")["zcta"].agg(lambda v: sorted(set(v))).to_dict()
    print("mine waste areas by ZIP code area:", dict(sorted(collections.Counter(z for v in hit.values() for z in v).items())))
    sites = [{"name": f", {n.strip()}" if (n or "").strip() else "", "lat": round(p.y, 4), "lon": round(p.x, 4), "r": round(x, 2), "zips": hit.get(i, [])} for i, (n, p, x) in enumerate(zip(g["Name"], c, r))]
    deq = {"name": "Oklahoma DEQ map of Tar Creek mine waste areas, 2012", "url": WASTE_URL, "pulled": pulled}
    save("local-sites.json", {"meta": meta([deq], "139 areas drawn by DEQ from 2012 aerial pictures. Cleanup has taken many away since. Not a test of any yard."), "groups": [{
        "key": "tar_creek_waste", "section": "nearby", "miles": 2, "card": "superfund-sites", "url": "https://oklahoma.gov/deq/divisions/land-protection/cleanup-redevelopment/superfund/tar-creek-superfund-site.html",
        "en": {"title": "Old lead and zinc mine waste (chat) that the state mapped in 2012, within {mi} miles:",
               "title_zip": "Old lead and zinc mine waste (chat) that the state mapped in 2012, in this ZIP code area or within {mi} miles of its middle:", "item": "{miles} miles away{name}",
               "note": "Stay off these piles and don't use chat in your yard. Cleanup has taken many of them away since 2012. This is a map of where the waste was, not a test of your yard.",
               "source": "Mapped by the Oklahoma Department of Environmental Quality."},
        "es": {"title": "Desechos de minas viejas de plomo y zinc (chat) que el estado marcó en un mapa en 2012, a {mi} millas o menos:",
               "title_zip": "Desechos de minas viejas de plomo y zinc (chat) que el estado marcó en un mapa en 2012, en la zona de este código postal o a {mi} millas o menos de su centro:", "item": "a {miles} millas{name}",
               "note": "No se acerque a estas pilas ni use chat en su patio. La limpieza ha quitado muchas desde 2012. Esto es un mapa de dónde estaban los desechos, no un análisis de su patio.",
               "source": "Mapa del Departamento de Calidad Ambiental de Oklahoma (DEQ)."},
        "sites": sites}]})
    print(f"{len(ws):,} wells not plugged, {sum(w[3] in ORPHAN for w in ws):,} of them orphans; {len(j):,} fall in a ZIP code area; "
          f"{sum(1 for v in near.values() if v):,} of {len(near):,} ZIP code areas have an earthquake in reach, at most {max(near.values()):,}")


def zcta_outlines():
    """The app's own ZIP outlines (TopoJSON), as shapes."""
    import geopandas as gpd, shapely
    t = json.loads((SITE / "zcta-shapes.json").read_text())
    if t.get("type") != "Topology":
        g = gpd.GeoDataFrame.from_features(t["features"], crs=4326)
        return g[["zcta", "geometry"]]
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
        g = shapely.make_valid(shapely.unary_union([shapely.Polygon(ring(p[0]), [ring(h) for h in p[1:]]).buffer(0) for p in polys if len(ring(p[0])) > 3]))
        rows.append({"zcta": str(o["properties"]["zcta"]), "geometry": g})
    return gpd.GeoDataFrame(rows, crs=4326)


def check():
    """Counts again from the downloads with code of its own: the list read a second way, a ray-casting
    point-in-outline test for a sample of ZIP code areas, and the earthquakes near five of them asked of USGS itself."""
    csv.field_size_limit(10**7)
    bad = []
    load = lambda f: json.loads((SITE / f).read_text())
    want = set(NOT_PLUGGED) | set(ORPHAN)
    seen, orphan, where, nrows = set(), set(), {}, 0
    with open(day() / "rbdms-wells.csv", encoding="utf-8-sig", errors="replace", newline="") as f:
        for r in csv.DictReader(f):
            nrows += 1
            r = {(k or "").strip().lower().replace(" ", "_"): v for k, v in r.items() if isinstance(v, str)}
            pick = lambda *ks: next((r[k].strip() for k in ks if r.get(k)), "")
            k = pick("api", "api_number") or f"row {nrows}"
            st = pick("wellstatus", "well_status", "status").upper()
            if st in want:
                seen.add(k)
            if st in ORPHAN:
                orphan.add(k)
            if k not in where and (p := place(pick("sh_lat", "surf_lat", "latitude", "lat"), pick("sh_lon", "surf_lon", "longitude", "lon", "long"))):
                where[k] = p
            if "OSAGE" in pick("county", "county_name").upper():
                seen.discard(k)
                orphan.discard(k)
    here = [(k, *where[k]) for k in seen if k in where]
    p = load("oil-gas-points.json")
    if len(p["lat"]) != len(here) or p["lat"] != sorted(p["lat"]) or sorted(zip(p["lat"], p["lon"])) != sorted((round(y * 1e4), round(x * 1e4)) for _, y, x in here):
        bad.append(f"points: {len(p['lat'])} in the file, {len(here)} counted again, or they aren't the same places")
    og, facts = {r["zcta"]: r["wells"] for r in load("oil-gas.json")["rows"]}, {x["key"]: x["zips"] for x in load("local-facts.json")["facts"]}
    orph, quake = facts["orphan_wells"], facts["quakes"]
    part = next(x["part"] for x in load("local-facts.json")["facts"] if x["key"] == "orphan_wells")
    rows = zips()
    osage = set(load("oil-gas.json")["meta"].get("unknown_zips") or {})
    if part != sorted(osage & set(orph)):
        bad.append(f"orphan wells: the file says that {part} count only a part of the ZIP code area, and it should be {sorted(osage & set(orph))}")
    if {r["zcta"] for r in rows if r["county_name"] == "Osage"} - osage or not osage or load("oil-gas.json")["meta"].get("unknown_counties") != ["Osage"]:
        bad.append(f"Osage County: {len(osage)} ZIP code areas, or the file doesn't say that nobody counts there")
    z = zcta_outlines().set_index("zcta").geometry

    def inside(ring, y, x):
        hit = False
        for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                hit = not hit
        return hit
    county = next(f["geometry"] for f in load("counties.json")["features"] if f["properties"]["name"] == "Osage")
    county = [q[0] for q in ([county["coordinates"]] if county["type"] == "Polygon" else county["coordinates"])]

    def deep(y, x):
        """More than a mile inside Osage County's outline."""
        if not any(inside(r, y, x) for r in county):
            return False
        k, best = math.cos(math.radians(y)), 9e9
        for r in county:
            for (x1, y1), (x2, y2) in zip(r, r[1:]):
                ax, ay, bx, by = (x1 - x) * k, y1 - y, (x2 - x) * k, y2 - y
                dx, dy = bx - ax, by - ay
                f = max(0, min(1, -(ax * dx + ay * dy) / (dx * dx + dy * dy))) if dx or dy else 0
                best = min(best, math.hypot(ax + f * dx, ay + f * dy))
        return math.radians(best) * EARTH > 1
    # Whether a ZIP code area has land there, seen another way: 1,600 points laid over each one near the county.
    xs, ys = [x for r in county for x, _ in r], [y for r in county for _, y in r]
    for r in rows:
        g = z[r["zcta"]]
        x0, y0, x1, y1 = g.bounds
        if x1 < min(xs) or x0 > max(xs) or y1 < min(ys) or y0 > max(ys):
            continue
        rings = [[list(q.exterior.coords)] + [list(h.coords) for h in q.interiors] for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon"]
        dots = [(y0 + (y1 - y0) * (a + 0.5) / 40, x0 + (x1 - x0) * (b + 0.5) / 40) for a in range(40) for b in range(40)]
        dots = [d for d in dots if any(sum(inside(c, *d) for c in q) % 2 for q in rings)]
        there = sum(any(inside(c, *d) for c in county) for d in dots) / max(1, len(dots))
        if (r["zcta"] in osage and there < LAND / 4) or (r["zcta"] not in osage and there > LAND * 2.5):
            bad.append(f"{r['zcta']}: {there:.1%} of its land seems to be in Osage County, and the file {'says' if r['zcta'] in osage else 'does not say'} it reaches in")
    # A sample across the state, and every ZIP code area with land in Osage County.
    tested = sorted(set(og) - osage, key=og.get)[:: max(1, len(og) // 12)] + sorted(osage)
    for code in tested:
        g = z[code]
        x0, y0, x1, y1 = g.bounds
        rings = [[list(q.exterior.coords)] + [list(h.coords) for h in q.interiors] for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon"]
        n = o = 0
        for k, y, x in here:
            if x0 <= x <= x1 and y0 <= y <= y1 and any(sum(inside(r, y, x) for r in q) % 2 for q in rings) and not (code in osage and deep(y, x)):
                n += 1
                o += k in orphan
        if abs(n - og.get(code, 0)) > 1 or abs(o - orph.get(code, 0)) > 1:
            bad.append(f"{code}: the files say {og.get(code, 0)} wells and {orph.get(code, 0)} orphans, counted {n} and {o}")
    # Asked in degrees, not kilometers: USGS turns kilometers into degrees at 111.12 to a degree (tried on one earthquake on Dec 25, 2026),
    # so its circle of 25 miles is 25.02 miles, and near many earthquakes that takes in a few more. Compared one by one, not only counted.
    here_ids = {}
    for r in csv.DictReader((day() / "quakes.txt").read_text().splitlines(), delimiter="|"):
        here_ids[r["#EventID"]] = (float(r["Latitude"]), float(r["Longitude"]))
    ask = {"format": "text", "starttime": SINCE, "endtime": day().name, "minmagnitude": 3, "maxradius": round(math.degrees(MILES / EARTH), 6)}
    for r in sorted(rows, key=lambda r: -quake[r["zcta"]])[:: max(1, len(rows) // 5)][:5]:
        t = get(QUAKES + "query?" + urllib.parse.urlencode({**ask, "latitude": r["lat"], "longitude": r["lon"]})).decode().splitlines()
        theirs = {x["#EventID"]: (float(x["Latitude"]), float(x["Longitude"])) for x in csv.DictReader(t, delimiter="|")}
        far = lambda p: miles(r["lat"], r["lon"], *p)
        ours = {k for k, p in here_ids.items() if far(p) <= MILES}
        print(f"  {r['zcta']}: {quake[r['zcta']]} earthquakes in the file, {len(theirs)} in USGS's own circle")
        odd = [(k, "only in the file" if k in ours else "only at USGS", f"{far(here_ids.get(k) or theirs[k]):.3f} miles", "" if k in here_ids else "not in the download") for k in sorted(ours ^ set(theirs))]
        if odd:
            print("    not in both:", odd)
        # One on the line, or one that USGS added, dropped or moved since the download, isn't a mistake in the count.
        real = [o for o in odd if o[0] in here_ids and abs(far(here_ids[o[0]]) - MILES) > 0.01]
        if quake[r["zcta"]] != len(ours) or len(real) > 2:
            bad.append(f"{r['zcta']}: {quake[r['zcta']]} earthquakes in the file, {len(ours)} counted again, {len(theirs)} at USGS, and {len(real)} that nothing explains")
    s = load("local-sites.json")["groups"][0]["sites"]
    out = [x for x in s if not (36.7 < x["lat"] < 37.01 and -95.1 < x["lon"] < -94.6)]
    if len(s) != 139 or out or any(set(x) != {"name", "lat", "lon", "r", "zips"} for x in s):
        bad.append(f"mine waste: {len(s)} areas (139 on Dec 25, 2026), {len(out)} outside the Tar Creek area, or a field that shouldn't be there")
    print(f"{nrows:,} rows read, {len(here):,} wells not plugged with a place, {len(tested)} ZIP code areas counted by hand: {', '.join(f'{c} {og.get(c, 0)}' for c in tested)}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check}[sys.argv[1]]()
