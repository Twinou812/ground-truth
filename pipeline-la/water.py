"""Step B: public water systems.

Outputs water-systems.json, water-boundaries.geojson (or per-county split), zcta-water.json.
Scope: active (PWS_ACTIVITY_CODE == 'A') community water systems (PWS_TYPE_CODE == 'CWS') with the state's PWSID prefix (LA).
"""
import datetime as dt, zipfile
import pandas as pd, geopandas as gpd
from common import *

TODAY = pd.Timestamp(BUILT)
FIVE_Y = TODAY - pd.DateOffset(years=5)
SOURCE = {"GW": "Groundwater", "SW": "Surface water", "GWP": "Purchased groundwater",
          "SWP": "Purchased surface water", "GU": "Groundwater under influence of surface water",
          "GUP": "Purchased groundwater under influence of surface water"}
# Violations EPA calls health-based that aren't about anything found in water. pipeline/rule_names.py gives them to files already built.
NOT_WATER = {("5200", "2E"): "Pipe list, late or not made public (not a lead test)",
             ("0400", "12"): "Operator license rule (about staffing, not a water test)"}
# plain-English names for contaminant codes that are acronyms or rule names in EPA's reference table
PLAIN = {"2950": "Total trihalomethanes (disinfection byproduct)", "2456": "Haloacetic acids (disinfection byproduct)",
         "5200": "Lead and copper (rule requirements)", "5000": "Lead and copper (rule requirements)",
         "4000": "Gross alpha radioactivity", "4010": "Radium-226 and -228 (radioactive)", "4006": "Uranium",
         "8000": "Coliform bacteria (total coliform rule)", "3100": "Coliform bacteria", "3014": "E. coli bacteria",
         "0800": "Surface water treatment (Long Term 2 rule)", "0300": "Surface water treatment (interim enhanced rule)",
         "0200": "Surface water treatment", "0700": "Groundwater rule (treatment/source problems)",
         "0400": "Disinfection byproducts rule (treatment)", "0999": "Chlorine (disinfectant)", "1040": "Nitrate", "1041": "Nitrite",
         "1038": "Nitrate + nitrite"}
ISSUE = {"arsenic": {"1005"}, "fluoride": {"1025"}, "nitrate": {"1040", "1041", "1038"}}
D = "%m/%d/%Y"


def main():
    echo_p, echo_row = raw("SDWA_latest_downloads.zip")
    b_p, b_row = raw(f"water_system_boundaries_{ST}.geojson")
    z = zipfile.ZipFile(echo_p)
    rd = lambda n, **k: pd.read_csv(z.open(n), dtype=str, encoding="latin-1", **k)
    tx = lambda df: df[df.PWSID.str.startswith(ST, na=False)]

    ref = rd("SDWA_REF_CODE_VALUES.csv")
    cname = ref[ref.VALUE_TYPE == "CONTAMINANT_CODE"].set_index("VALUE_CODE").VALUE_DESCRIPTION.to_dict()
    rname = ref[ref.VALUE_TYPE == "RULE_CODE"].set_index("VALUE_CODE").VALUE_DESCRIPTION.to_dict()
    def plain(c):
        if c in PLAIN:
            return PLAIN[c]
        n = (cname.get(c) or c or "").strip()
        return n.capitalize() if n.isupper() else n

    def germ_name(row):
        # Under the Revised Total Coliform Rule, EPA files an E. coli MCL violation as contaminant 8000 with
        # violation code 1A (code 3014 is only used for source-water monitoring). Name it E. coli so the app
        # can tell it apart from coliform treatment-technique violations (2A-2D).
        if row.CONTAMINANT_CODE == "8000" and row.VIOLATION_CODE == "1A":
            return "E. coli bacteria (total coliform rule)"
        return NOT_WATER.get((row.CONTAMINANT_CODE, row.VIOLATION_CODE)) or plain(row.CONTAMINANT_CODE)

    pws = tx(rd("SDWA_PUB_WATER_SYSTEMS.csv"))
    pws = pws[(pws.PWS_TYPE_CODE == "CWS") & (pws.PWS_ACTIVITY_CODE == "A")].copy()
    ids = set(pws.PWSID)

    geo = tx(rd("SDWA_GEOGRAPHIC_AREAS.csv"))
    geo = geo[geo.PWSID.isin(ids)]
    counties = geo.dropna(subset=["COUNTY_SERVED"]).groupby("PWSID").COUNTY_SERVED.apply(lambda s: sorted(set(s.str.strip().str.title())))
    zips = geo.dropna(subset=["ZIP_CODE_SERVED"]).groupby("PWSID").ZIP_CODE_SERVED.apply(lambda s: sorted(set(s.str[:5])))

    # health-based violations begun in the last 5 years.
    # The raw file has one row per (violation, enforcement action), so a violation repeats once per action.
    # EPA reuses VIOLATION_IDs between systems: one violation = one (PWSID, VIOLATION_ID) pair (see README).
    v = tx(rd("SDWA_VIOLATIONS_ENFORCEMENT.csv", usecols=["PWSID", "VIOLATION_ID", "IS_HEALTH_BASED_IND", "CONTAMINANT_CODE",
                                                          "RULE_CODE", "VIOLATION_CODE", "NON_COMPL_PER_BEGIN_DATE", "NON_COMPL_PER_END_DATE",
                                                          "VIOLATION_STATUS", "CALCULATED_RTC_DATE"]))
    v = v[(v.IS_HEALTH_BASED_IND == "Y") & v.PWSID.isin(ids)].drop_duplicates(["PWSID", "VIOLATION_ID"])
    v["begin"] = pd.to_datetime(v.NON_COMPL_PER_BEGIN_DATE, format=D, errors="coerce")
    v = v[v.begin >= FIVE_Y].sort_values(["begin", "VIOLATION_ID"], ascending=False, kind="mergesort")
    iso = lambda s: pd.to_datetime(s, format=D, errors="coerce").strftime("%Y-%m-%d") if isinstance(s, str) else None
    viol = {}
    for row in v.itertuples():
        rtc = row.VIOLATION_STATUS in ("Resolved", "Archived")
        viol.setdefault(row.PWSID, []).append({
            "contaminant": germ_name(row), "contaminant_code": row.CONTAMINANT_CODE,
            "rule": rname.get(row.RULE_CODE, row.RULE_CODE), "begin": row.begin.strftime("%Y-%m-%d"),
            "end": iso(row.NON_COMPL_PER_END_DATE) if rtc else "open",
            "returned_to_compliance": rtc, "rtc_date": iso(row.CALCULATED_RTC_DATE), "status": row.VIOLATION_STATUS})

    # lead & copper 90th percentile: latest monitoring period per system
    lcr = tx(rd("SDWA_LCR_SAMPLES.csv"))
    lcr = lcr[lcr.PWSID.isin(ids)].copy()
    lcr["end"] = pd.to_datetime(lcr.SAMPLING_END_DATE, format=D, errors="coerce")
    lcr["val"] = pd.to_numeric(lcr.SAMPLE_MEASURE, errors="coerce")
    units = lcr.groupby("CONTAMINANT_CODE").UNIT_OF_MEASURE.unique().to_dict()
    future = int((lcr.end > TODAY).sum())
    lcr = lcr[lcr.end <= TODAY]   # monitoring periods that have ended. Not always the newest result: pipeline/lead.py puts that into the app's data
    # latest ended period per (system, contaminant). Ties on the end date (about 200 Texas cases: two reports for the
    # same period) are broken by the later period start, then the later SAR_ID (EPA's newer record), so the pick is
    # the same on every run. check_violations.py uses the same rule.
    lcr["start"] = pd.to_datetime(lcr.SAMPLING_START_DATE, format=D, errors="coerce")
    lcr["sar"] = pd.to_numeric(lcr.SAR_ID, errors="coerce")
    latest = (lcr.sort_values(["end", "start", "sar"], kind="mergesort", na_position="first")
              .groupby(["PWSID", "CONTAMINANT_CODE"]).tail(1).set_index(["PWSID", "CONTAMINANT_CODE"]))

    def lc(p):
        out = {}
        if (p, "PB90") in latest.index:
            x = latest.loc[(p, "PB90")]
            out.update(lead_p90_ppb=r(x.val * 1000, 1), lead_period_end=x.end.strftime("%Y-%m-%d"),
                       lead_above_15ppb=bool(x.val * 1000 > 15))
        if (p, "CU90") in latest.index:
            x = latest.loc[(p, "CU90")]
            out.update(copper_p90_mg_l=r(x.val, 3), copper_period_end=x.end.strftime("%Y-%m-%d"),
                       copper_above_1_3=bool(x.val > 1.3))
        return out or None

    cu = lcr[lcr.CONTAMINANT_CODE == "CU90"].dropna(subset=["val"])
    cu_note = (f"{len(cu)} copper 90th-percentile rows for {cu.PWSID.nunique()} systems; {(cu.val <= 1.3).mean():.0%} are at or below the 1.3 mg/L action level, "
               f"newest period end {cu.end.max():%Y-%m-%d}. " + (f"{ST_NAME} appears to send EPA copper 90th percentiles only when they exceed the action level, so missing copper usually means no exceedance was reported, not that copper is unknown; always show copper_period_end."
               if (cu.val <= 1.3).mean() < 0.05 else "Missing copper means EPA has no copper 90th percentile for the system.")) if len(cu) else "no copper 90th percentiles reported."

    # boundaries
    b = gpd.read_file(b_p)
    b = b[b.PWSID.isin(ids)]
    btype = {}
    for row in b.itertuples():
        mm = row.Model_Method.strip() if isinstance(row.Model_Method, str) else ""
        dp = row.Data_Provider_Type.strip().lower() if isinstance(row.Data_Provider_Type, str) else ""
        btype[row.PWSID] = ("modeled" if mm else "utility_mapped" if dp == "water utility" else
                            "local_mapped" if dp == "local" else "state_mapped")

    # ZCTA overlap (also used for zips when ECHO lists none)
    zc = gpd.read_file(WORK / "zcta_st.gpkg")
    zc["zarea"] = zc.area
    ba = b[["PWSID", "geometry"]].to_crs(ALBERS)
    ba["geometry"] = ba.make_valid()
    ov = gpd.overlay(zc, ba, how="intersection", keep_geom_type=True)
    ba["sarea"] = ba.area
    ov = ov.join(ba.set_index("PWSID").sarea, on="PWSID")
    ov["share"] = ov.area / ov.zarea
    ov["sys_share"] = ov.area / ov.sarea
    ov = ov[(ov.share >= 0.005) | (ov.sys_share >= 0.05)]   # drop slivers relative to both shapes
    ov_zips = ov.groupby("PWSID").zcta.apply(lambda x: sorted(set(x)))
    echo_zip_rows = int(geo.ZIP_CODE_SERVED.notna().sum())

    systems = []
    for p in pws.sort_values("PWSID").itertuples():
        vs = viol.get(p.PWSID, [])
        codes = {x["contaminant_code"] for x in vs}
        systems.append({
            "pwsid": p.PWSID, "name": (p.PWS_NAME or "").strip(), "population": int(p.POPULATION_SERVED_COUNT or 0),
            "primary_source": SOURCE.get(p.PRIMARY_SOURCE_CODE, p.PRIMARY_SOURCE_CODE),
            "counties": counties.get(p.PWSID, []),
            "zips": zips.get(p.PWSID) or ov_zips.get(p.PWSID, []),
            "zips_source": "echo" if p.PWSID in zips.index else ("boundary_overlap" if p.PWSID in ov_zips.index else None),
            "boundary_type": btype.get(p.PWSID, "none"),
            "violations_5y": vs, "lead_copper": lc(p.PWSID),
            **{f"has_{k}_issue": bool(codes & c) for k, c in ISSUE.items()}})

    srcs = [source_entry(echo_row, "EPA ECHO SDWA data download (national zip)",
                         {"data_as_of": pws.SUBMISSIONYEARQUARTER.max()}),
            source_entry(b_row, f"EPA Community Water System Service Area Boundaries (v3 FeatureServer, {ST_NAME})")]
    m = meta(f"{ST_NAME} community water systems", srcs, [
        f"Scope: active community water systems (homes served year-round) with {ST_NAME} PWSIDs.",
        "violations_5y: health-based violations whose noncompliance began on or after " + FIVE_Y.strftime("%Y-%m-%d") + "; one entry per violation, i.e. per (PWSID, VIOLATION_ID): EPA reuses violation IDs between systems, and the raw file repeats a violation once per enforcement action.",
        "end = 'open' when EPA status is Unaddressed or Addressed (not yet returned to compliance); otherwise the noncompliance period end date.",
        "Coliform rule (contaminant 8000): violation code 1A (E. coli maximum contaminant level) is named 'E. coli bacteria (total coliform rule)'; treatment-technique codes 2A-2D stay 'Coliform bacteria (total coliform rule)'.",
        "Lead and Copper Rule Revisions (contaminant 5200): violation code 2E is the list of pipes due October 16, 2024, late or not made public, and has its own name. It is not a lead test.",
        "has_arsenic/fluoride/nitrate_issue = at least one of those health-based violations in the 5-year window (nitrate includes nitrite and nitrate+nitrite). Not based on raw sample results.",
        "lead_copper: latest ended monitoring period's 90th-percentile value. EPA reports lead in mg/L; converted to ppb (x1000). Action levels 15 ppb lead, 1.3 mg/L copper.",
        f"Copper: {cu_note} {future} LCR rows with future period end dates were ignored.",
        f"zips: {ST_NAME} lists {echo_zip_rows} ZIP_CODE_SERVED rows for these systems in ECHO. zips = those ECHO ZIPs when a system lists any (zips_source=echo); otherwise ZCTAs the service-area polygon overlaps (at least 0.5% of the ZCTA or 5% of the service area; zips_source=boundary_overlap). Systems with neither have no zips.",
        f"LCR units seen: {{{', '.join(f'{k}: {list(u)}' for k, u in units.items())}}}",
        "boundary_type: state_mapped (state agency or unlabelled provider), local_mapped (local government map), utility_mapped (lead service line inventory map), modeled (EPA model), none (no polygon).",
        "Population is as reported to EPA by the system."], count=len(systems))
    write_json("water-systems.json", {"meta": m, "systems": systems})

    # boundary polygons
    bb = b[["PWSID", "geometry"]].rename(columns={"PWSID": "pwsid"}).to_crs(WGS84)
    bb["geometry"] = bb.simplify(0.002, preserve_topology=True).make_valid()
    bb = bb[~bb.geometry.is_empty]
    bb = bb[bb.geom_type.isin(["Polygon", "MultiPolygon"]) | bb.geometry.apply(lambda g: g.geom_type == "GeometryCollection")]
    bb["geometry"] = bb.geometry.apply(lambda g: g if g.geom_type != "GeometryCollection" else
                                       __import__("shapely").ops.unary_union([p for p in g.geoms if p.area > 0]))
    bm = meta(f"{ST_NAME} community water system service areas", srcs[1:], [
        "Polygons carry pwsid only; join to water-systems.json.",
        "Simplified to ~0.002 degree (~200 m) and repaired with make_valid; for display, not legal boundaries.",
        "Some boundaries are modeled by EPA; see boundary_type in water-systems.json."], count=len(bb),
        invalid_after_repair=int((~bb.is_valid).sum()))
    fc = geojson_fc(bb, bm, precision=5)
    p = write_json("water-boundaries.geojson", fc)
    if p.stat().st_size > 8e6:
        print("  over 8 MB: splitting by county")
        p.unlink()
        split_by_county(bb, bm)

    # ZCTA <-> water system
    listed = zips.explode().reset_index().rename(columns={"ZIP_CODE_SERVED": "zcta"})
    out = {}
    for row in ov.sort_values("share", ascending=False).itertuples():
        out.setdefault(row.zcta, []).append({"pwsid": row.PWSID, "share": r(row.share, 3), "match": "boundary"})
    for row in listed.itertuples():
        if row.zcta in set(zc.zcta) and row.PWSID not in {x["pwsid"] for x in out.get(row.zcta, [])}:
            out.setdefault(row.zcta, []).append({"pwsid": row.PWSID, "share": None, "match": "zip_listed"})
    zm = meta(f"Water systems by {ST_NAME} ZCTA", srcs, [
        "match=boundary: service-area polygon overlaps the ZCTA; share = overlap area / ZCTA area (EPSG:5070 equal-area). Overlaps are kept if they cover at least 0.5% of the ZCTA or at least 5% of the service area (so small systems inside big ZCTAs are kept); smaller ones are dropped as slivers.",
        f"match=zip_listed: the system lists this ZIP in ECHO ZIP_CODE_SERVED but its polygon does not overlap (or it has no polygon). {ST_NAME} systems list ZIPs for {len(zips)} systems.",
        "share uses the ZCTA polygon (cartographic, includes some water); shares can sum above 1 where service areas overlap.",
        "Homes on private wells are not served by any system; a ZCTA with low total share may have many well users."],
        zctas_with_any=len(out), zctas_total=len(zc))
    write_json("zcta-water.json", {"meta": zm, "zctas": out})


def split_by_county(bb, bm):
    co_p, _ = raw("cb_2024_us_county_500k")
    cty = gpd.read_file(f"zip://{co_p}")
    cty = cty[cty.STATEFP == ST_FIPS].to_crs(WGS84)
    j = gpd.sjoin(bb, cty[["GEOID", "NAME", "geometry"]], predicate="intersects")
    index = {}
    for fips, g in j.groupby("GEOID"):
        name = f"water-boundaries/{fips}.geojson"
        write_json(name, geojson_fc(g[["pwsid", "geometry"]], {**bm, "county_fips": fips}, precision=5))
        index[fips] = {"county": g.NAME.iloc[0], "file": name, "count": len(g)}
    write_json("water-boundaries/index.json", {"meta": {**bm, "notes": bm["notes"] + ["Split per county; a system crossing counties appears in each."]}, "counties": index})


if __name__ == "__main__":
    main()
