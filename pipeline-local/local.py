"""Arkansas's, West Virginia's and Mississippi's own layers. Run after the shared build has made site-data/XX/site/.

  .venv/bin/python -I pipeline-local/local.py AR fetch    # downloads into data/raw/AR-local/<date>/
  .venv/bin/python -I pipeline-local/local.py AR build    # writes into site-data/AR/site/ (or the folder in GT_SITE)
  .venv/bin/python -I pipeline-local/local.py AR check    # counts again another way, and asks the state's server
  .venv/bin/python -I pipeline-local/local.py WV streams  # West Virginia only, between fetch and build: reads the stream shapefile

AR  wells not plugged (oil, gas, brine), orphaned wells, farms with a liquid-waste permit
WV  wells not plugged, orphan wells (USGS), old coal mine problem areas, coal sites the state took over, coal refuse impoundments
MS  wells not plugged, wells that look plugged with no record

Only the fields named below are ever asked for. These layers also hold owners' names, staff names, phones and
addresses, and none of that is fetched. No library beyond Python's own, but for the streams step (geopandas). A status word that isn't listed stops the build.
"""
import collections, datetime as dt, json, os, random, sys, time, urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (compatible; ground-truth-data-pull)"
OEHS = "https://oehsportal.wvdhhr.org/arcgis/rest/services/WV_PSSC/MapServer"
ARGIS = "https://gis.arkansas.gov/arcgis/rest/services/FEATURESERVICES"

# layer: url, fields to ask for, which rows, page size, and how many there were on Dec 25, 2026
LAYERS = {
    "AR": {
        "wells": dict(url=f"{ARGIS}/Utilities/FeatureServer/5", fields="objectid,permitnumberstring,welltype,wellstatus,wellstatusdescription", page=500, seen=38245),
        "farms": dict(url=f"{ARGIS}/Environment/FeatureServer/1", fields="objectid,ptypedesc,pstatusdes", where="ptypedesc LIKE 'Ag (0213%'", page=1000, seen=None),
    },
    "WV": {
        "wells": dict(url=f"{OEHS}/15", fields="OBJECTID,api,WellStatus,WellType", page=1000, seen=118688),
        "orphans": dict(url="https://services.arcgis.com/v01gqwM5QqNysAAi/ArcGIS/rest/services/US_Documented_Unplugged_Orphaned_Oil_and_Gas_Well_Dataset/FeatureServer/0", fields="*id", where="State='West Virginia'", page=1000, seen=3789),
        "aml": dict(url=f"{OEHS}/4", fields="OBJECTID,padnumber,status,amlis_status", page=500, seen=6638, poly=True),
        "forfeit": dict(url=f"{OEHS}/6", fields="OBJECTID,PERMIT,LAND_STATUS,WATER_STATUS", page=1000, seen=2090),
        "refuse": dict(url=f"{OEHS}/5", fields="OBJECTID,permit_typ,impoundment", page=500, seen=403, poly=True),
    },
    "MS": {
        "wells": dict(url="https://gis.mississippi.edu/server/rest/services/UtilityTelecom/MS_Oil_n_Gas_Board_Wells_July_2025/MapServer/0", fields="API,typedesc,status,statdesc", page=1000, seen=25200),
    },
}
# How each status counts. "open": not marked plugged. "orphan"/"norecord": counted in "open" or apart, and shown on its own line. None: left out.
STATUS = {
    "AR": {"field": "wellstatus", "id": "permitnumberstring",
           "PR": "open", "A": "open", "SI": "open", "TA": "open", "IN": "open", "C": "open", "DW": "open", "AOW": "orphan",
           "PA": None, "DA": None, "EX": None, "PW": None, "PWI": None, "SP": None, "UN": None, "RW": None, "": None},
    "WV": {"field": "WellStatus", "id": "api",
           "ACTIVE WELL": "open", "ABANDONED WELL": "open", "SHUTIN": "open", "FUTURE USE": "open",
           "PLUGGED": None, "UNDER CONSTRUCTION": None, "PERMIT ISSUED": None, "PERMIT APPLICATION": None, "NEVER DRILLED": None, "NEVER ISSUED": None,
           "DUPLICATE API": None, "REVERTED MINE VENT": None, "UNLOCATABLE": None, "": None},
    "MS": {"field": "status", "id": "API",
           "PR": "open", "AI": "open", "CI": "open", "TA": "open", "SB": "open", "PO": "open", "APA": "norecord", "APS": "norecord",
           "PA": None, "PAS": None, "OPA": None, "DA": None, "": None,
           # Rarer words, decided Dec 25, 2026 on what the layer says each one means (README has the reasons). In the ground and not marked plugged:
           "AA": "open", "CPLNP": "open", "O": "open", "DGW": "open", "PWP": "open", "PWI": "open", "LEACH": "open", "I": "open", "AUS": "open", "AU": "open",
           # A hole lost or never finished, a permit only, or a well that isn't for oil or gas and has no word on plugging:
           "JA": None, "DG": None, "PW": None, "CA": None, "EX": None, "DWW": None, "NRR": None},
}
BOX = {"AR": (32.9, 36.6, -94.7, -89.6), "WV": (37.1, 40.7, -82.7, -77.6), "MS": (30.0, 35.1, -91.7, -88.0)}  # south, north, west, east
SOURCE = {
    "AR": ("Arkansas Oil and Gas Commission wells, from the state GIS office", "https://gis.arkansas.gov/"),
    "WV": ("West Virginia Department of Environmental Protection well permits, from the state health department's source water map", OEHS),
    "MS": ("Mississippi State Oil and Gas Board wells (July 2025), hosted by the University of Mississippi", "https://gis.mississippi.edu/server/rest/services/UtilityTelecom/MS_Oil_n_Gas_Board_Wells_July_2025/MapServer"),
}

# ---------- downloads
def get(url, tries=5):
    for a in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=300) as r:
                d = json.loads(r.read())
            if isinstance(d, dict) and d.get("error"):
                raise ValueError(str(d["error"])[:200])
            return d
        except Exception as e:  # noqa: BLE001
            if a == tries - 1:
                sys.exit(f"gave up on {url[:160]}: {type(e).__name__} {str(e)[:200]}")
            time.sleep(8 * (a + 1))


def ask(url, **q):
    return get(url + "/query?" + urllib.parse.urlencode({"f": "json", **q}))


def streams():
    """West Virginia's impaired streams, 2024, from the zip already unzipped in data/raw/WV-streams/: only the columns used here, as plain lines.
    This one step needs geopandas. The file and its columns are named as the state sent them (seen Dec 25, 2026)."""
    import geopandas as gpd
    from shapely.geometry import LineString
    found = sorted(p for p in (HERE / "data" / "raw" / "WV-streams").rglob("*ImpairedStreamsCat45.shp") if not p.name.startswith("."))
    if len(found) != 1:
        sys.exit(f"ImpairedStreamsCat45: {len(found)} files found")
    g = gpd.read_file(found[0])
    overall, iron, germs = "OverallIRC", "IRON", "FECALCOLIF"
    if {overall, iron, germs} - set(g.columns):
        sys.exit(f"a column is missing. The columns are {', '.join(map(str, g.columns))}")
    if len(g) != 5550:
        sys.exit(f"{len(g):,} sections, 5,550 on Dec 25, 2026")
    for c in (overall, iron, germs):
        g[c] = g[c].where(g[c].notna(), "").astype(str).str.strip().replace({"nan": "", "None": "", "<NA>": ""})
    codes = set(g[overall]) | set(g[iron]) | set(g[germs])
    if codes - {"", "4A", "4B", "4C", "5", "5R"} or "" in set(g[overall]):
        sys.exit(f"category codes nobody expected: {sorted(codes)}")
    if g.crs is None or not g.crs.is_projected:
        sys.exit(f"the map isn't in meters: {g.crs}")
    def dense(line):  # a point at least every 200 m, so no ZIP code area is stepped over; heights are dropped
        pts = [q[:2] for q in line.simplify(5).coords]
        out = pts[:1]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            k = max(1, int(((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 // 200) + 1)
            out += [(x1 + (x2 - x1) * i / k, y1 + (y2 - y1) * i / k) for i in range(1, k + 1)]
        return out
    owner, points = [], []
    for i, shape in enumerate(g.geometry):
        for line in [] if shape is None or shape.is_empty else getattr(shape, "geoms", [shape]):
            pts = dense(line)
            if len(pts) > 1:
                owner.append(i)
                points.append(LineString(pts))
    lines = collections.defaultdict(list)
    for i, line in zip(owner, gpd.GeoSeries(points, crs=g.crs).to_crs(4326)):
        lines[i] += [[round(x, 5), round(y, 5)] for x, y in line.coords]
    rows = [{"c": c, "iron": bool(a), "germs": bool(b), "g": lines[i]} for i, (c, a, b) in enumerate(zip(g[overall], g[iron], g[germs]))]
    away = sum(not ok("WV", y, x) for r in rows for x, y in r["g"])
    if away > 0.01 * sum(len(r["g"]) for r in rows):
        sys.exit(f"{away:,} points fall outside West Virginia: the map was read wrong")
    f = raw_dir("WV") / "streams.json"
    f.write_text(json.dumps({"file": found[0].name, "rows": rows}))
    print(f"{f}: {len(rows):,} sections, by category {dict(collections.Counter(r['c'] for r in rows))}, iron {sum(r['iron'] for r in rows):,}, fecal bacteria {sum(r['germs'] for r in rows):,}, no line {sum(not r['g'] for r in rows)}")


def raw_dir(st):
    days = sorted(p for p in (HERE / "data" / "raw" / f"{st}-local").glob("20*") if p.is_dir())
    if not days:
        sys.exit("nothing downloaded yet: run fetch first")
    return days[-1]


def fetch(st):
    today = dt.date.today().isoformat()
    done = HERE / "data" / "raw" / f"{st}-local" / today
    if done.exists():
        sys.exit(f"{done} is already here")
    part = done.with_name("part-" + today)
    part.mkdir(parents=True, exist_ok=True)
    for name, L in LAYERS[st].items():
        f = part / f"{name}.json"
        if f.exists():
            print(f"{name}: already here")
            continue
        info = get(L["url"] + "?f=json")
        have = {x["name"].lower(): x["name"] for x in info["fields"]}
        oid = next((x["name"] for x in info["fields"] if x["type"] == "esriFieldTypeOID"), None) or sys.exit(f"{name}: no row number field")
        want = [oid] if L["fields"] == "*id" else [have.get(x.lower()) or sys.exit(f"{name}: no field {x}. It has {', '.join(have.values())}") for x in L["fields"].split(",") if x.lower() != "objectid"] + [oid]
        where = L.get("where", "1=1")
        n = ask(L["url"], where=where, returnCountOnly="true")["count"]
        if L["seen"] and not 0.9 * L["seen"] <= n <= 1.15 * L["seen"]:
            sys.exit(f"{name}: {n:,} rows now, {L['seen']:,} on Dec 25, 2026. Look before going on")
        page = min(L["page"], info.get("maxRecordCount") or L["page"])
        # The list of row numbers first, then the rows in pieces between two of them. Mississippi's server has no pages and no order,
        # and this way a row can't come twice or be missed on any server.
        numbers = sorted(ask(L["url"], where=where, returnIdsOnly="true").get("objectIds") or [])
        if len(numbers) != n or len(set(numbers)) != n:
            sys.exit(f"{name}: the server counts {n:,} and lists {len(numbers):,} row numbers")
        rows = []
        for i in range(0, n, page):
            a, b = numbers[i], numbers[min(i + page, n) - 1]
            q = dict(where=f"({where}) AND {oid} >= {a} AND {oid} <= {b}", outFields=",".join(want), outSR=4326, returnGeometry="true")
            if L.get("poly"):
                q["maxAllowableOffset"] = 0.0003
            fs = ask(L["url"], **q).get("features", [])
            for x in fs:
                g = x.get("geometry") or {}
                rows.append({"a": {k: v for k, v in x["attributes"].items()}, "g": g.get("rings") or ([g["x"], g["y"]] if isinstance(g.get("x"), (int, float)) else None)})
        ids = [r["a"][oid] for r in rows]
        if len(set(ids)) != len(ids) or len(ids) != n:
            sys.exit(f"{name}: the server counts {n:,} and sent {len(ids):,} ({len(set(ids)):,} different)")
        f.write_text(json.dumps({"url": L["url"], "where": where, "description": (info.get("description") or "")[:600], "copyright": info.get("copyrightText") or "", "rows": rows}))
        print(f"{name}: {n:,} rows. The layer says: {(info.get('description') or 'nothing')[:160]!r}. Credit field: {(info.get('copyrightText') or 'blank')[:160]!r}")
    part.rename(done)
    print("saved in", done)


# ---------- shapes
def outlines(site):
    """The app's own ZIP outlines (TopoJSON or GeoJSON): {zip: [polygon, ...]}, each polygon a list of rings."""
    t = json.loads((site / "zcta-shapes.json").read_text())
    if t.get("type") != "Topology":
        return {str(f["properties"]["zcta"]): [f["geometry"]["coordinates"]] if f["geometry"]["type"] == "Polygon" else f["geometry"]["coordinates"] for f in t["features"]}
    tr, arcs = t.get("transform"), []
    for a in t["arcs"]:
        x = y = 0
        pts = []
        for p in a:
            if tr:
                x, y = x + p[0], y + p[1]
                pts.append((x * tr["scale"][0] + tr["translate"][0], y * tr["scale"][1] + tr["translate"][1]))
            else:
                pts.append((p[0], p[1]))
        arcs.append(pts)
    def ring(ix):
        out = []
        for i in ix:
            a = arcs[i] if i >= 0 else arcs[~i][::-1]
            out += a[1:] if out else a
        return out
    key = "zcta" if "zcta" in t["objects"] else next(iter(t["objects"]))
    return {str(o["properties"]["zcta"]): [[ring(r) for r in p] for p in ([o["arcs"]] if o["type"] == "Polygon" else o["arcs"])] for o in t["objects"][key]["geometries"] if o.get("arcs")}


def crossings(ring, x, y):
    hit = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def within(polys, x, y):
    return any(sum(crossings(r, x, y) for r in p) % 2 for p in polys)


class Finder:
    """Which ZIP code area a point is in."""
    def __init__(self, z):
        self.z, self.cells = z, collections.defaultdict(list)
        for code, polys in z.items():
            xs = [q[0] for p in polys for q in p[0]]
            ys = [q[1] for p in polys for q in p[0]]
            b = (min(xs), min(ys), max(xs), max(ys))
            for i in range(int(b[0] * 5) - 1, int(b[2] * 5) + 2):
                for j in range(int(b[1] * 5) - 1, int(b[3] * 5) + 2):
                    self.cells[i, j].append((code, b))
    def __call__(self, lat, lon):
        for code, b in self.cells.get((int(lon * 5), int(lat * 5)), ()):
            if b[0] <= lon <= b[2] and b[1] <= lat <= b[3] and within(self.z[code], lon, lat):
                return code


def middle(rings):
    """A point for a polygon: the center of its biggest ring, or a corner of it when the center falls outside. And its size in square miles."""
    def area(r):
        return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1])) / 2
    r = max(rings, key=lambda r: abs(area(r)))
    a = area(r)
    if abs(a) < 1e-12:
        return r[0][1], r[0][0], 0.0
    cx = sum((p[0] + q[0]) * (p[0] * q[1] - q[0] * p[1]) for p, q in zip(r, r[1:] + r[:1])) / (6 * a)
    cy = sum((p[1] + q[1]) * (p[0] * q[1] - q[0] * p[1]) for p, q in zip(r, r[1:] + r[:1])) / (6 * a)
    if not crossings(r, cx, cy):
        cx, cy = r[0]
    return cy, cx, abs(a) * 69.0 * 69.17 * 0.79


def load(st, name):
    return json.loads((raw_dir(st) / f"{name}.json").read_text())["rows"]


def ok(st, lat, lon):
    b = BOX[st]
    return b[0] < lat < b[1] and b[2] < lon < b[3]


def wells(st):
    """{(number, place): (lat, lon, group)} for the wells that count, and what was left out. Rows with the same number and
    the same place are one well. It's left out only when no row of it counts."""
    S = STATUS[st]
    tally, odd, types, by, noplace = collections.Counter(), collections.Counter(), collections.Counter(), {}, 0
    repeats = 0
    for i, r in enumerate(load(st, "wells")):
        a = {k.lower(): v for k, v in r["a"].items()}
        s = str(a.get(S["field"].lower()) or "").strip().upper()
        tally[s] += 1
        if s not in S or s in ("FIELD", "ID"):
            odd[s] += 1
            continue
        kind = S[s]
        if st == "MS" and str(a.get("typedesc") or "").upper().startswith("EX"):
            kind = None  # "Expired Location": likely never drilled
        if not kind:
            continue
        types[str(a.get("welltype") or a.get("typedesc") or "")] += 1
        g = r["g"]
        if not g or not ok(st, g[1], g[0]):
            noplace += 1
            continue
        k = (str(a.get(S["id"].lower()) or "").strip() or f"row {i}", round(g[1], 3), round(g[0], 3))
        repeats += k in by
        if k not in by or kind != "open":
            by[k] = (g[1], g[0], kind)
    return by, dict(status=tally, odd=odd, types=types, noplace=noplace, repeats=repeats)


# ---------- words
def fact(key, url, en, es, zips):
    k = ("one", "many", "note", "source")
    return {"key": key, "section": "nearby", "url": url, "en": dict(zip(k, en)), "es": dict(zip(k, es)), "zips": dict(sorted(zips.items()))}


def build(st, site):
    find, pulled, built = Finder(outlines(site)), raw_dir(st).name, dt.date.today().isoformat()
    src = lambda n, u: {"name": n, "url": u, "pulled": pulled}
    def save(name, obj):
        (site / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
        print(f"  {name}: {(site / name).stat().st_size:,} bytes")
    by, q = wells(st)
    print("well statuses in the file:", dict(q["status"].most_common()))
    print("kinds of the wells kept:", dict(q["types"].most_common(25)))
    print(f"no usable place: {q['noplace']}; rows that repeat a well: {q['repeats']}")
    if q["odd"]:
        sys.exit(f"statuses nobody has read the meaning of: {dict(q['odd'])}. Look them up before counting them or leaving them out.")
    # Mississippi's "looks plugged, no record" wells are shown apart, not among the wells that aren't plugged.
    main = {k: v for k, v in by.items() if v[2] != "norecord"}
    n, special, lost, lost2 = collections.Counter(), collections.Counter(), 0, 0
    for lat, lon, kind in by.values():
        z = find(lat, lon)
        if not z:
            lost += kind != "norecord"
            lost2 += kind == "norecord"
            continue
        n[z] += kind != "norecord"
        special[z] += kind != "open"
    note = {
        "AR": "Oil, gas, brine and related wells whose status isn't plugged, never drilled, expired or unknown. The state gives no date for the list.",
        "WV": "Wells the state lists as active, abandoned, shut in or kept for future use. Permits never used, wells under construction and wells the state can't find are left out.",
        "MS": "Oil, gas and related wells not marked plugged, from a layer named July 2025. Wells that look plugged but have no record are counted apart. Holes still being drilled, permits never used, and water and monitoring wells the list gives no plugging word for are left out.",
    }[st]
    if lost:
        note += f" {lost:,} wells are in no ZIP code area, so they only count around a spot on the map."
    S = src(*SOURCE[st])
    meta = lambda s, notes: {"sources": s, "built": built, "notes": notes}
    save("oil-gas.json", {"meta": meta([S], note), "rows": [{"zcta": z, "wells": c} for z, c in sorted(n.items()) if c]})
    o = sorted((round(a * 1e4), round(b * 1e4)) for a, b, _ in main.values())
    save("oil-gas-points.json", {"meta": meta([S], note + " Degrees x 10,000, sorted by latitude."), "lat": [a for a, _ in o], "lon": [b for _, b in o]})

    facts, groups, sources = [], [], [S]
    special = {z: c for z, c in special.items() if c}
    if st == "AR":
        facts.append(fact("orphan_wells", SOURCE["AR"][1],
            ("The state lists 1 orphaned well in this ZIP code area: an old oil or gas well with nobody left to plug it.",
             "The state lists {n} orphaned wells in this ZIP code area: old oil and gas wells with nobody left to plug them.",
             "Stay off old well sites. Old wells that aren't on the state's list won't show here.",
             "Worked out by Ground Truth from the Arkansas Oil and Gas Commission's well list."),
            ("El estado tiene en su lista 1 pozo huérfano en la zona de este código postal: un pozo viejo de petróleo o gas que ya no tiene quien lo selle.",
             "El estado tiene en su lista {n} pozos huérfanos en la zona de este código postal: pozos viejos de petróleo y gas que ya no tienen quien los selle.",
             "No se acerque a los sitios de pozos viejos. Los pozos viejos que no están en la lista del estado no aparecen aquí.",
             "Calculado por Ground Truth con la lista de pozos de la Arkansas Oil and Gas Commission."), special))
        farms = load(st, "farms")
        print("farm permits by status:", dict(collections.Counter((r["a"].get("pstatusdes"), r["a"].get("ptypedesc")) for r in farms)))
        pts = sorted({(round(r["g"][1], 3), round(r["g"][0], 3)) for r in farms if r["g"] and str(r["a"].get("pstatusdes") or "").strip().lower() == "active" and ok(st, r["g"][1], r["g"][0])})
        u = "https://agriculture.arkansas.gov/payments-licenses-permits/liquid-animal-waste-management-system/"
        sources.append(src("Arkansas DEQ permit sites, from the state GIS office", f"{ARGIS}/Environment/FeatureServer/1"))
        groups.append({"key": "liquid_waste_farms", "section": "nearby", "miles": 2, "card": "nitrate", "url": u,
            "en": {"title": "Farms with a state permit for liquid animal waste, within {mi} miles:", "title_zip": "Farms with a state permit for liquid animal waste, in this ZIP code area or within {mi} miles of its middle:", "item": "{miles} miles away",
                   "note": "These are hog, dairy, egg or cattle farms that hold liquid manure. A permit isn't a violation, and this isn't a test of your water. The list may miss newer farms, and it doesn't include dry poultry litter. If you have a well close by, test it for nitrate and germs.",
                   "source": "From the state's permit list. Spots are approximate."},
            "es": {"title": "Granjas con permiso del estado para desechos líquidos de animales, a {mi} millas o menos:", "title_zip": "Granjas con permiso del estado para desechos líquidos de animales, en la zona de este código postal o a {mi} millas o menos de su centro:", "item": "a {miles} millas",
                   "note": "Son granjas de cerdos, lecheras, de huevos o de ganado que guardan estiércol líquido. Un permiso no es una violación, y esto no es un análisis de su agua. Puede que falten granjas nuevas en la lista, y no incluye el estiércol seco de aves. Si tiene un pozo cerca, mande analizar el agua para buscar nitrato y gérmenes.",
                   "source": "De la lista de permisos del estado. Los lugares son aproximados."},
            "sites": [{"lat": a, "lon": b, "zips": [z for z in [find(a, b)] if z]} for a, b in pts]})
    if st == "MS":
        facts.append(fact("no_plug_record", SOURCE["MS"][1],
            ("1 old well in this ZIP code area looks plugged, but the state's list has no record of it.",
             "{n} old wells in this ZIP code area look plugged, but the state's list has no record of it.",
             "They aren't in the count of wells that aren't plugged. Stay off old well sites.",
             "Worked out by Ground Truth from the Mississippi State Oil and Gas Board's well list, July 2025."),
            ("1 pozo viejo en la zona de este código postal parece sellado, pero la lista del estado no tiene registro de eso.",
             "{n} pozos viejos en la zona de este código postal parecen sellados, pero la lista del estado no tiene registro de eso.",
             "No están en el conteo de pozos sin sellar. No se acerque a los sitios de pozos viejos.",
             "Calculado por Ground Truth con la lista de pozos de la Mississippi State Oil and Gas Board, de julio de 2025."), special))
    if st == "WV":
        def per_zip(rows, poly=False):
            c = collections.Counter()
            for r in rows:
                if r["g"]:
                    la, lo = middle(r["g"])[:2] if poly else (r["g"][1], r["g"][0])
                    z = find(la, lo) if ok(st, la, lo) else None
                    if z:
                        c[z] += 1
            return dict(c)
        aml, forf, orph, ref = (load(st, x) for x in ("aml", "forfeit", "orphans", "refuse"))
        print("old mine areas by status letter:", dict(collections.Counter(r["a"].get("status") for r in aml)), dict(collections.Counter(r["a"].get("amlis_status") for r in aml)))
        print("refuse sites:", dict(collections.Counter((str(r["a"].get("permit_typ") or "").lower(), str(r["a"].get("impoundment") or "").upper()) for r in ref)))
        A, R = "https://dep.wv.gov/dlr/aml/Pages/default.aspx", "https://dep.wv.gov/oil-and-gas/abandoned-well-plugging/report-a-well/Pages/default.aspx"
        sources += [src("West Virginia DEP coal layers, from the state health department's source water map", OEHS), src("USGS documented orphaned oil and gas wells", "https://doi.org/10.5066/P13FHBYG")]
        facts += [
            fact("old_mine_areas", A,
                ("The state lists 1 old coal mine problem area centered in this ZIP code area.",
                 "The state lists {n} old coal mine problem areas centered in this ZIP code area.",
                 "These are places mined before August 1977 and left with problems like open mine holes, unstable ground or bad water. The list doesn't say which ones are finished. Stay out of old mines. If your home's water was hurt by old mining, the state takes applications for water lines. For danger, call 911. To report a problem, call 1-304-926-0499.",
                 "Worked out by Ground Truth from the West Virginia Department of Environmental Protection's list."),
                ("El estado tiene en su lista 1 zona con problemas de minas de carbón viejas, con su centro en la zona de este código postal.",
                 "El estado tiene en su lista {n} zonas con problemas de minas de carbón viejas, con su centro en la zona de este código postal.",
                 "Son lugares minados antes de agosto de 1977 que quedaron con problemas, como entradas de mina abiertas, tierra inestable o agua mala. La lista no dice cuáles ya están terminados. No entre en minas viejas. Si la minería vieja dañó el agua de su casa, el estado recibe solicitudes para tuberías de agua. Si hay peligro, llame al 911. Para reportar un problema, llame al 1-304-926-0499.",
                 "Calculado por Ground Truth con la lista del Departamento de Protección Ambiental de Virginia Occidental."), per_zip(aml, True)),
            fact("coal_forfeit", A,
                ("At 1 coal site in this ZIP code area, the company didn't finish the cleanup and the state took it over. The list goes back to 1977.",
                 "At {n} coal sites in this ZIP code area, the company didn't finish the cleanup and the state took it over. The list goes back to 1977.",
                 "Many may be finished by now. The list uses codes the state doesn't explain, so we can't tell you which. About 3 in 10 sites on the list have no location, so they aren't counted here.",
                 "Worked out by Ground Truth from the state's list of forfeited coal bonds."),
                ("En 1 sitio de carbón de la zona de este código postal, la compañía no terminó la limpieza y el estado se hizo cargo. La lista empieza en 1977.",
                 "En {n} sitios de carbón de la zona de este código postal, la compañía no terminó la limpieza y el estado se hizo cargo. La lista empieza en 1977.",
                 "Puede que muchos ya estén terminados. La lista usa códigos que el estado no explica, así que no podemos decirle cuáles. Cerca de 3 de cada 10 sitios de la lista no tienen ubicación, así que no se cuentan aquí.",
                 "Calculado por Ground Truth con la lista del estado de fianzas de carbón perdidas."), per_zip(forf)),
            fact("orphan_wells", R,
                ("1 orphan well is on record in this ZIP code area: an old oil or gas well with nobody left to plug it.",
                 "{n} orphan wells are on record in this ZIP code area: old oil and gas wells with nobody left to plug them.",
                 "Stay off old well sites. Very old wells may not be on any list. If you find one, report it to the state at 1-304-926-0499. For danger, call 911.",
                 "Worked out by Ground Truth from the U.S. Geological Survey's list of documented orphan wells."),
                ("Hay registro de 1 pozo huérfano en la zona de este código postal: un pozo viejo de petróleo o gas que ya no tiene quien lo selle.",
                 "Hay registro de {n} pozos huérfanos en la zona de este código postal: pozos viejos de petróleo y gas que ya no tienen quien los selle.",
                 "No se acerque a los sitios de pozos viejos. Puede que los pozos muy viejos no estén en ninguna lista. Si encuentra uno, avise al estado al 1-304-926-0499. Si hay peligro, llame al 911.",
                 "Calculado por Ground Truth con la lista de pozos huérfanos documentados del Servicio Geológico de EE. UU. (USGS)."), per_zip(orph))]
        W = "https://dep.wv.gov/WWE/watershed/IR/Pages/303d_305b.aspx"
        if (raw_dir(st) / "streams.json").exists():
            touch = {"all": collections.Counter(), "iron": collections.Counter(), "germs": collections.Counter()}
            for r in load(st, "streams"):
                zs = {find(y, x) for x, y in r["g"]} - {None}
                for z in zs:
                    touch["all"][z] += 1
                    touch["iron"][z] += r["iron"]
                    touch["germs"][z] += r["germs"]
            sources.append(src("West Virginia DEP 2024 Integrated Report, impaired streams", W))
            by_en, by_es = "Worked out by Ground Truth from the state's 2024 stream report.", "Calculado por Ground Truth con el informe de arroyos del estado de 2024."
            facts += [
                fact("streams_impaired", W,
                    ("1 stream section in this ZIP code area is on the state's 2024 list of impaired waters.", "{n} stream sections in this ZIP code area are on the state's 2024 list of impaired waters.",
                     "Impaired means the stream falls short for a use the state set for it, like fishing, swimming or fish life. This isn't about your tap. The state cuts one stream into several sections, and streams that aren't on the list may never have been tested. Reasons include iron, bacteria, acid, other metals, and too little life in the stream.", by_en),
                    ("1 tramo de arroyo o río en la zona de este código postal está en la lista del estado de 2024 de aguas deterioradas.", "{n} tramos de arroyos o ríos en la zona de este código postal están en la lista del estado de 2024 de aguas deterioradas.",
                     "Deteriorada quiere decir que el arroyo no cumple con lo que pide el estado para un uso, como pescar, nadar o la vida de los peces. No se trata del agua de su llave. El estado divide un arroyo en varios tramos, y puede que los arroyos que no están en la lista nunca se hayan analizado. Entre las razones están el hierro, las bacterias, el ácido, otros metales y muy poca vida en el arroyo.", by_es), {z: c for z, c in touch["all"].items() if c}),
                fact("streams_iron", W,
                    ("1 stream section here is on that list for iron.", "{n} stream sections here are on that list for iron.", "Iron can turn a stream orange. It often comes from old mines, and it also comes from soil that washes in.", by_en),
                    ("1 tramo de arroyo de aquí está en esa lista por el hierro.", "{n} tramos de arroyo de aquí están en esa lista por el hierro.", "El hierro puede poner anaranjado un arroyo. A menudo viene de minas viejas, y también de la tierra que arrastra la lluvia.", by_es), {z: c for z, c in touch["iron"].items() if c}),
                fact("streams_germs", W,
                    ("1 stream section here is on that list for bacteria from sewage or animal waste.", "{n} stream sections here are on that list for bacteria from sewage or animal waste.", "Don't swallow stream water, keep it out of cuts, and wash your hands after you touch it.", by_en),
                    ("1 tramo de arroyo de aquí está en esa lista por bacterias de aguas negras o desechos de animales.", "{n} tramos de arroyo de aquí están en esa lista por bacterias de aguas negras o desechos de animales.", "No trague agua del arroyo, no deje que toque heridas y lávese las manos después de tocarla.", by_es), {z: c for z, c in touch["germs"].items() if c})]
        else:
            print("no streams.json: run the streams step first to add them")
        gone, sites = {"eliminated", "reclaimed", "not started", "freshwater"}, []
        for r in ref:
            if r["g"] and str(r["a"].get("impoundment") or "").strip().upper() == "Y" and str(r["a"].get("permit_typ") or "").strip().lower() not in gone:
                la, lo, sq = middle(r["g"])
                if ok(st, la, lo):
                    sites.append({"lat": round(la, 4), "lon": round(lo, 4), "r": round((sq / 3.14159) ** 0.5, 2),
                                  "zips": sorted({z for z in [find(la, lo)] + [find(q[1], q[0]) for ring in r["g"] for q in ring] if z})})
        groups.append({"key": "coal_refuse", "section": "nearby", "miles": 2, "card": "coal-mining-and-water", "url": "https://dep.wv.gov/dmr/Pages/default.aspx",
            "en": {"title": "Coal waste ponds on the state's map, within {mi} miles:", "title_zip": "Coal waste ponds on the state's map, in this ZIP code area or within {mi} miles of its middle:", "item": "{miles} miles away",
                   "note": "These hold rock, mud or slurry left after coal is washed, behind a dam. The state drew them from pictures, and the map is from October 2025. Being near one doesn't tell you about your water, or whether the dam is sound. Ask your county emergency office if your home is in a dam's flood path.",
                   "source": "From the state's coal refuse map."},
            "es": {"title": "Estanques de desechos de carbón en el mapa del estado, a {mi} millas o menos:", "title_zip": "Estanques de desechos de carbón en el mapa del estado, en la zona de este código postal o a {mi} millas o menos de su centro:", "item": "a {miles} millas",
                   "note": "Guardan roca, lodo o líquido que queda después de lavar el carbón, detrás de una presa. El estado los dibujó a partir de fotos, y el mapa es de octubre de 2025. Estar cerca de uno no dice nada de su agua, ni si la presa está en buen estado. Pregunte en la oficina de emergencias de su condado si su casa está en el camino del agua si falla una presa.",
                   "source": "Del mapa del estado de desechos de carbón."},
            "sites": sites})
    save("local-facts.json", {"meta": meta(sources, "Counts per ZIP code area, worked out by Ground Truth."), "facts": facts})
    if groups:
        save("local-sites.json", {"meta": meta(sources, "Places on the state's own maps. No owner or company is named."), "groups": groups})
    print(f"{len(main):,} wells not plugged, {sum(1 for v in by.values() if v[2] != 'open'):,} on the second line; in no ZIP code area: {lost:,} and {lost2:,}")
    for f in facts:
        print(f"  {f['key']}: {sum(f['zips'].values()):,} in {len(f['zips']):,} ZIP code areas, most {max(f['zips'].values(), default=0):,}")
    for g in groups:
        print(f"  {g['key']}: {len(g['sites']):,} places")


# ---------- check: other code, and the state's own server
def turns(ring, x, y):
    """Winding number, not the ray test used above."""
    w = 0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        side = (x2 - x1) * (y - y1) - (x - x1) * (y2 - y1)
        if y1 <= y < y2 and side > 0:
            w += 1
        elif y2 <= y < y1 and side < 0:
            w -= 1
    return w != 0


def check(st, site):
    bad, S = [], STATUS[st]
    read = lambda f: json.loads((site / f).read_text())
    url = LAYERS[st]["wells"]["url"]
    words = sorted(k for k, v in S.items() if v in ("open", "orphan", "norecord") and k not in ("field", "id"))
    listed = ",".join(f"'{w}'" for w in words)
    # Mississippi's server takes only plain questions, so its words are asked for as they are written there.
    in_words = f"{S['field']} IN ({listed}) AND typedesc NOT LIKE 'EX%'" if st == "MS" else f"UPPER({S['field']}) IN ({listed})"
    # 1. the server's own count of those statuses against the rows we saved, read here without the code above
    server = ask(url, where=in_words, returnCountOnly="true")["count"]
    mine, places = 0, {}
    for i, r in enumerate(json.loads((raw_dir(st) / "wells.json").read_text())["rows"]):
        a = {k.lower(): str(v or "").strip() for k, v in r["a"].items()}
        if a[S["field"].lower()].upper() in words and not (st == "MS" and a.get("typedesc", "").upper().startswith("EX")):
            mine += 1
            if r["g"] and ok(st, r["g"][1], r["g"][0]):
                places.setdefault((a[S["id"].lower()] or f"row {i}", round(r["g"][1], 3), round(r["g"][0], 3)), []).append((r["g"][0], r["g"][1], S[a[S["field"].lower()].upper()]))
    print(f"wells with those statuses: the server counts {server:,}, the download has {mine:,}")
    if abs(server - mine) > max(50, 0.02 * mine):
        bad.append("the server and the download don't agree")
    final = [next((p for p in reversed(v) if p[2] != "open"), v[0]) for v in places.values()]
    if not (site / "oil-gas-points.json").exists():
        sys.exit("FAIL\nnothing built here yet: run build first")
    p = read("oil-gas-points.json")
    if len(p["lat"]) != sum(x[2] != "norecord" for x in final) or p["lat"] != sorted(p["lat"]):
        bad.append(f"points: {len(p['lat'])} in the file, {sum(x[2] != 'norecord' for x in final)} counted again")
    # 2. ZIP code areas counted by the winding number
    z, og = outlines(site), {r["zcta"]: r["wells"] for r in read("oil-gas.json")["rows"]}
    facts = {f["key"]: f["zips"] for f in read("local-facts.json")["facts"]}
    second = facts.get("no_plug_record" if st == "MS" else "orphan_wells", {}) if st != "WV" else {}
    order = sorted(og, key=og.get)
    test = sorted(set(order[:: max(1, len(og) // 25)] + order[-5:] + random.Random(5).sample(sorted(z), min(15, len(z)))))
    def inside(code, x, y):
        return any(turns(q[0], x, y) and not any(turns(h, x, y) for h in q[1:]) for q in z[code])
    for code in test:
        a = sum(1 for x, y, k in final if k != "norecord" and inside(code, x, y))
        b = sum(1 for x, y, k in final if k != "open" and inside(code, x, y))
        if abs(a - og.get(code, 0)) > 1 or (st != "WV" and abs(b - second.get(code, 0)) > 1):
            bad.append(f"{code}: the files say {og.get(code, 0)} and {second.get(code, 0)}, counted {a} and {b}")
    print("ZIP code areas counted again:", ", ".join(f"{c} {og.get(c, 0)}" for c in test))
    if st == "WV":
        for name, key in (("orphans", "orphan_wells"), ("forfeit", "coal_forfeit")):
            rows = [r["g"] for r in json.loads((raw_dir(st) / f"{name}.json").read_text())["rows"] if r["g"]]
            for code in sorted(facts[key], key=facts[key].get)[-4:]:
                c = sum(inside(code, *g) for g in rows)
                if abs(c - facts[key][code]) > 1:
                    bad.append(f"{key} {code}: {facts[key][code]} in the file, {c} counted")
        for name, key in (("aml", "old_mine_areas"),):
            total = len(json.loads((raw_dir(st) / f"{name}.json").read_text())["rows"])
            if sum(facts[key].values()) < 0.95 * total:
                bad.append(f"{key}: only {sum(facts[key].values())} of {total} are in a ZIP code area")
    if st == "WV" and "streams_impaired" in facts:
        rows = json.loads((raw_dir(st) / "streams.json").read_text())["rows"]
        top = sorted(facts["streams_impaired"], key=facts["streams_impaired"].get)
        for code in top[-3:] + top[:: max(1, len(top) // 8)]:
            xs = [q[0] for p1 in z[code] for q in p1[0]]; ys = [q[1] for p1 in z[code] for q in p1[0]]
            near = [r for r in rows if any(min(xs) <= x <= max(xs) and min(ys) <= y <= max(ys) and inside(code, x, y) for x, y in r["g"])]
            got = (len(near), sum(r["iron"] for r in near), sum(r["germs"] for r in near))
            said = tuple(facts[k].get(code, 0) for k in ("streams_impaired", "streams_iron", "streams_germs"))
            if any(abs(a - b) > 1 for a, b in zip(got, said)):
                bad.append(f"streams {code}: the file says {said}, counted {got}")
        if any(facts["streams_iron"].get(c, 0) > n or facts["streams_germs"].get(c, 0) > n for c, n in facts["streams_impaired"].items()):
            bad.append("streams: more for one cause than in all")
    # Forests and water can lie outside every ZIP code area, so wells there are counted again too, and only a big share is a mistake.
    boxes = {}
    for code, polys in z.items():
        q = [c for one in polys for c in one[0]]
        boxes[code] = (min(c[0] for c in q), min(c[1] for c in q), max(c[0] for c in q), max(c[1] for c in q))
    cells = collections.defaultdict(list)
    for code, (x1, y1, x2, y2) in boxes.items():
        for i in range(int(x1 * 5) - 1, int(x2 * 5) + 2):
            for j in range(int(y1 * 5) - 1, int(y2 * 5) + 2):
                cells[i, j].append(code)
    outside = sum(1 for x, y, k in final if k != "norecord" and not any(boxes[c][0] <= x <= boxes[c][2] and boxes[c][1] <= y <= boxes[c][3] and inside(c, x, y) for c in cells.get((int(x * 5), int(y * 5)), ())))
    said = len(p["lat"]) - sum(og.values())
    print(f"wells in no ZIP code area: {said:,} by the files, {outside:,} counted again")
    if abs(said - outside) > max(3, 0.002 * len(p["lat"])) or said > 0.1 * len(p["lat"]):
        bad.append(f"{said:,} of {len(p['lat']):,} wells are in no ZIP code area, {outside:,} counted again")
    # 3. nothing private, and both languages whole
    files = ["oil-gas.json", "oil-gas-points.json", "local-facts.json"] + (["local-sites.json"] if (site / "local-sites.json").exists() and st != "MS" else [])
    for f in read("local-facts.json")["facts"]:
        if set(f["en"]) != set(f["es"]) or not f["zips"] or any(v < 1 for v in f["zips"].values()):
            bad.append(f"{f['key']}: words missing in one language, or an empty count")
    if "local-sites.json" in files:
        for g in read("local-sites.json")["groups"]:
            if any(set(s) - {"lat", "lon", "r", "zips"} for s in g["sites"]) or not g["sites"]:
                bad.append(f"{g['key']}: no places, or a field that shouldn't be there")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in LAYERS or sys.argv[2] not in ("fetch", "build", "check", "streams") or (sys.argv[2] == "streams" and sys.argv[1] != "WV"):
        sys.exit("use: local.py AR|WV|MS fetch|build|check, or local.py WV streams")
    st, what = sys.argv[1:]
    site = Path(os.environ.get("GT_SITE") or HERE / "site-data" / st / "site")
    fetch(st) if what == "fetch" else streams() if what == "streams" else (build if what == "build" else check)(st, site)
