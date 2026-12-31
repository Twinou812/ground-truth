"""What ky.py needs beyond Alaska's and Arizona's tools (akaz_tools.py, the copy of JOB91f, which keeps all of a ZIP code area whose outline touches itself, and its holes): shapes from map servers, shares of a ZIP code area.
Kentucky's own copy of pipeline-coast/more.py of December 26, 2026, so a change there can't change Kentucky. Different here: from_rings, only, frame and zones."""
import json, sys
from akaz_tools import *  # noqa: F401,F403
import akaz_tools as t


def shapes(url, fields, oid, where="1=1", page=1000, coarse=0.0005, order=True):
    """Every row of a layer with its outline in degrees, in pages: [(attributes, shape)]. The server's count has to match, as in layer().
    coarse: how far, in degrees, the server may move a line to make it simpler (0.0005 is about 50 meters)."""
    import shapely
    want = t.ask(url, where=where, returnCountOnly="true")["count"]
    rows, blank = [], 0
    while len(rows) < want:
        q = {"orderByFields": oid} if order else {}
        got = t.ask(url, where=where, outFields=",".join([oid, *fields]), resultOffset=len(rows), resultRecordCount=page, returnGeometry="true", outSR=4326,
                    geometryPrecision=5, **({"maxAllowableOffset": coarse} if coarse else {}), **q)["features"]
        if not got:
            break
        for f in got:
            g = f.get("geometry") or {}
            s = from_rings(g["rings"]) if g.get("rings") else shapely.Point(g["x"], g["y"]) if isinstance(g.get("x"), (int, float)) else None
            blank += s is None or s.is_empty
            rows.append((f["attributes"], s))
    ids = [a[oid] for a, _ in rows]
    if len(rows) != want or len(set(ids)) != want:
        sys.exit(f"{url}: the server counts {want}, sent {len(rows)}, {len(set(ids))} of them different")
    if blank:
        print(f"  {url.split('/services/')[-1]}: {blank} of {want} rows have no shape left")
    return rows


def only(g, kind):
    """Just the areas ("Polygon") or just the lines ("LineString") of a shape. Mending a shape can leave stray lines and points in it, and geopandas
    won't cut a table that mixes kinds."""
    import shapely
    if g is None or g.is_empty:
        return None
    if g.geom_type in (kind, "Multi" + kind):
        return g
    bits = [p for p in shapely.get_parts(shapely.get_parts(g)) if p.geom_type == kind and not p.is_empty]
    return shapely.union_all(bits) if bits else None


def from_rings(rings):
    """A map server's rings (outer ones, holes, islands in holes) as one shape: a point counts when an odd number of rings go around it.
    Each ring is mended by itself first, by the same rule. shapely.build_area can't be used here: it stops on some rings that touch themselves or each other, and
    gives a wrong area for others without a word (a hole along the edge came back filled in)."""
    import collections, math, shapely
    parts, seen = [], set()
    for r in rings:
        pts = [(float(p[0]), float(p[1])) for p in r if all(isinstance(v, (int, float)) and math.isfinite(v) for v in p[:2])]
        # Its sides, each with its direction. A ring sent twice counts once, wherever the copy starts. The same ring the other way around is a hole, or
        # an island that fills one: that counts by itself.
        sides = collections.Counter((a, b) for a, b in zip(pts, [*pts[1:], *pts[:1]]) if a != b)
        if len(set(pts)) < 3 or (key := frozenset(sides.items())) in seen:      # a line, a dot, or a ring sent twice
            continue
        seen.add(key)
        one = shapely.Polygon(pts)
        if not one.is_valid:        # it touches or crosses itself: cut it where it does, and keep the pieces that an odd number of its turns go around
            faces = shapely.get_parts(shapely.polygonize([shapely.unary_union(shapely.LineString([*pts, pts[0]]))]))
            faces = [f for f in faces if t.inside([[pts]], *reversed(f.representative_point().coords[0]))]
            one = shapely.union_all(faces) if faces else None
        if p := only(one, "Polygon"):
            parts.append(p)
    while len(parts) > 1:       # two at a time, so a shape with a thousand rings doesn't take a thousand long steps
        parts = [only(shapely.symmetric_difference(*parts[i:i + 2]), "Polygon") or shapely.Polygon() if i + 1 < len(parts) else parts[i] for i in range(0, len(parts), 2)]
    return parts[0] if parts and not parts[0].is_empty else None


def as_wkt(rows):
    """Shapes as text, so they can be saved: [{..attributes, "g": wkt}]"""
    import shapely
    return [{**a, "g": shapely.to_wkt(s, rounding_precision=5) if s is not None and not s.is_empty else None} for a, s in rows]


def whole(s):
    """A saved area as it was. Saving rounds to a meter, and then a hole can come to share a side with the edge around it: make_valid() alone would fill the hole.
    So an area that isn't valid any more is put together from its rings again. (JOB91f found this in California.)"""
    import shapely
    if s is None or s.geom_type not in ("Polygon", "MultiPolygon") or shapely.is_valid(s):
        return s
    return from_rings([list(g.coords) for p in shapely.get_parts(s).tolist() for g in (p.exterior, *p.interiors)]) or shapely.Polygon()


def frame(state, rows, keep=(), kind="Polygon"):
    """Saved rows as a table of shapes in the state's own projection, all of one kind: areas, or lines."""
    import geopandas as gpd, shapely
    rows = [r for r in rows if r["g"]]
    g = gpd.GeoDataFrame({k: [r[k] for r in rows] for k in keep} | {"id": range(len(rows))}, geometry=[whole(x) for x in shapely.from_wkt([r["g"] for r in rows])], crs=4326).to_crs(state.epsg)
    g["geometry"] = [only(s, kind) for s in g.make_valid()]
    lost = int(g.geometry.isna().sum())
    if lost > 0.01 * len(g):
        sys.exit(f"{lost} of {len(g)} shapes have nothing left after mending")
    return g[g.geometry.notna()].reset_index(drop=True)


def zones(state):
    z = t.outlines(state).to_crs(state.epsg)
    z["geometry"] = [only(s, "Polygon") for s in z.make_valid()]
    return z[z.geometry.notna()].reset_index(drop=True)


def share(state, g):
    """{zip: how much of its area, 0 to 1, lies in any of the shapes}. Shapes that overlap count once."""
    import shapely
    z = zones(state)
    tree = shapely.STRtree(g.geometry.values)
    out = {}
    for code, a in zip(z.zcta, z.geometry):
        hits = tree.query(a, predicate="intersects")
        if len(hits):
            part = shapely.union_all([p for p in shapely.intersection(g.geometry.values[hits], a) if p.area > 0])
            if part.area > 0:
                out[code] = float(min(1.0, part.area / a.area))
    return out


def by_zip(state, pts, reach=0.5):
    """{zip: [ids]} for points (id, lat, lon): the ZIP code area each is in, or the closest within reach miles."""
    out = {}
    for i, z in t.zip_of(state, pts, reach).items():
        out.setdefault(z, []).append(i)
    return out


def usable(state):
    """A test for points: inside the box around the state's ZIP code areas, with room for half a degree."""
    zs = state.load("zcta.json")["rows"]
    a, b, c, d = min(z["lat"] for z in zs) - 1, max(z["lat"] for z in zs) + 1, min(z["lon"] for z in zs) - 1, max(z["lon"] for z in zs) + 1
    def ok(lat, lon):
        try:
            return a < float(lat) < b and c < float(lon) < d
        except (TypeError, ValueError):
            return False
    return ok


def towns_near(state):
    """A function that gives the closest town's name to a point."""
    rows = [r for r in state.load("towns.json")["rows"]]
    return lambda lat, lon: min(rows, key=lambda r: t.miles(lat, lon, r["lat"], r["lon"]))["name"]


def one(line_en, line_es, note_en, note_es, src_en, src_es):
    return (line_en, note_en, src_en), (line_es, note_es, src_es)


def write(state, facts, groups, sources, notes, extra=None):
    today = t.dt.date.today().isoformat()
    meta = {"sources": sources, "built": today, "notes": notes}
    facts = [f for f in facts if f and f["zips"]]
    state.save("local-facts.json", {"meta": meta, "facts": facts})
    if groups:
        state.save("local-sites.json", {"meta": meta, "groups": groups})
    for name, obj in (extra or {}).items():
        state.save(name, {"meta": meta, **obj})
    return facts


# local-sites.json and the oil and gas files have more fields than Alaska's and Arizona's.
t.FIELDS["local-sites.json"] += " title_zip card r zips"
t.FIELDS["oil-gas-points.json"] = "meta sources name url pulled built notes lat lon"
t.FIELDS["oil-gas.json"] = "meta sources name url pulled built notes rows zcta wells"


def tell(facts, n=1):
    """Every kind of line, filled in, in both languages, so a person can read them."""
    for f in facts:
        z = sorted(f["zips"], key=lambda c: -f["zips"][c])
        k = [z[0], z[len(z) // 2]][:1 + (len(z) > 2)] if n > 1 else [z[len(z) // 2]]
        for c in k:
            v = f["zips"][c]
            for l in ("en", "es"):
                w = f[l]
                line = w["zero"] if v == 0 else w["one"] if v == 1 else w["many"]
                print(f"  {f['key']} {c}: {line.replace('{n}', f'{v:,}')} {w.get('note', '')} [{w['source']}]")


def only_our_phones(state, bad, ours):
    """plain_checks() stops on any phone number, since one could be a person's. Here an agency's own help line may be in a note: this drops that
    general stop and puts a stricter one in its place, which names every number that isn't one of ours."""
    import re
    bad = [b for b in bad if not b.startswith("a phone number is in ")]
    for p in sorted(state.out.glob("*.json")):
        text = p.read_text(encoding="utf-8")
        if other := set(re.findall(r"(?<!\d)(?:\(\d{3}\) ?|\d{3}[-. ])\d{3}[-. ]\d{4}(?!\d)", text)) - set(ours):
            bad.append(f"{p.name}: phone numbers that aren't ours: {sorted(other)[:5]}")
    return bad


def about(url):
    """A layer's own word for its row number, and its field names, so a question uses the server's upper and lower case."""
    j = json.loads(t.get(url + "?f=json"))
    if "error" in j or not j.get("fields"):
        sys.exit(f"{url}: no list of fields came back ({str(j)[:200]})")
    names = {f["name"].lower(): f["name"] for f in j["fields"]}
    oid = j.get("objectIdField") or next((f["name"] for f in j["fields"] if f["type"] == "esriFieldTypeOID"), None)
    return oid, names


def rows_of(url, fields, where="1=1", page=1000, geometry=None, coarse=None, order=True):
    """layer() or, with coarse, shapes(), by the field names we know in any case. A field the layer doesn't have stops the run. The rows carry our names."""
    oid, names = about(url)
    if gone := [f for f in fields if f.lower() not in names]:
        sys.exit(f"{url}: no field called {gone}. It has: {sorted(names.values())}")
    real = {f: names[f.lower()] for f in fields}
    ours = lambda a: {f: a[r] for f, r in real.items()}
    if coarse is not None:
        return [(ours(a), s) for a, s in shapes(url, list(real.values()), oid, where, page, coarse, order)]
    out = []
    for r in t.layer(url, list(real.values()), oid, where, page, geometry):
        g = r.get("geometry") or {}
        out.append({**ours(r["attributes"]), **({"lat": g.get("y"), "lon": g.get("x")} if geometry is not None else {})})
    return out


def different(url, field, where="1=1"):
    """How many different values the server itself counts in one field."""
    _, names = about(url)
    return t.ask(url, where=where, outFields=names[field.lower()], returnDistinctValues="true", returnGeometry="false", returnCountOnly="true")["count"]


def rows_by(url, order, fields, where="1=1", page=1000, geometry=5):
    """Like rows_of(), for a layer whose own row number is no such thing. Two of Kentucky's are like that. The cleanup list calls the facility's number its row
    number, and one facility can have fifteen rows. The well list makes its row numbers up again for each question, so pages sorted by them can skip a well and
    send another twice. order: the state's own numbers, the main one first. Rows are sorted by those, and the server's count of the main one has to match."""
    _, names = about(url)
    every = [*order, *(f for f in fields if f not in order)]
    if gone := [f for f in every if f.lower() not in names]:
        sys.exit(f"{url}: no field called {gone}. It has: {sorted(names.values())}")
    want, kinds, rows = t.ask(url, where=where, returnCountOnly="true")["count"], different(url, order[0], where), []
    while len(rows) < want:
        got = t.ask(url, where=where, outFields=",".join(names[f.lower()] for f in every), orderByFields=",".join(names[f.lower()] for f in order), resultOffset=len(rows),
                    resultRecordCount=page, returnGeometry="true", outSR=4326, geometryPrecision=geometry)["features"]
        if not got:
            break
        for r in got:
            g = r.get("geometry") or {}
            rows.append({**{f: r["attributes"][names[f.lower()]] for f in every}, "lat": g.get("y"), "lon": g.get("x")})
    have = len({r[order[0]] for r in rows})
    if len(rows) != want or have != kinds:
        sys.exit(f"{url}: the server counts {want} rows with {kinds} different {order[0]}, sent {len(rows)} with {have}")
    print(f"  {url.split('/services/')[-1]}: {want:,} rows, {kinds:,} different {order[0]}")
    return rows


def column(header, *patterns):
    """The column of a file whose name fits the first pattern that fits any, by letters and numbers only."""
    import re
    bare = {h: re.sub("[^a-z0-9]", "", h.lower()) for h in header}
    for p in patterns:
        if hit := [h for h, b in bare.items() if re.fullmatch(p, b)]:
            return hit[0]
    return None


def by_part(state, rows, keep):
    """Shapes with a class: {class: {zip: share}}. keep: which attribute says the class."""
    g = frame(state, rows, (keep,))
    return {k: share(state, g[g[keep] == k]) for k in sorted(set(g[keep]))}
