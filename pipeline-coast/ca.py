"""California's own records. Run after the shared build has made site-data/CA/site/.

  .venv/bin/python -I pipeline-coast/ca.py fetch    # downloads into data/raw/CA-local/<date>/
  .venv/bin/python -I pipeline-coast/ca.py places pipeline-us/places/CA.csv    # water systems the shared build couldn't place; build California again after it
  .venv/bin/python -I pipeline-coast/ca.py build    # writes site-data/CA/local/ (or into the folder in GT_OUT)
  .venv/bin/python -I pipeline-coast/ca.py check    # counts everything again another way

What it makes:
- oil-gas.json, oil-gas-points.json: wells the state lists as active or idle. In local-facts.json: idle ones, plugged ones, and those in a checked health zone.
- failing_*: one line for each community water system on the state's Failing list; other places on it (schools, camps) are a count.
- well_blocks_*, well_near_*: the state's risk map for home wells, by square mile. tiny_systems: shared systems of 5 to 14 homes.
- dry_wells, dry_wells_few: homes that reported a dry well. Under 5 the line says "a few".
- leaking_tanks, spill_sites: open cases on the Water Board's GeoTracker.
- farm_pesticides, diesel: two single measures of CalEnviroScreen 5.0, never its score.
- fire_zone, tsunami, radon_zone_*: shares of a ZIP code area. local-sites.json: dams.

Privacy: these layers also hold operators, owners, staff, addresses and phones. Every field asked for is named here, and none of those is. The dry well file is
cut down to place, date and status in memory, before anything is saved. EnviroStor is only counted for the log: nobody has read the state's meaning of its status words.
"""
import collections, csv, datetime as dt, io, json, re, sys, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import more as m  # noqa: E402

CA = m.State("CA", 3310)      # California Albers, meters
WB = "https://gispublic.waterboards.ca.gov/portalserver/rest/services"
WELLS = "https://gis.conservation.ca.gov/server/rest/services/WellSTAR/Wells/MapServer/0"
STARR = "https://services3.arcgis.com/Oy2JTCD10wkoelxS/arcgis/rest/services/Envirostor_Public_Data_Export/FeatureServer/0"
TRACK = WB + "/Hosted/geotracker_sites_download/FeatureServer/371"
RISK = WB + "/Hosted/CombinedRiskAnalysis2026/FeatureServer/1"
TINY = WB + "/Hosted/CombinedRiskAnalysis2026/FeatureServer/0"
SAFER_MAP = WB + "/Hosted/Public_Water_Systems_SAFER_Status_ARGQ/FeatureServer/0"
SAFER = "https://data.ca.gov/dataset/ef20c688-98b6-4243-81b1-0aa42e940433/resource/255887bb-5451-4c19-8e35-27899ae8c3ad/download/drinking-water-risk-assessment.csv"
AREAS = WB + "/Drinking_Water/California_Drinking_Water_System_Area_Boundaries/FeatureServer/0"
# On December 26, 2026 the state's site refused this file to a script (403), so nothing asks for it any more. A person can open the state's page for it (P_DRY).
# When the state lets programs read it again, set DRY_OPEN to True: the rest of the script still knows what to do with it.
DRY_OPEN = False
DRY = "https://data.cnra.ca.gov/dataset/2cf184d1-2d34-46cc-8bb0-1dec86b6caf6/resource/e1fd9f48-a613-4567-8042-3d2e064d77c8/download/householdwatersupplyshortagereportingsystemdata.csv"
CES = "https://services1.arcgis.com/PCHfdHz4GlDNAhBb/arcgis/rest/services/calenviroscreen50results_F_070126_gdb/FeatureServer/2"
FIRE = "https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/arcgis/rest/services/"
FIRE_STATE, FIRE_CITY = FIRE + "FHSZSRA_23_3/FeatureServer/0", FIRE + "FHSALRA25_v1_All/FeatureServer/0"
DAMS = "https://utility.arcgis.com/usrsvcs/servers/9e02a3a4c90b4e1ba70257cc9cdf0a3b/rest/services/Structure/i17_California_Jurisdictional_Dams/MapServer/0"
WAVES = "https://services2.arcgis.com/zr3KAIbsRSUyARHG/arcgis/rest/services/CA_Tsunami_Hazard_Area/FeatureServer/0"
RADON = "https://gis.conservation.ca.gov/server/rest/services/CGS/RadonPotentialZones/MapServer/0"
FEVER = "https://www.cdph.ca.gov/documents/cid/dcdc/valleyfeverdashboard_data.xlsx"
# pages for people
P_WELLS = "https://www.conservation.ca.gov/calgem/Pages/SB1137.aspx/1000"
P_SAFER = "https://data.ca.gov/dataset/safer-failing-and-at-risk-drinking-water-systems"
P_RISK = "https://waterboards.ca.gov/drinking_water/programs/safer_drinking_water/ssws_dw.html"
P_DRY = "https://mydrywell.water.ca.gov/report/"
P_TRACK = "https://geotracker.waterboards.ca.gov/"
P_CES = "https://oehha.ca.gov/calenviroscreen/report/calenviroscreen-50"
P_FIRE = "https://osfm.fire.ca.gov/what-we-do/community-wildfire-preparedness-and-mitigation/fire-hazard-severity-zones"
P_DAMS = "https://fmds.water.ca.gov/maps/damim"
P_WAVES = "https://maps.conservation.ca.gov/cgs/informationwarehouse/ts_evacuation"
P_RADON = "https://www.cdph.ca.gov/ceh/drsem/emb/radon/radon/"

FEW = 5
# How many rows each had on December 26, 2026. A download far from it stops the run. EnviroStor's layer is empty for a moment each day.
SEEN = {"wells.json": 242688, "envirostor.json": 14090, "geotracker.json": 7159, "risk.json": 34251, "safer-map.json": 4993, "areas.json": 5085, "ces.json": 9106, "fire-state.json": 18423, "fire-city.json": 9752, "dams.json": 1229}
OPEN_WELL, OTHER_WELL = {"Active", "Idle"}, {"New", "Unknown", "Plugged", "PluggedOnly", "Canceled", "NotCalGEMJurisdiction", "Abeyance"}
OIL_TYPES = set("OG DG GAS GS SC SF WF WD GD PM INJ AI LG MULTI UNK".split())
NOT_OIL = set("WS WSW OB CH DH STR EPA1 EPA5 EPA6".split())
HPZ = {"Verified HPZ", "Potentially HPZ", "Uncertainty Area", "Potentially Not Within HPZ", "Not Within HPZ"}


def sized(name, rows):
    n = SEEN.get(name)
    if n and not 0.85 * n <= len(rows) <= 1.25 * n:
        sys.exit(f"{name}: {len(rows):,} rows now, {n:,} on December 26, 2026. Look before going on")
    return rows


def each(files):
    """m.fetch(), one file at a time: a file that stops doesn't keep the others from being saved, and one run names every one that stops. A second run on the
    same day only asks for what is missing."""
    stopped = []
    for name, f in files.items():
        (CA.raw / f"part-{dt.date.today().isoformat()}" / name).unlink(missing_ok=True)      # left by a run that stopped
    for name, f in files.items():
        try:
            m.fetch(CA, {name: f})
        except SystemExit as e:
            stopped.append(f"{name}: {e}")
        except Exception as e:  # noqa: BLE001
            stopped.append(f"{name}: {type(e).__name__}: {e}")
    if stopped:
        sys.exit("\n".join(["Not all files came. These stopped, the others are saved:", *stopped]))


def fetch():
    today = dt.date.today().isoformat()
    J = lambda b: json.dumps(b, ensure_ascii=False).encode()
    def safer():       # the state's daily file. Only the number, the status, the date and a reason if it has one are kept
        head, *rows = list(csv.reader(io.StringIO(m.get(SAFER).decode("utf-8-sig", "replace"))))
        print("  the daily list's own column names:", head)
        want = {"id": m.column(head, "watersystemnumber", "pwsid", ".*systemnumber.*", ".*systemno", "systemid"), "status": m.column(head, "finalsaferstatus", ".*saferstatus.*", "currentstatus"),
                "failing": m.column(head, "currentfailing", ".*currentlyfailing.*"), "since": m.column(head, "failingstartdate", ".*failing.*start.*"),
                "reason": m.column(head, "failingcriteria", ".*failing.*(criteria|reason).*", ".*primaryanalyte.*")}
        print("  columns used:", want)
        if not want["id"] or not (want["status"] or want["failing"]):
            print("  LOOK: the file has no column we know for the system's number or its status. The map layer of February 2026 is used instead")
            return J({"found": False, "head": head, "rows": []})
        i = {k: head.index(v) for k, v in want.items() if v}
        return J({"found": True, "head": head, "checked": today, "rows": [{k: r[n].strip() for k, n in i.items()} for r in rows if len(r) == len(head)]})
    def dry():         # people's own reports: only place (to about 100 meters), date and status ever reach the disk
        if not DRY_OPEN:
            print("  dry wells: not asked for, because the state's site refuses the file to programs. The report says that it isn't shown")
            return J({"rows": []})
        head, *rows = list(csv.reader(io.StringIO(m.get(DRY).decode("utf-8-sig", "replace"))))
        print("  the dry well file's own column names:", head)
        want = {"lat": m.column(head, "latitude", "lat", ".*latitude.*"), "lon": m.column(head, "longitude", "lon", "long", ".*longitude.*"),
                "date": m.column(head, "reportdate", "createdate", "reporteddate", ".*reportdate.*", ".*date.*"), "status": m.column(head, "status", ".*status.*")}
        print("  columns used:", want)
        if not (want["lat"] and want["lon"]):
            print("  LOOK: the file has no place we can use. Nothing about dry wells will be shown")
            return J({"rows": []})
        i = {k: head.index(v) for k, v in want.items() if v}
        def near(x):
            try:
                return round(float(x), 3)
            except ValueError:
                return None
        return J({"rows": [{k: near(r[n]) if k in ("lat", "lon") else r[n].strip()[:40] for k, n in i.items()} for r in rows if len(r) == len(head)]})
    def zones(url, name):
        rows = sized(name, m.rows_of(url, ["FHSZ_Description"], page=500, coarse=0.0005))
        said = m.words(name, [a["FHSZ_Description"] for a, _ in rows], {"Very High", "High", "Moderate", "NonWildland"}, 1)      # NonWildland: city land with no class. The state's legend leaves it out
        return m.as_wkt([(a, s) for (a, s), w in zip(rows, said) if w == "Very High"])
    def radon():
        rows = m.rows_of(RADON, ["Rn_ZONE_POTENTIAL", "STUDY_AREA"], page=200, coarse=0.0003)
        said = m.words("radon zones", [a["Rn_ZONE_POTENTIAL"] for a, _ in rows], {"Very High", "High", "Moderate", "Low", "Unknown"})
        return m.as_wkt([({**a, "Rn_ZONE_POTENTIAL": w}, s) for (a, s), w in zip(rows, said)])
    def waves():
        rows = m.rows_of(WAVES, ["Evacuate"], page=200, coarse=0.0002)
        said = m.words("tsunami areas", [str(a["Evacuate"] or "").split(",")[0] for a, _ in rows], {"Yes", "No"})
        return m.as_wkt([(a, s) for (a, s), w in zip(rows, said) if w == "Yes"])
    def risk():        # square miles with at least one home well on record: only the middle of each is kept
        return sized("risk.json", [{**a, "lat": round(s.centroid.y, 4), "lon": round(s.centroid.x, 4)} for a, s in m.rows_of(RISK, ["mtrs", "wq", "ws", "sl1", "dwr_dom_count"], "dwr_dom_count > 0", page=2000, coarse=0) if s is not None])
    lost = {k for k, r in unplaced().items()}
    each({
        "safer.json": safer,
        "dry-wells.json": dry,
        "wells.json": lambda: sized("wells.json", m.rows_of(WELLS, ["API", "WellStatus", "WellType", "inHPZ", "Latitude", "Longitude"], page=5000)),
        "envirostor.json": lambda: sized("envirostor.json", m.rows_of(STARR, ["envirostor_id", "site_type", "status"], page=2000)),
        "geotracker.json": lambda: sized("geotracker.json", m.rows_of(TRACK, ["global_id", "case_type", "status", "latitude", "longitude"], "case_type IN ('LUST Cleanup Site','Cleanup Program Site') AND status LIKE 'Open%'", page=5000)),
        "risk.json": risk,
        "tiny.json": lambda: m.rows_of(TINY, ["pwsid", "wq", "lat", "long"], page=1000),
        "safer-map.json": lambda: sized("safer-map.json", [{**a, "lat": round(s.representative_point().y, 4) if s is not None and not s.is_empty else None, "lon": round(s.representative_point().x, 4) if s is not None and not s.is_empty else None}
                                                           for a, s in m.rows_of(SAFER_MAP, ["water_system_number", "water_system_name", "final_safer_status", "federal_classification"], page=1000, coarse=0.001)]),
        "areas.json": lambda: m.as_wkt([(a, s) for a, s in sized("areas.json", m.rows_of(AREAS, ["WATER_SYSTEM_NUMBER", "BOUNDARY_TYPE"], page=1000, coarse=0.0002)) if a["WATER_SYSTEM_NUMBER"] in lost]),
        "ces.json": lambda: sized("ces.json", m.as_wkt(m.rows_of(CES, ["tract", "Pesticides", "Diesel_PM_Pctl"], page=500, coarse=0.0003))),
        "fire-state.json": lambda: zones(FIRE_STATE, "fire-state.json"),
        "fire-city.json": lambda: zones(FIRE_CITY, "fire-city.json"),
        "dams.json": lambda: sized("dams.json", m.rows_of(DAMS, ["State_ID", "National_ID", "Dam_Name", "Latitude", "Longitude", "Downstream_Hazard", "Condition_Assessment", "Restricted"], page=1000)),
        "tsunami.json": waves,
        "radon-zones.json": radon,
        "valley-fever.xlsx": lambda: m.get(FEVER),
    })
    try:
        fever()
    except Exception as e:  # noqa: BLE001
        print(f"  Valley fever file: couldn't be read as we know it ({type(e).__name__}: {e}). It is only for the log")


def fever():
    """Only a look: what the state's Valley fever file holds, so the next version can use it. Nothing of it is written out."""
    with zipfile.ZipFile(CA.day() / "valley-fever.xlsx") as z:
        names = re.findall(r'<sheet [^>]*name="([^"]+)"', z.read("xl/workbook.xml").decode())
        words = [re.sub("<[^>]+>", "", x) for x in re.findall(r"<si>(.*?)</si>", z.read("xl/sharedStrings.xml").decode(), re.S)] if "xl/sharedStrings.xml" in z.namelist() else []
        print("  Valley fever file, sheets:", names)
        for n in sorted(x for x in z.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", x)):
            for row in re.findall(r"<row .*?</row>", z.read(n).decode(), re.S)[:4]:
                cells = [("s" if 't="s"' in at else "", (re.search(r"<v>(.*?)</v>", x) or [0, ""])[1]) for at, x in re.findall(r"<c ([^>]*)>(.*?)</c>", row, re.S)]
                print("   ", n[14:], [words[int(v)] if k and v else v for k, v in cells][:14])


# ---------- water systems
def unplaced():
    p = CA.site.parent / "unplaced.csv"
    return {r["pwsid"]: r for r in csv.DictReader(p.open(encoding="utf-8", newline=""))} if p.exists() else {}


def places(table):
    """Systems the shared build couldn't place, by the state's own map of their service area: every ZIP code area that holds 5% or more of it."""
    import shapely
    todo, near = unplaced(), m.towns_near(CA)
    rows = [r for r in CA.raw_json("areas.json") if r["g"]]
    kinds = collections.Counter(r["BOUNDARY_TYPE"] for r in rows)
    print("kinds of outline for these systems:", dict(kinds))
    best = {}
    for r in rows:      # where the pipes are first; where a district may serve only when there is nothing else
        best.setdefault(r["WATER_SYSTEM_NUMBER"], {}).setdefault("service" if "service" in str(r["BOUNDARY_TYPE"]).lower() else "other", []).append(m.whole(shapely.from_wkt(r["g"])))
    z = m.zones(CA)
    tree = shapely.STRtree(z.geometry.values)
    new, rest, day = [], [], CA.day().name
    for k, r in sorted(todo.items(), key=lambda x: -int(float(x[1]["people"] or 0))):
        people = int(float(r["people"] or 0))
        if people == 0 or k not in best:
            rest.append((k, r["name"], people, "serves nobody directly" if people == 0 else "a tribal system, which the state doesn't map" if not k.startswith("CA") else "no outline"))
            continue
        kind = "service" if "service" in best[k] else "other"
        import geopandas as gpd
        shape = m.areas(shapely.union_all([m.areas(shapely.make_valid(s)) for s in gpd.GeoSeries(best[k][kind], crs=4326).to_crs(CA.epsg)]))
        if not shape.area:
            rest.append((k, r["name"], people, "its outline has no area"))
            continue
        part = {z.zcta.iloc[i]: shapely.intersection(z.geometry.iloc[i], shape).area / shape.area for i in tree.query(shape, predicate="intersects")}
        zips = sorted((c for c, v in part.items() if v >= 0.05), key=lambda c: -part[c])
        if not zips:
            rest.append((k, r["name"], people, f"its outline is in no ZIP code area ({ {c: round(v, 3) for c, v in part.items()} })"))
            continue
        c = gpd.GeoSeries([shape.representative_point()], crs=CA.epsg).to_crs(4326).iloc[0]
        town = near(c.y, c.x)
        new.append([k, "zip", "", town, " ".join(zips), town, town, f"the state's map of {'its service area' if kind == 'service' else 'where it may serve'} (State Water Board, Drinking Water System Area Boundaries, {day}): " + ", ".join(f"{100 * part[c]:.0f}% in {c}" for c in zips)])
    m.add_places(table, new)
    print(f"placed: {len(new)}, {sum(int(float(todo[r[0]]['people'] or 0)) for r in new):,} people. Not placed: {len(rest)}")
    for r in rest:
        print("  ", *r)


def failing():
    j, layer = CA.raw_json("safer.json"), {r["water_system_number"]: r for r in CA.raw_json("safer-map.json")}
    if j["found"]:
        rows, d = j["rows"], dt.date.fromisoformat(j["checked"])
        on = {r["id"]: r for r in rows if str(r.get("status", "")).strip().lower() == "failing" or (not r.get("status") and str(r.get("failing", "")).strip().lower() in ("yes", "y", "true", "failing", "1"))}
        print("the state's words and how many systems:", dict(collections.Counter(r.get("status") for r in rows)))
        if r_ := [r["reason"] for r in on.values() if r.get("reason")]:
            print("LOOK: the file gives a reason, which no line of ours uses yet:", collections.Counter(r_).most_common(25))
    else:
        d, on = dt.date(2026, 2, 23), {k: {"id": k} for k, r in layer.items() if r["final_safer_status"] == "Failing"}
    if not 250 <= len(on) <= 700:
        sys.exit(f"{len(on)} systems on the Failing list. The state said 420 on December 16, 2026")
    to, name = m.served(CA)
    facts, others, nowhere = [], [], []
    for k in sorted(on):
        if k not in to or k not in name:
            others.append(k)
            continue
        facts.append(m.fact(f"failing_{k}", "water", P_SAFER, {c: 1 for c in to[k]},
            (f"On {m.day_en(d)}, the state had {m.calm(name[k])} on its list of Failing water systems.",
             "California uses that word when a system broke a drinking water rule and the state's order is still open, when it keeps missing tests, or when it can't supply enough water. The list doesn't say which. Ask your water company what is wrong, if the water is OK to drink and cook with, and if there is free bottled water.",
             "California State Water Resources Control Board, SAFER program."),
            (f"El {m.day_es(d)}, el estado tenía a {m.calm(name[k])} en su lista de sistemas de agua que fallan (Failing).",
             "California usa esa palabra cuando un sistema no cumplió una norma de agua potable y la orden del estado sigue abierta, cuando deja de hacer análisis una y otra vez, o cuando no tiene suficiente agua. La lista no dice cuál es el caso. Pregunte a su compañía de agua qué pasa, si se puede tomar el agua y cocinar con ella, y si hay agua embotellada gratis.",
             "Junta Estatal de Control de Recursos del Agua de California, programa SAFER.")))
    pts = [(k, layer[k]["lat"], layer[k]["lon"]) for k in others if k in layer and layer[k]["lat"]]
    nowhere = [k for k in others if k not in {p[0] for p in pts}]
    z = {c: len(v) for c, v in m.by_zip(CA, pts).items()}
    facts.append(m.fact("failing_other_places", "water", P_SAFER, z,
        ({"one": "1 more place in this ZIP code area with a water system of its own, like a school, a camp or a small park, is on the state's Failing list.", "many": "{n} more places in this ZIP code area with a water system of their own, like schools, camps or small parks, are on the state's Failing list."},
         f"This is about the water at those places, on {m.day_en(d)}. If you drink water at one, ask who runs its water what is wrong.", "California State Water Resources Control Board, SAFER program."),
        ({"one": "1 lugar más en la zona de este código postal que tiene su propio sistema de agua, como una escuela, un campamento o un parque pequeño, está en la lista de sistemas que fallan (Failing) del estado.", "many": "{n} lugares más en la zona de este código postal que tienen su propio sistema de agua, como escuelas, campamentos o parques pequeños, están en la lista de sistemas que fallan (Failing) del estado."},
         f"Esto es sobre el agua de esos lugares, el {m.day_es(d)}. Si toma agua en uno, pregunte a quien maneja el agua cuál es el problema.", "Junta Estatal de Control de Recursos del Agua de California, programa SAFER.")))
    print(f"Failing: {len(on)} systems on {d}: {len(on) - len(others)} named by system, {sum(z.values())} counted by place, {len(nowhere)} with no place known: {nowhere[:30]}")
    return facts


# ---------- home wells
SQUARE = ("The state worked this out from tests of wells in or near each square mile, most of them public wells about as deep as home wells. It isn't a test of your well. Only a test of your own well can tell you.",
          "El estado calculó esto con análisis de pozos dentro o cerca de cada milla cuadrada, casi todos pozos públicos de más o menos la misma profundidad que los de las casas. No es un análisis de su pozo. Solo un análisis de su propio pozo se lo puede decir.")
WHO_RISK = ("Worked out by Ground Truth from the State Water Board's 2026 risk map for home wells, with well records from the Department of Water Resources.", "Calculado por Ground Truth con el mapa de riesgo de 2026 para pozos de casas de la Junta Estatal del Agua, con registros de pozos del Departamento de Recursos Hídricos.")
NEAR = {"nitrate": ({"NO3N"}, "nitrate", "nitrato"), "arsenic": ({"AS"}, "arsenic", "arsénico"), "tcp": ({"TCPR123"}, "1,2,3-TCP, an old farm chemical", "1,2,3-TCP, un químico agrícola viejo"), "uranium": ({"U"}, "uranium", "uranio"),
        "chromium6": ({"CR6"}, "chromium-6", "cromo 6"), "fluoride": ({"F"}, "fluoride", "fluoruro"), "dbcp": ({"DBCP"}, "DBCP, a farm chemical banned long ago", "DBCP, un químico agrícola prohibido hace mucho"), "pfas": ({"PFOA", "PFOS", "PFHXSA", "PFNA", "HFPA-DA"}, "PFAS, the so-called forever chemicals", "PFAS, los llamados químicos eternos")}


def risk():
    rows = CA.raw_json("risk.json")
    rows = [{**r, "wq": w} for r, w in zip(rows, m.words("home well risk", [r["wq"] for r in rows], {"high", "medium", "low", "unknown"})) if w]      # a square with no class says nothing: it isn't "unknown", which is the state's word for no test nearby
    where = m.by_zip(CA, [(i, r["lat"], r["lon"]) for i, r in enumerate(rows)])
    kinds, near, seen = collections.defaultdict(dict), collections.defaultdict(dict), collections.Counter()
    for z, ids in where.items():
        rs = [rows[int(i)] for i in ids]
        n, c = len(rs), collections.Counter(r["wq"] for r in rs)
        kind = "all" if c["high"] == n else "most" if c["high"] * 2 >= n else "some" if c["high"] else "unknown" if c["unknown"] * 2 >= n else "none"
        kinds[kind][z] = n
        for r in rs:
            codes = {x.strip() for x in str(r["sl1"] or "").split(";") if x.strip()}
            seen.update(codes)
            for k, (which, *_) in NEAR.items():
                if codes & which:
                    near[k][z] = near[k].get(z, 0) + 1
    print(f"home well blocks: {len(rows):,}, in {len(where)} ZIP code areas. By class: { {k: len(v) for k, v in kinds.items()} }")
    print("what was over a limit near them, all codes:", seen.most_common(70))
    line = {   # class: (one en, many en, one es, many es)
        "all": ("The 1 square mile in this ZIP code area with a home well on record had nearby well tests over a limit.", "All {n} square miles in this ZIP code area with home wells on record had nearby well tests over a limit.", "En la única milla cuadrada en la zona de este código postal con un pozo de casa registrado hubo análisis de pozos cercanos por encima de un límite.", "En las {n} millas cuadradas en la zona de este código postal con pozos de casas registrados hubo análisis de pozos cercanos por encima de un límite."),
        "most": ("", "Of the {n} square miles in this ZIP code area with home wells on record, half or more had nearby well tests over a limit.", "", "De las {n} millas cuadradas en la zona de este código postal con pozos de casas registrados, en la mitad o más hubo análisis de pozos cercanos por encima de un límite."),
        "some": ("", "Of the {n} square miles in this ZIP code area with home wells on record, fewer than half had nearby well tests over a limit.", "", "De las {n} millas cuadradas en la zona de este código postal con pozos de casas registrados, en menos de la mitad hubo análisis de pozos cercanos por encima de un límite."),
        "none": ("The 1 square mile in this ZIP code area with a home well on record had no nearby well test over a limit.", "Not one of the {n} square miles in this ZIP code area with home wells on record had a nearby well test over a limit. Some may have no test nearby, and the state didn't check for manganese.", "En la única milla cuadrada en la zona de este código postal con un pozo de casa registrado no hubo análisis de pozos cercanos por encima de un límite.", "En ninguna de las {n} millas cuadradas en la zona de este código postal con pozos de casas registrados hubo análisis de pozos cercanos por encima de un límite. Puede que en algunas no haya análisis cerca, y el estado no revisó el manganeso."),
        "unknown": ("The state has no well test near the 1 square mile in this ZIP code area with a home well on record.", "For most of the {n} square miles in this ZIP code area with home wells on record, the state has no well test nearby.", "El estado no tiene análisis de pozos cerca de la única milla cuadrada en la zona de este código postal con un pozo de casa registrado.", "Para la mayoría de las {n} millas cuadradas en la zona de este código postal con pozos de casas registrados, el estado no tiene análisis de pozos cercanos.")}
    facts = [m.fact(f"well_blocks_{k}", "well", P_RISK, kinds[k], ({"one": a or b, "many": b}, SQUARE[0], WHO_RISK[0]), ({"one": c or d, "many": d}, SQUARE[1], WHO_RISK[1])) for k, (a, b, c, d) in line.items()]
    for k, (_, en, es) in NEAR.items():
        facts.append(m.fact(f"well_near_{k}", "well", P_RISK, near[k],
            ({"one": f"Over the limit in well tests near 1 of those square miles: {en}.", "many": f"Over the limit in well tests near {{n}} of those square miles: {en}."}, "Ask the lab to test for it. Don't count on boiling: it doesn't fix this, and can make it worse.", WHO_RISK[0]),
            ({"one": f"Por encima del límite en análisis de pozos cerca de 1 de esas millas cuadradas: {es}.", "many": f"Por encima del límite en análisis de pozos cerca de {{n}} de esas millas cuadradas: {es}."}, "Pida al laboratorio que lo busque. Hervir el agua no arregla esto, y puede empeorarlo.", WHO_RISK[1])))
    return facts


def counted(name, rows, lat, lon, key=None):
    """{zip: how many different ones}, and how many had no usable place or no ZIP code area."""
    if key:
        if (none := sum(not str(r[key] or "").strip() for r in rows)) > max(5, 0.01 * len(rows)):
            sys.exit(f"{name}: {none:,} of {len(rows):,} rows have no number. Look at why first")
        again = len(rows) - len({r[key] for r in rows})
        rows = list({r[key]: r for r in rows}.values())
        if again:
            print(f"{name}: {again} rows repeat a number and count once")
    ok = m.usable(CA)
    pts = [(i, float(r[lat]), float(r[lon])) for i, r in enumerate(rows) if ok(r[lat], r[lon])]
    z = {c: len(v) for c, v in m.by_zip(CA, pts).items()}
    print(f"{name}: {len(rows):,}, {len(rows) - len(pts)} with no usable place, {len(pts) - sum(z.values())} in no ZIP code area, most in {sorted(z.items(), key=lambda x: -x[1])[:5]}")
    return z


def tiny():
    rows = CA.raw_json("tiny.json")
    z = counted("shared systems of 5 to 14 homes", rows, "lat", "long", "pwsid")
    return [m.fact("tiny_systems", "well", P_RISK, z,
        ({"one": "The state's list has 1 very small shared water system in this ZIP code area, for 5 to 14 homes.", "many": "The state's list has {n} very small shared water systems in this ZIP code area, each for 5 to 14 homes."},
         "Systems this small aren't in EPA's records, so no part of this report shows their tests. Is yours one? Ask your county's environmental health office for its results.", "California State Water Resources Control Board, 2026 risk map."),
        ({"one": "La lista del estado tiene en la zona de este código postal 1 sistema de agua compartido muy pequeño, para 5 a 14 casas.", "many": "La lista del estado tiene en la zona de este código postal {n} sistemas de agua compartidos muy pequeños, cada uno para 5 a 14 casas."},
         "Los sistemas tan pequeños no están en los registros de la EPA, así que ninguna parte de este informe muestra sus análisis. ¿El suyo es uno? Pida los resultados a la oficina de salud ambiental de su condado.", "Junta Estatal de Control de Recursos del Agua de California, mapa de riesgo de 2026."))]


def dry():
    rows = CA.raw_json("dry-wells.json")["rows"]
    src = ("California Department of Water Resources, Dry Well Reporting System.", "Departamento de Recursos Hídricos de California, sistema de reportes de pozos secos.")
    if not rows:
        zips = [r["zcta"] for r in CA.load("zcta.json")["rows"]]
        print(f"dry wells: no list, so {len(zips)} ZIP code areas say that the reports aren't shown")
        return [m.fact("dry_wells_not_shown", "well", P_DRY, {z: 1 for z in zips},
            ("The state keeps a list of home wells that people reported as dry. This report doesn't show it, because we couldn't get the list. That doesn't mean there are none here.",
             "The state's page has the counts, and you can report a dry well there. If your well fails, also ask for water: in the San Joaquin Valley call 559-802-1685. Elsewhere, call your county's emergency services office.", src[0]),
            ("El estado tiene una lista de pozos de casas que la gente reportó como secos. Este informe no la muestra, porque no pudimos obtener la lista. Eso no quiere decir que aquí no haya ninguno.",
             "La página del estado tiene los totales, y ahí puede reportar un pozo seco. Si su pozo falla, también pida agua: en el valle de San Joaquín llame al 559-802-1685. En otros lugares, llame a la oficina de servicios de emergencia de su condado.", src[1]))]
    print("dry well reports, the state's own status words:", collections.Counter(r.get("status") for r in rows).most_common(12))
    dates = sorted(x[:10] for r in rows if (x := str(r.get("date") or "")))
    print(f"  dates from {dates[:2]} to {dates[-2:]}")
    z = counted("dry well reports", rows, "lat", "lon")
    note = ("Some are fixed by now, and the same home can be in the list twice. Reporting is a choice, so there may be more. If your well fails, report it, and also ask for water: in the San Joaquin Valley call 559-802-1685. Elsewhere, call your county's emergency services office.",
            "Algunos ya están arreglados, y la misma casa puede estar dos veces en la lista. Reportar es voluntario, así que puede haber más. Si su pozo falla, repórtelo y también pida agua: en el valle de San Joaquín llame al 559-802-1685. En otros lugares, llame a la oficina de servicios de emergencia de su condado.")
    return [m.fact("dry_wells", "well", P_DRY, {c: n for c, n in z.items() if n >= FEW}, ({"one": "{n}", "many": "People in this ZIP code area have sent the state {n} reports of a home well that ran dry."}, note[0], src[0]), ({"one": "{n}", "many": "La gente en la zona de este código postal ha mandado al estado {n} reportes de pozos de casas que se secaron."}, note[1], src[1])),
            m.fact("dry_wells_few", "well", P_DRY, {c: 1 for c, n in z.items() if n < FEW}, ("People in this ZIP code area have sent the state a few reports of a home well that ran dry.", note[0], src[0]), ("La gente en la zona de este código postal ha mandado al estado unos pocos reportes de pozos de casas que se secaron.", note[1], src[1]))]


# ---------- ground
def wells():
    rows = CA.raw_json("wells.json")
    for k, known in (("WellStatus", OPEN_WELL | OTHER_WELL), ("WellType", None), ("inHPZ", HPZ)):
        if known:
            for r, w in zip(rows, m.words(f"wells, {k}", [r[k] for r in rows], known, 1 if k == "inHPZ" else 0.01)):
                r[k] = w
    for r, w in zip(rows, m.words("wells, WellType", [str(r["WellType"] or "").upper() for r in rows], OIL_TYPES | NOT_OIL)):
        r["WellType"] = w
    s, ty, hp = (collections.Counter(r[k] for r in rows) for k in ("WellStatus", "WellType", "inHPZ"))
    print("wells by the state's own words:", dict(s), dict(ty), dict(hp))
    if none := sum(not str(r["API"] or "").strip() for r in rows):
        print(f"LOOK: {none:,} wells have no number, and count as one")
    one = {}
    for r in rows:
        if r["API"] in one and one[r["API"]]["WellStatus"] in OPEN_WELL and r["WellStatus"] not in OPEN_WELL:      # an open row wins, and then the last one
            continue
        one[r["API"]] = r
    if len(rows) - len(one) > 0.01 * len(rows):
        sys.exit(f"wells: {len(rows) - len(one):,} rows repeat a well's number. Look at why first")
    oil = [r for r in one.values() if str(r["WellType"]).upper() in OIL_TYPES]
    ok = m.usable(CA)
    alive = [r for r in oil if r["WellStatus"] in OPEN_WELL]
    if not any(r["inHPZ"] == "Verified HPZ" for r in alive):
        sys.exit("wells: not one is in a checked health zone any more. Look at why first")
    n = counted("active and idle wells", alive, "Latitude", "Longitude")
    day = CA.day().name
    src = [{"name": "California Department of Conservation, Geologic Energy Management Division (CalGEM), WellSTAR", "url": WELLS, "pulled": day}]
    lost = sum(1 for r in alive if not ok(r["Latitude"], r["Longitude"]))
    note = f"Wells the state lists as Active or Idle. Active means drilled and finished, not that it pumps today. Water, observation, core, dry and test holes are left out, and so are EPA's injection wells and geothermal wells. {lost:,} have no usable location."
    pts = sorted((round(float(r["Latitude"]) * 1e4), round(float(r["Longitude"]) * 1e4)) for r in alive if ok(r["Latitude"], r["Longitude"]))
    extra = {"oil-gas.json": {"rows": [{"zcta": z, "wells": c} for z, c in sorted(n.items())]}, "oil-gas-points.json": {"lat": [a for a, _ in pts], "lon": [b for _, b in pts]}}
    who = ("California Department of Conservation, CalGEM well list.", "Departamento de Conservación de California, lista de pozos de CalGEM.")
    facts = [m.fact("wells_near_homes", "nearby", P_WELLS, counted("active and idle wells in a checked health zone", [r for r in alive if r["inHPZ"] == "Verified HPZ"], "Latitude", "Longitude"),
            ({"one": "The state has confirmed that 1 of the active or idle oil and gas wells in this ZIP code area is within 3,200 feet of a home, a school or another place it protects.", "many": "The state has confirmed that {n} of the active and idle oil and gas wells in this ZIP code area are within 3,200 feet of homes, schools or other places it protects."},
             "The state is still checking other wells, so there may be more. With few exceptions, new wells aren't allowed that close, but old ones may keep running. Before big work on one starts, the company must tell owners and renters nearby, and test your water well if you ask.", who[0]),
            ({"one": "El estado confirmó que 1 de los pozos de petróleo y gas activos o parados en la zona de este código postal está a 3,200 pies o menos de una casa, una escuela u otro lugar que protege.", "many": "El estado confirmó que {n} de los pozos de petróleo y gas activos y parados en la zona de este código postal están a 3,200 pies o menos de casas, escuelas u otros lugares que protege."},
             "El estado todavía está revisando otros pozos, así que puede haber más. Con pocas excepciones, ya no se permiten pozos nuevos tan cerca, pero los viejos pueden seguir. Antes de empezar un trabajo grande en uno, la compañía debe avisar a los dueños e inquilinos cercanos, y analizar su pozo de agua si usted lo pide.", who[1])),
        m.fact("wells_idle", "nearby", "https://www.conservation.ca.gov/calgem/idle_well", counted("idle wells", [r for r in alive if r["WellStatus"] == "Idle"], "Latitude", "Longitude"),
            ({"one": "1 oil or gas well in this ZIP code area is idle: it hasn't worked for two years or more, and isn't plugged.", "many": "{n} oil and gas wells in this ZIP code area are idle: they haven't worked for two years or more, and aren't plugged."}, "An idle well can leak without anyone seeing it. If you find one that leaks or smells, stay away and call 911.", who[0]),
            ({"one": "1 pozo de petróleo o gas en la zona de este código postal está parado: no ha trabajado en dos años o más, y no está sellado.", "many": "{n} pozos de petróleo y gas en la zona de este código postal están parados: no han trabajado en dos años o más, y no están sellados."}, "Un pozo parado puede tener fugas sin que nadie lo vea. Si encuentra uno con fugas o mal olor, no se acerque y llame al 911.", who[1])),
        m.fact("wells_plugged", "nearby", "https://maps.conservation.ca.gov/calgem/HPZ/", counted("plugged wells", [r for r in oil if r["WellStatus"] == "Plugged"], "Latitude", "Longitude"),
            ({"one": "The state also lists 1 plugged oil or gas well in this ZIP code area: closed for good, but still in the ground.", "many": "The state also lists {n} plugged oil and gas wells in this ZIP code area: closed for good, but still in the ground."}, "A plugged well can sit under a street, a yard or a house. If you're buying, building or digging, look up the address on the state's map first.", who[0]),
            ({"one": "El estado también tiene en su lista 1 pozo de petróleo o gas sellado en la zona de este código postal: cerrado para siempre, pero todavía en la tierra.", "many": "El estado también tiene en su lista {n} pozos de petróleo y gas sellados en la zona de este código postal: cerrados para siempre, pero todavía en la tierra."}, "Un pozo sellado puede estar debajo de una calle, un patio o una casa. Si va a comprar, construir o excavar, busque primero la dirección en el mapa del estado.", who[1]))]
    return facts, extra, src, note


def cases():
    rows = CA.raw_json("geotracker.json")
    print("open cases by kind and status:", dict(collections.Counter((r["case_type"], r["status"]) for r in rows)))
    es_ = CA.raw_json("envirostor.json")
    print("EnviroStor, only for the log:", dict(collections.Counter(r["status"] for r in es_)))
    who = ("California State Water Resources Control Board, GeoTracker.", "Junta Estatal de Control de Recursos del Agua de California, GeoTracker.")
    note = ("This doesn't mean your tap water is affected. Water companies must test their water, and your yearly water report shows the results. If you have a well close to one, ask a lab what to test for. Closed cases aren't counted, and closed doesn't always mean all of it is gone.",
            "Esto no quiere decir que el agua de su llave esté afectada. Las compañías de agua deben analizar su agua, y el informe anual muestra los resultados. Si tiene un pozo cerca de uno, pregunte a un laboratorio qué buscar. No se cuentan los casos cerrados, y cerrado no siempre quiere decir que ya no queda nada.")
    a = counted("leaking tank cases", [r for r in rows if r["case_type"].startswith("LUST")], "latitude", "longitude", "global_id")
    b = counted("other open cleanup cases", [r for r in rows if not r["case_type"].startswith("LUST")], "latitude", "longitude", "global_id")
    return [m.fact("leaking_tanks", "nearby", P_TRACK, a, ({"one": "1 leaking underground fuel tank case is open in this ZIP code area.", "many": "{n} leaking underground fuel tank cases are open in this ZIP code area."}, note[0], who[0]), ({"one": "En la zona de este código postal hay 1 caso abierto de un tanque de combustible subterráneo con fugas.", "many": "En la zona de este código postal hay {n} casos abiertos de tanques de combustible subterráneos con fugas."}, note[1], who[1])),
            m.fact("spill_sites", "nearby", P_TRACK, b, ({"one": "The state's water board also has 1 other open cleanup case in this ZIP code area, for soil or groundwater.", "many": "The state's water board also has {n} other open cleanup cases in this ZIP code area, for soil or groundwater."}, "They range from old dry cleaners to factories and pipelines. Some are open with nobody working on them. Search GeoTracker by address to see what each one is.", who[0]),
                   ({"one": "La junta del agua del estado también tiene en la zona de este código postal 1 caso más de limpieza abierto, de suelo o agua subterránea.", "many": "La junta del agua del estado también tiene en la zona de este código postal {n} casos más de limpieza abiertos, de suelo o agua subterránea."}, "Van desde tintorerías viejas hasta fábricas y tuberías. Algunos siguen abiertos sin que nadie trabaje en ellos. Busque por dirección en GeoTracker para ver qué es cada uno.", who[1]))]


def screen():
    """Two single measures. Pounds per square mile are averaged by land, which is right for a number per square mile. Diesel is the tract at the ZIP code area's point."""
    import geopandas as gpd, shapely
    rows = CA.raw_json("ces.json")
    if text := sum(isinstance(r[k], str) for r in rows for k in ("Pesticides", "Diesel_PM_Pctl")):
        sys.exit(f"CalEnviroScreen: {text} numbers came as text")
    val = lambda x: float(x) if isinstance(x, (int, float)) and x >= 0 else None      # the state writes -999 for no number
    g = m.frame(CA, rows, ("Pesticides", "Diesel_PM_Pctl"))
    g["p"], g["d"] = g.Pesticides.map(val), g.Diesel_PM_Pctl.map(val)
    z, tree = m.zones(CA), shapely.STRtree(g.geometry.values)
    farm = {}
    for code, a in zip(z.zcta, z.geometry):
        hit = [i for i in tree.query(a, predicate="intersects") if g.p.iloc[i] == g.p.iloc[i] and g.p.iloc[i] is not None]
        w = [shapely.intersection(g.geometry.iloc[i], a).area for i in hit]
        if sum(w) > 0.5 * a.area:
            v = sum(x * g.p.iloc[i] for x, i in zip(w, hit)) / sum(w)
            if v >= 1:
                farm[code] = round(v)
    pts = CA.load("zcta.json")["rows"]
    near = gpd.GeoSeries(gpd.points_from_xy([p["lon"] for p in pts], [p["lat"] for p in pts]), crs=4326).to_crs(CA.epsg)
    diesel = {}
    for p, q in zip(pts, near):
        i = tree.query(q, predicate="intersects")
        if len(i) and (d := g.d.iloc[i[0]]) == d and d is not None:
            diesel[p["zcta"]] = min(99, int(d))
    top = sorted(farm.values())
    print(f"farm pesticides: {len(farm)} ZIP code areas with 1 pound or more per square mile, middle {top[len(top) // 2] if top else 0:,}, highest {sorted(farm.items(), key=lambda x: -x[1])[:5]}. Diesel: {len(diesel)} ZIP code areas")
    who = ("CalEnviroScreen 5.0, California Office of Environmental Health Hazard Assessment, July 2026. The area number is worked out by Ground Truth.", "CalEnviroScreen 5.0, Oficina de Evaluación de Peligros para la Salud Ambiental de California, julio de 2026. El número de la zona lo calculó Ground Truth.")
    return [m.fact("farm_pesticides", "nearby", "https://spraydays.cdpr.ca.gov", farm,
            ({"one": "Farms in this ZIP code area used about 1 pound a year of the riskier pesticides for each square mile, on average from 2022 to 2024.", "many": "Farms in this ZIP code area used about {n} pounds a year of the riskier pesticides for each square mile, on average from 2022 to 2024."},
             "It counts 124 pesticides the state picked because they are more harmful and get into the air easily. Homes, parks and golf courses aren't counted. You can get a free text or e-mail before many of them are used near you: sign up at SprayDays.", who[0]),
            ({"one": "Los campos en la zona de este código postal usaron cerca de 1 libra al año de los pesticidas de más riesgo por cada milla cuadrada, en promedio de 2022 a 2024.", "many": "Los campos en la zona de este código postal usaron cerca de {n} libras al año de los pesticidas de más riesgo por cada milla cuadrada, en promedio de 2022 a 2024."},
             "Cuenta 124 pesticidas que el estado escogió porque son más dañinos y pasan al aire con facilidad. No cuenta casas, parques ni campos de golf. Puede recibir gratis un texto o un correo antes de que usen muchos de ellos cerca de usted: inscríbase en SprayDays.", who[1])),
        m.fact("diesel", "air", P_CES, diesel,
            ({"zero": "The neighborhood at the middle of this ZIP code area is among the lowest in California for diesel exhaust.", "one": "The neighborhood at the middle of this ZIP code area has more diesel exhaust than 1 in 100 California neighborhoods.", "many": "The neighborhood at the middle of this ZIP code area has more diesel exhaust than {n} in 100 California neighborhoods."},
             "Trucks, trains, ships and warehouses make most of it. It's a ranking worked out by a model, not a measurement at your home, and it changes from street to street.", who[0]),
            ({"zero": "El vecindario del centro de la zona de este código postal está entre los que menos humo de diésel tienen en California.", "one": "El vecindario del centro de la zona de este código postal tiene más humo de diésel que 1 de cada 100 vecindarios de California.", "many": "El vecindario del centro de la zona de este código postal tiene más humo de diésel que {n} de cada 100 vecindarios de California."},
             "La mayor parte sale de camiones, trenes, barcos y bodegas. Es una comparación calculada con un modelo, no una medición en su casa, y cambia de una calle a otra.", who[1]))]


def fire():
    s = m.share(CA, m.frame(CA, CA.raw_json("fire-state.json") + CA.raw_json("fire-city.json")))
    z = {c: max(1, round(100 * v)) for c, v in s.items() if v >= 0.005}
    print(f"Very High fire zones: {len(z)} ZIP code areas, {sum(v >= 50 for v in z.values())} with half or more of their land")
    return [m.fact("fire_zone", "climate", P_FIRE, z,
        ({"one": "About 1% of the land in this ZIP code area is in a Very High fire hazard zone on the state's maps.", "many": "About {n}% of the land in this ZIP code area is in a Very High fire hazard zone on the state's maps."},
         "The maps go by land, slope and weather over 30 to 50 years. They don't count a safer roof or cleared brush, and federal land isn't on them. Look up your address on the state's map.", "Worked out by Ground Truth from CAL FIRE's maps of 2024 (state land) and 2025 (city land)."),
        ({"one": "Cerca del 1% de la tierra en la zona de este código postal está en una zona de peligro de incendio Muy Alto (Very High) en los mapas del estado.", "many": "Cerca del {n}% de la tierra en la zona de este código postal está en una zona de peligro de incendio Muy Alto (Very High) en los mapas del estado."},
         "Los mapas miran la tierra, la pendiente y el clima de 30 a 50 años. No cuentan un techo más seguro ni la maleza cortada, y no incluyen tierras federales. Busque su dirección en el mapa del estado.", "Calculado por Ground Truth con los mapas de CAL FIRE de 2024 (tierras del estado) y 2025 (ciudades)."))]


def waves():
    s = m.share(CA, m.frame(CA, CA.raw_json("tsunami.json")))
    z = {c: 1 for c, v in s.items() if v > 0.0002}
    print(f"tsunami: {len(z)} ZIP code areas reach into the state's hazard area")
    if not 60 <= len(z) <= 330:
        sys.exit("that many can't be right for California's coast")
    return [m.fact("tsunami", "climate", P_WAVES, z,
        ("Part of this ZIP code area is in a tsunami hazard area.", "If you feel a strong or long earthquake at the coast, drop, cover your head and hold on. When the shaking stops, walk inland or to high ground right away. Don't wait for a siren or a message. Stay there until officials say you can go back. Look up your address on the state's map.", "California Geological Survey."),
        ("Una parte de la zona de este código postal está en un área de peligro de tsunami.", "Si siente un terremoto fuerte o largo en la costa, agáchese, cúbrase la cabeza y agárrese. Cuando deje de temblar, camine de inmediato tierra adentro o a un lugar alto. No espere una sirena ni un mensaje. Quédese ahí hasta que las autoridades digan que puede volver. Busque su dirección en el mapa del estado.", "Servicio Geológico de California."))]


def radon():
    parts = m.by_part(CA, CA.raw_json("radon-zones.json"), "Rn_ZONE_POTENTIAL")
    z = {}
    for w in ("Low", "Moderate", "High", "Very High"):      # the highest class that covers 5% or more of the land wins
        for c, v in parts.get(w, {}).items():
            if v >= 0.05:
                z[c] = "high" if "High" in w else w.lower()
    print(f"radon zones: { {w: sum(v == w for v in z.values()) for w in ('low', 'moderate', 'high')} } ZIP code areas; all others aren't mapped")
    who = ("California Geological Survey, indoor radon potential zones.", "Servicio Geológico de California, zonas de potencial de radón en casas.")
    line = {"high": ("Part of this ZIP code area is in a zone the state rates High for radon: more than 20 in 100 homes may have too much.", "Una parte de la zona de este código postal está en un área que el estado califica con radón Alto: más de 20 de cada 100 casas podrían tener demasiado."),
            "moderate": ("Part of this ZIP code area is in a zone the state rates Moderate for radon: 5 to 20 in 100 homes may have too much.", "Una parte de la zona de este código postal está en un área que el estado califica con radón Moderado: de 5 a 20 de cada 100 casas podrían tener demasiado."),
            "low": ("The state rates all or most of the part of this area it has mapped as Low for radon: fewer than 5 in 100 homes may have too much.", "El estado califica con radón Bajo toda o casi toda la parte de esta zona que tiene en su mapa: menos de 5 de cada 100 casas podrían tener demasiado.")}
    note = ("A home can be high in any zone. Only a test of your own home can tell you.", "Una casa puede tener mucho radón en cualquier zona. Solo una prueba en su propia casa se lo dice.")
    return [m.fact(f"radon_zone_{k}", "home", P_RADON, {c: 1 for c, w in z.items() if w == k}, (en, note[0], who[0]), (es, note[1], who[1])) for k, (en, es) in line.items()]


def dams():
    rows = CA.raw_json("dams.json")
    # The words and their meaning: "Definitions for Downstream Hazard and Condition Assessment", Division of Safety of Dams, September 2021. "Not Rated" is one of
    # them; a blank isn't. So a dam with a blank gets no line at all: the state doesn't say how it is, or what lies below it.
    haz = m.words("dams, downstream hazard", [r["Downstream_Hazard"] for r in rows], {"Extremely High", "High", "Significant", "Low"})
    how = m.words("dams, condition", [r["Condition_Assessment"] for r in rows], {"Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated"}, 0.02)
    print("dams, the state's own words:", dict(collections.Counter(haz)), dict(collections.Counter(how)))
    print("  dams with a blank, in no line:", [(r["Dam_Name"], r["State_ID"], h or "no hazard class", c or "no condition") for r, h, c in zip(rows, haz, how) if not h or not c][:40])
    rows = [{**r, "Downstream_Hazard": h, "Condition_Assessment": c, "Dam_Name": str(r["Dam_Name"] or "").strip() or f"Dam {r['State_ID']}"} for r, h, c in zip(rows, haz, how)]
    ok = m.usable(CA)
    if away := [r["Dam_Name"] for r in rows if r["Downstream_Hazard"].endswith("High") and r["Condition_Assessment"] in ("Fair", "Poor", "Unsatisfactory") and not ok(r["Latitude"], r["Longitude"])]:
        print("LOOK: dams that belong in a line and have no usable place:", away)
    use = [r for r in rows if r["Downstream_Hazard"].endswith("High") and ok(r["Latitude"], r["Longitude"])]
    spots = lambda want: sorted(({"name": m.calm(r["Dam_Name"]) + (" (Unsatisfactory)" if r["Condition_Assessment"] == "Unsatisfactory" else ""), "lat": round(float(r["Latitude"]), 4), "lon": round(float(r["Longitude"]), 4)} for r in use if r["Condition_Assessment"] in want), key=lambda x: (x["lat"], x["lon"]))
    who = ("California Department of Water Resources, Division of Safety of Dams, October 2025. Federal dams aren't on this list.", "Departamento de Recursos Hídricos de California, División de Seguridad de Presas, octubre de 2025. Las presas federales no están en esta lista.")
    below = ("Being close doesn't mean you're below it. See the state's flood maps for each dam, and sign up for your county's emergency alerts.", "Estar cerca no quiere decir que usted esté abajo de ella. Vea los mapas de inundación del estado para cada presa, e inscríbase para los avisos de emergencia de su condado.")
    groups = []
    for key, want, en, es, ne, ns in (
        ("dams_poor", {"Poor", "Unsatisfactory"}, "Dams the state rates in poor condition, where a break would likely cost lives,", "Presas que el estado califica en mala condición, donde una rotura probablemente costaría vidas,", "Poor means something must be fixed, or that not enough is known. It doesn't mean the dam is about to break. A dam marked Unsatisfactory is worse: it needs work right away.", "Mala quiere decir que hay algo por arreglar, o que no se sabe lo suficiente. No quiere decir que la presa esté a punto de romperse. Una presa marcada como Unsatisfactory (no satisfactoria) está peor: necesita arreglos de inmediato."),
        ("dams_fair", {"Fair"}, "Dams the state rates in fair condition, where a break would likely cost lives,", "Presas que el estado califica en condición regular, donde una rotura probablemente costaría vidas,", "Fair means the dam holds in normal use, but could have a problem in a rare big storm or earthquake.", "Regular quiere decir que la presa aguanta en uso normal, pero podría tener un problema en una tormenta o un terremoto muy grande y poco común.")):
        sites = spots(want)
        print(f"{key}: {len(sites)}")
        if sites:
            groups.append({"key": key, "section": "safe", "miles": 10, "url": P_DAMS, "en": {"title": en + " within {mi} miles:", "title_zip": en + " in this ZIP code area or within {mi} miles of its middle:", "item": "{name}, {miles} miles away", "note": f"{ne} {below[0]}", "source": who[0]},
                           "es": {"title": es + " a {mi} millas o menos:", "title_zip": es + " en la zona de este código postal o a {mi} millas o menos de su centro:", "item": "{name}, a {miles} millas", "note": f"{ns} {below[1]}", "source": who[1]}, "sites": sites})
    return groups


def build():
    day = CA.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    (wf, extra, wsrc, wnote), *rest, groups = m.parts(wells, failing, risk, tiny, dry, cases, screen, fire, waves, radon, dams)
    facts = [*wf, *(f for part in rest for f in part)]
    today = dt.date.today().isoformat()
    for name, body in extra.items():
        CA.save(name, {"meta": {"sources": wsrc, "built": today, "notes": wnote + (" Degrees x 10,000, sorted by latitude." if "points" in name else "")}, **body})
    facts = m.write(CA, facts, groups, [*wsrc, src("State Water Board, SAFER Failing and At-Risk list", P_SAFER), src("State Water Board, 2026 risk map for home wells", RISK), *([src("Department of Water Resources, Dry Well Reporting System", P_DRY)] if CA.raw_json("dry-wells.json")["rows"] else []), src("State Water Board, GeoTracker", TRACK),
        src("OEHHA, CalEnviroScreen 5.0", CES), src("CAL FIRE, fire hazard severity zones 2024 and 2025", FIRE_STATE), src("California Geological Survey, tsunami hazard area", WAVES), src("California Geological Survey, radon potential zones", RADON), src("Department of Water Resources, dams under state jurisdiction", DAMS)],
        f"From lists read on {day}. Counts are of points inside each ZIP code area, or within half a mile of it. " + (f"Dry well reports: under {FEW} the line says a few." if CA.raw_json("dry-wells.json")["rows"] else "Dry well reports aren't here: the state's site refuses the file to programs."))
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    many = [f for f in facts if f["key"].startswith("failing_CA")]
    m.tell([f for f in facts if f not in many] + many[:2])
    per = collections.Counter(z for f in many for z in f["zips"])
    print("ZIP code areas with the most systems on the Failing list:", per.most_common(8))
    for g in groups:
        for l in ("en", "es"):
            print(f"  {g['key']}: {g[l]['title_zip']} | {g[l]['item']} | {g[l]['note']} [{g[l]['source']}]")


# ---------- check: other code
def check():
    bad, f = m.plain_checks(CA, forbidden=("OperatorName", "LeaseName", "caseworker"))
    bad = [b for b in bad if b != "oil-gas-points.json: fields that must not be there: ['.lat[a bare int]', '.lon[a bare int]']"]      # that file is two lists of numbers, on purpose
    bad = m.only_our_phones(CA, bad, {"559-802-1685"})
    if any("'Residence'" in b for b in bad) and "Residence" not in "".join(json.dumps(x, ensure_ascii=False) for k, x in f.items() if not k.startswith("failing_CA")) and "Residence" not in (CA.out / "local-sites.json").read_text(encoding="utf-8"):
        bad = [b for b in bad if "'Residence'" not in b]       # only in a water system's own name
    zs, ok = {z["zcta"]: z for z in CA.load("zcta.json")["rows"]}, m.usable(CA)
    bare = lambda x: str(x or "").strip()
    all_ = [{**x, "WellStatus": bare(x["WellStatus"]), "WellType": bare(x["WellType"]).upper(), "inHPZ": bare(x["inHPZ"])} for x in CA.raw_json("wells.json")]
    w = [x for x in {x["API"]: x for x in sorted(all_, key=lambda x: x["WellStatus"] in OPEN_WELL)}.values() if x["WellType"] and x["WellType"] not in NOT_OIL]
    P = lambda rows, a, b: [(float(x[a]), float(x[b])) for x in rows if ok(x[a], x[b])]
    og = json.loads((CA.out / "oil-gas.json").read_text())
    pt = json.loads((CA.out / "oil-gas-points.json").read_text())
    gt = list({(x["global_id"], x["case_type"]): x for x in CA.raw_json("geotracker.json")}.values())
    alive = [x for x in w if x["WellStatus"] in ("Active", "Idle")]
    for key, have, pts in (("oil-gas.json", {x["zcta"]: x["wells"] for x in og["rows"]}, P(alive, "Latitude", "Longitude")),
                           ("wells_near_homes", None, P([x for x in alive if x["inHPZ"] == "Verified HPZ"], "Latitude", "Longitude")), ("wells_idle", None, P([x for x in alive if x["WellStatus"] == "Idle"], "Latitude", "Longitude")),
                           ("wells_plugged", None, P([x for x in w if x["WellStatus"] == "Plugged"], "Latitude", "Longitude")),
                           ("leaking_tanks", None, P([x for x in gt if x["case_type"] == "LUST Cleanup Site"], "latitude", "longitude")), ("spill_sites", None, P([x for x in gt if x["case_type"] == "Cleanup Program Site"], "latitude", "longitude")),
                           ("tiny_systems", None, P(list({x["pwsid"]: x for x in CA.raw_json("tiny.json")}.values()), "lat", "long")),
                           ("dry_wells", None, P(CA.raw_json("dry-wells.json")["rows"], "lat", "lon"))):
        if have is None:
            have = f.get(key, {"zips": {}})["zips"]
        bad += m.differ(key, have, m.recount(CA, pts), (lambda n: n >= FEW) if key == "dry_wells" else (lambda n: n > 0))
    if len(pt["lat"]) != len(P(alive, "Latitude", "Longitude")) or pt["lat"] != sorted(pt["lat"]) or len(pt["lat"]) != len(pt["lon"]):
        bad.append(f"oil-gas-points.json: {len(pt['lat'])} points, {len(P(alive, 'Latitude', 'Longitude'))} counted again, or not sorted")
    risk_ = [x for x in CA.raw_json("risk.json") if bare(x["wq"])]
    spots = lambda rows: [(x["lat"], x["lon"]) for x in rows]      # the middle of a square mile. Nothing is dropped here, and build() drops nothing either
    bad += m.differ("home well blocks", {z: n for k in f if k.startswith("well_blocks_") for z, n in f[k]["zips"].items()}, m.recount(CA, spots(risk_)))
    for k, codes in (("nitrate", {"NO3N"}), ("arsenic", {"AS"}), ("uranium", {"U"}), ("tcp", {"TCPR123"}), ("chromium6", {"CR6"}), ("fluoride", {"F"}), ("dbcp", {"DBCP"}), ("pfas", {"PFOA", "PFOS", "PFHXSA", "PFNA", "HFPA-DA"})):
        bad += m.differ(f"home well blocks near {k}", f.get(f"well_near_{k}", {"zips": {}})["zips"], m.recount(CA, spots([x for x in risk_ if codes & {y.strip() for y in str(x["sl1"] or "").split(";")}])))
    twice = [z for z in zs if sum(z in f[k]["zips"] for k in f if k.startswith("well_blocks_")) > 1 or sum(z in f[k]["zips"] for k in f if k.startswith("radon_zone_")) > 1 or sum(z in f[k]["zips"] for k in ("dry_wells", "dry_wells_few") if k in f) > 1]
    if twice:
        bad.append(f"two answers of one kind for a ZIP code: {twice[:5]}")
    if low := {z: n for z, n in f.get("dry_wells", {"zips": {}})["zips"].items() if n < FEW}:
        bad.append(f"dry well reports shown for fewer than {FEW}: {low}")
    if ("dry_wells_not_shown" in f) == bool(CA.raw_json("dry-wells.json")["rows"]) or set(f.get("dry_wells_not_shown", {"zips": zs})["zips"]) != set(zs):
        bad.append("dry wells: with no list, every ZIP code area must say that it isn't shown, and with one, none")
    if set(f.get("dry_wells_few", {"zips": {}})["zips"].values()) - {1}:
        bad.append("dry_wells_few gives a count")
    listed = {x["water_system_number"] for x in CA.raw_json("safer-map.json") if x["final_safer_status"] == "Failing"}
    ours = {k[8:] for k in f if k.startswith("failing_CA")}
    print(f"Failing list: {len(ours)} named, {len(ours & listed)} of them also Failing on the state's map of February 2026")
    j, (to, name), layer = CA.raw_json("safer.json"), m.served(CA), {x["water_system_number"]: x for x in CA.raw_json("safer-map.json")}
    on = {x["id"] for x in j["rows"] if (str(x.get("status") or "").strip() or str(x.get("failing", "")).strip()).lower() in ("failing", "yes", "y", "true", "1")} if j["found"] else listed
    want = {k for k in on if k in to and k in name}
    print(f"  {len(on)} systems on the list, {len(want)} of them serve homes in a ZIP code area we know, {len(on - want)} others")
    if ours != want or len(ours) < 100:
        bad.append(f"the Failing list: {len(ours)} named in the file, {len(want)} expected (100 or more), {len(on)} on the list. Only in one: {sorted(ours ^ want)[:12]}")
    if wrong := [k for k in ours & want if set(f[f"failing_{k}"]["zips"]) != set(to[k])]:
        bad.append(f"the Failing list: not where the system serves: {wrong[:12]}")
    bad += m.differ("failing_other_places", f.get("failing_other_places", {"zips": {}})["zips"], m.recount(CA, [(layer[k]["lat"], layer[k]["lon"]) for k in on - want if k in layer and layer[k]["lat"]]))
    if len(ours & listed) < 0.3 * len(ours):
        bad.append("the Failing list hardly agrees with the state's own map")
    for z, k, yes in (("90755", "wells_plugged", True), ("93268", "wells_idle", True), ("96161", "fire_zone", True), ("94111", "fire_zone", False), ("95531", "tsunami", True), ("93301", "tsunami", False), ("93640", "farm_pesticides", True), ("93615", "well_near_nitrate", True)):
        # Signal Hill, Taft, Truckee, downtown San Francisco, Crescent City, Bakersfield, Mendota, Cutler
        if z in zs and (z in f.get(k, {"zips": {}})["zips"]) != yes:
            bad.append(f"{k} {'is missing' if yes else 'should not be'} in {z}")
    said = lambda x, k: str(x[k] or "").strip()
    want = {k: sorted((round(float(x["Latitude"]), 4), round(float(x["Longitude"]), 4)) for x in CA.raw_json("dams.json") if said(x, "Downstream_Hazard") in ("High", "Extremely High") and said(x, "Condition_Assessment") in v and ok(x["Latitude"], x["Longitude"])) for k, v in (("dams_poor", ("Poor", "Unsatisfactory")), ("dams_fair", ("Fair",)))}
    p = CA.out / "local-sites.json"
    have = {g["key"]: sorted((x["lat"], x["lon"]) for x in g["sites"]) for g in json.loads(p.read_text(encoding="utf-8"))["groups"]} if p.exists() else {}
    print("dams counted again:", {k: (len(have.get(k, [])), len(v)) for k, v in want.items()})
    if any(have.get(k, []) != v for k, v in want.items()):
        bad.append("dams: the file and the state's list differ")
    if any(not 1 <= v <= 100 for v in f["fire_zone"]["zips"].values()):
        bad.append("fire_zone: a share that isn't 1 to 100")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "places": places, "app": lambda dest: m.to_app(CA, dest)}[sys.argv[1]](*sys.argv[2:])
