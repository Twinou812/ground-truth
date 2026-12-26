"""The live states' ZIP codes stand where their people live, where a reader would notice: another county, or a point 10 miles or more off.

usage: .venv/bin/python -I pipeline-us/live_places.py pick TX LA NM OK          (reads us-results/zip-places-by-people.csv, writes places/live_zip_places.csv and prints it)
       .venv/bin/python -I pipeline-us/live_places.py apply TX release/public/data/TX [--write]

The files of the live states were made by land and hold corrections made since, so they aren't built again: apply changes zcta.json in place, and in it only
the county and the point of the ZIP codes in the table. Then it compares every other row with how it was. geography.py reads the same table when it builds one of
these states again, so the two stay alike. by_people.py says why the people count and not the land.
"""
import collections, csv, json, os, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ROOT = Path(os.environ.get("GT_ROOT") or HERE.parent)
TABLE = Path(os.environ.get("GT_LIVE_PLACES") or HERE / "places" / "live_zip_places.csv")
FIELDS = ["state", "zcta", "county_fips", "county", "lat", "lon", "why"]
NOTICE = 10            # miles
dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def read(p):
    with open(p, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def table(st):
    """{zcta: row} for one state. Nothing when there is no table."""
    return {x["zcta"]: x for x in read(TABLE) if x["state"] == st} if TABLE.exists() else {}


def choose(rows, live, sts, by_hand=()):
    """rows of zip-places-by-people.csv -> the rows of the table. live: {state: {zcta: row people see}}. by_hand: ZIP codes that zip_go.csv moved, left alone."""
    out = []
    for x in rows:
        st, q = x["state"], x["zcta"]
        if st not in sts or q in by_hand or q not in live[st]:
            continue
        now = live[st][q]
        assert (x["county_now"], float(x["lat_now"]), float(x["lon_now"])) == (now["county_name"], now["lat"], now["lon"]), f"{st} {q}: the live files changed since the list was made. Run by_people.py again"
        assert not x["far_land"], f"{st} {q}: most of its land is far from its people. Its hazards need another look too"
        other, miles = str(x["county_fips"]) != str(now["county_fips"]), float(x["miles_moved"] or 0)
        if not other and miles < NOTICE:
            continue
        lat, lon = (x["lat"], x["lon"]) if x["lat"] else (now["lat"], now["lon"])
        why = "; ".join(w for w in (f"{float(x['people_there']):.0%} of about {int(x['people']):,} people live in this county, most of the land is in {now['county_name']}" if other else "",
                                    f"its people live {miles:.0f} miles from the point it had" if miles else "") if w)
        out.append({"state": st, "zcta": q, "county_fips": x["county_fips"] if other else now["county_fips"], "county": x["county"] if other else now["county_name"], "lat": lat, "lon": lon, "why": why})
    return sorted(out, key=lambda x: (sts.index(x["state"]), x["zcta"]))


def change(rows, tab):
    """The rows of zcta.json with the table's county and point. Everything else in a row, and every other row, stays."""
    out, did = [], []
    for r in rows:
        x = tab.get(r["zcta"])
        n = {**r, "lat": float(x["lat"]), "lon": float(x["lon"]), "county_fips": x["county_fips"], "county_name": x["county"]} if x else r
        assert list(n) == list(r), f"{r['zcta']}: a field that wasn't there"
        did += [r["zcta"]] if n != r else []
        out.append(n)
    assert all(a == b for a, b in zip(rows, out) if a["zcta"] not in tab) and len(out) == len(rows)
    return out, did


def pick(sts):
    live = {s: {r["zcta"]: r for r in json.loads((ROOT / "release/public/data" / s / "zcta.json").read_text(encoding="utf-8"))["rows"]} for s in sts}
    go = {x["zcta"] for x in read(HERE / "places" / "zip_go.csv")}
    out = choose(read(ROOT / "us-results" / "zip-places-by-people.csv"), live, sts, go)
    with open(TABLE, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(out)
    for s in sts:
        mine = [x for x in out if x["state"] == s]
        other = [x for x in mine if x["county_fips"] != str(live[s][x["zcta"]]["county_fips"])]
        print(f"  {s}: {len(mine)} ZIP codes, {len(other)} of them with another county")
        print("    county: " + ", ".join(f"{x['zcta']} {live[s][x['zcta']]['county_name']}>{x['county']}" for x in other))
        print("    point only: " + ", ".join(f"{x['zcta']} {x['why'].split(' miles')[0].split()[-1]} mi" for x in mine if x not in other))


def apply(st, folder, write):
    import shapely
    from line_zips import degrees, outline, shape
    p, tab = folder / "zcta.json", table(st)
    text = p.read_text(encoding="utf-8")
    old = json.loads(text)
    assert tab, f"{st}: nothing in {TABLE.name}"
    assert dump(old) == text, "zcta.json isn't written the way the pipeline writes it"
    gone = set(tab) - {r["zcta"] for r in old["rows"]}
    assert not gone, f"not in {folder}: {sorted(gone)}"
    rows, did = change(old["rows"], tab)
    topo = json.loads((folder / "zcta-shapes.json").read_text(encoding="utf-8"))
    ps = {g["properties"]["zcta"]: g for g in topo["objects"]["zcta"]["geometries"]}
    cty = {f["properties"]["fips"]: shapely.make_valid(shapely.geometry.shape(f["geometry"])) for f in json.loads((folder / "counties.json").read_text(encoding="utf-8"))["features"]}
    names = {f["properties"]["fips"]: f["properties"]["name"] for f in json.loads((folder / "counties.json").read_text(encoding="utf-8"))["features"]}
    off = collections.defaultdict(list)
    for r in rows:
        if r["zcta"] in did:
            at = shapely.Point(r["lon"], r["lat"])
            assert names.get(r["county_fips"]) == r["county_name"], f"{r['zcta']}: {r['county_fips']} is {names.get(r['county_fips'])}, not {r['county_name']}"
            d = shape(degrees(topo, outline(topo, ps[r["zcta"]]))).distance(at) * 60          # about miles; the outlines are drawn with few points
            assert d < 2, f"{r['zcta']}: its new point is {d:.0f} miles outside its outline"
            if d:
                off["just outside its outline, which is drawn with few points"].append(r["zcta"])
            if cty[r["county_fips"]].distance(at) * 60 > .5:
                off["in another county than the one it is told by"].append(r["zcta"])
    print(f"  {st}: {len(did)} of {len(rows):,} rows change, all others the same" + "".join(f"; the point is {k}: {', '.join(v)}" for k, v in off.items()))
    if write:
        p.write_text(dump({**old, "rows": rows}), encoding="utf-8")
    print("  written: zcta.json" if write else "  nothing written (no --write)")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--write"]
    if a[:1] == ["pick"] and len(a) > 1:
        pick(a[1:])
    elif a[:1] == ["apply"] and len(a) == 3:
        apply(a[1], Path(a[2]), "--write" in sys.argv)
    else:
        sys.exit(__doc__)
