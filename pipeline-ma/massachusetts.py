"""Massachusetts' own records. Run after the shared build has made site-data/MA/site/, and after ma_people.py write.

  .venv/bin/python -B -I pipeline-ma/massachusetts.py fetch    # downloads into data/raw/MA-local/<date>/
  .venv/bin/python -B -I pipeline-ma/massachusetts.py build    # writes site-data/MA/local/ (or into the folder in GT_OUT)
  .venv/bin/python -B -I pipeline-ma/massachusetts.py check    # counts everything again another way
  .venv/bin/python -B -I pipeline-ma/massachusetts.py app release/public/data    # puts the shared files and these into the app

What it makes:
- local-facts.json: each water system's own PFAS tests from the state's data portal; the state's 2020 to 2022 tests of private wells by town, matched to ZIP code areas; places with oil or chemical
  pollution on the state's list, and ones with a legal limit on how the land may be used; streams and lakes in trouble.
- local-sites.json: dams where a break could kill someone, and the ones of those rated poor or unsatisfactory.

Terms. MassGIS asks for its credit line on its map layers (CREDIT). The state's private well layers say "Permission is granted to copy and use the materials herein". No name, address or owner is asked for.
Every PFAS figure says what it is compared with: the state's limit is 20 parts per trillion for six PFAS added together. It is never compared with one PFAS alone.
"""
import collections, datetime as dt, json, sys, time, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import akaz_tools, ky_tools as m, ma_names  # noqa: E402
akaz_tools.get.__defaults__ = (1,)          # one try: a server that refuses is not asked again

MA = m.State("MA", 26986)      # Massachusetts State Plane, meters, the state's own
EPA = "https://gispub.epa.gov/arcgis/rest/services/OW/ATTAINS_Assessment/MapServer"
STREAMS, AREAS = EPA + "/1", EPA + "/2"
DAMS = "https://geospatial.sec.usace.army.mil/dls/rest/services/NID/National_Inventory_of_Dams_Public_Service/FeatureServer/0"
GIS = "https://arcgisserver.digital.mass.gov/arcgisserver/rest/services/AGOL/"
SITES, LIMITS = GIS + "C21e/FeatureServer/0", GIS + "AUL_Sites/FeatureServer/0"
HOSTED = "https://services1.arcgis.com/7iJyYTjCtKsZS1LR/arcgis/rest/services/"
WELLS, WELL_TESTS = HOSTED + "DATA_PW/FeatureServer/0", HOSTED + "PW_PFAS_DASH/FeatureServer/0"
PORTAL = "https://eeaonline.eea.state.ma.us/EEA/DataLake/V1.0/DataLakeAPI/drinkingWater?"

# How many rows each had on December 30, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"streams.json": 620, "areas.json": 944, "sites.json": 1847, "limits.json": 3461, "dams.json": 339, "wells.json": 351, "well-tests.json": 1793, "pfas6.json": 16374}
CYCLE = 2022
IMPAIRED = "state='MA' AND isimpaired='Y'"
HIGH = "STATE='Massachusetts' AND HAZARD_POTENTIAL='High'"


def sized(name, rows):
    n = SEEN[name]
    if not .8 * n <= len(rows) <= 1.2 * n + 3:
        sys.exit(f"{name}: {len(rows):,} rows now, {n:,} on December 30, 2026. Look before going on")
    return rows


def lines(url, fields, where, page):
    """Like ky_tools.shapes(), for a layer of lines."""
    import shapely
    oid, names = m.about(url)
    if gone := [f for f in fields if f.lower() not in names]:
        sys.exit(f"{url}: no field called {gone}")
    want, rows = m.ask(url, where=where, returnCountOnly="true")["count"], []
    while len(rows) < want:
        got = m.ask(url, where=where, outFields=",".join([oid, *(names[f.lower()] for f in fields)]), orderByFields=oid, resultOffset=len(rows), resultRecordCount=page,
                    returnGeometry="true", outSR=4326, geometryPrecision=5, maxAllowableOffset=0.0001)["features"]
        if not got:
            break
        rows += got
    if len(rows) != want or len({r["attributes"][oid] for r in rows}) != want:
        sys.exit(f"{url}: the server counts {want} rows, sent {len(rows)}")
    out = []
    for r in rows:
        paths = [[q[:2] for q in p] for p in (r.get("geometry") or {}).get("paths", []) if len(p) > 1]
        out.append(({f: r["attributes"][names[f.lower()]] for f in fields}, shapely.MultiLineString(paths) if paths else None))
    return out


def portal(chemical):
    """The state's public test results for one chemical, community systems, finished water only, one page at a time. A result of ND (not detected) is saved as 0."""
    out, n, step = [], 0, 5000
    while True:
        d = json.loads(akaz_tools.get(PORTAL + urllib.parse.urlencode({"ChemicalName": chemical, "Class": "COM", "_start": n, "_end": n + step})))
        out += d["Items"]
        n += step
        if n >= d["TotalCount"] or not d["Items"]:
            break
        time.sleep(1)
    if len(out) != d["TotalCount"]:
        sys.exit(f"{chemical}: the portal counts {d['TotalCount']} rows, sent {len(out)}")
    known("portal, raw or finished", {r["RaworFinished"] for r in out}, {"R", "F"})
    known("portal, unit", {(r["DefContamLimituom"] or "").upper() for r in out}, {"NG/L", ""})
    return [{"p": "MA" + r["PWSId"], "code": r["SampleLocCode"], "place": r["LocationName"], "day": r["CollectedDate"][:10], "v": measured(r["Result"])} for r in out if r["RaworFinished"] == "F"]


def measured(text):
    """The number in a result. ND is 0. Any other word stops the run."""
    text = str(text if text is not None else "").strip()
    if text.upper() in ("ND", ""):
        return 0.0
    try:
        return float(text)
    except ValueError:
        sys.exit(f"portal: a result nobody has read the meaning of: {text!r}")


def fetch():
    J = m.as_wkt
    water = ["assessmentunitidentifier", "reportingcycle", "pathogens", "fishconsumption_use"]
    pt = lambda url, fields, where="1=1": lambda: m.rows_of(url, fields, where, page=1000, geometry=5)
    take = {
        "sites.json": pt(SITES, ["RTN", "STATUS"]),
        "limits.json": pt(LIMITS, ["RTN", "STATUS"]),
        "dams.json": pt(DAMS, ["FEDERAL_ID", "CONDITION_ASSESSMENT", "LAST_INSPECTION_DATE"], HIGH),
        "wells.json": lambda: J(m.rows_of(WELLS, ["TOWN_ID", "TOWN", "wells_sampl", "Wells_over_20"], page=100, coarse=0.0001)),
        "well-tests.json": lambda: m.rows_of(WELL_TESTS, ["Town__City", "PFAS6"], page=1000),
        "areas.json": lambda: J(m.rows_of(AREAS, water, IMPAIRED, page=50, coarse=0.0001)),
        "streams.json": lambda: J(lines(STREAMS, water, IMPAIRED, 500)),
        "pfas6.json": lambda: portal("PFAS6"),
    }
    m.fetch(MA, {n: (lambda n=n, f=f: sized(n, f())) for n, f in take.items()})


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


MILE = 1609.344
# pages for people, each opened on December 30, 2026
P_WATERS = "https://www.mass.gov/lists/integrated-lists-of-waters-related-reports"
P_FISH = "https://www.mass.gov/info-details/freshwater-fish-consumption-advisory-lookup-table"
P_SITES = "https://www.mass.gov/info-details/massgis-data-massdep-tier-classified-oil-andor-hazardous-material-sites-mgl-c-21e"
P_LIMITS = "https://www.mass.gov/info-details/massgis-data-massdep-oil-andor-hazardous-material-sites-with-activity-and-use-limitations-aul"
P_WELLS = "https://mass-eoeea.maps.arcgis.com/apps/dashboards/f15b2464024645ec8215be1685fe88f1"
P_PORTAL = "https://eeaonline.eea.state.ma.us/portal#!/search/drinking-water"
P_DAMS = "https://nid.sec.usace.army.mil/"
CREDIT = "MassGIS (Bureau of Geographic Information), Commonwealth of Massachusetts EOTSS"
BY, POR = "Worked out by Ground Truth from ", "Calculado por Ground Truth con "
MONTHS = "January February March April May June July August September October November December".split()
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
day_en = lambda d: f"{MONTHS[int(d[5:7]) - 1]} {int(d[8:])}, {d[:4]}"
day_es = lambda d: f"{int(d[8:])} de {MESES[int(d[5:7]) - 1]} de {d[:4]}"
num = lambda v: f"{round(v + 1e-9, 1):g}"


def every():
    return {r["zcta"]: 1 for r in MA.load("zcta.json")["rows"]}


# ---------- PFAS in each water system's finished water, from the state's portal
RECENT = 730        # days: a place whose newest test is older than this may be shut, so it isn't used


def yearly(tests):
    """The mean of the last four quarters' means, up to the newest test: how the state's rule looks at a year. tests: [(day, value)] of one place. A quarter with no test isn't counted."""
    q = lambda d: int(d[:4]) * 4 + (int(d[5:7]) - 1) // 3
    by = collections.defaultdict(list)
    for d, v in tests:
        by[q(d)].append(v)
    last = max(by)
    means = [sum(v) / len(v) for k, v in by.items() if k > last - 4]
    return sum(means) / len(means)


def places(rows, today):
    """{system: [(yearly average, newest value, newest day)]}, one for each place where finished water was tested within RECENT days. Two results on one day count as their mean."""
    at, first = collections.defaultdict(lambda: collections.defaultdict(list)), (dt.date.fromisoformat(today) - dt.timedelta(days=RECENT)).isoformat()
    for r in rows:
        at[r["p"], r["code"], r["place"]][r["day"]].append(r["v"])
    out = collections.defaultdict(list)
    for (p, _, _), days in at.items():
        tests = sorted((d, sum(v) / len(v)) for d, v in days.items())
        if tests[-1][0] >= first:
            out[p].append((yearly(tests), tests[-1][1], tests[-1][0]))
    return out


SELLER = "MA6000000"      # the Massachusetts Water Resources Authority. It sells water to the systems with (MWRA) in their names


def pfas():
    rows, systems = MA.raw_json("pfas6.json"), {r["pwsid"]: r for r in MA.load("water-systems.json")["rows"]}
    got, at = places(rows, MA.day().name), collections.defaultdict(set)
    for r in MA.load("zcta-water.json")["rows"]:
        for s in r["systems"]:
            if s.get("inside", 0) >= .05 or ("inside" not in s and s.get("share", 1) >= .05):
                at[s["pwsid"]].add(r["zcta"])
                if "(MWRA" in systems[s["pwsid"]]["name"]:
                    at[SELLER].add(r["zcta"])
    facts, src = [], ("Tests reported to the state by the system. Average worked out by Ground Truth.", "Pruebas que el sistema informó al estado. Promedio calculado por Ground Truth.")
    for p in sorted(at, key=lambda p: (-(systems[p]["population"] or 0), p)):
        if not (v := got.get(p)):
            continue
        name = m.nice_name(ma_names.spelled(systems[p]["name"]))
        if p == SELLER:
            name = "Massachusetts Water Resources Authority (MWRA)"
        top, (_, new, day) = max(x[0] for x in v), max(v, key=lambda x: (x[1], x[2]))
        if not top and not new:
            day = max(x[2] for x in v)
            en, es = f"{name}: none of the six was found, newest test {day_en(day)}.", f"{name}: no se encontró ninguno de los seis, prueba más nueva del {day_es(day)}."
        else:
            en = f"{name}: highest yearly average at one place {num(top)} ppt. Highest of the newest tests {num(new)} ppt, from {day_en(day)}."
            es = f"{name}: promedio anual más alto en un punto, {num(top)} ppt. La más alta de las pruebas más nuevas, {num(new)} ppt, del {day_es(day)}."
        facts.append(m.fact("pfas6_" + p, "water", P_PORTAL, dict.fromkeys(at[p], 1), (en, "", src[0]), (es, "", src[1])))
    told = {z for f in facts for z in f["zips"]}
    print(f"pfas: {len(rows):,} finished water tests, {len(got)} systems with a test in {RECENT} days, {len(facts)} shown in {len(told)} ZIP code areas; most in one {max(collections.Counter(z for f in facts for z in f['zips']).values())}")
    about = m.fact("pfas6", "water", P_PORTAL, dict.fromkeys(told, 1),
        ("PFAS (forever chemicals) in treated water, from the state's own records. Each number is six PFAS added together, in parts per trillion (ppt):",
         "The state's limit is 20 ppt for the six added together, judged on an average over three months. EPA's coming limits are different: 4 ppt each for PFOA and PFOS alone, so don't compare them with these sums. A system can mix water from many places, and one place "
         "can be shut, so these aren't the numbers at your tap. No line for your system? It may be small, or buy its water from another one. Look up every test at the link.", "Massachusetts Department of Environmental Protection (MassDEP), Energy and Environmental Affairs Data Portal."),
        ("PFAS (químicos eternos) en el agua ya tratada, según los registros del propio estado. Cada número es la suma de seis PFAS, en partes por billón (ppt):",
         "El límite del estado es de 20 ppt para los seis sumados, y se mira el promedio de tres meses. Los límites que vienen de la EPA son otros: 4 ppt para el PFOA y 4 para el PFOS, cada uno solo, así que no los compare con estas sumas. Un sistema puede mezclar agua de "
         "muchos puntos, y un punto puede estar cerrado, así que estos no son los números de su llave. ¿No hay una línea de su sistema? Quizás es pequeño, o compra el agua a otro. Busque todas las pruebas en el enlace.", "Departamento de Protección Ambiental de Massachusetts (MassDEP), portal de datos de energía y medio ambiente."))
    return [about, *facts]


# ---------- private wells, by town
def share_of(rows, key):
    """{(ZIP code area, key): (part of the ZIP area, part of the shape)} for areas laid over each other."""
    import geopandas as gpd
    g, z = m.frame(MA, rows, (key,)), m.zones(MA)[["zcta", "geometry"]]
    whole, land = g.geometry.area.groupby(g[key]).sum(), dict(zip(z.zcta, z.geometry.area))
    j = gpd.overlay(g[[key, "geometry"]], z, keep_geom_type=True)
    j["part"] = j.geometry.area
    return {(str(c), k): (v / land[c], v / whole[k]) for (c, k), v in j.groupby(["zcta", key]).part.sum().items()}


def town_lines(r, over_too):
    """The town's line in both languages, or None when no well was tested. over_too: results over 20 in the state's other table, which counts repeat tests."""
    n, over, name = int(r["wells_sampl"] or 0), int(r["Wells_over_20"] or 0), r["TOWN"].title()
    if not n:
        return None
    if over_too and not over:
        return (f"{name}: {n} tested. One of the state's two tables shows a well over 20 ppt here, and the other doesn't.", f"{name}: {n} analizados. Una de las dos tablas del estado muestra un pozo por encima de 20 ppt aquí, y la otra no.")
    en = f"{name}: {n} tested, {over or 'none'} over 20 ppt."
    es = f"{name}: {n} {'analizado' if n == 1 else 'analizados'}, {over or 'ninguno'} por encima de 20 ppt."
    return en, es


def in_towns(rows):
    """{town number: ZIP code areas}: the town is a tenth of the area's land or more, or half of the town or more lies in the area."""
    out = collections.defaultdict(set)
    for (c, k), (a, b) in share_of(rows, "TOWN_ID").items():
        if a >= .1 or b >= .5:
            out[k].add(c)
    return out


def wells():
    rows, more = MA.raw_json("wells.json"), collections.Counter()
    for r in MA.raw_json("well-tests.json"):
        more[r["Town__City"].strip().upper()] += (r["PFAS6"] or 0) > 20
    at, facts, told = in_towns(rows), [], set()
    src = ("Tested for the state. Town matched to this ZIP code by Ground Truth.", "Analizado para el estado. Municipio emparejado con este código postal por Ground Truth.")
    for r in sorted(rows, key=lambda r: r["TOWN"]):
        if (said := town_lines(r, more[r["TOWN"].upper()])) and at[r["TOWN_ID"]]:
            told |= at[r["TOWN_ID"]]
            facts.append(m.fact(f"welltown_{r['TOWN_ID']}", "well", P_WELLS, dict.fromkeys(at[r["TOWN_ID"]], 1), (said[0], "", src[0]), (said[1], "", src[1])))
    tested, over = sum(int(r["wells_sampl"] or 0) for r in rows), sum(int(r["Wells_over_20"] or 0) for r in rows)
    print(f"wells: {len(facts)} towns with tests, {tested:,} wells, {over} over 20, shown in {len(told)} ZIP code areas; most towns in one: {max(collections.Counter(z for f in facts for z in f['zips']).values())}")
    about = m.fact("welltowns", "well", P_WELLS, dict.fromkeys(told, 1),
        ("From 2020 to 2022 the state paid to test private wells for PFAS (forever chemicals) in towns where most homes use a well. These are its counts for the towns here, not for your ZIP code:",
         f"The number is six PFAS added together. The state's limit for public water is 20 parts per trillion (ppt). In all, about {round(100 * over / tested)} of every 100 wells were over it. Only some wells were tested, and one well can differ from the next. The state now says every "
         "private well should be tested for PFAS.", "Massachusetts Department of Environmental Protection (MassDEP). Towns matched by land area by Ground Truth."),
        ("De 2020 a 2022 el estado pagó pruebas de PFAS (químicos eternos) en pozos privados de pueblos donde casi todas las casas usan pozo. Estas son sus cuentas para los pueblos de aquí, no para su código postal:",
         f"El número es la suma de seis PFAS. El límite del estado para el agua pública es de 20 partes por billón (ppt). En total, cerca de {round(100 * over / tested)} de cada 100 pozos lo pasaban. Solo se analizaron algunos pozos, y uno puede ser distinto del de al lado. El estado "
         "dice ahora que todos los pozos privados deben analizarse para PFAS.", "Departamento de Protección Ambiental de Massachusetts (MassDEP). Municipios emparejados según el terreno por Ground Truth."))
    return [about, *facts]


# ---------- lakes and streams
def miles_in(rows):
    """{ZIP code area: miles of these lines in it}. A line that is there twice counts once."""
    import geopandas as gpd
    one = list({r["g"]: r for r in rows if r["g"]}.values())
    j = gpd.overlay(m.frame(MA, one, kind="LineString")[["id", "geometry"]], m.zones(MA)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.length / MILE
    return {str(c): float(v) for c, v in j.groupby("zcta").part.sum().items()}


def whole_miles(got):
    return {c: max(1, round(v)) for c, v in got.items() if v >= .25}          # under a quarter of a mile may be only the edge of an outline


def fish(r):
    return r["fishconsumption_use"] == "Not Supporting"


def waters():
    import geopandas as gpd
    st, ar = MA.raw_json("streams.json"), MA.raw_json("areas.json")
    known("waters, report", {str(r["reportingcycle"]) for r in st + ar}, {str(CYCLE)})
    known("waters, germs", {str(r["pathogens"]) for r in st + ar}, {"Cause", "Meeting Criteria", "Insufficient Information", "None"})
    known("waters, fish", {str(r["fishconsumption_use"]) for r in st + ar}, {"Not Supporting", "Fully Supporting", "Not Assessed", "Insufficient Information"})
    bad, germs, eat = miles_in(st), miles_in([r for r in st if r["pathogens"] == "Cause"]), miles_in([r for r in st if fish(r)])
    ar = list({(r["assessmentunitidentifier"], r["g"]): r for r in ar if r["g"]}.values())          # some lakes and bays are in the layer twice
    g = m.frame(MA, ar, ("assessmentunitidentifier",)).rename(columns={"assessmentunitidentifier": "unit"})
    whole = g.geometry.area.groupby(g.unit).sum()
    j = gpd.overlay(g[["unit", "geometry"]], m.zones(MA)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.area
    open_water = collections.defaultdict(set)
    for (u, c), part in j.groupby(["unit", "zcta"]).part.sum().items():
        if part >= 40469 or part >= .1 * whole[u]:          # at least 10 acres of it, or a tenth of a small one
            open_water[str(c)].add(u)
    print(f"streams in trouble: {sum(bad.values()):,.0f} miles in {len(bad)} ZIP code areas; for germs {sum(germs.values()):,.0f}; for the fish {sum(eat.values()):,.0f}; lakes in {len(open_water)}")
    src = (BY + f"the state's {CYCLE} report on its waters, on EPA's map.", POR + f"el informe de {CYCLE} de Massachusetts sobre sus aguas, en el mapa de la EPA.")
    return [
        m.fact("streams_impaired", "nearby", P_WATERS, whole_miles(bad),
            ({"one": "About 1 mile of river or stream in this ZIP code area falls short of the state's goals.", "many": "About {n} miles of river and stream in this ZIP code area fall short of the state's goals."},
             "Each stretch fails for at least one use, like swimming, fish life or eating the fish. This isn't about your tap. The state checks some streams and not others.", src[0]),
            ({"one": "Cerca de 1 milla de río o arroyo en la zona de este código postal no cumple las metas del estado.", "many": "Cerca de {n} millas de ríos y arroyos en la zona de este código postal no cumplen las metas del estado."},
             "Cada tramo falla en al menos un uso, como nadar, la vida de los peces o comer el pescado. No se trata del agua de su llave. El estado revisa algunos arroyos y otros no.", src[1])),
        m.fact("streams_germs", "nearby", P_WATERS, whole_miles(germs),
            ({"one": "The state found too many germs in about 1 mile of river or stream in this ZIP code area.", "many": "The state found too many germs in about {n} miles of river and stream in this ZIP code area."},
             "These germs point to waste from people or animals. Keep river and creek water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it.", src[0]),
            ({"one": "El estado encontró demasiados gérmenes en cerca de 1 milla de río o arroyo en la zona de este código postal.", "many": "El estado encontró demasiados gérmenes en cerca de {n} millas de ríos y arroyos en la zona de este código postal."},
             "Estos gérmenes son señal de desechos de personas o animales. No deje que el agua de ríos y arroyos le entre a la boca ni a heridas, sobre todo después de la lluvia, y lávese las manos después de tocarla.", src[1])),
        m.fact("streams_fish", "nearby", P_FISH, whole_miles(eat),
            ({"one": "About 1 mile of river or stream in this ZIP code area fails the state's goal for fish that are safe to eat.", "many": "About {n} miles of river and stream in this ZIP code area fail the state's goal for fish that are safe to eat."},
             "This doesn't say how much is safe to eat, and at some waters the state says to eat no fish. Most streams were never checked for this, so a place with no number here can still have advice. Look up your spot in the state's fish list before you eat your catch.", src[0]),
            ({"one": "Cerca de 1 milla de río o arroyo en la zona de este código postal no cumple la meta del estado para que el pescado sea seguro de comer.", "many": "Cerca de {n} millas de ríos y arroyos en la zona de este código postal no cumplen la meta del estado para que el pescado sea seguro de comer."},
             "Esto no dice cuánto es seguro comer, y en algunas aguas el estado dice que no se coma ningún pescado. La mayoría de los arroyos nunca se revisó para esto, así que un lugar sin número aquí también puede tener consejos. Busque su lugar en la lista del estado sobre el pescado antes de comer lo que pesque.", src[1])),
        m.fact("waters_impaired", "nearby", P_WATERS, {c: len(v) for c, v in open_water.items()},
            ({"one": "1 lake, pond or bay in this ZIP code area falls short of the state's goals.", "many": "{n} lakes, ponds or bays in this ZIP code area fall short of the state's goals."},
             "The reason can be germs, harmful chemicals in the fish, or too much algae. A harbor or a part of a bay can count as one. This isn't about your tap.", src[0]),
            ({"one": "1 lago, laguna o bahía en la zona de este código postal no cumple las metas del estado.", "many": "{n} lagos, lagunas o bahías en la zona de este código postal no cumplen las metas del estado."},
             "La razón puede ser gérmenes, químicos dañinos en los peces o demasiadas algas. Un puerto o parte de una bahía puede contar como uno. No se trata del agua de su llave.", src[1]))]


# ---------- points: how many in each ZIP code area
def per_zip(what, rows, key):
    """{ZIP code area: how many}, each number once. A point in no area counts for the closest one within half a mile."""
    ok, one = m.usable(MA), {}
    for r in rows:
        one.setdefault(r[key], r)
    use = [(k, float(r["lat"]), float(r["lon"])) for k, r in one.items() if ok(r["lat"], r["lon"])]
    z = {c: len(v) for c, v in m.by_zip(MA, use).items()}
    print(f"{what}: {len(rows):,} rows, {len(one):,} different, {len(one) - len(use)} with no usable place, {sum(z.values()):,} in {len(z)} ZIP code areas, most in {sorted(z.items(), key=lambda x: -x[1])[:5]}")
    return z


def sites():
    rows, land = MA.raw_json("sites.json"), MA.raw_json("limits.json")
    known("sites, status", {r["STATUS"] for r in rows}, {"TIERI", "TIERII", "TIER1D"})
    src = (BY + f"a map layer from {CREDIT}, and MassDEP.", POR + f"una capa de mapas de {CREDIT}, y del MassDEP.")
    return [
        m.fact("cleanup_sites", "nearby", P_SITES, per_zip("cleanup sites", rows, "RTN"),
            ({"one": "1 place in this ZIP code area is on the state's list of oil or chemical pollution still being looked into or cleaned up.", "many": "{n} places in this ZIP code area are on the state's list of oil or chemical pollution still being looked into or cleaned up."},
             "These are cases that weren't finished within a year of being reported. The points on the map are rough, and newer cases aren't on it. Being on the list doesn't mean that people are exposed now. The state's site lookup has the file on each one.", src[0]),
            ({"one": "1 lugar en la zona de este código postal está en la lista del estado de contaminación por petróleo o químicos que todavía se estudia o se limpia.", "many": "{n} lugares en la zona de este código postal están en la lista del estado de contaminación por petróleo o químicos que todavía se estudia o se limpia."},
             "Son casos que no terminaron en el año después de reportarse. Los puntos del mapa son aproximados, y los casos más nuevos no están. Estar en la lista no quiere decir que haya personas expuestas ahora. El buscador de sitios del estado tiene el expediente de cada uno.", src[1])),
        m.fact("land_limits", "nearby", P_LIMITS, per_zip("limits on land use", land, "RTN"),
            ({"one": "1 place in this ZIP code area was cleaned up with some pollution left behind, under a legal limit on how the land may be used.", "many": "{n} places in this ZIP code area were cleaned up with some pollution left behind, under legal limits on how the land may be used."},
             "The state calls this an Activity and Use Limitation (AUL). It can forbid things like digging or planting food. Before you buy or rent there, ask for the AUL. It's on file at the county Registry of Deeds.", src[0]),
            ({"one": "1 lugar en la zona de este código postal se limpió dejando algo de contaminación, con un límite legal sobre cómo se puede usar el terreno.", "many": "{n} lugares en la zona de este código postal se limpiaron dejando algo de contaminación, con límites legales sobre cómo se puede usar el terreno."},
             "El estado lo llama Activity and Use Limitation (AUL). Puede prohibir cosas como excavar o sembrar comida. Antes de comprar o rentar allí, pida el AUL. Está archivado en el Registry of Deeds del condado.", src[1]))]


# ---------- dams
RATINGS = {"Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated", "Not Available", "None", ""}
WEAK = {"Poor", "Unsatisfactory"}


def placed(name, rows, miles=0.5):
    """Points for local-sites.json, each with the ZIP code area it is in."""
    ok = m.usable(MA)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(MA, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    return sorted(({"lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use), key=lambda x: (x["lat"], x["lon"]))


def dams():
    rows = MA.raw_json("dams.json")
    known("dams, rating", {str(r["CONDITION_ASSESSMENT"] or "").strip() for r in rows}, RATINGS)
    rows = list({(r["FEDERAL_ID"], r["lat"], r["lon"]): r for r in rows}.values())
    weak = [r for r in rows if str(r["CONDITION_ASSESSMENT"] or "").strip() in WEAK]
    act = "Ask your town's emergency management office if your home is in a dam's flood path, and sign up for alerts. If you're told to leave, go to high ground right away."
    haz = "Pregunte a la oficina de emergencias de su pueblo si su casa está en el camino del agua, e inscríbase para recibir alertas. Si le dicen que salga, vaya de inmediato a un lugar alto."
    group = lambda key, sec, mi, url, en, es, note, nota, src, fuente, rows: {"key": key, "section": sec, "miles": mi, "url": url,
        "en": {"title": f"{en}, within {{mi}} miles:", "title_zip": f"{en}, in this ZIP code area or within {{mi}} miles of its middle:", "item": "{miles} miles away", "note": note, "source": src},
        "es": {"title": f"{es}, a {{mi}} millas o menos:", "title_zip": f"{es}, en la zona de este código postal o a {{mi}} millas o menos de su centro:", "item": "a {miles} millas", "note": nota, "source": fuente},
        "sites": placed(key, rows)}
    dam = ("U.S. Army Corps of Engineers, National Inventory of Dams.", "Cuerpo de Ingenieros del Ejército de EE. UU., Inventario Nacional de Presas.")
    return [group("dams_high", "safe", 5, P_DAMS, "Dams where a break could kill someone", "Presas donde una rotura podría matar a alguien",
                  "That's about what lies below the dam. It doesn't mean that the dam is weak, and being close doesn't mean you're below it. " + act + " We leave out names, because some dams carry a family's name.",
                  "Eso depende de lo que hay río abajo de la presa. No quiere decir que la presa sea débil, y estar cerca no quiere decir que usted viva río abajo. " + haz + " No ponemos nombres, porque algunas presas llevan el apellido de una familia.", *dam, rows),
            group("dams_poor", "safe", 5, P_DAMS, "Dams like that rated poor or unsatisfactory at their last listed inspection", "Presas de ese tipo calificadas como malas o no satisfactorias en su última inspección de la lista",
                  "The federal list says a safety problem was found. It may have been worked on since. " + act,
                  "La lista federal dice que se encontró un problema de seguridad. Puede que ya se haya trabajado en él. " + haz, *dam, weak)]


def build():
    day = MA.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    a, b, c, e, d = m.parts(pfas, wells, waters, sites, dams)
    facts = m.write(MA, [*a, *b, *c, *e], d, [src("MassDEP, public water system test results, Energy and Environmental Affairs Data Portal", P_PORTAL), src("MassDEP and UMass Amherst, private well PFAS sampling program", WELLS),
        src(CREDIT + ", MassDEP Tier Classified Oil and/or Hazardous Material Sites", SITES), src(CREDIT + ", MassDEP sites with Activity and Use Limitations", LIMITS),
        src(f"EPA ATTAINS, Massachusetts' {CYCLE} Integrated Report", STREAMS), src("U.S. Army Corps of Engineers, National Inventory of Dams", DAMS)],
        f"Read on {day}. Towns and miles of stream are measured inside each ZIP code area. A point in no area is counted for the closest one within half a mile. No site or dam is named. PFAS: six added together, finished water, places tested in the last {RECENT // 365} years.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    many = ("welltown_", "pfas6_")
    m.tell([x for x in facts if not x["key"].startswith(many)] + [x for x in facts if x["key"].startswith(many)][::40])


# ---------- check: other code
def check():
    import shapely, shapely.ops, collections as C
    bad, f = m.plain_checks(MA, forbidden=("NAME", "OTHER_NAMES", "ADDRESS", "SITE_INFO", "OWNER"))
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    bad = m.only_our_phones(MA, bad, set())
    r = m.rings(MA)
    poly = {c: shapely.make_valid(shapely.MultiPolygon([(p[0], p[1:]) for p in ps if len(p[0]) > 3])) for c, ps in r.items()}
    codes, tree = list(poly), shapely.STRtree(list(poly.values()))

    def compare(key, again, room):
        have = f[key]["zips"]
        off = {c: (have.get(c, 0), round(again.get(c, 0), 2)) for c in {*have, *again} if abs(have.get(c, 0) - again.get(c, 0)) > room(max(have.get(c, 0), again.get(c, 0)))}
        print(f"{key}: {len(have)} ZIP code areas, {sum(have.values()):,} in all; counted again {sum(again.values()):,.0f}; {len(off)} differ {dict(list(off.items())[:6])}")
        if off:
            bad.append(f"{key}: {len(off)} areas differ: {dict(list(off.items())[:10])}")

    # points: straight into the outlines, in degrees. Ones in no outline go to the closest area
    def spots(rows, key):
        one = {}
        for x in rows:
            one.setdefault(x[key], (float(x["lon"] or 0), float(x["lat"] or 0)))
        pts = shapely.points(list(one.values()))
        hit = tree.query(pts, predicate="within")
        got = C.Counter(codes[k] for k in hit[1])
        for p in pts[sorted({*range(len(pts))} - {int(i) for i in hit[0]})]:          # in no outline: the closest one within half a mile
            def far(k):
                q = shapely.ops.nearest_points(p, tree.geometries[k])[1]
                return m.miles(p.y, p.x, q.y, q.x)
            close = min(((far(k), codes[k]) for k in tree.query(p.buffer(.02))), default=(9, ""))
            if close[0] <= .5:
                got[close[1]] += 1
        return got
    near = lambda n: max(2, .03 * n)
    compare("cleanup_sites", spots(MA.raw_json("sites.json"), "RTN"), near)
    compare("land_limits", spots(MA.raw_json("limits.json"), "RTN"), near)

    # PFAS: each system's two numbers again, with the days sorted another way
    rows, today = MA.raw_json("pfas6.json"), dt.date.fromisoformat(MA.day().name)
    by, wrong = C.defaultdict(list), []
    for x in rows:
        by[x["p"]].append(x)
    shown = [k for k in f if k.startswith("pfas6_")]
    for k in shown:
        tops, news = [], []
        for spot in {(x["code"], x["place"]) for x in by[k[6:]]}:
            t = [x for x in by[k[6:]] if (x["code"], x["place"]) == spot]
            last = max(x["day"] for x in t)
            if (today - dt.date.fromisoformat(last)).days > RECENT:
                continue
            y, q = int(last[:4]), (int(last[5:7]) + 2) // 3
            means = []
            for back in range(4):
                yy, qq = (y, q - back) if q > back else (y - 1, q - back + 4)
                days = C.defaultdict(list)
                for x in t:
                    if int(x["day"][:4]) == yy and (int(x["day"][5:7]) + 2) // 3 == qq:
                        days[x["day"]].append(x["v"])
                if days:
                    means.append(sum(sum(v) / len(v) for v in days.values()) / len(days))
            tops.append(sum(means) / len(means))
            now = [x["v"] for x in t if x["day"] == last]
            news.append((sum(now) / len(now), last))
        line = f[k]["en"]["one"]
        a, (b, when) = max(tops), max(news)
        want = [f"average at one place {num(a)} ppt", f"newest tests {num(b)} ppt, from {day_en(when)}"] if a or b else ["none of the six", day_en(max(n[1] for n in news))]
        wrong += [(k, line, w) for w in want if w not in line]
    print(f"pfas: {len(shown)} systems counted again, {len(wrong)} differ {wrong[:3]}")
    if wrong or len(shown) < 200:          # 238 on December 30, 2026
        bad.append(f"pfas: {len(shown)} systems, {len(wrong)} differ")

    # towns: which ones, laid over in degrees, and that the numbers are the state's own
    towns, whole, at = MA.raw_json("wells.json"), {}, C.defaultdict(set)
    for x in towns:
        g = shapely.make_valid(shapely.from_wkt(x["g"]))
        for k in tree.query(g, predicate="intersects"):
            part = shapely.intersection(g, tree.geometries[k]).area
            if part >= .1 * tree.geometries[k].area or part >= .5 * g.area:
                at[x["TOWN_ID"]].add(codes[k])
    off = []
    for x in towns:
        have = f.get(f"welltown_{x['TOWN_ID']}")
        if bool(have) != bool(x["wells_sampl"] and at[x["TOWN_ID"]]):
            bad.append(f"{x['TOWN']}: a line that should or shouldn't be there")
        elif have:
            if set(have["zips"]) ^ at[x["TOWN_ID"]]:
                off.append((x["TOWN"], sorted(set(have["zips"]) ^ at[x["TOWN_ID"]])))
            if f"{x['TOWN'].title()}: {int(x['wells_sampl'])} tested" not in have["en"]["one"] or x["Wells_over_20"] and f", {int(x['Wells_over_20'])} over 20" not in have["en"]["one"]:
                bad.append(f"{x['TOWN']}: {have['en']['one']}")
    print(f"towns: {sum(k.startswith('welltown_') for k in f)} with a line, {len(off)} with another set of ZIP codes {off[:5]}")
    if len(off) > 4 or any(len(v) > 1 for _, v in off):
        bad.append(f"towns: {off}")

    # miles of stream, by the formula for a globe, on pieces cut in degrees
    def length(g):
        t = 0
        for part in shapely.get_parts(g):
            if part.geom_type == "LineString":
                xy = shapely.get_coordinates(part)
                t += sum(m.miles(a[1], a[0], b[1], b[0]) for a, b in zip(xy, xy[1:]))
        return t

    def miles(rows):
        gs, out = shapely.from_wkt(sorted({x["g"] for x in rows if x["g"]})), C.Counter()
        i, k = tree.query(gs, predicate="intersects")
        cut = shapely.intersection(gs[i], tree.geometries[k])
        for z, g in zip(k, cut):
            out[codes[z]] += length(g)
        return {c: v for c, v in out.items() if v >= .25}
    st = MA.raw_json("streams.json")
    mile = lambda n: max(1.01, .02 * n)
    compare("streams_impaired", miles(st), mile)
    compare("streams_germs", miles([x for x in st if x["pathogens"] == "Cause"]), mile)
    compare("streams_fish", miles([x for x in st if x["fishconsumption_use"][:3] == "Not" and "Sup" in x["fishconsumption_use"]]), mile)
    # lakes: the share of each one in each area, cut in degrees
    units, big, got = C.defaultdict(list), {}, C.defaultdict(set)
    for x in MA.raw_json("areas.json"):
        if x["g"]:
            units[x["assessmentunitidentifier"]].append(shapely.make_valid(shapely.from_wkt(x["g"])))
    for u, gs in units.items():
        g = shapely.union_all(gs)
        acre = 4046.86 / (111320 ** 2 * __import__("math").cos(__import__("math").radians(g.centroid.y)))
        for k in tree.query(g, predicate="intersects"):
            part = shapely.intersection(g, tree.geometries[k]).area
            if part >= 10 * acre or part >= .1 * g.area:
                got[codes[k]].add(u)
    compare("waters_impaired", {c: len(v) for c, v in got.items()}, lambda n: max(1, .05 * n))

    sites = {g["key"]: g["sites"] for g in json.loads((MA.out / "local-sites.json").read_text())["groups"]}
    if set(sites) != {"dams_high", "dams_poor"} or any("name" in x for v in sites.values() for x in v):
        bad.append(f"local-sites.json: other groups than expected, or a name: {sorted(sites)}")
    at = lambda k: {(x["lat"], x["lon"]) for x in sites[k]}
    if not at("dams_poor") < at("dams_high"):
        bad.append("a dam rated poor isn't among the ones where a break could kill")
    wrong = [x for v in sites.values() for x in v for c in x.get("zips", []) if poly[c].distance(shapely.Point(x["lon"], x["lat"])) > .01]
    print(f"dams: {len(sites['dams_high'])}, {len(sites['dams_poor'])} of them rated poor or unsatisfactory, {len(wrong)} not where they say")
    if wrong:
        bad.append(f"dams: {wrong[:3]}")
    for part, whole in (("streams_germs", "streams_impaired"), ("streams_fish", "streams_impaired")):
        if over := {c for c, v in f[part]["zips"].items() if v > f[whole]["zips"].get(c, 0)}:
            bad.append(f"more in {part} than in {whole}: {sorted(over)[:5]}")
    # places a person knows: the Charles runs through Waltham, the Housatonic through Pittsfield; Carlisle's wells were tested, Boston's Back Bay has none
    for z, key, yes in (("02453", "streams_impaired", True), ("01201", "streams_fish", True), ("01741", "welltown_51", True), ("02116", "welltowns", False), ("02767", "pfas6_MA4245000", True)):
        if (z in f.get(key, {"zips": {}})["zips"]) != yes:
            bad.append(f"{z} {'is missing from' if yes else 'should not be in'} {key}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


def app(dest):
    m.to_app(MA, dest)
    p = Path(dest) / "MA/lands.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    if not d["rows"]:  # check-data asks an empty file to say why
        d["meta"]["none"] = "In the Census Bureau's file, no reservation or tribal trust land covers 1% or more of a ZIP code area in Massachusetts. Smaller pieces are left out."
        p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": app}[sys.argv[1]](*sys.argv[2:])
