"""Step E: checks on site-data/NM and BUILD-REPORT.md (row counts, null rates, sizes, ZIP spot checks)."""
import gzip, json, math
import numpy as np, pandas as pd
from pyproj import Transformer
from common import *

SPOT = {"87420": "Shiprock, Navajo Nation", "87313": "Crownpoint, Navajo Nation", "87327": "Zuni Pueblo", "87052": "Santo Domingo Pueblo",
        "87102": "Albuquerque downtown", "87105": "Albuquerque South Valley", "87501": "Santa Fe", "87571": "Taos",
        "88001": "Las Cruces", "88021": "Anthony (colonias)", "88101": "Clovis (Cannon AFB)", "88310": "Alamogordo (Holloman AFB)",
        "88345": "Ruidoso (2024 fires)", "87021": "Milan (Homestake mill)", "88220": "Carlsbad (oil and gas)", "87701": "Las Vegas (Hermits Peak)"}
CAP_MB = 15


def load(n):
    return json.loads((OUT / n).read_text())


def km(lat1, lon1, lat2, lon2):
    p = math.pi / 180
    a = 0.5 - math.cos((lat2 - lat1) * p) / 2 + math.cos(lat1 * p) * math.cos(lat2 * p) * (1 - math.cos((lon2 - lon1) * p)) / 2
    return 12742 * math.asin(math.sqrt(a))


def null_rate(rows, keys):
    return {k: round(sum(1 for x in rows if x.get(k) in (None, [], "")) / max(len(rows), 1), 3) for k in keys}


def main():
    zc = load("zcta.json"); ws = load("water-systems.json"); zw = load("zcta-water.json")
    wg = load("wells-grid.json"); am = load("arsenic-model-grid.json"); fac = load("facilities.json")
    hz = load("zcta-hazards.json"); bm = load("basemap.geojson")
    wb = load("water-boundaries.geojson") if (OUT / "water-boundaries.geojson").exists() else None
    qa = json.loads((WORK / "wells_qa.json").read_text())
    L = []; P = L.append
    sysd = {s["pwsid"]: s for s in ws["systems"]}

    # ---- counts & null rates
    S = ws["systems"]
    counts = {
        "zcta.json zctas": len(zc["zctas"]),
        "basemap counties / places": f'{bm["meta"]["counties"]} / {bm["meta"]["places"]}',
        "water-systems.json systems": len(S),
        "  with boundary polygon": sum(s["boundary_type"] != "none" for s in S),
        "  with any 5-yr health violation": sum(bool(s["violations_5y"]) for s in S),
        "  with an open 5-yr health violation": sum(any(v["end"] == "open" for v in s["violations_5y"]) for s in S),
        "  arsenic / fluoride / nitrate issue": f'{sum(s["has_arsenic_issue"] for s in S)} / {sum(s["has_fluoride_issue"] for s in S)} / {sum(s["has_nitrate_issue"] for s in S)}',
        "  with lead 90th pct / above 15 ppb": f'{sum(bool(s["lead_copper"] and "lead_p90_ppb" in s["lead_copper"]) for s in S)} / {sum(bool(s["lead_copper"] and s["lead_copper"].get("lead_above_15ppb")) for s in S)}',
        "  with copper 90th pct / above 1.3": f'{sum(bool(s["lead_copper"] and "copper_p90_mg_l" in s["lead_copper"]) for s in S)} / {sum(bool(s["lead_copper"] and s["lead_copper"].get("copper_above_1_3")) for s in S)}',
        "water-boundaries features": len(wb["features"]) if wb else "split",
        "zcta-water zctas with any system": len(zw["zctas"]),
        "  boundary links / zip_listed links": f'{sum(x["match"]=="boundary" for v in zw["zctas"].values() for x in v)} / {sum(x["match"]=="zip_listed" for v in zw["zctas"].values() for x in v)}',
        "  community links (systems with no EPA map)": sum(x["match"]=="community" for v in zw["zctas"].values() for x in v),
        "wells-grid cells (3+ wells)": len(wg["cells"]),
        "arsenic-model cells": len(am["cells"]),
        "facilities TRI / NPL / data centers": f'{len(fac["tri"])} / {len(fac["superfund_npl"])} / {len(fac["data_centers"])}',
        "zcta-hazards zctas": len(hz["zctas"]),
    }
    H = list(hz["zctas"].values())
    nulls = {
        "zcta.json": null_rate(zc["zctas"], ["lat", "lon", "county_fips", "land_sq_mi"]),
        "water-systems.json": null_rate(S, ["name", "primary_source", "counties", "zips", "lead_copper"]),
        "wells-grid.json": {a: round(sum(c[a] is None for c in wg["cells"]) / len(wg["cells"]), 3) for a in ["arsenic", "fluoride", "nitrate", "sulfate", "uranium"]},
        "zcta-hazards.json": {
            "pm25 2021": round(sum(h["pm25"]["2021"] is None for h in H) / len(H), 3),
            "heat_wave rating": round(sum(h["heat_wave"]["rating"] is None for h in H) / len(H), 3),
            "riverine rating": round(sum(h["riverine_flooding"]["rating"] is None for h in H) / len(H), 3),
            "wildfire rating": round(sum(h["wildfire"]["rating"] is None for h in H) / len(H), 3),
            "days over 35 (2021)": round(sum(h["pm25_days_over_35"].get("2021") is None for h in H) / len(H), 3),
            "housing_age": round(sum(h["housing_age"] is None for h in H) / len(H), 3)},
        "facilities.json data_centers": null_rate(fac["data_centers"], ["name", "operator"]),
        "facilities.json tri": null_rate(fac["tri"], ["lat", "lon", "county"]),
    }
    water_cover = sum(1 for z in zc["zctas"] if z["zcta"] in zw["zctas"]) / len(zc["zctas"])

    # ---- spot checks
    tr = Transformer.from_crs(WGS84, ALBERS, always_xy=True)
    zidx = {z["zcta"]: z for z in zc["zctas"]}
    wgi = {c["id"]: c for c in wg["cells"]}; ami = {c["id"]: c for c in am["cells"]}
    spots = {}
    for z in SPOT:
        info = zidx.get(z)
        if not info:
            spots[z] = {"error": f"not a {ST_NAME} ZCTA in zcta.json"}; continue
        x, y = tr.transform(info["lon"], info["lat"])
        cid = f"{int(np.floor(x/10000))}_{int(np.floor(y/10000))}"
        systems = []
        for link in zw["zctas"].get(z, [])[:4]:
            s = sysd.get(link["pwsid"], {})
            lc = s.get("lead_copper") or {}
            systems.append({"pwsid": link["pwsid"], "name": s.get("name"), "match": link["match"], "share": link["share"],
                            "population": s.get("population"), "source": s.get("primary_source"),
                            "health_violations_5y": [f'{v["contaminant"]} {v["begin"]} ({v["end"]})' for v in s.get("violations_5y", [])][:4],
                            "n_violations_5y": len(s.get("violations_5y", [])),
                            "lead_p90_ppb": lc.get("lead_p90_ppb"), "lead_period_end": lc.get("lead_period_end"),
                            "copper_p90_mg_l": lc.get("copper_p90_mg_l")})
        near = lambda rows, d: sorted([(round(km(info["lat"], info["lon"], f["lat"], f["lon"]), 1), f["name"]) for f in rows
                                       if f["lat"] is not None and km(info["lat"], info["lon"], f["lat"], f["lon"]) <= d])
        cell = wgi.get(cid)
        spots[z] = {"zcta": info, "water_systems": systems, "wells_cell": cid,
                    "wells": ({a: (cell[a] and {k: cell[a][k] for k in ("wells", "median_latest", "newest_year") if k in cell[a]} | {k: v for k, v in cell[a].items() if k.startswith("share")}) for a in ["arsenic", "fluoride", "nitrate", "sulfate", "uranium"]} | {"aquifers": cell["aquifers"], "wells_in_cell": cell["wells"]}) if cell else "no published cell (<3 wells)",
                    "arsenic_model_p_over_10": (ami.get(cid) or {}).get("p_over_10"),
                    "hazards": hz["zctas"].get(z),
                    "tri_within_5km": near(fac["tri"], 5)[:6], "tri_within_5km_count": len(near(fac["tri"], 5)),
                    "superfund_within_5km": near(fac["superfund_npl"], 5),
                    "data_centers_within_10km": near(fac["data_centers"], 10)[:5]}
    (WORK / "spot_checks.json").write_text(json.dumps(spots, indent=1))

    # ---- sizes
    sizes = []
    for p in sorted(OUT.rglob("*")):
        if p.is_file() and p.suffix in (".json", ".geojson") and p.parent == OUT:
            b = p.read_bytes()
            sizes.append((str(p.relative_to(OUT)), len(b), len(gzip.compress(b, 9))))
    tot, totgz = sum(s[1] for s in sizes), sum(s[2] for s in sizes)

    # ---- report
    P(f"# Ground Truth {ST_NAME}: build report\n")
    P(f"Built {BUILT} by `pipeline-nm/build_all.py`. All outputs are in `site-data/{ST}/`.\n")
    P("## Inputs\n")
    P("| Source | File | Date pulled |\n|---|---|---|")
    seen = set()
    for n in ["zcta.json", "basemap.geojson", "water-systems.json", "wells-grid.json", "arsenic-model-grid.json", "facilities.json", "zcta-hazards.json"]:
        for s in load(n)["meta"]["sources"]:
            if s["file"] not in seen:
                seen.add(s["file"]); P(f'| {s["name"]} | `{s["file"]}` | {s["date_pulled"]} |')
    P(f'\nECHO SDWA data are as of quarter {ws["meta"]["sources"][0].get("data_as_of")}. FEMA NRI version: {hz["meta"]["nri_version"]} (frozen). TRI year: {fac["tri"][0]["year"]}.\n')
    P("## Outputs\n")
    P("| File | Size | Gzip |\n|---|---:|---:|")
    for n, b, g in sizes:
        P(f"| {n} | {b/1e6:.2f} MB | {g/1e6:.2f} MB |")
    P(f"| **Total** | **{tot/1e6:.2f} MB** | **{totgz/1e6:.2f} MB** |\n")
    site_sizes = [(p.name, p.stat().st_size, len(gzip.compress(p.read_bytes(), 9))) for p in sorted((OUT / "site").glob("*")) if p.is_file()]
    stot, sgz = sum(x[1] for x in site_sizes), sum(x[2] for x in site_sizes)
    P(f"Step A-D files: {tot/1e6:.2f} MB. Website files in site/: {stot/1e6:.2f} MB. Whole site-data/{ST}: {(tot+stot)/1e6:.2f} MB "
      f"-> {'OK' if tot+stot < CAP_MB*1e6 else f'OVER the {CAP_MB} MB budget (Step A-D files are kept as instructed; site/ alone is what the website loads)'}.\n")
    P("## Row counts\n")
    for k, v in counts.items():
        P(f"- {k}: {v}")
    P(f"- {ST_NAME} ZCTAs with at least one linked water system: {water_cover:.1%}\n")
    P("## Null rates (share of rows missing the field)\n")
    for k, v in nulls.items():
        P(f"- {k}: " + ", ".join(f"{a} {b:.1%}" for a, b in v.items()))
    P("\n## Spot checks\n")
    for z, s in spots.items():
        P(f"### ZIP {z}\n")
        if "error" in s:
            P(s["error"] + "\n"); continue
        i = s["zcta"]; P(f'{SPOT[z]}. {i["county"]} County ({i["county_fips"]}), {i["land_sq_mi"]} sq mi, point {i["lat"]}, {i["lon"]}.\n')
        P("Water systems:")
        for w in s["water_systems"]:
            P(f'- {w["name"]} ({w["pwsid"]}), {w["match"]}{"" if w["share"] is None else f", {w["share"]:.0%} of area"}, pop {w["population"]:,}, {w["source"]}; '
              f'5-yr health violations: {w["n_violations_5y"]}{": " + "; ".join(w["health_violations_5y"]) if w["health_violations_5y"] else ""}; '
              f'lead 90th pct: {w["lead_p90_ppb"]} ppb ({w["lead_period_end"]}); copper: {w["copper_p90_mg_l"]}')
        P(f'\nWells (10 km cell {s["wells_cell"]}): {json.dumps(s["wells"])}')
        P(f'\nUSGS model chance of arsenic > 10 ug/L in a private well: {s["arsenic_model_p_over_10"]}')
        h = s["hazards"]
        P(f'\nPM2.5 2021/2022: {h["pm25"]["2021"]} / {h["pm25"]["2022"]} ug/m3. NRI heat wave: {h["heat_wave"]["rating"]} ({h["heat_wave"]["score"]}); '
          f'riverine flood: {h["riverine_flooding"]["rating"]} ({h["riverine_flooding"]["score"]}); wildfire: {h["wildfire"]["rating"]} ({h["wildfire"]["score"]}); days over 35 ug/m3: {h["pm25_days_over_35"]}. '
          f'Housing: {h["housing_age"]}')
        P(f'\nTRI facilities within 5 km: {s["tri_within_5km_count"]} {s["tri_within_5km"]}. Superfund NPL within 5 km: {s["superfund_within_5km"] or "none"}. '
          f'Data centers (OSM) within 10 km: {s["data_centers_within_10km"] or "none"}.\n')
    P("## Assumptions\n")
    for n in ["zcta.json", "water-systems.json", "zcta-water.json", "wells-grid.json", "arsenic-model-grid.json", "facilities.json", "zcta-hazards.json"]:
        P(f"**{n}**")
        for t in load(n)["meta"]["notes"]:
            P(f"- {t}")
        P("")
    P("Spot-check 'nearby' distances (5 km TRI/Superfund, 10 km data centers) are measured from the ZCTA internal point and are only for this report; the site's own rule is not decided yet.\n")
    if (OUT / "site").exists():
        P(f"## Website files (site-data/{ST}/site/)\n")
        P("| File | Size | Gzip |\n|---|---:|---:|")
        for n, b, g in site_sizes:
            P(f"| {n} | {b/1e6:.2f} MB | {g/1e6:.2f} MB |")
        P(f"| **Total** | **{stot/1e6:.2f} MB** | **{sgz/1e6:.2f} MB** |\n")
        sl = lambda n: json.loads((OUT / "site" / n).read_text())
        sz, sw, szw, sh, sg, sf = sl("zcta.json"), sl("water-systems.json"), sl("zcta-water.json"), sl("zcta-hazards.json"), sl("wells-grid.json"), sl("facilities.json")
        zset, pset = {x["zcta"] for x in sz["rows"]}, {x["pwsid"] for x in sw["rows"]}
        miss_p = sorted({s_["pwsid"] for x in szw["rows"] for s_ in x["systems"]} - pset)
        miss_zh = sorted({x["zcta"] for x in sh["rows"]} - zset)
        miss_zw = sorted({x["zcta"] for x in szw["rows"]} - zset)
        ok = lambda m: "PASS" if not m else f"FAIL ({len(m)}: {m[:10]})"
        P("Checks:")
        P(f"- every pwsid in zcta-water.json exists in water-systems.json: {ok(miss_p)}")
        P(f"- every zcta in zcta-hazards.json exists in zcta.json: {ok(miss_zh)}")
        P(f"- every zcta in zcta-water.json exists in zcta.json: {ok(miss_zw)}")
        allsite = "".join((OUT / "site" / n).read_text() for n, _, _ in site_sizes)
        P(f"- no file contains \"sample\": true: {'PASS' if '\"sample\":true' not in allsite.replace(' ', '') else 'FAIL'}")
        base = ["zcta.json", "water-systems.json", "zcta-water.json", "water-boundaries.geojson", "wells-grid.json", "facilities.json", "zcta-hazards.json", "zcta-shapes.json", "water-boundaries.json"]
        P(f"- every Texas-style file has meta first with sources/built/notes: {'PASS' if all(list(sl(n).keys())[0] == 'meta' and set(sl(n)['meta']) >= {'sources', 'built', 'notes'} for n in base) else 'FAIL'}")
        extra = ["pfas.json", "flood-claims.json", "water-limits.json", "towns.json", "lands.json", "lands-shapes.json", "fires.json", "oil-gas.json", "oil-gas-points.json"]
        P(f"- later-job files and New Mexico's own (lands, fires, oil and gas) have meta with built/sources, as in Texas: {'PASS' if all({'built', 'sources'} <= set(sl(n)['meta']) for n in extra) else 'FAIL'}; counties.json has meta.sources: {'PASS' if 'sources' in sl('counties.json')['meta'] else 'FAIL'}")
        pf, fl = sl("pfas.json"), sl("flood-claims.json")
        P(f"- every zcta in flood-claims.json exists in zcta.json: {ok(sorted({x['zcta'] for x in fl['rows']} - zset))}")
        P(f"- pfas pwsids not in water-systems.json (UCMR 5 includes non-community systems): {len({x['pwsid'] for x in pf['rows']} - pset)} of {len(pf['rows'])}")
        bt = __import__("collections").Counter(x.get("boundary_type", "none (no map)") for x in sw["rows"])
        P(f"\nService areas: {bt.get('provided', 0)} systems have a provided map, {bt.get('modeled', 0)} an EPA-modeled map, {bt.get('none (no map)', 0)} no map (of {len(sw['rows'])}).")
        xq = json.loads((WORK / "extras_qa.json").read_text())
        P(f"\nLater-job files QA: {json.dumps(xq)}\n")
        # what the site would show for each spot ZIP, from the website files themselves
        swi = {x["pwsid"]: x for x in sw["rows"]}; pfi = {x["pwsid"]: x for x in pf["rows"]}
        fli = {x["zcta"]: x for x in fl["rows"]}; zwi = {x["zcta"]: x for x in szw["rows"]}; shi = {x["zcta"]: x for x in sh["rows"]}
        P("### Spot checks: what the site would show (from site/ files)\n")
        for z in SPOT:
            zi = next((x for x in sz["rows"] if x["zcta"] == z), None)
            if not zi:
                P(f"**{z}** ({SPOT[z]}): not in zcta.json\n"); continue
            P(f"**{z}** ({SPOT[z]}): {zi['county_name']} County. Flood claims: {fli.get(z) or 'none on record'}. Hazards: {json.dumps(shi.get(z, {}).get('nri'))}")
            for l in zwi.get(z, {"systems": []})["systems"][:4]:
                w = swi[l["pwsid"]]
                P(f"- {w['name']} ({w['pwsid']}), {l['match']} {l.get('places') or ''} share {l.get('share')}, {w.get('boundary_type', 'no map')}, pop {w['population']:,}; phone {w.get('phone')}; "
                  f"5-yr health violations {len(w['violations_5y'])} (open: {sum(v['end'] == 'open' for v in w['violations_5y'])}); history {json.dumps(w.get('history'))}; "
                  f"lead {json.dumps(w.get('lead_copper'))}; PFAS {json.dumps(pfi.get(w['pwsid']))}")
            P("")
        bad_share = [x for x in sg["rows"] for a in ("arsenic", "fluoride", "nitrate", "sulfate", "uranium") if a in x and x[a]["wells"] < 3]
        P(f"- no contaminant shown with fewer than 3 wells: {ok(bad_share)}")
        eq = json.loads((WORK / "export_qa.json").read_text())
        P(f"\nRows: zcta {len(sz['rows'])}, water-systems {len(sw['rows'])}, zcta-water {len(szw['rows'])}, wells-grid {eq['wells_cells']} well cells + {eq['model_only_cells']} model-only cells, "
          f"tri {len(sf['tri'])}, superfund {len(sf['superfund'])}, data_centers {len(sf['data_centers'])}, zcta-hazards {len(sh['rows'])}.\n")
        P("Left out or changed in the website export:")
        P(f"- boundary_type omitted for {eq['boundary_type_omitted']} systems with no service-area map; source omitted for {eq['source_omitted']} system with no primary source code.")
        P(f"- {eq['analytes_hidden_under_3_wells']} contaminant entries hidden because fewer than 3 wells in the square were tested for them; {eq['cells_hidden_no_analyte_with_3_wells']} squares became model-only.")
        P(f"- FEMA 'Not Applicable' shown as 'No Rating' in {eq['nri_not_applicable_to_no_rating']} entries.")
        P(f"- Housing: {eq.get('zctas_housing_units_under_50')} ZCTAs have fewer than 50 housing units (site hides their shares); {eq.get('zctas_housing_null')} have no ACS housing estimate.")
        P(f"- zcta-shapes.json (TopoJSON): {json.dumps(eq.get('zcta_shapes'))}. water-boundaries.json (TopoJSON): {json.dumps(eq.get('water_topojson'))}. "
          "Ring winding was corrected after simplification so d3-geo reads every shape correctly (check with pipeline-la/topo-check-la.mjs ../site-data/NM/site, run from release/).")
        P(f"- Copper left out for {len(eq['copper_dropped'])} systems because it was not reported for the same period as lead ({ST_NAME} sends copper mainly when it exceeds the action level):\n")
        P("| pwsid | copper 90th (mg/L) | copper period end | lead period end |\n|---|---:|---|---|")
        for c in sorted(eq["copper_dropped"], key=lambda c: c["copper_period_end"], reverse=True):
            P(f'| {c["pwsid"]} | {c["copper_90th_mgl"]} | {c["copper_period_end"]} | {c["lead_period_end"]} |')
        P("")
        # New Mexico's own files
        ld, fi, og, gp = sl("lands.json"), sl("fires.json"), sl("oil-gas.json"), sl("oil-gas-points.json")
        ldi, fii, ogi = ({x["zcta"]: x for x in o["rows"]} for o in (ld, fi, og))
        fn = {x["id"]: x for x in fi["fires"]}
        wq_, lq = json.loads((WORK / "water_qa.json").read_text()), json.loads((WORK / "lands_qa.json").read_text())
        P("### New Mexico's own parts\n")
        P(f"- zctas in lands / fires / oil-gas that are not in zcta.json: {ok(sorted((set(ldi) | set(fii) | set(ogi)) - zset))}")
        P(f"- oil and gas: total {og['total']}, points file {len(gp['lat'])}: {'PASS' if og['total'] == len(gp['lat']) == len(gp['lon']) else 'FAIL'}")
        P(f"- old uranium mines and mills: {len(sf['uranium_mines'])}, by land: {json.dumps(__import__('collections').Counter(x['land'] or 'not tribal or not stated' for x in sf['uranium_mines']))}")
        P(f"- water: {json.dumps(wq_)}")
        P(f"- lands: {json.dumps(lq, ensure_ascii=False)}\n")
        P("| ZIP | Lands | Fires since 2021 | Active oil and gas wells |\n|---|---|---|---:|")
        for z in SPOT:
            P(f"| {z} | {', '.join(x['name'] for x in ldi.get(z, {}).get('lands', []))} | {', '.join(fn[i]['name'] + ' ' + str(fn[i]['year']) for i in fii.get(z, {}).get('fires', []))} | {ogi.get(z, {}).get('wells', 0)} |")
        P("")
    P("## Problems found\n")
    P(f'- Water Quality Portal wells: {qa["wells_outside_state"]} well locations fall outside {ST_NAME} (+1 km) and were dropped; {qa["quality_control_rows_dropped"]} field quality-control replicate results dropped; '
      f'{qa["same_sample_alternate_codes_collapsed"]} results collapsed where one sample had several codes for the same analyte (e.g. dissolved and total, nitrate as N and as NO3); '
      f'{qa["unparseable_values"]} results have no value ({json.dumps(qa["unparseable_by_flag"])}) and were dropped; {qa["negative_values"]} negative values; rows with an unknown code or unit dropped: {json.dumps(qa["rows_unknown_code_or_unit"])}.')
    P(f'- Results by provider organization: {json.dumps(qa["results_by_org"])}. Wells with results by analyte: {json.dumps(qa["wells_with_results_by_analyte"])}. Newest year by analyte: {json.dumps(qa["newest_year_by_analyte"])}. Results by decade: {json.dumps(qa["results_by_decade"])}.')
    P(f'- Coordinate datums of well locations: {json.dumps(qa["station_datums"])} (all read as NAD83; a NAD27 shift of tens of metres does not matter on a 10 km grid).')
    P(f'- Non-detects by analyte (flag counts): {json.dumps(qa["flags"])}. Non-detects whose detection limit is above the main yardstick: {qa["nondetects_with_limit_above_yardstick"]}.')
    P(f'- Units by code: {json.dumps(qa["units_by_code"])}.')
    P(f'- Grid privacy: {qa["cells_dropped_under_3_wells"]} cells with fewer than 3 wells were not published.')
    P("- ECHO LCR has rows with monitoring periods ending in the future (ignored).")
    P("- FEMA NRI application is retired; tract data frozen at v1.20 (Dec 2025).")
    P("- PM2.5 and NRI use tract-to-ZCTA AREA weights, not population weights.")
    P("- CDC PM2.5 source swaps its latitude/longitude fields; joined by tract ID only.")
    P("- OSM data centers are volunteer-mapped and incomplete; many have no operator tag.")
    (OUT / "BUILD-REPORT.md").write_text("\n".join(L) + "\n")
    print(f"  wrote site-data/{ST}/BUILD-REPORT.md; total {tot/1e6:.2f} MB raw, {totgz/1e6:.2f} MB gzip")



if __name__ == "__main__":
    main()
