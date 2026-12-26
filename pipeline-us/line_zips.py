"""Takes a ZIP area out of a live state's files, or puts one in, when zip_state.py gives it to the other side of the state line.

usage: .venv/bin/python -I pipeline-us/line_zips.py NM release/public/data/NM --out 86515 --in 87328 [--write]
       --note: the ZIP codes were moved before; only put the note in zcta.json right
(after the ZIP codes are in places/zip_go.csv, and zip_state.py, build.py for both states and neighbors.py have run)

A live state's files hold corrections made after they were built, so they are changed in place and only where the ZIP area is:
- out: its rows and its outline go. A system whose only ZIP area it was takes the rebuilt state's word: other ZIP areas, or its county.
- in: its rows and its outline come from us-compare/<state>/site, with only the fields the live rows have.
- neighbors.json: a ZIP area takes its systems from across the line with it. When the state has none left, the file goes.
- the note in zcta.json, which lists the ZIP areas left out, says which came or went by their people and mail.
Then every other row, outline and system is compared with how it was. Without --write nothing is written; a problem stops it before anything is.
"""
import argparse, copy, json, os, re
from pathlib import Path
import shapely
from shapely.geometry import MultiPolygon, Point, Polygon

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("GT_ROOT") or HERE.parent)
ROWS = ("zcta.json", "zcta-water.json", "zcta-hazards.json", "flood-claims.json", "lands.json", "fires.json", "oil-gas.json")
OWN = {"systems.places", "systems.places_es", "systems.chapters", "systems.share"}      # fields the app knows, though a state may have none yet
dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def fields(o, pre=""):
    """Every field in these rows, with the ones inside them: {'nri', 'nri.wildfire', ...}."""
    if isinstance(o, list):
        return {f for x in o for f in fields(x, pre)}
    return {f for k, v in o.items() for f in {pre + k} | fields(v, pre + k + ".")} if isinstance(o, dict) else set()


def fit(o, known, pre=""):
    """The row without the fields no live row has: Texas's live rows have no wildfire, and one ZIP code alone shouldn't."""
    if isinstance(o, list):
        return [fit(x, known, pre) for x in o]
    return {k: fit(v, known, pre + k + ".") for k, v in o.items() if pre + k in known} if isinstance(o, dict) else o


def flat(a):
    return [a] if isinstance(a, int) else [y for x in a for y in flat(x)]


def renumber(a, new):
    return [renumber(x, new) for x in a] if isinstance(a, list) else new[a] if a >= 0 else ~new[~a]


def outline(topo, geom):
    """The rings of one shape in whole steps of the file's own grid: [[ring, ring], ...], one list a polygon."""
    def arc(i):
        x = y = 0
        pts = []
        for dx, dy in topo["arcs"][i if i >= 0 else ~i]:
            x += dx; y += dy
            pts.append((x, y))
        return pts if i >= 0 else pts[::-1]
    def ring(ids):
        pts = []
        for i in ids:
            pts += arc(i)[1 if pts else 0:]
        return pts
    polys = geom["arcs"] if geom["type"] == "MultiPolygon" else [geom["arcs"]]
    return [[ring(r) for r in p] for p in polys]


def degrees(topo, rings):
    (sx, sy), (tx, ty) = topo["transform"]["scale"], topo["transform"]["translate"]
    return [[[(x * sx + tx, y * sy + ty) for x, y in r] for r in p] for p in rings]


def shape(polys):
    return shapely.make_valid(MultiPolygon([Polygon(p[0], p[1:]) for p in polys]))


def box_of(topo):
    b = shapely.total_bounds([shape(degrees(topo, outline(topo, g))) for g in topo["objects"]["zcta"]["geometries"]])
    return [round(float(v), 6) for v in b]


def take_out(topo, q):
    gs = topo["objects"]["zcta"]["geometries"]
    keep = [g for g in gs if g["properties"]["zcta"] != q]
    assert len(keep) == len(gs) - 1, f"{q}: {len(gs) - len(keep)} outlines"
    used = sorted({i if i >= 0 else ~i for g in keep for i in flat(g["arcs"])})
    new = {i: k for k, i in enumerate(used)}
    for g in keep:
        g["arcs"] = renumber(g["arcs"], new)
    topo["arcs"] = [topo["arcs"][i] for i in used]
    topo["objects"]["zcta"]["geometries"] = keep


def put_in(topo, src, q):
    g = next((g for g in src["objects"]["zcta"]["geometries"] if g["properties"]["zcta"] == q), None)
    assert g, f"{q} has no outline in the rebuilt state"
    (sx, sy), (tx, ty) = topo["transform"]["scale"], topo["transform"]["translate"]
    polys = []
    for p in degrees(src, outline(src, g)):
        out = []
        for r in p:
            pts = [(round((x - tx) / sx), round((y - ty) / sy)) for x, y in r]
            pts = [v for k, v in enumerate(pts) if not k or v != pts[k - 1]]
            if len(pts) >= 4:
                topo["arcs"].append([list(pts[0])] + [[b[0] - a[0], b[1] - a[1]] for a, b in zip(pts, pts[1:])])
                out.append([len(topo["arcs"]) - 1])
            elif not out:
                break               # a piece smaller than the grid
        if out:
            polys.append(out)
    gs = topo["objects"]["zcta"]["geometries"]
    new = {"properties": g["properties"], "type": "MultiPolygon", "arcs": polys} if len(polys) > 1 else {"properties": g["properties"], "type": "Polygon", "arcs": polys[0]}
    ids = [x["id"] for x in gs if isinstance(x.get("id"), int)]
    if ids:
        new["id"] = max(ids) + 1
    gs.append(new)


LEFT_OUT = re.compile(r"(\d+) ZCTAs touch (.+?) but lie mostly in another state and are excluded: ?(none|\d{5}(?:, \d{5})*)?")
MOVED = re.compile(r"\.? By their people and mail, not their land \(pipeline-us/zip_state\.py\): (?:(\d{5}(?:, \d{5})*) included)?(?:; )?(?:(\d{5}(?:, \d{5})*) excluded)?\.")


def tell(note, into, out):
    """zcta.json's note once these ZIP areas came in or went out: none is said to lie mostly in another state when that isn't why, or when it's here."""
    zips = lambda s: set(re.findall(r"\d{5}", s or ""))
    was = MOVED.search(note)
    came, went = (zips(was[1]), zips(was[2])) if was else (set(), set())
    note = MOVED.sub("", note)
    came, went = (came | set(into)) - set(out), (went | set(out)) - set(into)
    m = LEFT_OUT.search(note)
    assert m and len(LEFT_OUT.findall(note)) == 1, "the note has no list of the ZIP areas left out"
    land = sorted(zips(m[3]) - came - went)
    parts = ([f"{', '.join(sorted(came))} included"] if came else []) + ([f"{', '.join(sorted(went))} excluded"] if went else [])
    said = f"{len(land)} ZCTAs touch {m[2]} but lie mostly in another state and are excluded: {', '.join(land) or 'none'}"
    if parts:
        said += f". By their people and mail, not their land (pipeline-us/zip_state.py): {'; '.join(parts)}."
    return note[:m.start()] + said + note[m.end():]


def only_note(a):
    """The ZIP areas moved before this script knew the note."""
    p = a.folder / "zcta.json"
    text = p.read_text(encoding="utf-8")
    d = json.loads(text)
    assert dump(d) == text, "zcta.json isn't written the way the pipeline writes it"
    here = {r["zcta"] for r in d["rows"]}
    assert here >= set(a.into) and not here & set(a.out), "these ZIP areas haven't moved in this file"
    old = d["meta"]["notes"]
    d["meta"]["notes"] = tell(old, a.into, a.out)
    assert not here & set(re.findall(r"\d{5}", LEFT_OUT.search(d["meta"]["notes"])[3] or "")), "the note still leaves out a ZIP area that is in the file"
    i = LEFT_OUT.search(d["meta"]["notes"]).start()
    print(f"{a.state}, before: {old[i:]}\n{a.state}, now:    {d['meta']['notes'][i:]}")
    if a.write:
        p.write_text(dump(d), encoding="utf-8")
    print("Written" if a.write and old != d["meta"]["notes"] else "Nothing to change" if old == d["meta"]["notes"] else "Nothing written (no --write)")


def main():
    a = argparse.ArgumentParser(usage=__doc__)
    a.add_argument("state"); a.add_argument("folder", type=Path)
    a.add_argument("--out", nargs="*", default=[]); a.add_argument("--in", nargs="*", default=[], dest="into")
    a.add_argument("--write", action="store_true")
    a.add_argument("--note", action="store_true")
    a = a.parse_args()
    if a.note:
        return only_note(a)
    src = ROOT / "us-compare" / a.state / "site"
    load = lambda p: json.loads(p.read_text(encoding="utf-8"))
    names = [n for n in ROWS + ("zcta-shapes.json", "water-systems.json", "neighbors.json") if (a.folder / n).exists()]
    text = {n: (a.folder / n).read_text(encoding="utf-8") for n in names}
    old = {n: json.loads(t) for n, t in text.items()}
    for n in names:
        assert dump(old[n]) == text[n], f"{n} isn't written the way the pipeline writes it"
    now = copy.deepcopy(old)
    new = {n: load(src / n) for n in names if (src / n).exists()}
    has = lambda n, q, d: next((r for r in d[n]["rows"] if r["zcta"] == q), None)
    for q in a.out:
        assert has("zcta.json", q, old), f"{q} isn't in {a.folder}"
        assert not has("zcta.json", q, new), f"{q} is still in the rebuilt {a.state}: is it in places/zip_go.csv, and did zip_state.py and build.py run?"
    for q in a.into:
        assert not has("zcta.json", q, old), f"{q} is in {a.folder} already"
        assert has("zcta.json", q, new), f"{q} isn't in the rebuilt {a.state}: is it in places/zip_go.csv, and did zip_state.py and build.py run?"

    extra = set()                       # other ZIP areas a system goes to now that its own is gone
    links = lambda d: {(r["zcta"], s["pwsid"]): s for r in d["zcta-water.json"]["rows"] for s in r["systems"]}
    before, rebuilt = links(old), links(new)
    for n in names:
        if n not in ROWS:
            continue
        rows = [r for r in now[n]["rows"] if r["zcta"] not in a.out]
        order = [r["zcta"] for r in rows] == sorted(r["zcta"] for r in rows)
        for q in a.into:
            r = has(n, q, new) if n in new and n != "fires.json" else None
            if r:
                known = fields(rows) | (OWN if n == "zcta-water.json" else set())
                rows.append(fit(r, known))
                gone = sorted(fields(r) - known)
                if gone:
                    print(f"{n}: {q} without {', '.join(gone)}: no live row has that")
        now[n]["rows"] = sorted(rows, key=lambda r: r["zcta"]) if order else rows
    now["zcta.json"]["meta"]["notes"] = tell(now["zcta.json"]["meta"]["notes"], a.into, a.out)
    fire = new.get("fires.json")
    for q in a.into:                    # fires go by number, and the numbers differ from build to build
        r = has("fires.json", q, new) if fire and "fires.json" in now else None
        if r:
            key = lambda f: (f["name"], f["year"], f["acres"])
            mine, theirs = {key(f): f["id"] for f in now["fires.json"]["fires"]}, {f["id"]: key(f) for f in fire["fires"]}
            lost = [theirs[i] for i in r["fires"] if theirs[i] not in mine]
            assert not lost, f"{q}: fires that aren't in the live file: {lost}"
            now["fires.json"]["rows"] = sorted(now["fires.json"]["rows"] + [{"zcta": q, "fires": [mine[theirs[i]] for i in r["fires"]]}], key=lambda r_: r_["zcta"])

    systems, theirs = ({r["pwsid"]: r for r in d["water-systems.json"]["rows"]} for d in (now, new))
    for p in sorted({p for (q, p) in before if q in a.out}):
        if any(k[1] == p for k in links(now)):
            continue
        other = [k for k in rebuilt if k[1] == p and k[0] not in a.into]
        for q, _ in other:
            row = has("zcta-water.json", q, now)
            assert has("zcta.json", q, now), f"{p}: the rebuilt state ties it to {q}, which isn't in the live files"
            if row:
                row["systems"].append(rebuilt[q, p])
            else:
                now["zcta-water.json"]["rows"] = sorted(now["zcta-water.json"]["rows"] + [{"zcta": q, "systems": [rebuilt[q, p]]}], key=lambda r: r["zcta"])
            extra.add(q)
        if not other:
            cs = theirs.get(p, {}).get("counties_served")
            assert cs, f"{p}: it would have no ZIP area and no county"
            systems[p]["counties_served"] = cs
        print(f"{p} {systems[p]['name']} ({systems[p]['population']:,} people) was only in a ZIP area that goes: now {'in ' + ', '.join(q for q, _ in other) if other else 'told by county: ' + ', '.join(systems[p]['counties_served'])}")
    for q in a.into:
        for s in (has("zcta-water.json", q, now) or {"systems": []})["systems"]:
            assert s["pwsid"] in systems, f"{q}: {s['pwsid']} isn't in the live list of systems"
            systems[s["pwsid"]].pop("counties_served", None)
            print(f"{q}: {s['pwsid']} {systems[s['pwsid']]['name']} ({systems[s['pwsid']]['population']:,} people), {s['match']}")

    topo = now["zcta-shapes.json"]
    for q in a.out:
        take_out(topo, q)
    for q in a.into:
        put_in(topo, new["zcta-shapes.json"], q)
        r, g = has("zcta.json", q, now), topo["objects"]["zcta"]["geometries"][-1]
        poly = shape(degrees(topo, outline(topo, g)))
        assert poly.contains(Point(r["lon"], r["lat"])), f"{q}: its point isn't inside its outline"
        was = next(g for g in new["zcta-shapes.json"]["objects"]["zcta"]["geometries"] if g["properties"]["zcta"] == q)
        full = shape(degrees(new["zcta-shapes.json"], outline(new["zcta-shapes.json"], was)))
        assert abs(poly.area / full.area - 1) < .01, f"{q}: the outline changed size"
        if "oil-gas-points.json" in os.listdir(a.folder) and "oil-gas.json" in now:
            o = load(a.folder / "oil-gas-points.json")
            x0, y0, x1, y1 = poly.bounds
            n_ = sum(poly.contains(Point(x / 1e4, y / 1e4)) for y, x in zip(o["lat"], o["lon"]) if x0 <= x / 1e4 <= x1 and y0 <= y / 1e4 <= y1)
            if n_:
                now["oil-gas.json"]["rows"] = sorted(now["oil-gas.json"]["rows"] + [{"zcta": q, "wells": int(n_)}], key=lambda r_: r_["zcta"])
            print(f"{q}: {n_} active oil and gas wells")
    if "bbox" in topo:
        topo["bbox"] = box_of(topo)

    # Systems from across the line. neighbors.py writes no file for a state that has none any more (Dell City's was New Mexico's only one), and an app
    # folder with an empty neighbors.json doesn't pass check-data: then the live file goes too, and the app doesn't ask for it.
    lists = ROOT / "us-results" / "neighbors"
    assert any(lists.glob("[A-Z][A-Z].json")), f"{lists} is empty: did neighbors.py run?"
    mine = lists / f"{a.state}.json"
    all_ = load(mine) if mine.exists() else {"meta": {}, "systems": [], "zctas": [], "pfas": []}
    into = [r for r in all_["zctas"] if r["zcta"] in a.into]
    gone = False
    if "neighbors.json" in now or into:
        nb = now.setdefault("neighbors.json", {"meta": all_["meta"], "systems": [], "zctas": [], "pfas": []})
        stay = [r for r in nb["zctas"] if r["zcta"] not in a.out]
        assert mine.exists() or not stay, f"neighbors.py has no list for {a.state}, but the live file still needs one for {', '.join(r['zcta'] for r in stay)}: did it run after build.py?"
        nb["zctas"] = sorted(stay + into, key=lambda r: r["zcta"])
        need = {s["pwsid"] for r in nb["zctas"] for s in r["systems"]}
        for k in ("systems", "pfas"):
            have = {r["pwsid"]: r for r in all_[k]} | {r["pwsid"]: r for r in nb[k]}
            nb[k] = [have[p] for p in sorted(need) if p in have]
        assert {r["pwsid"] for r in nb["systems"]} == need, "neighbors.json lacks a system"
        x, y = ({r["zcta"]: dump(r) for r in d} for d in (old.get("neighbors.json", {"zctas": []})["zctas"], nb["zctas"]))
        assert all(x.get(q) == y.get(q) for q in (x.keys() | y.keys()) - {*a.out, *a.into}), "neighbors.json: another ZIP area changed too"
        gone = not nb["zctas"]
        print(f"neighbors.json: {len(x)} ZIP areas with a system from across the line before, {len(y)} now" + (": the file goes" if gone else ": a new file" if "neighbors.json" not in old else ""))

    # The test: nothing else changed.
    moved = {*a.out, *a.into}
    for n in names:
        if n in ROWS:
            x, y = ({r["zcta"]: dump(r) for r in d[n]["rows"]} for d in (old, now))
            d = {q for q in x.keys() | y.keys() if x.get(q) != y.get(q)} - moved - (extra if n == "zcta-water.json" else set())
            assert not d, f"{n}: {sorted(d)[:5]} changed too"
            assert not set(a.out) & y.keys() and len(y) == len(now[n]["rows"]), n
            rest = lambda d_: dump({**{k: v for k, v in d_[n].items() if k != "rows"}, **({"meta": {k: v for k, v in d_[n]["meta"].items() if k != "notes"}} if n == "zcta.json" else {})})
            assert rest(old) == rest(now), n
            print(f"{n}: {len(x):,} rows before, {len(y):,} now; {', '.join(sorted(q + (' in' if q in y else ' out') for q in moved if (q in x) != (q in y))) or 'no change'}")
    x, y = ({g["properties"]["zcta"]: outline(d["zcta-shapes.json"], g) for g in d["zcta-shapes.json"]["objects"]["zcta"]["geometries"]} for d in (old, now))
    assert all(x[q] == y[q] for q in x.keys() - moved) and y.keys() == {r["zcta"] for r in now["zcta.json"]["rows"]}, "an outline changed, or is missing"
    print(f"zcta-shapes.json: {len(x):,} outlines before, {len(y):,} now, all others the same point by point")
    x, y = ({r["pwsid"]: r for r in d["water-systems.json"]["rows"]} for d in (old, now))
    d = sorted(p for p in x.keys() | y.keys() if x.get(p) != y.get(p))
    assert x.keys() == y.keys() and all({k: v for k, v in x[p].items() if k != "counties_served"} == {k: v for k, v in y[p].items() if k != "counties_served"} for p in d)
    tied = {p for _, p in links(now)}
    assert all(y[p].get("counties_served") or p in tied for p in d), d
    print(f"water-systems.json: {len(y):,} systems, only counties_served differs, for: {', '.join(d) or 'none'}")
    done = [n for n in now if n not in text or dump(now[n]) != text[n]]
    if a.write:
        for n in done:
            if n == "neighbors.json" and gone:
                (a.folder / n).unlink()
            else:
                (a.folder / n).write_text(dump(now[n]), encoding="utf-8")
    print(("Written: " if a.write else "Nothing written (no --write). Would change: ") + ", ".join(n + (" (taken out)" if n == "neighbors.json" and gone else "") for n in done))


if __name__ == "__main__":
    main()
