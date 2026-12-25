"""Ties systems that EPA's service map leaves out to the ZIP area of the town EPA's record gives.

usage: .venv/bin/python -I pipeline/add_by_town.py <state> [site dir] [--dry-run] [--names-only]

It only touches systems that are in water-systems.json and in no row of zcta-water.json. A match needs:
- a town: the one in the system's own name ("CITY OF X", "X WATER SYSTEM"), else EPA's CITY_SERVED (not with --names-only,
  which is how Texas and Louisiana are run; it reads no EPA file)
- exactly one town of that name in towns.json, in the system's county: the one in its number (Texas and
  Louisiana number systems by county) or in EPA's record. Only a name like "CITY OF X" can do without a county
- when only CITY_SERVED names the town, a small town (at most 2 ZIP areas centered within 5 miles, and at most
  20,000 people in the Census Bureau's estimates), because in a city the middle of town says little about where a small system is
Then the system goes to the ZIP area around the middle of that town, as match=community with places=[town].
Everything else is printed as not placed; nothing is guessed. Old rows don't change, and the build date isn't moved.
Tribal systems are left to tribal_systems.csv and pipeline-nm/tribal_places.csv.
"""
import collections, csv, io, json, math, re, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from add_tribal import ROOT, dump, sdwa_zip

csv.field_size_limit(10**9)
NOTE = (" match=community with a town in places: EPA's service map has no area for the system, so it is tied to the ZIP area around the middle of the town that its name or "
        "EPA's record gives (pipeline/add_by_town.py). It is not a map of where the pipes run.")
TAIL = re.compile(r"\b(PUBLIC|MUNICIPAL|COMMUNITY|DOMESTIC|RURAL|PURCHASED?|REGIONAL)?\s*(WATER SYSTEM|WATER SUPPLY|WATER WORKS|WATERWORKS|WATER DEPARTMENT|WATER DEPT|WATER|WS|UTILITY|UTILITIES|MDWCA|MDWC & SWA|MDWUA)$")


def key(s):
    s = re.sub(r"[^A-Z0-9 ]", "", (s or "").upper().replace("Ñ", "N").replace("&", " ").replace("-", " "))
    s = re.sub(r"\bSAINT\b", "ST", re.sub(r"\bFORT\b", "FT", s))
    return " ".join(s.split())


def town_in_name(name):
    """The words of a system's name that could be a town: 'CITY OF X WATER SYSTEM' and 'X, CITY OF' and 'X WATER SYSTEM' give X."""
    n = " ".join((name or "").upper().replace(",", " ").split())
    n = re.sub(r"\b(CITY|TOWN|VILLAGE) OF$", "", n).strip()
    n = re.sub(r"^(CITY|TOWN|VILLAGE) OF ", "", n)
    while True:
        m = TAIL.sub("", n).strip()
        if m == n or not m:
            return key(n)
        n = m


def number_county(p):
    """The county FIPS code in a Texas or Louisiana system number. Texas numbers its counties 1 to 254 in the alphabet's order; Louisiana uses the FIPS code."""
    if re.match(r"TX\d{7}$", p):
        return f"48{int(p[2:5]) * 2 - 1:03d}"
    if re.match(r"LA1\d{6}$", p):
        return "22" + p[3:6]
    return None


def polygons(topo):
    """[(zcta, [rings])] from the TopoJSON outlines, each ring a list of (lon, lat)."""
    (sx, sy), (tx, ty) = topo["transform"]["scale"], topo["transform"]["translate"]
    arcs = []
    for a in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy, *_ in a:
            x += dx; y += dy
            pts.append((x * sx + tx, y * sy + ty))
        arcs.append(pts)
    ring = lambda ids: [p for k in ids for p in (arcs[k] if k >= 0 else arcs[~k][::-1])]
    out = []
    for g in next(iter(topo["objects"].values()))["geometries"]:
        polys = [g["arcs"]] if g["type"] == "Polygon" else g.get("arcs", [])
        out.append((str(g["properties"]["zcta"]), [ring(r) for p in polys for r in p]))
    return out


def inside(lon, lat, rings):
    odd = False
    for r in rings:
        for (x1, y1), (x2, y2) in zip(r, r[1:] + r[:1]):
            if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
                odd = not odd
    return odd


def big_places(st):
    """{town name: people} for incorporated places of more than 20,000, from the Census estimates file the pipeline already uses."""
    fips = {"NM": "35"}.get(st)
    hits = sorted((ROOT / "data" / "raw").glob(f"**/sub-est2025_{fips}.csv")) if fips else []
    if not hits:
        sys.exit(f"add_by_town {st}: no Census population estimates file for this state, so a city can't be told from a small town. Nothing was written.")
    with open(hits[-1], encoding="latin-1", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["SUMLEV"] == "162"]
    return {key(re.sub(r" (city|town|village)$", "", r["NAME"])): int(r["POPESTIMATE2025"]) for r in rows if int(r["POPESTIMATE2025"]) > 20000}


def put_counties(site, text, ws, left, county, zc):
    """A system nothing places keeps the county EPA's record gives it, so a report names it in that county and not in the whole state."""
    if dump(ws) != text:
        sys.exit("add_by_town: water-systems.json isn't written the way the pipeline writes it. The counties were not written.")
    shown = {key(r["county_name"]): r["county_name"] for r in zc["rows"]}
    todo = {x[0] for x in left}
    for r in ws["rows"]:
        r.pop("counties_served", None)
        cs = sorted(shown[k] for k in county.get(r["pwsid"], ()) if k in shown)
        if r["pwsid"] in todo and cs:
            r["counties_served"] = cs
    note = " counties_served: only for a system in no ZIP area's list, the county EPA's record gives."
    if note not in ws["meta"]["notes"]:
        ws["meta"]["notes"] += note
    (site / "water-systems.json").write_text(dump(ws), encoding="utf-8")
    for r in ws["rows"]:
        if r["pwsid"] in todo:
            print("  county", r["pwsid"], "|", r["name"], "|", ", ".join(r.get("counties_served", [])) or "none in EPA's record")


def main(argv):
    dry = "--dry-run" in argv
    names_only = "--names-only" in argv
    argv = [a for a in argv if not a.startswith("--")]
    st = argv[0].upper()
    site = Path(argv[1]) if len(argv) > 1 else ROOT / "site-data" / st / "site"
    text = {n: (site / n).read_text(encoding="utf-8") for n in ("water-systems.json", "zcta-water.json", "towns.json", "zcta.json", "zcta-shapes.json")}
    ws, zw, tw, zc, sh = (json.loads(t) for t in text.values())
    if dump(zw) != text["zcta-water.json"]:
        sys.exit(f"add_by_town {st}: zcta-water.json isn't written the way the pipeline writes it. Nothing was written.")
    linked = {s["pwsid"] for r in zw["rows"] for s in r["systems"]}
    todo = {r["pwsid"]: r for r in ws["rows"] if r["pwsid"] not in linked}
    city, county = collections.defaultdict(set), collections.defaultdict(set)
    big = {} if names_only else big_places(st)
    if not names_only:
        with zipfile.ZipFile(sdwa_zip()) as z:
            for r in csv.DictReader(io.TextIOWrapper(z.open("SDWA_GEOGRAPHIC_AREAS.csv"), encoding="latin-1")):
                if r["PWSID"] in todo:
                    if (r.get("CITY_SERVED") or "").strip():
                        city[r["PWSID"]].add(r["CITY_SERVED"].strip())
                    if (r.get("COUNTY_SERVED") or "").strip():
                        county[r["PWSID"]].add(key(r["COUNTY_SERVED"]))
    fips = {str(r.get("county_fips")): key(r.get("county_name")) for r in zc["rows"]}
    for p in todo:
        if number_county(p) in fips:
            county[p] = {fips[number_county(p)]}
    shapes = polygons(sh)
    cname = {r["zcta"]: key(r.get("county_name")) for r in zc["rows"]}
    towns = collections.defaultdict(list)
    for t in tw["rows"]:
        towns[key(t["name"])].append(t)
    zip_at = {}

    def zip_of(t):
        k = (t["lon"], t["lat"])
        if k not in zip_at:
            zip_at[k] = next((q for q, rings in shapes if q in cname and inside(t["lon"], t["lat"], rings)), None)
        return zip_at[k]

    def crowded(t):
        if key(t["name"]) in big:
            return True
        c = math.cos(math.radians(t["lat"]))
        return sum(math.hypot((r["lon"] - t["lon"]) * 69.17 * c, (r["lat"] - t["lat"]) * 69) <= 5 for r in zc["rows"] if r.get("lat") is not None) > 2

    def place(p, r):
        if re.match(r"\d{9}$|NN", p):
            return None, "on tribal land: placed only from the tribal tables"
        if not r["population"]:
            return None, "EPA lists 0 people served"
        cs = county[p]
        sure = re.search(r"\b(CITY|TOWN|VILLAGE) OF\b", r["name"].upper())
        why = "no town in its name" + ("" if names_only else " or EPA's record")
        for how, names in (("name", [town_in_name(r["name"])]), ("record", sorted({key(c) for c in city[p]}))):
            for n in names:
                hits = [(t, zip_of(t)) for t in towns.get(n, [])]
                hits = [(t, q) for t, q in hits if q and (cname[q] in cs if cs else sure and how == "name")]
                if len(hits) > 1:
                    why = f"{len(hits)} towns named {n}"
                elif hits and how == "record" and crowded(hits[0][0]):
                    why = f"EPA's record says only {hits[0][0]['name']}, which is too big or has too many ZIP codes for its middle to say where this is"
                elif hits:
                    return (hits[0][0]["name"], hits[0][1], how), None
                elif n and how == "record":
                    why = f"EPA's record says {n}, which isn't one town in {', '.join(sorted(cs)) or 'the state'}"
        return None, why

    byzip = {r["zcta"]: r for r in zw["rows"]}
    old = {q: dump(r) for q, r in byzip.items()}
    placed, left = [], []
    for p, r in sorted(todo.items()):
        hit, why = place(p, r)
        (placed if hit else left).append((p, r["name"], r["population"], *(hit or (why,))))
        if hit:
            row = byzip.get(hit[1])
            if row is None:
                row = byzip[hit[1]] = {"zcta": hit[1], "systems": []}
                zw["rows"].append(row)
            row["systems"].append({"pwsid": p, "match": "community", "places": [hit[0]]})
    print(f"add_by_town {st}: {len(todo)} systems were in no ZIP area; {len(placed)} placed by town ({sum(x[2] for x in placed):,} people), {len(left)} not placed ({sum(x[2] for x in left):,} people)")
    for x in placed:
        print("  placed", " | ".join(map(str, x)))
    for x in left:
        print("  not placed", " | ".join(map(str, x)))
    if not names_only and not dry:
        put_counties(site, text["water-systems.json"], ws, left, county, zc)
    if dry or not placed:
        return
    if NOTE not in zw["meta"]["notes"]:
        zw["meta"]["notes"] += NOTE
    assert all(dump(byzip[q]).startswith(t[:-2]) for q, t in old.items())
    (site / "zcta-water.json").write_text(dump(zw), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
