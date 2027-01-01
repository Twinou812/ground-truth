"""What or.py and ca.py need beyond Alaska's and Arizona's tools (akaz_tools.py, a copy with outlines() mended: it keeps all of a ZIP code area whose outline touches itself, and its holes): shapes from map servers, shares of a ZIP code area."""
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


def areas(s):
    """Only the areas of a shape: an overlay can leave a line where two shapes touch, and some versions of the map library refuse such a mix."""
    import shapely
    if s is None or s.is_empty or s.geom_type in ("Polygon", "MultiPolygon"):
        return s
    flat = [p for p in shapely.get_parts(shapely.get_parts(s)).tolist() if p.geom_type == "Polygon" and p.area > 0]
    return areas(shapely.union_all(flat)) if flat else shapely.Polygon()


def from_rings(rings):
    """A map server's rings (outer ones, holes, islands in holes) as one shape: a point counts when an odd number of rings go around it.
    Rings may touch, cross themselves or each other, or be flat. The same ring sent twice counts once, also when
    the copy starts at another corner. Nothing left: None."""
    import shapely
    left, seen = [], set()
    for r in rings:
        pts = [(p[0], p[1]) for p in r if all(isinstance(v, (int, float)) and v == v for v in p[:2])]
        if len(set(pts)) < 3:
            continue
        once = pts[:-1] if pts[0] == pts[-1] else pts
        i = once.index(min(once))
        if (k := tuple(once[i:] + once[:i])) in seen:
            continue
        seen.add(k)
        a = shapely.Polygon(pts)
        if not shapely.is_valid(a):
            a = areas(odd([[*once, once[0]]]))
        if not a.is_empty:
            left.append(a)
    while len(left) > 1:       # in pairs, so that a shape with a thousand holes doesn't take long
        left = [_either(*left[i:i + 2]) if i + 1 < len(left) else left[i] for i in range(0, len(left), 2)]
    return left[0] if left and not left[0].is_empty else None


def _either(a, b):
    import shapely
    try:
        return areas(a.symmetric_difference(b))
    except shapely.errors.GEOSException:       # a hundred-millionth of a degree is a millimeter
        return areas(shapely.symmetric_difference(a, b, grid_size=1e-8))


def as_wkt(rows):
    """Shapes as text, so they can be saved: [{..attributes, "g": wkt}]"""
    import shapely
    return [{**a, "g": shapely.to_wkt(s, rounding_precision=5) if s is not None and not s.is_empty else None} for a, s in rows]


def whole(s):
    """A saved shape as it was. Saving rounds to a meter, and then a hole can come to share a side with the edge around it: make_valid() alone would fill
    the hole. So a shape that isn't valid any more is put together from its rings again."""
    import shapely
    if s.geom_type not in ("Polygon", "MultiPolygon") or shapely.is_valid(s):
        return s
    return from_rings([list(g.coords) for p in shapely.get_parts(s).tolist() for g in (p.exterior, *p.interiors)]) or shapely.Polygon()


def frame(state, rows, keep=()):
    """Saved rows as a table of shapes in the state's own projection."""
    import geopandas as gpd, shapely
    rows = [r for r in rows if r["g"]]
    g = gpd.GeoDataFrame({k: [r[k] for r in rows] for k in keep} | {"id": range(len(rows))}, geometry=[whole(x) for x in shapely.from_wkt([r["g"] for r in rows])], crs=4326).to_crs(state.epsg)
    g["geometry"] = [areas(x) if x.geom_type not in ("Point", "MultiPoint", "LineString", "MultiLineString") else x for x in g.make_valid()]
    return g[~g.is_empty].reset_index(drop=True)


def zones(state):
    z = t.outlines(state).to_crs(state.epsg)
    z["geometry"] = [areas(x) for x in z.make_valid()]
    return z


def share(state, g):
    """{zip: how much of its area, 0 to 1, lies in any of the shapes}. Shapes that overlap count once."""
    import shapely
    z = zones(state)
    tree = shapely.STRtree(g.geometry.values)
    out = {}
    for code, a in zip(z.zcta, z.geometry):
        hits = tree.query(a, predicate="intersects")
        if len(hits):
            part = shapely.union_all([areas(p) for p in shapely.intersection(g.geometry.values[hits], a) if p.area > 0])
            if part.area > 0:
                out[code] = float(min(1.0, part.area / a.area))
    return out


def by_zip(state, pts, reach=0.5):
    """{zip: [ids]} for points (id, lat, lon): the ZIP code area each is in, or the closest within reach miles."""
    out = {}
    for i, z in t.zip_of(state, pts, reach).items():
        out.setdefault(z, []).append(i)
    return out


def recount(state, pts, reach=0.5):
    """For check(): the rule of by_zip() worked out another way, without a map library: a point belongs to the ZIP code area it is in, or to the closest one
    within reach miles. Gives {zip: (sure, possible)}: how many points must be counted there, and how many may be. The two differ only by points so close to a
    line that the two ways can disagree: 0.03 miles (50 meters), and a little more where an outline has long straight sides, because a straight side in
    degrees bends a little in the state's own projection."""
    import numpy as np
    A = np.array([(float(a), float(b)) for a, b in pts], dtype=float).reshape(-1, 2)
    if not len(A):
        return {}
    order = np.argsort(A[:, 0])
    A = A[order]
    who, dist, tol, zips = [], [], [], []
    for z, polys in t.rings(state).items():
        parts_ = [[np.array(r if r[0] == r[-1] else [*r, r[0]], dtype=float) for r in p if len(r) > 2] for p in polys]
        parts_ = [p for p in parts_ if p]
        rings_ = [r for p in parts_ for r in p]
        if not rings_:
            continue
        first = np.cumsum([0, *(sum(len(r) - 1 for r in p) for p in parts_[:-1])])       # where each part's sides start
        x0, y0, x1, y1 = (min(r[:, 0].min() for r in rings_), min(r[:, 1].min() for r in rings_), max(r[:, 0].max() for r in rings_), max(r[:, 1].max() for r in rings_))
        ky = 69.0
        kx = 69.172 * np.cos(np.radians((y0 + y1) / 2))
        near = reach + 0.2
        lo, hi = np.searchsorted(A[:, 0], (y0 - near / ky, y1 + near / ky))
        at = np.arange(lo, hi)[(A[lo:hi, 1] > x0 - near / kx) & (A[lo:hi, 1] < x1 + near / kx)]
        if not len(at):
            continue
        a, b = np.concatenate([r[:-1] for r in rings_]), np.concatenate([r[1:] for r in rings_])
        long_ = float((np.hypot((b[:, 0] - a[:, 0]) * kx, (b[:, 1] - a[:, 1]) * ky)).max())
        d = np.empty(len(at))
        for i in range(0, len(at), 400):
            p = A[at[i:i + 400]]
            y, x = p[:, :1], p[:, 1:]
            up = (a[:, 1] > y) != (b[:, 1] > y)
            with np.errstate(divide="ignore", invalid="ignore"):
                hit = up & (x < (b[:, 0] - a[:, 0]) * (y - a[:, 1]) / (b[:, 1] - a[:, 1]) + a[:, 0])
            inside_ = (np.add.reduceat(hit.astype(int), first, axis=1) % 2 == 1).any(1)       # part by part, as inside() does: two parts of one ZIP code area may overlap a little, and the overlap is in it
            k = 69.172 * np.cos(np.radians(y))
            ax, ay, bx, by = (a[:, 0] - x) * k, (a[:, 1] - y) * ky, (b[:, 0] - x) * k, (b[:, 1] - y) * ky
            ll = (bx - ax) ** 2 + (by - ay) ** 2
            u = np.clip(np.divide(-(ax * (bx - ax) + ay * (by - ay)), ll, out=np.zeros_like(ll), where=ll > 0), 0, 1)
            d[i:i + 400] = np.where(inside_, 0, np.hypot(ax + u * (bx - ax), ay + u * (by - ay)).min(1))
        keep = d < near
        who.append(at[keep]); dist.append(d[keep]); tol.append(np.full(keep.sum(), 0.03 + 1.5 * long_ ** 2 / (8 * 3959))); zips.append(np.full(keep.sum(), z))
    if not who:
        return {}
    who, dist, tol, zips = (np.concatenate(v) for v in (who, dist, tol, zips))
    best = np.full(len(A), np.inf); np.minimum.at(best, who, dist)
    may = (dist <= best[who] + tol) & (dist <= reach + tol)
    n = np.bincount(who[may], minlength=len(A))
    sure = may & (n[who] == 1) & (dist <= reach - tol)
    out = {}
    for z, s, m_ in zip(zips.tolist(), sure.tolist(), may.tolist()):
        if m_:
            q = out.setdefault(z, [0, 0]); q[0] += s; q[1] += 1
    return {z: tuple(v) for z, v in out.items()}


def differ(name, have, again, shown=lambda n: n > 0):
    """What is wrong with a line's counts, held against recount(): every ZIP code area, those the file doesn't have too. shown: from which count on the line shows."""
    off = {z: (have.get(z), again.get(z, (0, 0))) for z in {*have, *again} if (not again.get(z, (0, 0))[0] <= have[z] <= again.get(z, (0, 0))[1] if z in have else shown(again[z][0]))}
    close = sum(b - a for a, b in again.values())
    print(f"{name} counted again in {len(again)} ZIP code areas: {sum(have.values()):,} in the file, {sum(a for a, _ in again.values()):,} sure, and {close:,} chances of another answer near a line. Wrong: {len(off)}")
    return [f"{name}: the file and the second count differ (file, (sure, possible)): {dict(sorted(off.items())[:12])}"] if off else []


def calm(name):
    """nice_name(), also for a name that mixes small letters with words in capitals, or keeps two words in capitals side by side."""
    import re
    name = str(name).replace("–", "-").replace("—", "-")
    n = t.nice_name(name)
    if re.search(r"\b[A-ZÑ]{4,} [A-ZÑ]{4,}\b", n):
        n = t.nice_name(name.upper())
    return re.sub(r"(?<=\w)'S\b", "'s", n.title()) if re.search(r"\b[A-ZÑ]{4,} [A-ZÑ]{4,}\b", n) else n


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


def words(what, values, known, blanks=0.01):
    """The state's own words in a column, trimmed, as a list: a word nobody has read the meaning of stops the run. A blank isn't a word: it comes back as "",
    is printed, and no line may be made from it. More than one row in a hundred (and more than 5) blank stops the run, since then the column has changed."""
    out = ["" if v is None or str(v).strip() in ("", "None", "<Null>") else str(v).strip() for v in values]
    if odd := set(out) - set(known) - {""}:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")
    if n := out.count(""):
        print(f"  {what}: {n:,} of {len(out):,} rows are blank there, and no line says anything from a blank")
        if n > max(5, blanks * len(out)):
            sys.exit(f"{what}: {n:,} of {len(out):,} rows are blank. Look at why first")
    return out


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
