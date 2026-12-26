"""Ties systems that EPA's service map leaves out to the ZIP area of the town EPA's record gives, and lists every one that is left.

usage: GT_STATE=XX python -I pipeline-us/by_town.py [--names-only]        (build.py runs it)

The rules are pipeline/add_by_town.py's. A match needs a town (the one in the system's own name, else EPA's CITY_SERVED), exactly one town of that
name, and the system's county. When only CITY_SERVED names the town it has to be small (at most 2 ZIP areas centered within 5 miles, at most 20,000
people), because in a city the middle of town says little about where a small system is. Everything else is listed, nothing is guessed.
unplaced.csv holds every system no ZIP area lists, with all EPA says about where it is, and for tribal ones what the Census files suggest.
"""
import collections, re, sys, unicodedata
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import *


def dump(o):
    return json.dumps(o, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


NOTE = (" match=community with a town in places: EPA's service map has no area for the system, so it is tied to the ZIP area around the middle of the town that its name or "
        "EPA's record gives (pipeline-us/by_town.py). It is not a map of where the pipes run.")
TAIL = re.compile(r"\b(PUBLIC|MUNICIPAL|COMMUNITY|DOMESTIC|RURAL|PURCHASED?|REGIONAL)?\s*(WATER SYSTEM|WATER SUPPLY|WATER WORKS|WATERWORKS|WATER DEPARTMENT|WATER DEPT|WATER|WS|UTILITY|UTILITIES|MDWCA|MDWC & SWA|MDWUA)$")
KIND_OF = "CITY|TOWN|VILLAGE"
if ST not in LIVE:       # words the three live states' systems don't use; their results stay as they are
    TAIL = re.compile(TAIL.pattern[:-2] + r"|MUNICIPAL AUTHORITY|MUN AUTH|MUNI AUTH|WATER AUTHORITY|WATER DIVISION|WATER DISTRICT|WATER AND SEWER|WATER & SEWER|WATER AND SEWER DEPARTMENT|DPW|BOROUGH|BORO|TOWNSHIP|TWP)$")
    KIND_OF = "CITY|TOWN|VILLAGE|BOROUGH|TOWNSHIP|MUNICIPALITY"


def key(s):
    s = re.sub(r"[^A-Z0-9 ]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().upper().replace("&", " ").replace("-", " "))
    s = re.sub(r"\bSAINT\b", "ST", re.sub(r"\bFORT\b", "FT", s))
    return " ".join(s.split())


TOWN_NOW = {"AK": {"BARROW": "UTQIAGVIK", "LITTLE DIOMEDE": "DIOMEDE"}}.get(ST, {})      # EPA's name -> the Census Bureau's


def town_in_name(name):
    """The words of a system's name that could be a town: 'CITY OF X WATER SYSTEM' and 'X, CITY OF' and 'X WATER SYSTEM' give X."""
    n = " ".join((name or "").upper().replace(",", " ").split())
    n = re.sub(rf"\b({KIND_OF}) OF$", "", n).strip()
    n = re.sub(rf"^({KIND_OF}) OF ", "", n)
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


def big_places():
    """Names of places of more than 20,000 people, from the Census estimates (incorporated places) and the 5-year survey (all places)."""
    big = set()
    p, _ = raw_or_none("sub-est2025.csv")
    if p:
        with open(p, encoding="latin-1", newline="") as f:
            big |= {key(re.sub(r" (city|town|village|borough|municipality)$", "", r_["NAME"])) for r_ in csv.DictReader(f) if r_["STATE"] == ST_FIPS and r_["SUMLEV"] == "162" and int(r_["POPESTIMATE2025"]) > 20000}
    ids = dict(json.loads((WORK / "town_ids.json").read_text()))
    p, _ = raw_or_none("acsdt5y2024-b01003.dat")
    if p:
        with open(p, encoding="utf-8", newline="") as f:
            for r_ in csv.DictReader(f, delimiter="|"):
                g = r_["GEO_ID"]
                if g[:9] == "1600000US" and g[9:11] == ST_FIPS and g[9:] in ids and int(r_["B01003_E001"] or 0) > 20000:
                    big.add(key(ids[g[9:]]))
    return big


def put_counties(site, text, ws, left, county, zc):
    """A system nothing places keeps the county EPA's record gives it, so a report names it in that county and not in the whole state."""
    if dump(ws) != text:
        sys.exit("add_by_town: water-systems.json isn't written the way the pipeline writes it. The counties were not written.")
    shown = {county_key(r["county_name"]): r["county_name"] for r in zc["rows"]}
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


def main(names_only=False):
    st, site = ST, SITE
    text = {n: (site / n).read_text(encoding="utf-8") for n in ("water-systems.json", "zcta-water.json", "towns.json", "zcta.json", "zcta-shapes.json")}
    ws, zw, tw, zc, sh = (json.loads(t) for t in text.values())
    if dump(zw) != text["zcta-water.json"]:
        sys.exit(f"add_by_town {st}: zcta-water.json isn't written the way the pipeline writes it. Nothing was written.")
    linked = {s["pwsid"] for r in zw["rows"] for s in r["systems"]}
    todo = {r["pwsid"]: r for r in ws["rows"] if r["pwsid"] not in linked}
    city, county, said = (collections.defaultdict(set) for _ in range(3))
    known = {county_key(r.get("county_name")) for r in zc["rows"]}
    big = set() if names_only else big_places()
    if not names_only:
        with open(split_csv("geo.csv"), encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r["PWSID"] in todo:
                    if r["CITY_SERVED"].strip():
                        city[r["PWSID"]].add(r["CITY_SERVED"].strip())
                    if r["COUNTY_SERVED"].strip():
                        said[r["PWSID"]].add(r["COUNTY_SERVED"].strip())
                        county[r["PWSID"]] |= county_keys(r["COUNTY_SERVED"], known)
    fips = {str(r.get("county_fips")): county_key(r.get("county_name")) for r in zc["rows"]}
    for p in todo:
        if number_county(p) in fips:
            county[p] = {fips[number_county(p)]}
    shapes = polygons(sh)
    cname = {r["zcta"]: county_key(r.get("county_name")) for r in zc["rows"]}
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
            return None, "on tribal land: placed only from the state's table"
        if not r["population"]:
            return None, "EPA lists 0 people served"
        cs = county[p]
        sure = re.search(rf"\b({KIND_OF}) OF\b", r["name"].upper())
        why = "no town in its name" + ("" if names_only else " or EPA's record")
        for how, names in (("name", [town_in_name(r["name"])]), ("record", sorted({key(c) for c in city[p]}))):
            for n in names:
                hits = [(t, zip_of(t)) for t in towns.get(TOWN_NOW.get(n, n), [])]
                hits = [(t, q) for t, q in hits if q and (cname[q] in cs if cs else sure and how == "name")]
                if len(hits) > 1:
                    why = f"{len(hits)} towns named {n}"
                elif hits and how == "record" and crowded(hits[0][0]):
                    why = f"EPA's record says only {hits[0][0]['name']}, which is too big or has too many ZIP codes for its middle to say where this is"
                elif hits:
                    return (hits[0][0]["name"], hits[0][1], how), None
                elif n and how == "record":
                    why = f"EPA's record says {n}, which isn't one town in {', '.join(sorted(said[p])) or 'the state'}"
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
    (WORK / "placed_by_town.json").write_text(dump(placed))
    if not names_only:
        put_counties(site, text["water-systems.json"], ws, left, county, zc)
    list_unplaced(left, todo, ws)
    if not placed:
        return
    if NOTE not in zw["meta"]["notes"]:
        zw["meta"]["notes"] += NOTE
    assert all(dump(byzip[q]).startswith(t[:-2]) for q, t in old.items())
    (site / "zcta-water.json").write_text(dump(zw), encoding="utf-8")


def list_unplaced(left, todo, ws):
    """unplaced.csv: what a person needs to place each system that is left."""
    geo = collections.defaultdict(lambda: collections.defaultdict(set))
    with open(split_csv("geo.csv"), encoding="utf-8", newline="") as f:
        for r_ in csv.DictReader(f):
            if r_["PWSID"] in todo:
                for k in ("CITY_SERVED", "COUNTY_SERVED", "ZIP_CODE_SERVED"):
                    if r_[k].strip():
                        geo[r_["PWSID"]][k].add(r_[k].strip())
    tribe = {}
    with open(SPLIT / "tribal-assign.csv", encoding="utf-8", newline="") as f:
        tribe = {r_["pwsid"]: r_["tribe"] for r_ in csv.DictReader(f) if r_["state"] == ST}
    lz, sz = (json.loads((WORK / n).read_text()) for n in ("land_zips.json", "subdivision_zips.json"))
    wq = json.loads((WORK / "water_qa.json").read_text())
    across = collections.defaultdict(list)
    for x in json.loads((WORK / "border_links.json").read_text()):
        across[x["pwsid"]].append(f"{x['zcta']} ({x['zip_state']})")
    towns_ = {key(t["name"]): t["name"] for t in json.loads((SITE / "towns.json").read_text(encoding="utf-8"))["rows"]}
    words = lambda s_: {w for w in key(s_).split() if len(w) > 2 and w not in {"THE", "AND", "TRIBE", "TRIBES", "NATION", "INDIAN", "INDIANS", "RESERVATION", "BAND", "PUEBLO", "COMMUNITY", "TRUST", "LAND", "OFF", "NATIVE", "VILLAGE", "OTSA", "ANVSA", "OF", "RANCHERIA", "CONFEDERATED", "TRIBAL", "STATE"}}
    lands_, subs = collections.defaultdict(list), collections.defaultdict(list)
    for x in lz:
        lands_[x["shown"]].append((x["share"], x["part"], x["zcta"]))
    for x in sz:
        subs[(x["cid"], x["NAME"])].append((x["cshare"], x["zshare"], x["zcta"]))
    rows = []
    for p, name, people, why in left:
        s_ = todo[p]
        hint = []
        if is_tribal(p):
            said = " ".join(sorted(geo[p]["CITY_SERVED"])) + " " + name
            for (cid, n), zs in subs.items():
                if words(n) and words(n) <= words(said):
                    hint.append(f"subdivision {cid} {n}: ZIPs {' '.join(sorted({z for c, zz, z in zs if c >= .1 or zz >= .1} or {max(zs)[2]}))}")
            for n, zs in lands_.items():
                if words(n) and words(n) & words(tribe.get(p, "")):
                    hint.append(f"land {n}: ZIPs {' '.join(sorted({z for sh, a, z in zs if sh >= .05} | {max(zs, key=lambda q: q[1])[2]})[:12])}")
            for c in geo[p]["CITY_SERVED"]:
                if key(c) in towns_:
                    hint.append(f"town {towns_[key(c)]}")
        v = s_["violations_5y"]
        rows.append({"pwsid": p, "name": name, "people": people, "tribal": "yes" if is_tribal(p) else "", "tribe": tribe.get(p, ""), "city_served": "; ".join(sorted(geo[p]["CITY_SERVED"])), "county_served": "; ".join(sorted(geo[p]["COUNTY_SERVED"])),
                     "zip_served": " ".join(sorted(geo[p]["ZIP_CODE_SERVED"])), "across_the_line": " ".join(across[p]), "epa_map": "drawn in the wrong place" if p in wq["map_off_tribal_land"] + wq["map_outside_state"] + wq["map_far_from_county"] + wq["map_wrong_by_hand"] else "drawn, but in another state's ZIP area" if p in wq["mapped_but_in_no_zip"] else "none",
                     "violations_5y": len(v), "open": sum(x["end"] == "open" for x in v), "why_not_placed": why, "census_suggests": " / ".join(hint)})
    rows.sort(key=lambda x: (x["tribal"] != "yes", -x["people"]))
    with open(OUT / "unplaced.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["pwsid", "name", "people", "tribal", "tribe", "city_served", "county_served", "zip_served", "across_the_line", "epa_map", "violations_5y", "open", "why_not_placed", "census_suggests"])
        w.writeheader()
        w.writerows(rows)
    print(f"  unplaced.csv: {len(rows)} systems, {sum(x['tribal'] == 'yes' for x in rows)} of them tribal, {sum(1 for x in rows if x['people'] and x['violations_5y'])} with people and a violation in five years")


if __name__ == "__main__":
    main("--names-only" in sys.argv)
