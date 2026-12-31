"""Missouri's own records. Run after the shared build has made site-data/MO/site/, and after mo_people.py write.

  .venv/bin/python -B -I pipeline-mo/mo.py fetch    # downloads into data/raw/MO-local/<date>/
  .venv/bin/python -B -I pipeline-mo/mo.py build    # writes site-data/MO/local/ (or into the folder in GT_OUT)
  .venv/bin/python -B -I pipeline-mo/mo.py check    # counts everything again another way
  .venv/bin/python -B -I pipeline-mo/mo.py app release/public/data    # puts the shared files and these into the app

What it makes:
- local-facts.json: from the Missouri Department of Natural Resources' (DNR) open map layers: cleanup sites by status, fuel tank sites with a cleanup that is open and ones with a letter or closure,
  land with limits on its use, streams and lakes on the state's 2026 list of polluted waters, permits for large animal farms, and sinkholes.
- local-sites.json: dams where a break could kill someone, and the ones of those rated poor or unsatisfactory (Army Corps of Engineers).
It also keeps the state's boil order list and its PFAS samples as they were on the day, for state.json.

Terms. The State of Missouri Data Policy (https://mo.gov/data-policy, read December 30, 2026) allows use in an application and REQUIRES a set disclaimer, word for word. It stands in
the meta of both files here (DISCLAIMER), in a note on every Missouri report, and in DATA-CHANGES.md. Never drop it. The state can ask an app to stop.
Privacy: the layers hold owners, operators, site names and addresses. Every field asked for is named here, and none of those is, but the names of public water systems.
Not used: the Drinking Water Viewer (a vendor's site, terms not read), mdc.mo.gov (terms not read).
"""
import collections, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import akaz_tools, ky_tools as m  # noqa: E402
akaz_tools.get.__defaults__ = (1,)          # one try: a server that refuses is not asked again

MO = m.State("MO", 32615)      # UTM zone 15 North, meters
S = "https://gis.dnr.mo.gov/host/rest/services/"
CLEAN, LIMITS, TANKS, TANKLIM = (S + f"e_start/e_start/MapServer/{i}" for i in (0, 1, 3, 4))
STREAMS, LAKES = S + "water/impairedWater/MapServer/0", S + "water/impairedWater/MapServer/1"
FARMS, SINKS, PFAS = S + "waste/NPDES_AnimalFeedingOperations/MapServer/0", S + "geology/sinkholes/MapServer/1", S + "water/PFAS_Samples/MapServer/0"
LEAD, SO2, OZONE = (S + f"air/nonattainment/MapServer/{i}" for i in (1, 2, 3))
BOIL, BOILMETA = "https://data.mo.gov/resource/j2a5-itxh.json?$limit=5000", "https://data.mo.gov/api/views/j2a5-itxh.json"
DAMS = "https://geospatial.sec.usace.army.mil/dls/rest/services/NID/National_Inventory_of_Dams_Public_Service/FeatureServer/0"
HIGH = "STATE='Missouri' AND HAZARD_POTENTIAL='High'"
FIVE = ["PERFLUOROCTANE SULFONIC ACID (PFOS)", "PERFLUOROCTANOIC ACID (PFOA)", "PERFLUOROHEXANE SULFONIC ACID (PFHxS)", "PERFLUORONONANOIC ACID (PFNA)", "HFPO-DA"]
CYCLE = 2026

# word for word from https://mo.gov/data-policy, read December 30, 2026
DISCLAIMER = ("The data made available here has been modified for use from its original source, which is the State of Missouri. THE STATE OF MISSOURI MAKES NO REPRESENTATIONS OR WARRANTY AS TO THE COMPLETENESS, "
              "ACCURACY, TIMELINESS, OR CONTENT OF ANY DATA MADE AVAILABLE THROUGH THIS SITE. THE STATE OF MISSOURI EXPRESSLY DISCLAIMS ALL WARRANTIES, WHETHER EXPRESS OR IMPLIED, INCLUDING ANY IMPLIED "
              "WARRANTIES OF MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE. The data is subject to change as modifications and updates are complete. It is understood that the information contained in "
              "the Web feed is being used at one's own risk.")

# How many rows each had on December 30, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"cleanup.json": 4349, "limits.json": 583, "tanks.json": 16221, "tanklimits.json": 145, "streams.json": 5655, "lakes.json": 260, "farms.json": 1421, "sinks.json": 16001, "pfas.json": 19882,
        "lead_area.json": 4, "so2_area.json": 2, "ozone_area.json": 7}


def sized(name, rows):
    n = SEEN.get(name)
    if n and not .8 * n <= len(rows) <= 1.2 * n + 3:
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


def fetch():
    J = m.as_wkt
    pt = lambda url, fields, where="1=1", page=1000: lambda: m.rows_of(url, fields, where, page=page, geometry=5)
    area = lambda url, fields, page=200, coarse=0.00002: lambda: J(m.rows_of(url, fields, page=page, coarse=coarse))
    water = ["WBID", "WATER_BODY", "POLLUTANT", "CYCLE"]
    chem = ["PWSID", "PWS_NAME", "PWS_TYPE", "FACILITYID", "FACILITYNM", "COLLECT_DT", "SAMPLEID", "ANALYTE", "CONCENTRAT", "CONCEN_UOM", "LESS_THAN_IND", "SMPL_CLS"]
    take = {
        "boil.json": lambda: m.get(BOIL), "boil-about.json": lambda: m.get(BOILMETA),
        "dams.json": pt(DAMS, ["FEDERAL_ID", "CONDITION_ASSESSMENT", "LAST_INSPECTION_DATE"], HIGH),
        "cleanup.json": pt(CLEAN, ["SITESTAT"], page=2000), "tanks.json": pt(TANKS, ["FACSTAT"], page=2000),
        "farms.json": pt(FARMS, ["AFOCLASS", "PERMIT_ID", "PF_EXPIRE"]), "sinks.json": pt(SINKS, ["FLD_VERIFY"], page=2000),
        "limits.json": area(LIMITS, ["AUL_ID"]), "tanklimits.json": area(TANKLIM, ["AUL_ID"]),
        "lakes.json": area(LAKES, water, 50, 0.0001), "streams.json": lambda: J(lines(STREAMS, water, "1=1", 500)),
        "pfas.json": lambda: m.rows_of(PFAS, chem, "ANALYTE IN (" + ",".join(f"'{a}'" for a in FIVE) + ")", page=10000),
        **{f"{k}_area.json": area(u, ["COUNTYNAME"], 10, 0.0001) for k, u in (("lead", LEAD), ("so2", SO2), ("ozone", OZONE))},
    }
    import concurrent.futures as c          # four at a time, each from its own place in the state's server
    today = m.t.dt.date.today().isoformat()
    todo = {n: f for n, f in take.items() if not (MO.raw / today / n).exists()}
    with c.ThreadPoolExecutor(4) as e:
        got = dict(zip(todo, e.map(lambda n: (lambda x: sized(n, x) if isinstance(x, list) else x)(todo[n]()), todo)))
    m.fetch(MO, {n: (lambda x=x: x) for n, x in got.items()})


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


MILE = 1609.344
H = "https://dnr.mo.gov/"          # pages for people, each opened on December 30, 2026
P_START = H + "waste-recycling/data-e-services/environmental-site-tracking-research-tool-e-start"
P_WATERS, P_METALS = H + "water/hows-water/quality/impaired", H + "water/hows-water/pollutants-sources/heavy-metals-cadmium-lead-nickel-zinc"
P_FARMS, P_SINKS = H + "water/business-industry-other-entities/agriculture-landowners/concentrated-animal-feeding-operation-cafo", H + "land-geology/hazards/sinkholes"
P_DAMS = "https://nid.sec.usace.army.mil/"
BY, POR = "Worked out by Ground Truth from ", "Calculado por Ground Truth con "
A, A_ES = "the Missouri Department of Natural Resources (DNR)", "del Departamento de Recursos Naturales de Missouri (DNR)"
READ, LEIDO = "Read on December 30, 2026.", "Leído el 30 de diciembre de 2026."
src = lambda what, que: (f"{BY}{what} of {A}. {READ}", f"{POR}{que} {A_ES}. {LEIDO}")

# The state's cleanup map, E-Start, has its own terms on P_START: "Any user of this map or related data sets ... agrees to hold the state of Missouri harmless". That is a promise only Jonathan can
# make, so its counts are worked out and checked but NOT put in the app until he says yes. To turn them on after his yes: E_START = True, then build, check and app again.
E_START = False
HELD = MO.out.parent / "held-cleanup.json"          # beside the app's files, not among them
E_KEYS = {"cleanup_active", "cleanup_closed", "cleanup_limits", "tanks_open", "tanks_closed"}
OPEN_TANK, DONE_TANK = {"Investigation/Corrective Action is Ongoing or Incomplete"}, {"No Further Action Letter Issued with Restriction", "No Further Action Letter Issued without Restriction"}


def per_zip(what, rows):
    """{ZIP code area: how many}. A point in no area counts for the closest one within half a mile."""
    ok = m.usable(MO)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    z = {c: len(v) for c, v in m.by_zip(MO, use).items()}
    print(f"{what}: {len(rows):,}, {len(rows) - len(use)} with no usable place, {sum(z.values()):,} in {len(z)} ZIP code areas, most in {sorted(z.items(), key=lambda x: -x[1])[:5]}")
    return z


def limits_in(rows):
    """{ZIP code area: how many of these pieces of land lie in it, by at least a tenth}. One drawn twice in the same place counts once."""
    import geopandas as gpd
    g = m.frame(MO, list({r["g"]: r for r in rows if r["g"]}.values()))[["geometry"]].reset_index(drop=True)
    g["n"], whole = g.index, g.geometry.area
    j = gpd.overlay(g, m.zones(MO)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.area
    out = collections.Counter(str(c) for (n, c), v in j.groupby(["n", "zcta"]).part.sum().items() if v >= .1 * whole[n])
    print(f"land with limits: {len(rows)} rows, {len(g)} different, in {len(out)} ZIP code areas")
    return dict(out)


def cleanup():
    cl, tk, li, tl = (MO.raw_json(f"{n}.json") for n in ("cleanup", "tanks", "limits", "tanklimits"))
    known("cleanup, status", {str(r["SITESTAT"]) for r in cl}, {"Completed", "Brownfield Assessment", "Active", "Long-Term Stewardship", "Inactive VCP (Terminated/Withdrew)", "Environmental Notice", "None"})
    known("tanks, status", {str(r["FACSTAT"]) for r in tk}, OPEN_TANK | DONE_TANK | {"Facility Closed Prior to Implementation of 2004 Tanks RBCA", "Operating UST Facilities with No Known Release",
          "Other Reported Petroleum Facilities with No Known Release", "Administrative Closure"})
    a, b = src("the cleanup map (E-Start)", "el mapa de limpiezas (E-Start)"), src("the map of storage tanks (E-Start)", "el mapa de tanques (E-Start)")
    ask, pida = "To ask about one, call the state's cleanup office: 573-751-3176.", "Para preguntar por uno, llame a la oficina estatal de limpieza: 573-751-3176."
    st = lambda *w: [r for r in cl if r["SITESTAT"] in w]
    return [
        m.fact("cleanup_active", "nearby", P_START, per_zip("cleanup, active", st("Active")),
            ({"one": "1 hazardous waste cleanup site is active in this ZIP code area.", "many": "{n} hazardous waste cleanup sites are active in this ZIP code area."},
             f"Active means the state still has work or questions there. It doesn't mean that people are exposed now, and the count says nothing about who caused it. {ask}", a[0]),
            ({"one": "1 sitio de limpieza de desechos peligrosos está activo en la zona de este código postal.", "many": "{n} sitios de limpieza de desechos peligrosos están activos en la zona de este código postal."},
             f"Activo quiere decir que el estado todavía tiene trabajo o preguntas ahí. No quiere decir que haya personas expuestas ahora, y el número no dice nada de quién lo causó. {pida}", a[1])),
        m.fact("cleanup_closed", "nearby", P_START, per_zip("cleanup, closed", st("Completed", "Long-Term Stewardship")),
            ({"one": "1 cleanup site is closed in this ZIP code area.", "many": "{n} cleanup sites are closed in this ZIP code area."},
             "The state lists these as completed, or as cleaned up with lasting rules it still checks on. Closed doesn't always mean that nothing is left in the ground. Ask before you buy, dig or drill.", a[0]),
            ({"one": "1 sitio de limpieza está cerrado en la zona de este código postal.", "many": "{n} sitios de limpieza están cerrados en la zona de este código postal."},
             "El estado los tiene como terminados, o como limpiados con reglas permanentes que todavía revisa. Cerrado no siempre quiere decir que no quede nada en el suelo. Pregunte antes de comprar, excavar o perforar.", a[1])),
        m.fact("cleanup_limits", "nearby", P_START, limits_in(li + tl),
            ({"one": "1 piece of land in this ZIP code area has limits on its use because pollution was left in place.", "many": "{n} pieces of land in this ZIP code area have limits on their use because pollution was left in place."},
             "A limit can cover digging, wells or building homes. Look at the state's map before you buy, dig or drill.", a[0]),
            ({"one": "1 terreno en la zona de este código postal tiene límites de uso porque quedó contaminación.", "many": "{n} terrenos en la zona de este código postal tienen límites de uso porque quedó contaminación."},
             "Un límite puede ser sobre excavar, perforar pozos o construir casas. Mire el mapa del estado antes de comprar, excavar o perforar.", a[1])),
        m.fact("tanks_open", "nearby", P_START, per_zip("tanks, open", [r for r in tk if r["FACSTAT"] in OPEN_TANK]),
            ({"one": "At 1 place with fuel tanks in this ZIP code area, a leak study or cleanup is not finished.", "many": "At {n} places with fuel tanks in this ZIP code area, a leak study or cleanup is not finished."},
             "These are often gas stations. It doesn't mean that people are exposed now, and the count says nothing about who caused it. Questions? Call the state's tank office: 573-751-6822.", b[0]),
            ({"one": "En 1 lugar con tanques de combustible en la zona de este código postal, el estudio o la limpieza de una fuga no ha terminado.", "many": "En {n} lugares con tanques de combustible en la zona de este código postal, el estudio o la limpieza de una fuga no ha terminado."},
             "Muchos son gasolineras. No quiere decir que haya personas expuestas ahora, y el número no dice nada de quién la causó. ¿Preguntas? Llame a la oficina estatal de tanques: 573-751-6822.", b[1])),
        m.fact("tanks_closed", "nearby", P_START, per_zip("tanks, closed", [r for r in tk if r["FACSTAT"] in DONE_TANK]),
            ({"one": "At 1 place with fuel tanks in this ZIP code area, the state said no further action is needed.", "many": "At {n} places with fuel tanks in this ZIP code area, the state said no further action is needed."},
             "Some of those letters come with a restriction, like no wells or no homes, so ask before you buy or dig.", b[0]),
            ({"one": "En 1 lugar con tanques de combustible en la zona de este código postal, el estado dijo que no hace falta hacer más.", "many": "En {n} lugares con tanques de combustible en la zona de este código postal, el estado dijo que no hace falta hacer más."},
             "Algunas de esas cartas traen una restricción, como no hacer pozos o casas, así que pregunte antes de comprar o excavar.", b[1]))]


# ---------- lakes and streams
METALS = {"Zinc", "Cadmium", "Lead", "Nickel", "Copper"}
OTHER = {"Escherichia coli", "Oxygen, Dissolved", "Mercury in Fish Tissue", "Chloride", "Aquatic Macroinvertebrate Bioassessments", "Habitat Assessment, Streams", "Sedimentation/Siltation", "Temperature, water", "pH",
         "Ammonia, Total", "Fishes Bioassessments", "Total Dissolved Solids", "Nutrient/Eutrophication Biol. Indicators", "Cause Unknown", "Polycyclic Aromatic Hydrocarbons-PAHs", "Chlorophyll-a", "Nitrogen, Total",
         "Phosphorus, Total", "Atrazine"}
kind = lambda r: r["POLLUTANT"].rsplit(" (", 1)[0]


def miles_in(rows):
    """{ZIP code area: miles of these lines in it}. A line that is there twice, for two reasons, counts once."""
    import geopandas as gpd
    one = list({r["g"]: r for r in rows if r["g"]}.values())
    j = gpd.overlay(m.frame(MO, one, kind="LineString")[["id", "geometry"]], m.zones(MO)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.length / MILE
    return {str(c): float(v) for c, v in j.groupby("zcta").part.sum().items()}


def whole_miles(got):
    return {c: max(1, round(v)) for c, v in got.items() if v >= .25}          # under a quarter of a mile may be only the edge of an outline


def waters():
    import geopandas as gpd
    st, ar = MO.raw_json("streams.json"), MO.raw_json("lakes.json")
    known("waters, list", {r["CYCLE"] for r in st + ar}, {CYCLE})
    known("waters, reasons", {kind(r) for r in st + ar}, METALS | OTHER)
    bad, germs, metal = miles_in(st), miles_in([r for r in st if kind(r) == "Escherichia coli"]), miles_in([r for r in st if kind(r) in METALS])
    ar = list({(r["WBID"], r["g"]): r for r in ar if r["g"]}.values())
    g = m.frame(MO, ar, ("WBID",)).rename(columns={"WBID": "unit"}).dissolve("unit").reset_index()
    whole = dict(zip(g.unit, g.geometry.area))
    j = gpd.overlay(g[["unit", "geometry"]], m.zones(MO)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.area
    lakes = collections.defaultdict(set)
    for (u, c), part in j.groupby(["unit", "zcta"]).part.sum().items():
        if part >= 40469 or part >= .1 * whole[u]:          # at least 10 acres of it, or a tenth of a small one
            lakes[str(c)].add(u)
    print(f"streams in trouble: {sum(bad.values()):,.0f} miles in {len(bad)} ZIP code areas; for germs {sum(germs.values()):,.0f}; for metals {sum(metal.values()):,.0f}; {len(whole)} lakes in {len(lakes)}")
    s = src(f"the {CYCLE} list of polluted waters", f"la lista de aguas contaminadas de {CYCLE}")
    return [
        m.fact("streams_impaired", "nearby", P_WATERS, whole_miles(bad),
            ({"one": "About 1 mile of river or stream in this ZIP code area is on the state's list of polluted waters.", "many": "About {n} miles of river and stream in this ZIP code area are on the state's list of polluted waters."},
             "Each stretch misses a goal for at least one use, like swimming, fish life or eating the fish. This isn't about your tap. The state checks some streams and not others.", s[0]),
            ({"one": "Cerca de 1 milla de río o arroyo en la zona de este código postal está en la lista estatal de aguas contaminadas.", "many": "Cerca de {n} millas de ríos y arroyos en la zona de este código postal están en la lista estatal de aguas contaminadas."},
             "Cada tramo no cumple la meta de al menos un uso, como nadar, la vida de los peces o comer el pescado. No se trata del agua de su llave. El estado revisa algunos arroyos y otros no.", s[1])),
        m.fact("streams_germs", "nearby", P_WATERS, whole_miles(germs),
            ({"one": "The state lists about 1 mile of river or stream in this ZIP code area for too many germs.", "many": "The state lists about {n} miles of river and stream in this ZIP code area for too many germs."},
             "These germs (E. coli) point to waste from people or animals. Keep river and creek water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it.", s[0]),
            ({"one": "El estado tiene en su lista cerca de 1 milla de río o arroyo en la zona de este código postal por demasiados gérmenes.", "many": "El estado tiene en su lista cerca de {n} millas de ríos y arroyos en la zona de este código postal por demasiados gérmenes."},
             "Estos gérmenes (E. coli) son señal de desechos de personas o animales. No deje que el agua de ríos y arroyos le entre a la boca ni a heridas, sobre todo después de la lluvia, y lávese las manos después de tocarla.", s[1])),
        m.fact("streams_metals", "nearby", P_METALS, whole_miles(metal),
            ({"one": "The state lists about 1 mile of river or stream in this ZIP code area for metals like lead, zinc or cadmium.", "many": "The state lists about {n} miles of river and stream in this ZIP code area for metals like lead, zinc or cadmium."},
             "The metals are in the water or in the mud. This count doesn't say where they came from. Keep children from playing in the mud there, and wash hands, toys and boots before you go inside.", s[0]),
            ({"one": "El estado tiene en su lista cerca de 1 milla de río o arroyo en la zona de este código postal por metales como plomo, zinc o cadmio.", "many": "El estado tiene en su lista cerca de {n} millas de ríos y arroyos en la zona de este código postal por metales como plomo, zinc o cadmio."},
             "Los metales están en el agua o en el lodo. Este número no dice de dónde vinieron. No deje que los niños jueguen en el lodo ahí, y lave manos, juguetes y botas antes de entrar a la casa.", s[1])),
        m.fact("waters_impaired", "nearby", P_WATERS, {c: len(v) for c, v in lakes.items()},
            ({"one": "1 lake in this ZIP code area is on the state's list of polluted waters.", "many": "{n} lakes in this ZIP code area are on the state's list of polluted waters."},
             "The most common reasons are too much algae and mercury in fish. This isn't about your tap.", s[0]),
            ({"one": "1 lago en la zona de este código postal está en la lista estatal de aguas contaminadas.", "many": "{n} lagos en la zona de este código postal están en la lista estatal de aguas contaminadas."},
             "Las razones más comunes son demasiadas algas y mercurio en los peces. No se trata del agua de su llave.", s[1]))]


# ---------- farms and sinkholes
def one_each(rows):
    """One point for each permit: the layer has one for every place a farm may let water out."""
    known("farms, class", {r["AFOCLASS"] for r in rows}, {"Class IA", "Class IB", "Class IC"})
    first = {}
    for r in sorted(rows, key=lambda r: (r["PERMIT_ID"], r["lat"], r["lon"])):
        first.setdefault(r["PERMIT_ID"], r)
    return list(first.values())


def ground():
    f, k = src("the map of animal feeding operations with a water permit", "el mapa de granjas de animales con permiso de agua"), src("the sinkhole map", "el mapa de sumideros")
    return [
        m.fact("farms", "nearby", P_FARMS, per_zip("large animal farms", one_each(MO.raw_json("farms.json"))),
            ({"one": "1 large animal farm with a state water permit is on the state's map in this ZIP code area.", "many": "{n} large animal farms with a state water permit are on the state's map in this ZIP code area."},
             "The map covers farms of 1,000 animal units or more. We didn't check if each permit is still in force. A permit isn't a sign of a leak. If your well is close to one, test it each year for germs and nitrate.", f[0]),
            ({"one": "1 granja grande de animales con permiso estatal de agua está en el mapa del estado en la zona de este código postal.", "many": "{n} granjas grandes de animales con permiso estatal de agua están en el mapa del estado en la zona de este código postal."},
             "El mapa cubre granjas de 1,000 unidades animales o más. No revisamos si cada permiso sigue vigente. Un permiso no es señal de una fuga. Si su pozo está cerca de una, analícelo cada año para gérmenes y nitrato.", f[1])),
        m.fact("sinkholes", "safe", P_SINKS, per_zip("sinkholes", MO.raw_json("sinks.json")),
            ({"one": "The state has mapped 1 known or probable sinkhole in this ZIP code area.", "many": "The state has mapped {n} known or probable sinkholes in this ZIP code area."},
             "The state says many more exist that nobody has reported. Never dump trash or oil in one, because it can reach well water fast. New cracks or a new hole near your home? Keep away from it, then call the state's geologists: 573-368-2100.", k[0]),
            ({"one": "El estado tiene en su mapa 1 sumidero (sinkhole) conocido o probable en la zona de este código postal.", "many": "El estado tiene en su mapa {n} sumideros (sinkholes) conocidos o probables en la zona de este código postal."},
             "El estado dice que hay muchos más que nadie ha reportado. Nunca tire basura ni aceite en uno, porque puede llegar rápido al agua de los pozos. ¿Grietas nuevas o un hoyo nuevo cerca de su casa? Aléjese y llame a los geólogos del estado: 573-368-2100.", k[1]))]


# ---------- dams
RATINGS = {"Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated", "Not Available", "None", ""}
WEAK = {"Poor", "Unsatisfactory"}


def placed(name, rows, miles=0.5):
    """Points for local-sites.json, each with the ZIP code area it is in."""
    ok = m.usable(MO)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(MO, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    return sorted(({"lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use), key=lambda x: (x["lat"], x["lon"]))


def dams():
    rows = MO.raw_json("dams.json")
    known("dams, rating", {str(r["CONDITION_ASSESSMENT"] or "").strip() for r in rows}, RATINGS)
    rows = list({(r["FEDERAL_ID"], r["lat"], r["lon"]): r for r in rows}.values())
    weak = [r for r in rows if str(r["CONDITION_ASSESSMENT"] or "").strip() in WEAK]
    act = "Ask your county emergency manager if your home is in a dam's flood path, and sign up for alerts. If you're told to leave, go to high ground right away."
    haz = "Pregunte a la oficina de emergencias de su condado si su casa está en el camino del agua, e inscríbase para recibir alertas. Si le dicen que salga, vaya de inmediato a un lugar alto."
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
    day = MO.day().name
    s = lambda n, u: {"name": n, "url": u, "pulled": day}
    a, b, c, d = m.parts(cleanup, waters, ground, dams)
    dnr = "Missouri Department of Natural Resources, "
    sources = [s(dnr + f"{CYCLE} 303(d) list, streams and lakes", STREAMS), s(dnr + "animal feeding operations", FARMS), s(dnr + "sinkholes", SINKS), s("U.S. Army Corps of Engineers, National Inventory of Dams", DAMS)]
    if E_START:
        sources += [s(dnr + "E-Start, hazardous waste cleanup sites", CLEAN), s(dnr + "E-Start, storage tanks", TANKS)]
    facts = m.write(MO, [*(a if E_START else []), *b, *c], d, sources, f"Read on {day}. {DISCLAIMER} (https://mo.gov/data-policy) Ground Truth put the state's points, lines and outlines into ZIP code areas and counted them. "
        "Miles of stream are measured inside each ZIP code area. A point in no ZIP code area counts for the closest one within half a mile. A farm with several points counts once.")
    HELD.write_text(json.dumps([] if E_START else a, ensure_ascii=False))
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts + ([] if E_START else a))


# ---------- check: other code
def check():
    import shapely, collections as C
    held = json.loads(HELD.read_text())
    bad, f = m.plain_checks(MO, forbidden=("SITENAME", "ADDRESS", "OWNER", "OWNERNAME", "WATER_BODY", "PERMIT_ID", "FACILITY"))
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    bad = m.only_our_phones(MO, bad, {"573-751-3176", "573-751-6822", "573-368-2100"})
    if not E_START and E_KEYS & set(f):
        bad.append("the cleanup map's counts are in the app's file before Jonathan's yes")
    f = {**f, **{x["key"]: x for x in held}}
    for n in ("local-facts.json", "local-sites.json"):
        if DISCLAIMER not in json.loads((MO.out / n).read_text())["meta"]["notes"]:
            bad.append(f"{n}: the state's disclaimer is missing or changed")
    r = m.rings(MO)
    poly = {c: shapely.make_valid(shapely.MultiPolygon([(p[0], p[1:]) for p in ps if len(p[0]) > 3])) for c, ps in r.items()}
    codes, tree = list(poly), shapely.STRtree(list(poly.values()))

    def compare(key, again, room):
        have = f[key]["zips"]
        off = {c: (have.get(c, 0), round(again.get(c, 0), 2)) for c in {*have, *again} if abs(have.get(c, 0) - again.get(c, 0)) > room(max(have.get(c, 0), again.get(c, 0)))}
        print(f"{key}: {len(have)} ZIP code areas, {sum(have.values()):,} in all; counted again {sum(again.values()):,.0f}; {len(off)} differ {dict(list(off.items())[:6])}")
        if off:
            bad.append(f"{key}: {len(off)} areas differ: {dict(list(off.items())[:10])}")

    # points and pieces of land, counted again in degrees
    def spots(rows):
        out = C.Counter()
        for x in rows:
            if isinstance(x["lat"], str) or not x["lat"] or not 35.9 < x["lat"] < 40.7 or not -95.9 < x["lon"] < -89:
                continue
            p = shapely.Point(x["lon"], x["lat"])
            k = [i for i in tree.query(p) if tree.geometries[i].covers(p)]
            i = k[0] if k else tree.nearest(p)
            if k or tree.geometries[i].distance(p) < .5 / 60:
                out[codes[i]] += 1
        return out
    near = lambda n: 1 if n < 20 else .05 * n
    raw = lambda n: MO.raw_json(n + ".json")
    compare("cleanup_active", spots([x for x in raw("cleanup") if x["SITESTAT"] == "Active"]), near)
    compare("cleanup_closed", spots([x for x in raw("cleanup") if str(x["SITESTAT"])[:4] in ("Comp", "Long")]), near)
    compare("tanks_open", spots([x for x in raw("tanks") if "Ongoing" in x["FACSTAT"]]), near)
    compare("tanks_closed", spots([x for x in raw("tanks") if x["FACSTAT"].startswith("No Further")]), near)
    compare("sinkholes", spots(raw("sinks")), near)
    farm = C.defaultdict(set)
    for x in raw("farms"):
        farm[x["PERMIT_ID"]].add((x["lat"], x["lon"]))
    compare("farms", spots([dict(zip(("lat", "lon"), min(v))) for v in farm.values()]), lambda n: 1)
    print(f"farms: {len(farm)} permits")
    land = C.Counter()
    for w in {x["g"] for x in raw("limits") + raw("tanklimits") if x["g"]}:
        g = shapely.make_valid(shapely.from_wkt(w))
        for i in tree.query(g, predicate="intersects"):
            if shapely.intersection(g, tree.geometries[i]).area >= .1 * g.area:
                land[codes[i]] += 1
    compare("cleanup_limits", land, near)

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
    st = raw("streams")
    mile = lambda n: max(1.01, .02 * n)
    compare("streams_impaired", miles(st), mile)
    compare("streams_germs", miles([x for x in st if "coli" in x["POLLUTANT"]]), mile)
    compare("streams_metals", miles([x for x in st if x["POLLUTANT"].split(" ")[0] in ("Zinc", "Cadmium", "Lead", "Nickel", "Copper")]), mile)
    units, got = C.defaultdict(list), C.defaultdict(set)
    for x in raw("lakes"):
        if x["g"]:
            units[x["WBID"]].append(shapely.make_valid(shapely.from_wkt(x["g"])))
    for u, gs in units.items():
        g = shapely.union_all(gs)
        acre = 4046.86 / (111320 ** 2 * __import__("math").cos(__import__("math").radians(g.centroid.y)))
        for k in tree.query(g, predicate="intersects"):
            part = shapely.intersection(g, tree.geometries[k]).area
            if part >= 10 * acre or part >= .1 * g.area:
                got[codes[k]].add(u)
    compare("waters_impaired", {c: len(v) for c, v in got.items()}, lambda n: max(1, .05 * n))
    sites = {g["key"]: g["sites"] for g in json.loads((MO.out / "local-sites.json").read_text())["groups"]}
    if set(sites) != {"dams_high", "dams_poor"} or any("name" in x for v in sites.values() for x in v):
        bad.append(f"local-sites.json: other groups than expected, or a name: {sorted(sites)}")
    at = lambda k: {(x["lat"], x["lon"]) for x in sites[k]}
    if not at("dams_poor") < at("dams_high"):
        bad.append("a dam rated poor isn't among the ones where a break could kill")
    wrong = [x for v in sites.values() for x in v for c in x.get("zips", []) if poly[c].distance(shapely.Point(x["lon"], x["lat"])) > .01]
    print(f"dams: {len(sites['dams_high'])}, {len(sites['dams_poor'])} of them rated poor or unsatisfactory, {len(wrong)} not where they say")
    if wrong:
        bad.append(f"dams: {wrong[:3]}")
    for part, whole in (("streams_germs", "streams_impaired"), ("streams_metals", "streams_impaired")):
        if over := {c for c, v in f[part]["zips"].items() if v > f[whole]["zips"].get(c, 0)}:
            bad.append(f"more in {part} than in {whole}: {sorted(over)[:5]}")
    # places a person knows: Joplin and the Old Lead Belt have streams with metals, Perry County and Springfield have sinkholes, St. Louis has cleanups; downtown Kansas City has no large farm
    for z, key, yes in (("64801", "streams_metals", True), ("63601", "streams_metals", True), ("63775", "sinkholes", True), ("65802", "sinkholes", True), ("63101", "cleanup_closed", True), ("64106", "farms", False)):
        if (z in f.get(key, {"zips": {}})["zips"]) != yes:
            bad.append(f"{z} {'is missing from' if yes else 'should not be in'} {key}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


def app(dest):
    m.to_app(MO, dest)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": app}[sys.argv[1]](*sys.argv[2:])
