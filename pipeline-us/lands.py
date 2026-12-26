"""Tribal land: which ZIP areas it covers, outlines for a map pin, and the ZIP areas of the communities that unmapped water systems serve.

Outputs site/lands.json and site/lands-shapes.json (only where the state has tribal land), data/work/US/<state>/tribal_land.gpkg, and
community_links.json: systems EPA's service map leaves out -> ZIP areas, from the table a person made for the state:
  places/<state>.csv   pwsid, kind (chapter | land | town | point | zip | none), census_id, name, zips, serves_en, serves_es, basis
                       (chapter: any Census subdivision of tribal land; point: a latitude and longitude, in the zips column)
Systems with no row there are matched by the names in EPA's record (tribal_auto.py).
New Mexico's table is pipeline-nm/tribal_places.csv; Texas's and Louisiana's is pipeline/tribal_systems.csv.
Names are the Census Bureau's (NAMELSAD) unless places/names-<state>.csv (census_name, shown) gives the nation's own.
"""
import importlib.util, sys
import pandas as pd, geopandas as gpd, shapely
from common import *
import tribal_auto

NAVAJO = "2430"


def kind_of(namelsad):
    n = namelsad.lower()
    return ("statistical area" if any(k in n for k in ("otsa", "sdtsa", "tdsa", "statistical area")) else "native village area" if "anvsa" in n or "native village" in n
            else "home land" if "home land" in n else "trust land" if "trust land" in n and "reservation" not in n else "land")


def names():
    p = HERE / "places" / f"names-{ST}.csv"
    given = {r_["census_name"]: r_["shown"] for r_ in csv.DictReader(open(p, encoding="utf-8"))} if p.exists() else {}
    nm = None
    if ST == "NM":
        src = (HERE.parent / "pipeline-nm" / "lands.py").read_text(encoding="utf-8")
        scope = {}
        exec(src[src.index("SHOWN = ["):src.index("def main")], scope)      # the list of names from the Indian Affairs Department's directory
        nm = scope["shown"]
    return lambda x: given.get(x.NAMELSAD) or given.get(x.NAME) or (nm(x.NAME) if nm else None)


def places_table():
    if ST == "NM":
        return list(csv.DictReader(open(HERE.parent / "pipeline-nm" / "tribal_places.csv", encoding="utf-8")))
    if ST in ("TX", "LA"):
        return [{**r_, "kind": "zip", "name": r_["serves_en"], "census_id": ""} for r_ in csv.DictReader(open(HERE.parent / "pipeline" / "tribal_systems.csv", encoding="utf-8")) if r_["state"] == ST]
    p = HERE / "places" / f"{ST}.csv"
    return list(csv.DictReader(open(p, encoding="utf-8"))) if p.exists() else []


def by_record(done, census, land, subs, os_, ov, town, at):
    """Every tribal system here with no row in the table: what EPA's record ties it to (tribal_auto.py). Also writes tribal-auto.csv for a person to read."""
    with open(SPLIT / "tribal-assign.csv", encoding="utf-8", newline="") as f:
        mine = [r_ for r_ in csv.DictReader(f) if r_["state"] == ST and r_["active_community"] == "yes" and r_["pwsid"] not in done]
    outline = dict(zip(land.shown, land.geometry)) if len(land) else {}
    chap = {x.cid: (x.NAME, x.geometry) for x in subs.itertuples()} if len(subs) else {}
    pts = gpd.GeoSeries(gpd.points_from_xy([t["lon"] for ts in town.values() for t in ts], [t["lat"] for ts in town.values() for t in ts]), crs="EPSG:4269").to_crs(ALBERS)
    towns = list(zip([t for ts in town.values() for t in ts], pts))
    out, rows, on_land = [], [], {}
    for r_ in mine:
        ls = tribal_auto.tribe_lands(r_["tribe"], census)
        here = sorted({census[n][0] for n in ls})
        codes = {census[n][1] for n in ls}
        mysubs = [(c, n) for c, (n, _) in chap.items() if c[:4] in codes and not re.match(r"RU\d+$", n)]
        k = tuple(here)
        if k not in on_land:
            on_land[k] = [(t, q) for t, q in towns if any(outline[h].contains(q) for h in here if h in outline)]
        mytowns = {}
        for t, q in on_land[k]:
            mytowns.setdefault(t["name"], []).append((t, q))
        mytowns = {n: v[0] for n, v in mytowns.items() if len(v) == 1}
        geom = lambda h: chap[h[1]][1] if h[0] == "sub" else mytowns[h[1]][1]

        def apart(hits):
            left, group = list(hits[1:]), [hits[0]]
            while True:
                near = [h for h in left if any(geom(h).distance(geom(g)) <= tribal_auto.FAR for g in group)]
                if not near:
                    return bool(left)
                group += near
                left = [h for h in left if h not in near]
        hits, why = tribal_auto.pick(r_["city"], r_["name"], mysubs, list(mytowns), (ST_NAME, ST), apart) if here else ([], "no land in the Census files matches the tribe's name" if r_["tribe"] else "EPA's record names no tribe")
        e, how = {"zctas": set(), "places": [], "places_es": [], "chapters": []}, []
        for kind, i in hits:
            if kind == "sub":
                hit = os_[os_.cid == i]
                if not len(hit):
                    continue                                  # that part of the nation is in another state
                e["zctas"] |= set(hit[(hit.cshare >= 0.10) | (hit.zshare >= 0.10)].zcta) or {hit.sort_values("cshare").zcta.iloc[-1]}
                e["places"].append(chap[i][0])
                if i.startswith(NAVAJO):
                    e["chapters"].append(i)
                how.append(f"subdivision {i} {chap[i][0]}")
            else:
                e["zctas"] |= at(mytowns[i][0]["lon"], mytowns[i][0]["lat"])
                e["places"].append(i)
                how.append(f"town {i}")
        if not e["zctas"] and why and why.startswith("EPA's record names no place"):
            res = [h for h in here if any(census[n][0] == h and census[n][2] == "land" for n in ls)]
            hit = ov[ov.shown.isin(res)] if res else ov.iloc[:0]
            zs = {z for h in res for z in (set(hit[(hit.shown == h) & (hit.share >= 0.05)].zcta) | set(hit[hit.shown == h].sort_values("part").zcta.tail(1)))}
            named = [w for w in tribal_auto.own_places(r_["name"]) if any(tribal_auto.tight(t) == tribal_auto.tight(w) for t in town)]
            if named:
                why = f"its own name says {named[0].title()}, which isn't on the tribe's land in the Census files"
            elif 0 < len(zs) <= 3:
                e["zctas"], e["places"] = zs, res
                how.append("the tribe's land")
            else:
                why += f", and the tribe's land covers {len(zs)} ZIP areas"
        ok = bool(e["zctas"])
        out.append({"pwsid": r_["pwsid"], "link": e if ok else None})
        rows.append({"pwsid": r_["pwsid"], "name": r_["name"], "people": r_["people"], "tribe": r_["tribe"], "epa_says": r_["city"], "tied_by": " / ".join(how) if ok else "", "zips": " ".join(sorted(e["zctas"])), "why_not": "" if ok else why or "that part of the tribe's land is in another state", "on_epa_map": r_["on_map"]})
    with open(OUT / "tribal-auto.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["pwsid", "name", "people", "tribe", "epa_says", "tied_by", "zips", "why_not", "on_epa_map"])
        w.writeheader()
        w.writerows(sorted(rows, key=lambda x: -int(x["people"] or 0)))
    print(f"  tribal systems without a row in the table: {len(rows)}; EPA's record ties {sum(1 for a in out if a['link'])} to a community (tribal-auto.csv; the ones EPA maps go by the map)")
    return out


def compare_with_table(auto, links):
    same = [a["pwsid"] for a in auto if a["link"] and a["pwsid"] in links and a["link"]["zctas"] == links[a["pwsid"]]["zctas"]]
    print(f"  RULE TEST against New Mexico's hand-made table: {len(links)} systems in the table; the rule gives {len(same)} the same ZIP areas")
    for a in auto:
        t = links.get(a["pwsid"])
        if a["link"] and t and a["pwsid"] not in same:
            print(f"    RULE TEST {a['pwsid']}: rule {a['link']['places']} {sorted(a['link']['zctas'])}, table {t['places']} {sorted(t['zctas'])}")
    print("    RULE TEST left for a person by the rule, in the table:", [a["pwsid"] for a in auto if not a["link"] and a["pwsid"] in links])


def main():
    zc = gpd.read_file(WORK / "zcta_st.gpkg")[["zcta", "geometry"]]
    zc["zarea"] = zc.area
    cty, _ = counties()
    st = state_shape(cty)
    la_p, la_row = raw("us_aiannh_500k")
    ch_p, ch_row = raw("us_aitsn_500k")
    qa = {}
    shown = names()

    def layer(p):
        g = gpd.read_file(f"zip://{p}")
        box = (-180, 51, 180, 72) if ST == "AK" else gpd.GeoSeries([st], crs=ALBERS).to_crs(g.crs).total_bounds
        return near_state(g, box).to_crs(ALBERS)

    land = layer(la_p)
    land["geometry"] = land.make_valid().intersection(st) if len(land) else land.geometry
    land = land[land.area > 2e5].copy()                       # 0.2 km2: drops slivers from the two files' outlines
    given = [shown(x) for x in land.itertuples()]
    land["shown"] = [g or (x.NAMELSAD if ST != "NM" else x.NAME) for g, x in zip(given, land.itertuples())]
    land["kind"] = [kind_of(x.NAMELSAD) for x in land.itertuples()]
    qa["lands"] = {k: v for k, v in land.groupby("shown").kind.first().to_dict().items()} if len(land) else {}
    qa["census_names_without_a_shown_name"] = sorted(x.NAMELSAD for g, x in zip(given, land.itertuples()) if not g)
    kinds = qa["lands"]
    census = {}                                               # Census name -> (name shown, the 4 digits its subdivisions' numbers start with, kind)
    for x in land.itertuples():
        census.setdefault(x.NAMELSAD, (x.shown, str(x.GEOID)[:4], x.kind))
    if len(land):
        land = land.dissolve("shown").reset_index()[["shown", "geometry"]]
    else:
        land = gpd.GeoDataFrame({"shown": []}, geometry=[], crs=ALBERS)

    sub = layer(ch_p)
    sub["cid"] = sub.GEOID.str[-7:]
    sub["geometry"] = sub.make_valid() if len(sub) else sub.geometry
    ch = sub[sub.cid.str.startswith(NAVAJO)][["cid", "NAME", "geometry"]].copy()
    if len(ch):
        ch = ch.dissolve("cid", aggfunc="first").reset_index()          # reservation and trust parts of one chapter together
    ch["area"] = ch.area
    chn = ch[ch.intersection(st).area > 2e5].copy() if len(ch) else ch
    qa["chapters_touching_state"] = len(chn)
    subs = sub[["cid", "NAME", "geometry"]].dissolve("cid", aggfunc="first").reset_index() if len(sub) else sub[["cid", "NAME", "geometry"]]
    subs["area"] = subs.area

    if len(land):
        land[["shown", "geometry"]].to_file(WORK / "tribal_land.gpkg")
    elif (WORK / "tribal_land.gpkg").exists():
        (WORK / "tribal_land.gpkg").unlink()

    ov = gpd.overlay(zc, land, how="intersection", keep_geom_type=True) if len(land) else gpd.GeoDataFrame({"zcta": [], "zarea": [], "shown": []}, geometry=[], crs=ALBERS)
    ov["share"] = ov.area / ov.zarea
    ov["part"] = ov.area
    ov.drop(columns="geometry").to_json(WORK / "land_zips.json", orient="records")
    os_ = gpd.overlay(zc, subs, how="intersection", keep_geom_type=True) if len(subs) else gpd.GeoDataFrame({"zcta": [], "zarea": [], "cid": [], "NAME": [], "area": []}, geometry=[], crs=ALBERS)
    os_["zshare"], os_["cshare"] = os_.area / os_.zarea, os_.area / os_["area"]
    os_.drop(columns="geometry").to_json(WORK / "subdivision_zips.json", orient="records")
    oc = os_[os_.cid.isin(set(chn.cid))] if len(chn) else os_.iloc[:0]

    for n in ("lands.json", "lands-shapes.json"):
        if (SITE / n).exists():
            (SITE / n).unlink()
    if len(land):
        rows = []
        for z in sorted(set(zc.zcta)):
            ls = [{"name": x.shown, "share": r(x.share, 2), **({} if ST == "NM" else {"kind": kinds.get(x.shown, "land")})}
                  for x in ov[(ov.zcta == z) & (ov.share >= 0.01)].sort_values("share", ascending=False).itertuples()]
            if ls:
                rows.append({"zcta": z, "lands": ls})
        src = [source_entry(la_row, "Census cartographic boundary file: American Indian, Alaska Native and Native Hawaiian areas"), source_entry(ch_row, "Census cartographic boundary file: tribal subdivisions (Navajo Nation chapters)")]
        sm = lambda notes: {"sources": [{"name": s["name"], "url": s["page_url"], "pulled": s["date_pulled"]} for s in src], "built": BUILT, "notes": notes}
        note = ("Names are the Census Bureau's unless the nation's own name was looked up. Outlines are the Census Bureau's, for statistics and maps, not legal boundaries. "
                "kind: land = reservation, with any trust land; statistical area = an area drawn for counting, such as Oklahoma's, that isn't a reservation boundary; native village area = around an Alaska Native village; home land = Hawaiian home land. "
                "Shares are of the ZIP area's land and water; lands under 1% are left out.")
        (SITE / "lands.json").write_text(json.dumps({"meta": sm(note), "rows": rows}, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")

        from export_site import topo
        def shape(g, obj):
            g = one_side(g.to_crs(WGS84))
            g = g.set_geometry(g.geometry.make_valid().buffer(0))
            g = g[~g.geometry.is_empty]
            g["geometry"] = shapely.orient_polygons(g.geometry.values, exterior_cw=True)
            return topo(g, obj, 0.002, {})
        out = {"meta": sm(note + " Simplified to about 200 m, for finding which land or chapter a map pin falls in."), "land": shape(land.rename(columns={"shown": "name"}), "land")}
        if len(chn):
            K = chn[["cid", "NAME", "geometry"]].copy()
            K["geometry"] = K.intersection(st)
            out["chapter"] = shape(K[~K.geometry.is_empty].rename(columns={"NAME": "name"})[["cid", "name", "geometry"]], "chapter")
        (SITE / "lands-shapes.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")

    # the table's systems -> ZIP areas
    gn = None
    if ST == "NM":
        gp, _ = raw_or_none("DomesticNames_NM_Text")
        if gp:
            with zipfile.ZipFile(gp) as zf:
                nm = [n for n in zf.namelist() if n.lower().endswith(".txt") and "nm" in n.lower()][0]
                gn = pd.read_csv(zf.open(nm), sep="|", dtype=str, encoding="utf-8-sig")
            gn.columns = gn.columns.str.lower()
    town = {}
    for t in json.loads((SITE / "towns.json").read_text(encoding="utf-8"))["rows"]:
        town.setdefault(t["name"].lower(), []).append(t)
    links, unplaced = {}, []
    def at(lon, lat, crs="EPSG:4269"):
        pt = gpd.GeoSeries(gpd.points_from_xy([lon], [lat]), crs=crs).to_crs(ALBERS).iloc[0]
        return set(zc[zc.contains(pt)].zcta)
    for p in places_table():
        k, zs, why = p["kind"], set(), p["basis"]
        if k == "chapter":
            hit = os_[os_.cid == p["census_id"]]
            if len(hit):    # a ZIP area counts when it holds a real part of the chapter, or the chapter a real part of it
                zs = set(hit[(hit.cshare >= 0.10) | (hit.zshare >= 0.10)].zcta) or {hit.sort_values("cshare").zcta.iloc[-1]}
            why = "subdivision not in the Census file"
        elif k == "land":
            hit = ov[ov.shown.str.contains(p["name"].split()[0], regex=False)] if ST == "NM" else ov[ov.shown == p["name"]]
            zs = set(hit[hit.share >= 0.05].zcta) | set(hit.sort_values("part").zcta.tail(1))
            why = "land not in the Census file under this name"
        elif k == "point":
            zs = at(*(float(v) for v in reversed(p["zips"].split())))
            why = f"{p['zips']} is in no ZIP area here"
        elif k == "zip":
            zs = set(p["zips"].split()) & set(zc.zcta)
            why = f"ZIP {p['zips']} isn't a ZIP area here"
        elif k == "town":
            hit = town.get(p["name"].lower(), [])
            zs = at(hit[0]["lon"], hit[0]["lat"]) if len(hit) == 1 else set()
            why = f"{len(hit)} Census places have this name"
        elif k in ("place_name", "landmark") and gn is not None:
            cls = ["Populated Place"] if k == "place_name" else ["Summit", "Pillar"]
            g = gn[(gn.feature_name.str.lower() == p["name"].lower()) & gn.feature_class.isin(cls) & gn.county_name.isin(["McKinley", "San Juan"])]
            zs = at(float(g.prim_long_dec.iloc[0]), float(g.prim_lat_dec.iloc[0])) if len(g) == 1 else set()
            why = f"{len(g)} matching place names"
        if not zs:
            unplaced.append([p["pwsid"], p["name"], why])
            continue
        e = links.setdefault(p["pwsid"], {"zctas": set(), "places": [], "places_es": [], "chapters": []})
        e["zctas"] |= zs
        if k != "land" or ST != "NM":
            e["places"].append(p.get("serves_en") or p["name"])
        if p.get("serves_es"):
            e["places_es"].append(p["serves_es"])
        if k == "chapter" and (ST == "NM" or p["census_id"].startswith(NAVAJO)):
            e["chapters"].append(p["census_id"])
    qa["placed_by_table"], qa["table_rows_not_placed"] = len(links), unplaced
    auto = by_record({p["pwsid"] for p in places_table()} if ST != "NM" else set(), census, land, subs, os_, ov, town, at)
    if ST == "NM":                                            # New Mexico's table was made by hand from the same records, so it tests the rule. Nothing there is changed.
        compare_with_table(auto, links)
    else:
        links.update({a["pwsid"]: a["link"] for a in auto if a["link"]})
    qa["placed_by_record"] = 0 if ST == "NM" else sum(1 for a in auto if a["link"])
    (WORK / "community_links.json").write_text(json.dumps({k: {**v, "zctas": sorted(v["zctas"])} for k, v in links.items()}, ensure_ascii=False))
    (WORK / "lands_qa.json").write_text(json.dumps(qa, indent=1, ensure_ascii=False))
    print("  lands QA:", json.dumps({k: (len(v) if k in ("lands", "census_names_without_a_shown_name") else v) for k, v in qa.items()}, ensure_ascii=False)[:1500])


if __name__ == "__main__":
    main()
