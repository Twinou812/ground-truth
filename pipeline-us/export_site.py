"""Step F: reshape Steps A-D outputs into the exact files the website reads (<out>/site/).

Every file is an object with meta first: {"sources":[{"name","url","pulled"}],"built","notes"}.
lat/lon rounded to 4 decimals, shares to 2. Fields are omitted rather than guessed; null = field exists, value unknown.
Writes data/work/US/<state>/export_qa.json (what was dropped).
"""
from common import *

SOURCE = {"Groundwater": "ground", "Groundwater under influence of surface water": "ground",
          "Surface water": "surface", "Purchased surface water": "purchased", "Purchased groundwater": "purchased",
          "Purchased groundwater under influence of surface water": "purchased"}
BOUNDARY = {"state_mapped": "provided", "utility_mapped": "provided", "local_mapped": "provided", "modeled": "modeled"}
FEMA = {"Very High", "Relatively High", "Relatively Moderate", "Relatively Low", "Very Low", "No Rating", "Insufficient Data"}
SHARE_KEYS = {"arsenic": ["arsenic_10"], "fluoride": ["fluoride_2", "fluoride_4"], "nitrate": ["nitrate_10"],
              "sulfate": ["sulfate_250", "sulfate_500"], "uranium": ["uranium_30"]}
MIN_WELLS = 3


def load(n):
    return json.loads((OUT / n).read_text())


def smeta(src_meta, notes, extra_sources=()):
    """Convert a Step A-D meta block to the site format (sources, built, notes)."""
    seen, sources = set(), []
    for s in list(src_meta["sources"]) + list(extra_sources):
        key = (s["name"], s["date_pulled"])
        if key not in seen:
            seen.add(key)
            sources.append({"name": s["name"], "url": s["page_url"], "pulled": s["date_pulled"]})
    return {"sources": sources, "built": BUILT, "notes": " ".join(notes)}


def put(name, meta_obj, **body):
    obj = {"meta": meta_obj, **body}
    s = json.dumps(obj)
    assert '"sample": true' not in s and '"sample":true' not in s
    p = SITE / name
    p.write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False, allow_nan=False))
    print(f"  wrote {p.relative_to(ROOT)} ({p.stat().st_size/1e6:.2f} MB)")


def r4(x):
    return r(x, 4)


def main():
    qa = {}

    # zcta.json
    z = load("zcta.json")
    put("zcta.json", smeta(z["meta"], z["meta"]["notes"]),
        rows=[{"zcta": x["zcta"], "lat": r4(x["lat"]), "lon": r4(x["lon"]),
               "county_fips": x["county_fips"], "county_name": x["county"]} for x in z["zctas"]])

    # water-systems.json
    w = load("water-systems.json")
    # Names to replace (e.g. a private person's name on a tiny system); kept in a file so a refresh keeps them.
    name_ov = {}
    for ov_path in (HERE.parent / "pipeline" / "name_overrides.csv", HERE / "places" / "name_overrides.csv"):
        if ov_path.exists():
            with open(ov_path, encoding="utf-8", newline="") as f_:
                name_ov.update({r["pwsid"].strip(): r["name"].strip() for r in csv.DictReader(f_)})
    rows, cu_drop, no_bt, no_src = [], [], 0, 0
    for s in w["systems"]:
        row = {"pwsid": s["pwsid"], "name": name_ov.get(s["pwsid"], s["name"]), "population": s["population"]}
        if s["primary_source"] in SOURCE:
            row["source"] = SOURCE[s["primary_source"]]
        else:
            no_src += 1
        if s["boundary_type"] in BOUNDARY:
            row["boundary_type"] = BOUNDARY[s["boundary_type"]]
        else:
            no_bt += 1
        row["violations_5y"] = [{"contaminant": v["contaminant"], "rule": v["rule"], "begin": v["begin"], "end": v["end"],
                                 "returned_to_compliance": v["returned_to_compliance"]} for v in s["violations_5y"]]
        lc = s["lead_copper"] or {}
        if "lead_p90_ppb" in lc:
            out = {"lead_90th_ppb": lc["lead_p90_ppb"], "period_end": lc["lead_period_end"],
                   "lead_above_action": lc["lead_above_15ppb"]}
            if "copper_p90_mg_l" in lc and lc["copper_period_end"] == lc["lead_period_end"]:
                out.update(copper_90th_mgl=lc["copper_p90_mg_l"], copper_above_action=lc["copper_above_1_3"])
            row["lead_copper"] = out
        if "copper_p90_mg_l" in lc and not ("lead_copper" in row and "copper_90th_mgl" in row["lead_copper"]):
            cu_drop.append({"pwsid": s["pwsid"], "copper_90th_mgl": lc["copper_p90_mg_l"],
                            "copper_period_end": lc["copper_period_end"], "lead_period_end": lc.get("lead_period_end")})
        for k in ("has_fluoride_issue", "has_arsenic_issue", "has_nitrate_issue"):
            row[k] = s[k]
        rows.append(row)
    qa["name_overrides_applied"] = sorted(p for p in name_ov if any(r["pwsid"] == p for r in rows))
    qa.update(copper_dropped=cu_drop, boundary_type_omitted=no_bt, source_omitted=no_src)
    notes = [n for n in w["meta"]["notes"] if not n.startswith(("LCR units", "zips:", "boundary_type:"))] + [
        "source: ground (incl. groundwater under the influence of surface water), surface, or purchased (bought from another system).",
        f"boundary_type: provided = map from a state or local agency or the utility; modeled = estimated by EPA; omitted when there is no map, or when EPA draws it in the wrong place.",
        "lead_copper.period_end is the end of the latest lead monitoring period. Copper is included only when reported for that same period; older copper values are left out.",
        "lead_copper is omitted when EPA has no lead 90th-percentile result."]
    put("water-systems.json", smeta(w["meta"], notes), rows=rows)
    ids = {x["pwsid"] for x in rows}

    # zcta-water.json
    zw = load("zcta-water.json")
    zrows = []
    for zc, links in sorted(zw["zctas"].items()):
        ov = sorted([l for l in links if l["match"] == "boundary"], key=lambda l: -(l["share"] or 0))
        systems = [{"pwsid": l["pwsid"], "share": r(l["share"], 2), "match": "overlap"} for l in ov]
        systems += [{"pwsid": l["pwsid"], "match": "community", "places": l["places"], **({"places_es": l["places_es"]} if l.get("places_es") else {}), **({"chapters": l["chapters"]} if l["chapters"] else {})} for l in links if l["match"] == "community"]
        systems += [{"pwsid": l["pwsid"], "match": "zip_listed"} for l in links if l["match"] == "zip_listed"]
        zrows.append({"zcta": zc, "systems": systems})
    notes = [n.replace("match=boundary", "match=overlap") for n in zw["meta"]["notes"]] + ["Systems sorted by share, largest first; share is rounded to 2 decimals, so small overlaps can show 0.0."]
    put("zcta-water.json", smeta(zw["meta"], notes), rows=zrows)

    wb = load("water-boundaries.geojson")

    # wells-grid.json (+ arsenic model)
    wg = load("wells-grid.json"); am = load("arsenic-model-grid.json")
    model = {c["id"]: c for c in am["cells"]}
    rows, dropped_analytes, dropped_cells = [], 0, 0
    for c in wg["cells"]:
        row = {"id": c["id"], "lat": r4(c["lat"]), "lon": r4(c["lon"]), "aquifers": c["aquifers"][:3]}
        any_ = False
        for a, keys in SHARE_KEYS.items():
            d = c.get(a)
            if not d or d["wells"] < MIN_WELLS:
                dropped_analytes += bool(d)
                continue
            any_ = True
            row[a] = {"wells": d["wells"], "samples": d["samples"], "median": d["median_latest"],
                      "share_over": {k: r(d[f"share_over_{k.split('_')[1]}"], 2) for k in keys},
                      "newest_year": d["newest_year"]}
        if not any_:
            dropped_cells += 1
            continue
        row["arsenic_model_p"] = model[c["id"]]["p_over_10"] if c["id"] in model else None
        rows.append(row)
    have = {x["id"] for x in rows}
    model_only = [{"id": c["id"], "lat": r4(c["lat"]), "lon": r4(c["lon"]), "aquifers": [], "arsenic_model_p": c["p_over_10"]}
                  for c in am["cells"] if c["id"] not in have]
    qa.update(wells_cells=len(rows), model_only_cells=len(model_only), analytes_hidden_under_3_wells=dropped_analytes,
              cells_hidden_no_analyte_with_3_wells=dropped_cells)
    notes = wg["meta"]["notes"] + [
        "Units: arsenic and uranium ug/L; fluoride mg/L; nitrate mg/L as N; sulfate mg/L.",
        "median = median of each well's latest result (non-detects excluded); share_over = share of wells whose latest result is above the number in the key.",
        f"A contaminant is shown only when at least {MIN_WELLS} wells in the square were tested for it; squares with none are shown only as model-only rows.",
        "arsenic_model_p = USGS model estimate (not a measurement) of the chance a private well here has arsenic above 10 ug/L; mean of 1 km model cells in the square.",
        "Model-only rows (aquifers []) have the USGS model value but no published well data."]
    put("wells-grid.json", smeta(wg["meta"], notes, am["meta"]["sources"]), rows=rows + model_only)

    # facilities.json
    f = load("facilities.json")
    tri = [{"id": t["id"], "name": t["name"], "lat": r4(t["lat"]), "lon": r4(t["lon"]), "city": t["city"],
            "industry": t["industry"], "year": t["year"], "total_onsite_lbs": t["onsite_release_lb"],
            "top_chemicals": [{"name": c["chemical"], "lbs": c["lb"], "carcinogen": c["carcinogen"]} for c in t["top_chemicals"]]}
           for t in f["tri"]]
    sf = [{"id": s["site_id"], "name": s["name"], "lat": r4(s["lat"]), "lon": r4(s["lon"]), "city": s["city"], "url": s["page_url"]}
          for s in f["superfund_npl"]]
    dc = [{"osm_id": d["osm_id"], "name": d["name"], "operator": d["operator"], "lat": r4(d["lat"]), "lon": r4(d["lon"])}
          for d in f["data_centers"]]
    notes = [n for n in f["meta"]["notes"] if not n.startswith("Data center data (c)")] + [
        "Superfund list includes deleted (cleaned-up) and proposed NPL sites; see EPA page for status.",
        "Data center locations © OpenStreetMap contributors, ODbL."]
    put("facilities.json", smeta(f["meta"], notes), tri=tri, superfund=sf, data_centers=dc)

    # zcta-hazards.json
    h = load("zcta-hazards.json")
    rows, na_map = [], 0
    for zc, v in sorted(h["zctas"].items()):
        nri = {}
        for k in ("heat_wave", "riverine_flooding", "coastal_flooding", "hurricane", "wildfire"):
            if k not in v:
                continue
            raw_r = v[k]["raw_rating"]
            if raw_r == "Not Applicable":
                raw_r = "No Rating"; na_map += 1
            nri[k] = {"rating": raw_r if raw_r in FEMA else None, "score": v[k]["score"]}
        ha = v["housing_age"]
        rows.append({"zcta": zc,
                     "pm25": [{"year": int(y), "value": val} for y, val in sorted(v["pm25"].items())],
                     "pm25_days_over_35": [{"year": int(y), "days": val} for y, val in sorted(v["pm25_days_over_35"].items()) if val is not None],
                     "nri": nri,
                     "housing": {"units": ha["units"], "built_before_1950": r(ha["share_pre1950"], 2), "built_before_1980": r(ha["share_pre1980"], 2)} if ha else None})
    qa["nri_not_applicable_to_no_rating"] = na_map
    qa["zctas_housing_units_under_50"] = sum(1 for x in rows if x["housing"] and x["housing"]["units"] < 50)
    qa["zctas_housing_null"] = sum(1 for x in rows if x["housing"] is None)
    notes = h["meta"]["notes"] + ["FEMA's 'Not Applicable' (where a hazard doesn't apply) is shown as 'No Rating'. Housing shares rounded to 2 decimals; housing null where ACS has no estimate. units = total housing units (B25034 total); shares from ZCTAs with few units are unreliable."]
    put("zcta-hazards.json", smeta(h["meta"], notes), rows=rows)

    topo_outputs(qa, z["meta"], wb["meta"])

    (WORK / "export_qa.json").write_text(json.dumps(qa, indent=1))
    print(f"  export QA: copper dropped {len(cu_drop)}, boundary_type omitted {no_bt}, model-only cells {len(model_only)}")


def d3_orient(gdf):
    """Exterior rings clockwise, holes counter-clockwise: the winding d3-geo expects (it reads the
    opposite winding as 'the whole globe minus this shape')."""
    import shapely
    g = gdf.copy()
    g["geometry"] = shapely.orient_polygons(g.geometry.values, exterior_cw=True)
    return g


def topo(gdf, name, simplify, meta_obj):
    """GeoDataFrame (WGS84) -> TopoJSON dict with meta first and one named object."""
    import topojson as tp
    t = tp.Topology(gdf, object_name=name, prequantize=int(1e6 if gdf.total_bounds[2] - gdf.total_bounds[0] > 20 else 1e5), topology=True,
                    toposimplify=simplify if simplify else False, prevent_oversimplify=True)
    d = json.loads(t.to_json())
    fixes = fix_winding(d, name)
    print(f"    {name}: rings reversed {fixes['reversed']}, collapsed parts dropped {fixes['dropped']}")
    TOPO_FIXES[name] = fixes
    return {"meta": meta_obj, **d}


TOPO_FIXES = {}


def fix_winding(d, name):
    """Simplify + quantize can flip or collapse small rings. Make exteriors clockwise and holes
    counter-clockwise (d3-geo convention) by reversing arc references, and drop zero-area parts."""
    tr = d.get("transform")
    arcs = []
    for a in d["arcs"]:
        pts, x, y = [], 0, 0
        for dx, dy in a:
            if tr:
                x, y = x + dx, y + dy
                pts.append((x * tr["scale"][0] + tr["translate"][0], y * tr["scale"][1] + tr["translate"][1]))
            else:
                pts.append((dx, dy))
        arcs.append(pts)

    def ring_pts(ring):
        out = []
        for i in ring:
            seg = arcs[i] if i >= 0 else arcs[~i][::-1]
            out.extend(seg if not out else seg[1:])
        return out

    def signed_area(pts):  # > 0 counter-clockwise (lon/lat plane)
        return 0.5 * sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]))

    rev = drop = 0
    for g in d["objects"][name]["geometries"]:
        polys = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"] if g["type"] == "MultiPolygon" else []
        keep = []
        for poly in polys:
            new = []
            for k, ring in enumerate(poly):
                a = signed_area(ring_pts(ring))
                if abs(a) < 1e-12:
                    drop += 1
                    if k == 0:
                        new = None
                        break
                    continue
                want_cw = k == 0
                if (a > 0) == want_cw:   # wrong direction
                    ring[:] = [~i for i in reversed(ring)]
                    rev += 1
                new.append(ring)
            if new:
                keep.append(new)
        if g["type"] == "Polygon" and keep:
            g["arcs"] = keep[0]
        elif g["type"] == "MultiPolygon":
            if keep:
                g["arcs"] = keep
            if len(keep) == 1:
                g["type"], g["arcs"] = "Polygon", keep[0]
    return {"reversed": rev, "dropped": drop}


def points_inside(obj, zc):
    """The app looks a ZIP's point up in the simplified outlines just published, so the point has to land in its own ZIP there too.
    geography.py checks the full outlines; simplifying can still move a border past a point. Such a point is moved the shortest way
    to a spot inside both outlines, about 200 m from the border where there's room, in zcta.json (site and working copy)."""
    import importlib.util
    import shapely
    spec = importlib.util.spec_from_file_location("gt_by_town", HERE / "by_town.py")
    abt = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(abt)
    rings = dict(abt.polygons(obj))
    boxes = {q: (min(p[0] for r_ in rr for p in r_), min(p[1] for r_ in rr for p in r_), max(p[0] for r_ in rr for p in r_), max(p[1] for r_ in rr for p in r_)) for q, rr in rings.items() if any(rr)}
    for q in set(x["zcta"] for x in json.loads((SITE / "zcta.json").read_text(encoding="utf-8"))["rows"]) - set(boxes):
        rings[q], boxes[q] = [], (999, 999, -999, -999)
    full = zc.set_index("zcta").geometry
    site = json.loads((SITE / "zcta.json").read_text(encoding="utf-8"))
    ok = lambda x, y, z: abt.inside(x, y, rings[z]) and not any(b[0] <= x <= b[2] and b[1] <= y <= b[3] and q != z and abt.inside(x, y, rings[q]) for q, b in boxes.items())
    moved, lost = {}, []
    for row in site["rows"]:
        z = row["zcta"]
        if ok(row["lon"], row["lat"], z):
            continue
        area = shapely.make_valid(shapely.Polygon()).union(shapely.unary_union([shapely.make_valid(shapely.Polygon(r_)) for r_ in rings[z] if len(r_) > 3])).intersection(full[z])
        pt = shapely.Point(row["lon"], row["lat"])
        spots = [shapely.ops.nearest_points(area.buffer(-d), pt)[0] for d in (0.002, 0.001, 0.0005) if not area.buffer(-d).is_empty] + [area.representative_point()]
        spot = next((s for s in spots if ok(r4(s.x), r4(s.y), z)), None)
        if spot is None:
            lost.append(z)
            continue
        km = ((spot.x - pt.x) ** 2 * math.cos(math.radians(pt.y)) ** 2 + (spot.y - pt.y) ** 2) ** 0.5 * 111.2
        moved[z] = (r4(spot.y), r4(spot.x), round(km, 2))
        row["lat"], row["lon"] = moved[z][:2]
    print("  ZIP areas whose point is outside the simplified outline, moved inside (lat, lon, km moved):", moved)
    bad = [x["zcta"] for x in site["rows"] if not ok(x["lon"], x["lat"], x["zcta"])]
    if bad:      # islets and slivers too small for the simplified outline. A ZIP search still works there; only a map pin can miss, so they are listed, not hidden.
        print(f"  CHECK ZIP areas no point of which is inside the simplified outline: {bad}")
    (WORK / "points_qa.json").write_text(json.dumps({"moved": moved, "outside": bad}))
    if moved:
        note = f" In {', '.join(moved)} the point was moved a little so that it also falls inside the simplified outline in zcta-shapes.json."
        site["meta"]["notes"] += note
        put("zcta.json", site["meta"], rows=site["rows"])
        work = load("zcta.json")
        for x in work["zctas"]:
            if x["zcta"] in moved:
                x["lat"], x["lon"] = moved[x["zcta"]][:2]
        work["meta"]["notes"].append(note.strip())
        write_json("zcta.json", work)


def topo_outputs(qa, zmeta, wbmeta):
    import geopandas as gpd
    zc = one_side(gpd.read_file(WORK / "zcta_st.gpkg").to_crs(WGS84)[["zcta", "geometry"]])
    zc["geometry"] = zc.make_valid()
    zc = d3_orient(zc)
    eps = 0.003
    for attempt in range(4):
        obj = topo(zc, "zcta", eps, smeta(zmeta, [
            f"{ST_NAME} ZCTA outlines (same set as zcta.json) as TopoJSON, object 'zcta', properties {{zcta}}.",
            f"Census 2020 cartographic boundary ZCTAs, simplified with shared borders kept (Douglas-Peucker on shared arcs, tolerance {eps} degree ~{int(eps*111000)} m) and quantized 1e5.",
            "For finding which ZIP area a map pin falls in; borders are approximate."]))
        p = SITE / "zcta-shapes.json"
        p.write_text(json.dumps(obj, separators=(",", ":")))
        if p.stat().st_size < 1.5e6:
            break
        eps *= 1.6
    n = len(obj["objects"]["zcta"]["geometries"])
    qa["zcta_shapes"] = {"winding_fixes": TOPO_FIXES.get("zcta"), "geometries": n, "expected": len(zc), "tolerance_deg": eps, "mb": round(p.stat().st_size / 1e6, 2)}
    print(f"  wrote {p.relative_to(ROOT)} ({p.stat().st_size/1e6:.2f} MB, {n} ZCTAs, tolerance {eps:.4f} deg)")
    points_inside(obj, zc)

    feats = load("water-boundaries.geojson")["features"]
    if not feats:
        (SITE / "water-boundaries.json").write_text(json.dumps({"meta": smeta(wbmeta, ["EPA's service map has no area here."]), "type": "Topology", "objects": {"water": {"type": "GeometryCollection", "geometries": []}}, "arcs": []}, separators=(",", ":")))
        qa["water_topojson"] = {"geometries": 0}
        print(f"  NOT COVERED {ST}: EPA's service map has no area here")
        return
    wb = d3_orient(one_side(gpd.read_file(OUT / "water-boundaries.geojson")[["pwsid", "geometry"]]))
    try:
        obj = topo(wb, "water", None, smeta(wbmeta, wbmeta["notes"] + [
            "TopoJSON version of water-boundaries.geojson (object 'water', properties {pwsid}); same ~0.002 degree simplification, quantized 1e5. Overlapping service areas are kept as separate shapes."]))
        p = SITE / "water-boundaries.json"
        p.write_text(json.dumps(obj, separators=(",", ":")))
        qa["water_topojson"] = {"winding_fixes": TOPO_FIXES.get("water"), "geometries": len(obj["objects"]["water"]["geometries"]), "mb": round(p.stat().st_size / 1e6, 2)}
        print(f"  wrote {p.relative_to(ROOT)} ({p.stat().st_size/1e6:.2f} MB)")
    except Exception as e:  # noqa: BLE001
        qa["water_topojson"] = {"error": f"{type(e).__name__}: {e}"}
        print("  water TopoJSON FAILED:", e)
        raise


if __name__ == "__main__":
    main()
