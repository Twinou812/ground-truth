"""Step B: public water systems.

Outputs water-systems.json, water-boundaries.geojson, zcta-water.json and water_qa.json.
Scope: active (PWS_ACTIVITY_CODE == 'A') community water systems (PWS_TYPE_CODE == 'CWS') that split.py gives this state: numbers with the
state's letters, and systems on tribal land, which EPA numbers another way.
Systems EPA's service map leaves out are tied to ZIP areas by the state's table (lands.py) or by their town (by_town.py). The rest are listed, never dropped.
"""
from collections import defaultdict
import pandas as pd, geopandas as gpd
import by_town
from by_people import shares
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
    _, echo_row = raw("SDWA_latest_downloads.zip")
    b_p, b_row = raw(f"water_system_boundaries_{ST}.geojson")
    t_p, t_row = raw_or_none("water_system_boundaries_tribal_US.geojson")
    rd = lambda n, **k: pd.read_csv(split_csv(n), dtype=str, encoding="utf-8", **k)

    ref = pd.read_csv(SPLIT / "ref.csv", dtype=str, encoding="latin-1")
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

    pws = rd("pws.csv")
    pws = pws[(pws.PWS_TYPE_CODE == "CWS") & (pws.PWS_ACTIVITY_CODE == "A")].copy()
    pws["PWS_NAME"], pws["POPULATION_SERVED_COUNT"] = pws.PWS_NAME.fillna(""), pws.POPULATION_SERVED_COUNT.fillna("0")
    ids = set(pws.PWSID)

    geo = rd("geo.csv")
    geo = geo[geo.PWSID.isin(ids)]
    gather = lambda col, fn: pd.Series({p: sorted(set(fn(g))) for p, g in geo.dropna(subset=[col]).groupby("PWSID")[col]}, dtype=object)
    said_counties = gather("COUNTY_SERVED", lambda s: s.str.strip().str.title())
    zips = gather("ZIP_CODE_SERVED", lambda s: s.str[:5])

    # what EPA's record says each tribal system serves: kept for checking tribal_places.csv, not published
    tg = geo[geo.PWSID.map(is_tribal)]
    (WORK / "tribal_records.json").write_text(json.dumps({p: {c: sorted(set(g[c].dropna())) for c in ("CITY_SERVED", "COUNTY_SERVED", "TRIBAL_CODE", "STATE_SERVED", "ZIP_CODE_SERVED")}
                                                          for p, g in tg.groupby("PWSID")}, indent=1))

    # health-based violations begun in the last 5 years.
    # The raw file has one row per (violation, enforcement action), so a violation repeats once per action.
    # EPA reuses VIOLATION_IDs between systems: one violation = one (PWSID, VIOLATION_ID) pair (see README).
    v = rd("violations.csv", usecols=["PWSID", "VIOLATION_ID", "IS_HEALTH_BASED_IND", "CONTAMINANT_CODE",
                                                          "RULE_CODE", "VIOLATION_CODE", "NON_COMPL_PER_BEGIN_DATE", "NON_COMPL_PER_END_DATE",
                                                          "VIOLATION_STATUS", "CALCULATED_RTC_DATE"])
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
    lcr = rd("lcr.csv")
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

    # boundaries: the state's own numbers, and the systems on tribal land from EPA's national map
    b = gpd.read_file(b_p) if b_p.stat().st_size > 100 else None      # an empty list of features is shorter than that
    if t_p and ST not in ("NM",):
        t = gpd.read_file(t_p)
        t = t[t.PWSID.isin(ids)]
        if b is not None:
            t = t[~t.PWSID.isin(set(b.PWSID))]
        b = t if b is None else pd.concat([b, t], ignore_index=True) if len(t) else b
    if b is None:
        b = gpd.GeoDataFrame({"PWSID": [], "Model_Method": [], "Data_Provider_Type": []}, geometry=[], crs=WGS84)
    b = b[b.PWSID.isin(ids)]
    doubled = sorted(b.PWSID[b.PWSID.duplicated()].unique())
    # EPA's map can put a system in the wrong place (on Dec 25, 2026 it drew Louisiana's Tunica-Biloxi system in New Mexico, and Taos Pueblo in the
    # next county). A tribal system's area that comes nowhere near tribal land isn't used, and neither is any area wholly outside the state.
    ba0 = b.to_crs(ALBERS)
    ba0["geometry"] = ba0.make_valid()
    stshape = state_shape()
    out_of_state = sorted(set(ba0[~ba0.intersects(stshape.buffer(2000))].PWSID))
    off_land = []
    if (WORK / "tribal_land.gpkg").exists():
        tland = gpd.read_file(WORK / "tribal_land.gpkg").to_crs(ALBERS).buffer(2000).union_all()
        tb = ba0[ba0.PWSID.map(is_tribal)].copy()
        tb["on"] = tb.intersection(tland).area / tb.area
        off_land = sorted(set(tb[tb["on"] < 0.05].PWSID))
        for x in tb[tb["on"] < 0.05].to_crs(WGS84).itertuples():      # where EPA drew it, so a person can see that it's wrong
            c = x.geometry.representative_point()
            print(f"  map not used: {x.PWSID}, drawn near {c.y:.3f}, {c.x:.3f}, {gpd.GeoSeries([c], crs=WGS84).to_crs(ALBERS).distance(tland).iloc[0] / 1000 + 2:.0f} km from the nearest tribal land")
    if out_of_state:
        print(f"  map not used: {len(out_of_state)} areas drawn outside {ST_NAME}: {out_of_state[:20]}")
    # And an area can be drawn in the wrong county: EPA's computer model put Franklin Parish's Turkey Creek system on the village of Turkey Creek, 124 km
    # away. A modeled area more than 8 km from every county EPA's own record gives isn't used. Nor is one from a state or utility that is more than 25 km
    # away: Mississippi's map has Calhoun City, in Calhoun County, 219 km south, at a place called Calhoun. The ZIP codes a system gave EPA decide where
    # there are any. A system that serves nobody directly (a wholesaler's plant or well field can be in another county) is only listed.
    cty, _ = counties()
    here = {}
    for x in cty[cty.STATEFP == ST_FIPS].itertuples():
        here.setdefault(county_key(x.NAME), []).append(x.geometry)
    people = dict(zip(pws.PWSID, pws.POPULATION_SERVED_COUNT.astype(float)))
    far_off, far_kept, far_rows = [], [], []
    is_model = lambda v_: isinstance(v_, str) and bool(v_.strip())
    ba0["model"] = ba0.Model_Method.map(is_model) if "Model_Method" in ba0 else False
    told = defaultdict(set)              # the ZIP codes a system in EPA's PFAS testing said it serves
    with open(split_csv("ucmr_zips.csv"), encoding="utf-8", newline="") as f:
        for r_ in csv.DictReader(f):
            told[r_["PWSID"]].add(r_["ZIP"])
    zg = gpd.read_file(WORK / "zcta_st.gpkg").set_index("zcta").geometry
    # EPA's county can be the wrong one, too: it puts Nunam Iqua, Alaska, in the next census area. A map a state or utility drew at the one town
    # EPA's record says the system serves stays. (Not the town in its name: Mississippi's map puts Magnolia Water Association at another Magnolia.)
    spots = defaultdict(list)
    for t in json.loads((SITE / "towns.json").read_text(encoding="utf-8"))["rows"]:
        spots[by_town.key(t["name"])].append((t["lon"], t["lat"]))
    serves = {p: {by_town.served(c)[0] for c in g} for p, g in geo.dropna(subset=["CITY_SERVED"]).groupby("PWSID").CITY_SERVED}
    mr = HERE / "places" / f"map_right-{ST}.csv"        # maps a person found to be right though EPA's county says otherwise
    sure = {r_["pwsid"] for r_ in csv.DictReader(open(mr, encoding="utf-8"))} if mr.exists() else set()

    def at_its_town(p, g):
        one = [spots[k][0] for k in serves.get(p, ()) if len(spots.get(k, ())) == 1]
        return bool(one) and gpd.GeoSeries(gpd.points_from_xy(*zip(*one)), crs=WGS84).to_crs(ALBERS).distance(g).min() < 10000

    check = ba0[~ba0.PWSID.isin(set(off_land) | set(out_of_state)) & ~ba0.PWSID.map(is_tribal)].copy()
    check["km"] = [min((g.distance(h) for c in said_counties.get(p, []) for k in county_keys(c, here) for h in here[k]), default=0) / 1000 for p, g in zip(check.PWSID, check.geometry)]
    for x in check.sort_values("km").drop_duplicates("PWSID").sort_values("PWSID").itertuples():      # a system drawn in two pieces goes by the nearer one
        said, km = said_counties.get(x.PWSID, []), x.km
        if km > 8:
            mine = [zg[q] for q in told[x.PWSID] if q in zg.index]
            fits = any(x.geometry.distance(g) < 1000 for g in mine) if mine else None
            use = not people.get(x.PWSID) or (fits if fits is not None else not x.model and (km <= 25 or at_its_town(x.PWSID, x.geometry))) or x.PWSID in sure
            (far_kept if use else far_off).append(x.PWSID)
            far_rows.append({"pwsid": x.PWSID, "people": int(people.get(x.PWSID) or 0), "km": round(km), "county": "; ".join(said), "drawn_by": "EPA's model" if x.model else "a state or utility",
                             "zips_it_gave_epa": "" if fits is None else "where it is drawn" if fits else "somewhere else", "used": "yes" if use else "no"})
            c = gpd.GeoSeries([x.geometry.representative_point()], crs=ALBERS).to_crs(WGS84).iloc[0]
            print(f"  {'map kept, look at it' if use else 'map not used'}: {x.PWSID}, {people.get(x.PWSID, 0):.0f} people, drawn near {c.y:.3f}, {c.x:.3f}, {km:.0f} km from {', '.join(said)} (EPA's record); {'EPA model' if x.model else 'a state or utility map'}" + ("" if fits is None else f"; the ZIP codes it gave EPA are {'there' if fits else 'somewhere else'}"))
    (WORK / "far_maps.json").write_text(json.dumps(far_rows))
    mw = HERE / "places" / f"map_wrong-{ST}.csv"       # areas a person found to be in the wrong place, though they pass the checks above
    by_hand = sorted({r_["pwsid"] for r_ in csv.DictReader(open(mw, encoding="utf-8"))} & set(b.PWSID)) if mw.exists() else []
    if by_hand:
        print(f"  map not used: {by_hand}, found to be wrong by a person ({mw.name})")
    wrong = set(off_land) | set(out_of_state) | set(far_off) | set(by_hand)
    b = b[~b.PWSID.isin(wrong)]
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
    ov = ov.join(ba.groupby("PWSID").sarea.sum(), on="PWSID")
    ov["share"] = shares(ov, homes())
    ov["sys_share"] = ov.area / ov.sarea
    ov = ov[(ov.share >= 0.005) | (ov.sys_share >= 0.05)]   # drop slivers relative to both shapes
    if ST in ("TX", "LA"):            # live there: a system in the hand-made tribal table goes by the table, with the tribe's name, even where EPA has since drawn a map
        tabled = set(json.loads((WORK / "community_links.json").read_text()))
        ov = ov[~ov.PWSID.isin(tabled)]
        b = b[~b.PWSID.isin(tabled)]
        btype = {k: v_ for k, v_ in btype.items() if k not in tabled}
    ov_zips = pd.Series({p: sorted(set(x)) for p, x in ov.groupby("PWSID").zcta}, dtype=object)
    # across the state line: this state's service areas inside a neighbor's ZIP areas. Not in the site files; summary.py gathers them for every state.
    border = []
    if (WORK / "zcta_next.gpkg").exists() and len(ba):
        nx = gpd.read_file(WORK / "zcta_next.gpkg")
        nx["zarea"] = nx.area
        bo = gpd.overlay(nx, ba[["PWSID", "sarea", "geometry"]], how="intersection", keep_geom_type=True)
        bo["share"], bo["sys_share"] = bo.area / bo.zarea, bo.area / bo.sarea
        border = [{"zcta": x.zcta, "zip_state": x.state, "pwsid": x.PWSID, "share": r(x.share, 3), "sys_share": r(x.sys_share, 3)} for x in bo.sort_values("share", ascending=False).itertuples() if x.share >= 0.005 or x.sys_share >= 0.05]
    (WORK / "border_links.json").write_text(json.dumps(border))
    echo_zip_rows = int(geo.ZIP_CODE_SERVED.notna().sum())

    systems = []
    for p in pws.sort_values("PWSID").itertuples():
        vs = viol.get(p.PWSID, [])
        codes = {x["contaminant_code"] for x in vs}
        systems.append({
            "pwsid": p.PWSID, "name": (p.PWS_NAME or "").strip(), "population": int(p.POPULATION_SERVED_COUNT or 0),
            "primary_source": SOURCE.get(p.PRIMARY_SOURCE_CODE, p.PRIMARY_SOURCE_CODE),
            "counties": said_counties.get(p.PWSID, []),
            "zips": zips.get(p.PWSID) or ov_zips.get(p.PWSID, []),
            "zips_source": "echo" if p.PWSID in zips.index else ("boundary_overlap" if p.PWSID in ov_zips.index else None),
            "boundary_type": btype.get(p.PWSID, "none"),
            "violations_5y": vs, "lead_copper": lc(p.PWSID),
            **{f"has_{k}_issue": bool(codes & c) for k, c in ISSUE.items()}})

    srcs = [source_entry(echo_row, "EPA ECHO SDWA data download (national zip)",
                         {"data_as_of": pws.SUBMISSIONYEARQUARTER.max()}),
            source_entry(b_row, f"EPA Community Water System Service Area Boundaries (v3 FeatureServer, {ST_NAME})")]
    m = meta(f"{ST_NAME} community water systems", srcs, [
        f"Scope: active community water systems (homes served year-round) that serve {ST_NAME}, including those on tribal land, which EPA numbers without the state's letters. Those here start with: " + (", ".join(sorted({p[:4] for p in ids if is_tribal(p)})) or "none") + ".",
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
    import shapely
    if len(bb):
        bb = bb[bb.geom_type.isin(["Polygon", "MultiPolygon", "GeometryCollection"])].copy()
        bb["geometry"] = [g if g.geom_type != "GeometryCollection" else shapely.unary_union([p for p in g.geoms if p.area > 0]) for g in bb.geometry]
    bm = meta(f"{ST_NAME} community water system service areas", srcs[1:], [
        "Polygons carry pwsid only; join to water-systems.json.",
        "Simplified to ~0.002 degree (~200 m) and repaired with make_valid; for display, not legal boundaries.",
        "Some boundaries are modeled by EPA; see boundary_type in water-systems.json."], count=len(bb),
        invalid_after_repair=int((~bb.is_valid).sum()))
    fc = geojson_fc(bb, bm, precision=5)
    write_json("water-boundaries.geojson", fc)

    # ZCTA <-> water system
    out = {}
    for row in ov.sort_values("share", ascending=False).itertuples():
        out.setdefault(row.zcta, []).append({"pwsid": row.PWSID, "share": r(row.share, 3), "match": "boundary"})
    zset = set(zc.zcta)
    here = {z_: {x["pwsid"] for x in v_} for z_, v_ in out.items()}
    for pid, zl in zips.items():
        for z_ in zl:
            if z_ in zset and pid not in here.setdefault(z_, set()):
                out.setdefault(z_, []).append({"pwsid": pid, "share": None, "match": "zip_listed"})
                here[z_].add(pid)
    # systems the service map leaves out, tied to ZIP areas by the communities EPA's record names (lands.py)
    comm = json.loads((WORK / "community_links.json").read_text())
    n_comm, on_map = 0, set(ov.PWSID)
    for pid, e in comm.items():
        if pid not in ids or pid in on_map or (pid in btype and ST in ("TX", "LA", "NM")):        # not active, or EPA has added a map for it: the map wins, unless it lies in a neighbor's ZIP areas
            continue
        for z_ in e["zctas"]:
            if z_ in zset and pid not in {x["pwsid"] for x in out.get(z_, [])}:
                out.setdefault(z_, []).append({"pwsid": pid, "share": None, "match": "community", "places": e["places"], "chapters": e["chapters"], **({"places_es": e["places_es"]} if e.get("places_es") else {})})
                n_comm += 1
    linked = {x["pwsid"] for v_ in out.values() for x in v_}
    trib = {p for p in ids if is_tribal(p)}
    qa = {"systems": len(ids), "people": int(sum(s_["population"] for s_ in systems)), "with_map": len(btype), "mapped_twice": doubled, "map_outside_state": out_of_state, "map_off_tribal_land": off_land, "map_far_from_county": far_off, "map_wrong_by_hand": by_hand, "map_far_from_county_kept": far_kept,
          "tribal_systems": len(trib), "tribal_with_map": len(trib & set(btype)), "community_links": n_comm, "tribal_in_no_zip": sorted(trib - linked), "all_in_no_zip": len(ids - linked),
          "mapped_but_in_no_zip": sorted(set(btype) - linked), "links_across_the_state_line": len(border)}
    (WORK / "water_qa.json").write_text(json.dumps(qa, indent=1))
    print("  water QA:", json.dumps({k: (v if not isinstance(v, list) or len(v) < 12 else f"{len(v)}: {v[:8]}...") for k, v in qa.items()}))
    zm = meta(f"Water systems by {ST_NAME} ZCTA", srcs, [
        "match=boundary: service-area polygon overlaps the ZCTA; share = overlap area / ZCTA area (EPSG:5070 equal-area). Overlaps are kept if they cover at least 0.5% of the ZCTA or at least 5% of the service area (so small systems inside big ZCTAs are kept); smaller ones are dropped as slivers.",
        f"match=zip_listed: the system lists this ZIP in ECHO ZIP_CODE_SERVED but its polygon does not overlap (or it has no polygon). {ST_NAME} systems list ZIPs for {len(zips)} systems.",
        "share uses the ZCTA polygon (cartographic, includes some water); shares can sum above 1 where service areas overlap.",
        "match=community: EPA's service map has no area for the system, or draws it in the wrong place. It is tied to the ZIP areas of the community or tribal land its record or name gives; places lists them. It is not a map of where the pipes run.",
        "Homes on private wells are not served by any system; a ZCTA with low total share may have many well users."],
        zctas_with_any=len(out), zctas_total=len(zc))
    write_json("zcta-water.json", {"meta": zm, "zctas": out})


if __name__ == "__main__":
    main()
