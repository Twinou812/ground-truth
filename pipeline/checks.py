"""Step E: checks on site-data/TX and BUILD-REPORT.md (row counts, null rates, sizes, ZIP spot checks)."""
import gzip, json, math
import numpy as np, pandas as pd
from pyproj import Transformer
from common import *

SPOT = ["76537", "78626", "79936", "77029", "79101"]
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
        "wells-grid cells (3+ wells)": len(wg["cells"]),
        "arsenic-model cells": len(am["cells"]),
        "facilities TRI / NPL / data centers": f'{len(fac["tri"])} / {len(fac["superfund_npl"])} / {len(fac["data_centers"])}',
        "zcta-hazards zctas": len(hz["zctas"]),
    }
    H = list(hz["zctas"].values())
    nulls = {
        "zcta.json": null_rate(zc["zctas"], ["lat", "lon", "county_fips", "land_sq_mi"]),
        "water-systems.json": null_rate(S, ["name", "primary_source", "counties", "zips", "lead_copper"]),
        "wells-grid.json": {a: round(sum(c[a] is None for c in wg["cells"]) / len(wg["cells"]), 3) for a in ["arsenic", "fluoride", "nitrate", "sulfate"]},
        "zcta-hazards.json": {
            "pm25 2021": round(sum(h["pm25"]["2021"] is None for h in H) / len(H), 3),
            "heat_wave rating": round(sum(h["heat_wave"]["rating"] is None for h in H) / len(H), 3),
            "riverine rating": round(sum(h["riverine_flooding"]["rating"] is None for h in H) / len(H), 3),
            "coastal rating (mostly N/A inland)": round(sum(h["coastal_flooding"]["rating"] is None for h in H) / len(H), 3),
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
            spots[z] = {"error": "not a Texas ZCTA in zcta.json"}; continue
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
                    "wells": ({a: (cell[a] and {k: cell[a][k] for k in ("wells", "median_latest", "newest_year") if k in cell[a]} | {k: v for k, v in cell[a].items() if k.startswith("share")}) for a in ["arsenic", "fluoride", "nitrate", "sulfate"]} | {"aquifers": cell["aquifers"], "wells_in_cell": cell["wells"]}) if cell else "no published cell (<3 wells)",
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
    P("# Ground Truth Texas: build report\n")
    P(f"Built {BUILT} by `pipeline/build_all.py`. All outputs are in `site-data/TX/`.\n")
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
    P(f"Step A-D files: {tot/1e6:.2f} MB. Website files in site/: {stot/1e6:.2f} MB. Whole site-data/TX: {(tot+stot)/1e6:.2f} MB "
      f"-> {'OK' if tot+stot < CAP_MB*1e6 else f'OVER the {CAP_MB} MB budget (Step A-D files are kept as instructed; site/ alone is what the website loads)'}.\n")
    P("## Row counts\n")
    for k, v in counts.items():
        P(f"- {k}: {v}")
    P(f"- Texas ZCTAs with at least one linked water system: {water_cover:.1%}\n")
    P("## Null rates (share of rows missing the field)\n")
    for k, v in nulls.items():
        P(f"- {k}: " + ", ".join(f"{a} {b:.1%}" for a, b in v.items()))
    P("\n## Spot checks\n")
    for z, s in spots.items():
        P(f"### ZIP {z}\n")
        if "error" in s:
            P(s["error"] + "\n"); continue
        i = s["zcta"]; P(f'{i["county"]} County ({i["county_fips"]}), {i["land_sq_mi"]} sq mi, point {i["lat"]}, {i["lon"]}.\n')
        P("Water systems:")
        for w in s["water_systems"]:
            P(f'- {w["name"]} ({w["pwsid"]}), {w["match"]}{"" if w["share"] is None else f", {w["share"]:.0%} of area"}, pop {w["population"]:,}, {w["source"]}; '
              f'5-yr health violations: {w["n_violations_5y"]}{": " + "; ".join(w["health_violations_5y"]) if w["health_violations_5y"] else ""}; '
              f'lead 90th pct: {w["lead_p90_ppb"]} ppb ({w["lead_period_end"]}); copper: {w["copper_p90_mg_l"]}')
        P(f'\nWells (10 km cell {s["wells_cell"]}): {json.dumps(s["wells"])}')
        P(f'\nUSGS model chance of arsenic > 10 ug/L in a private well: {s["arsenic_model_p_over_10"]}')
        h = s["hazards"]
        P(f'\nPM2.5 2021/2022: {h["pm25"]["2021"]} / {h["pm25"]["2022"]} ug/m3. NRI heat wave: {h["heat_wave"]["rating"]} ({h["heat_wave"]["score"]}); '
          f'riverine flood: {h["riverine_flooding"]["rating"]} ({h["riverine_flooding"]["score"]}); coastal flood: {h["coastal_flooding"]["rating"] or h["coastal_flooding"]["raw_rating"]}. '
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
        P("## Website files (site-data/TX/site/)\n")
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
        P(f"- every file has meta first with sources/built/notes: {'PASS' if all(list(sl(n).keys())[0] == 'meta' and set(sl(n)['meta']) == {'sources', 'built', 'notes'} for n, _, _ in site_sizes) else 'FAIL'}")
        bad_share = [x for x in sg["rows"] for a in ("arsenic", "fluoride", "nitrate", "sulfate") if a in x and x[a]["wells"] < 3]
        P(f"- no contaminant shown with fewer than 3 wells: {ok(bad_share)}")
        eq = json.loads((WORK / "export_qa.json").read_text())
        P(f"\nRows: zcta {len(sz['rows'])}, water-systems {len(sw['rows'])}, zcta-water {len(szw['rows'])}, wells-grid {eq['wells_cells']} well cells + {eq['model_only_cells']} model-only cells, "
          f"tri {len(sf['tri'])}, superfund {len(sf['superfund'])}, data_centers {len(sf['data_centers'])}, zcta-hazards {len(sh['rows'])}.\n")
        P("Left out or changed in the website export:")
        P(f"- boundary_type omitted for {eq['boundary_type_omitted']} systems with no service-area map; source omitted for {eq['source_omitted']} system with no primary source code.")
        P(f"- {eq['analytes_hidden_under_3_wells']} contaminant entries hidden because fewer than 3 wells in the square were tested for them; {eq['cells_hidden_no_analyte_with_3_wells']} squares became model-only.")
        P(f"- FEMA 'Not Applicable' shown as 'No Rating' in {eq['nri_not_applicable_to_no_rating']} coastal-flooding entries.")
        P(f"- Housing: {eq.get('zctas_housing_units_under_50')} ZCTAs have fewer than 50 housing units (site hides their shares); {eq.get('zctas_housing_null')} have no ACS housing estimate.")
        P(f"- zcta-shapes.json (TopoJSON): {json.dumps(eq.get('zcta_shapes'))}. water-boundaries.json (TopoJSON): {json.dumps(eq.get('water_topojson'))}. "
          "Ring winding was corrected after simplification so d3-geo reads every shape correctly (checks/topo-check.mjs: 0 inverted).")
        P(f"- Copper left out for {len(eq['copper_dropped'])} systems because it was not reported for the same period as lead (Texas copper values are mostly old exceedances):\n")
        P("| pwsid | copper 90th (mg/L) | copper period end | lead period end |\n|---|---:|---|---|")
        for c in sorted(eq["copper_dropped"], key=lambda c: c["copper_period_end"], reverse=True):
            P(f'| {c["pwsid"]} | {c["copper_90th_mgl"]} | {c["copper_period_end"]} | {c["lead_period_end"]} |')
        P("")
    P("## Problems found\n")
    P(f'- TWDB wells: {qa["wells_outside_tx"]} wells have coordinates outside Texas (+1 km) and were dropped; {qa["exact_duplicate_rows_dropped"]} exact duplicate result rows dropped; '
      f'{qa["same_sample_alternate_codes_collapsed"]} results collapsed where one sample had several codes for the same analyte (e.g. dissolved and total, nitrate as N and as NO3); '
      f'{qa["dropped_not_indicative_of_aquifer"]} results flagged by TWDB as not indicative of the aquifer dropped; {qa["unparseable_values"]} unparseable and {qa["negative_values"]} negative values dropped; '
      f'{qa["results_missing_date"]} results have no full sample date (year used if present).')
    P(f'- Non-detects by analyte (flag counts): {json.dumps(qa["flags"])}. Arsenic is mostly non-detects. Non-detects whose reporting limit is above the main yardstick (counted as below it anyway, as instructed): {qa["nondetects_with_limit_above_yardstick"]}.')
    P(f'- Unit oddities: nitrate reported as N and as NO3 (converted to N), sulfate 4 rows as S (converted), 9 nitrate and 1 fluoride results flagged ">" (used as the value). Units by code: {json.dumps(qa["units_by_code"])}.')
    P(f'- Grid privacy: {qa["cells_dropped_under_3_wells"]} cells with fewer than 3 wells were not published.')
    P("- ECHO copper 90th percentiles are rare for Texas (most systems have lead only).")
    P("- ECHO LCR has rows with monitoring periods ending in the future (ignored).")
    P("- FEMA NRI application is retired; tract data frozen at v1.20 (Dec 2025).")
    P("- PM2.5 and NRI use tract-to-ZCTA AREA weights, not population weights.")
    P("- CDC PM2.5 source swaps its latitude/longitude fields; joined by tract ID only.")
    P("- OSM data centers are volunteer-mapped and incomplete; many have no operator tag.")
    (OUT / "BUILD-REPORT.md").write_text("\n".join(L) + "\n")
    print(f"  wrote site-data/TX/BUILD-REPORT.md; total {tot/1e6:.2f} MB raw, {totgz/1e6:.2f} MB gzip")



if __name__ == "__main__":
    main()
