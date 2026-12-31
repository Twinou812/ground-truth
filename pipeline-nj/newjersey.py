"""New Jersey's own records. Run after the shared build has made site-data/NJ/site/, and after nj_people.py write.

  .venv/bin/python -I pipeline-nj/newjersey.py fetch    # downloads into data/raw/NJ-local/<date>/
  .venv/bin/python -I pipeline-nj/newjersey.py build    # writes site-data/NJ/local/ (or into the folder in GT_OUT)
  .venv/bin/python -I pipeline-nj/newjersey.py check    # counts everything again another way
  .venv/bin/python -I pipeline-nj/newjersey.py app release/public/data    # puts the shared files and these into the app

What it makes:
- local-facts.json: private well results by town, matched to ZIP code areas; each water system's own count of lead pipes; polluted groundwater areas; urgent well and indoor air cases;
  known contaminated sites; and streams in trouble.
- local-sites.json: dams where a break could kill someone, and the ones of those rated poor or unsatisfactory.

It needs ky_tools.py, akaz_tools.py and nj_names.py beside it, and geopandas, which is in the server's .venv.

Terms. New Jersey's map data (NJDEP) may be reused if the state's own credit sentence is printed (CREDIT, word for word) and the metadata goes with the data. Every line here links to the state's page
for its layer, which holds the metadata. Whether a link is enough for a cut-down copy is a question for the state: nobody has asked yet. The outlines aren't copied into the app, only counts.

Privacy: every field asked for is named here. The site lists have names (PI_NAME), addresses and contacts, and the dam list has names and kinds of owners: never ask for them, and never for outFields=*.
"""
import collections, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import akaz_tools, ky_tools as m, nj_names  # noqa: E402
akaz_tools.get.__defaults__ = (1,)          # one try: a server that refuses is not asked again

NJ = m.State("NJ", 32618)      # UTM zone 18 North, meters. All of New Jersey lies in it
WATERS = "https://gispub.epa.gov/arcgis/rest/services/OW/ATTAINS_Assessment/MapServer/2"
DAMS = "https://geospatial.sec.usace.army.mil/dls/rest/services/NID/National_Inventory_of_Dams_Public_Service/FeatureServer/0"
HOSTED = "https://services1.arcgis.com/QWdNfRs7lkPq4g4Q/arcgis/rest/services/"
WELLS = HOSTED + "Private_Well_Testing_Act_Summary_Results_by_Municipality_for_New_Jersey/FeatureServer/64"
PIPES = HOSTED + "Public_Community_Water_Purveyor_Service_Line_Inventory_for_New_Jersey/FeatureServer/37"
STATE = "https://mapsdep.nj.gov/arcgis/rest/services/Features/"
SITES, URGENT = STATE + "Environmental_NJEMS/MapServer/0", STATE + "Environmental_NJEMS/MapServer/20"
WELL_AREAS, CEA = STATE + "Environmental_mon_gw/MapServer/0", STATE + "Environmental_mon_gw/MapServer/11"

# How many rows each had on December 29, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"waters.json": 905, "dams.json": 232, "wells.json": 564, "pipes.json": 1689, "sites.json": 12624, "urgent.json": 523, "well-areas.json": 240, "cea.json": 7015}
CYCLE = 2022
IMPAIRED = "state='NJ' AND isimpaired='Y'"
HIGH = "STATE='New Jersey' AND HAZARD_POTENTIAL='High'"


def sized(name, rows):
    n = SEEN[name]
    if not .8 * n <= len(rows) <= 1.2 * n + 3:
        sys.exit(f"{name}: {len(rows):,} rows now, {n:,} on December 29, 2026. Look before going on")
    return rows


TESTS = ["ARSENIC", "PFAS", "NITRATE", "GROSS_ALPHA", "URANIUM", "FECAL_COLIFORM"]


def fetch():
    J = m.as_wkt
    pt = lambda url, fields, where="1=1": lambda: m.rows_of(url, fields, where, page=1000, geometry=5)
    area = lambda url, fields, where="1=1", page=500, coarse=0.0001: lambda: J(m.rows_of(url, fields, where, page=page, coarse=coarse))
    take = {
        "dams.json": pt(DAMS, ["FEDERAL_ID", "CONDITION_ASSESSMENT", "LAST_INSPECTION_DATE"], HIGH),
        "waters.json": area(WATERS, ["assessmentunitidentifier", "reportingcycle", "pathogens", "fishconsumption_use"], IMPAIRED, 50),
        "wells.json": area(WELLS, ["MUN_CODE", "MUN_LABEL", "COUNTY", *TESTS], page=100),
        "pipes.json": lambda: m.rows_of(PIPES, ["PWID", "SUBMISSION_YEAR", "LSLI", "LSGA", "LSGO", "LSUN", "LSNL"], page=1000),
        "sites.json": pt(SITES, ["PI_NUMBER", "STATUS"]),
        "urgent.json": pt(URGENT, ["PREF_ID_NUM", "IEC_NUM", "IEC_TYPE", "RECEPTOR_STATUS"]),
        "well-areas.json": area(WELL_AREAS, ["PREF_ID_NUM"], coarse=0.00005),
        "cea.json": area(CEA, ["SUBJECT_ITEM_ID", "PREF_ID_NUM"], coarse=0.00005),
    }
    m.fetch(NJ, {n: (lambda n=n, f=f: sized(n, f())) for n, f in take.items()})


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


# The state's page for each layer: what it is, its terms and its metadata. Read December 29, 2026
ITEM = "https://www.arcgis.com/home/item.html?id="
P_WELLS, P_PIPES = ITEM + "e9d0d1fa66a744709c8ea15c59c8d8e3", ITEM + "54dd411b2c8449cc9efb3748143716f2"
P_SITES, P_URGENT = ITEM + "b167bb2ae09c43f8ab9e954700be45d9", ITEM + "c873dd2ce4d641d7b49a283cd7f03e36"
P_AREAS, P_CEA = ITEM + "e9c928c786424028ad3bcb4ecdb83d3d", ITEM + "bfd549e193a947e9923492da13c24e4b"
P_WATERS = "https://mywaterway.epa.gov/state/NJ/water-quality-overview"
P_DAMS = "https://nid.sec.usace.army.mil/"
CREDIT = ("This report was developed using New Jersey Department of Environmental Protection Geographic Information System digital data, but this secondary product has not been verified by NJDEP "
          "and is not state-authorized or endorsed.")
BY, POR = "Worked out by Ground Truth from ", "Calculado por Ground Truth con "
DEP, DEPS = "the New Jersey Department of Environmental Protection (NJDEP)", "el Departamento de Protección Ambiental de Nueva Jersey (NJDEP)"

DE, AL = DEPS.replace("el D", "del D", 1), DEPS.replace("el D", "al D", 1)


def every():
    return {r["zcta"]: 1 for r in NJ.load("zcta.json")["rows"]}


def same(line):
    return {"one": line, "many": line}


# ---------- private wells, by town
def share_of(rows, key):
    """{(ZIP code area, key): (part of the ZIP area, part of the shape)} for areas laid over each other."""
    import geopandas as gpd
    g, z = m.frame(NJ, rows, (key,)), m.zones(NJ)[["zcta", "geometry"]]
    whole, land = g.geometry.area.groupby(g[key]).sum(), dict(zip(z.zcta, z.geometry.area))
    j = gpd.overlay(g[[key, "geometry"]], z, keep_geom_type=True)
    j["part"] = j.geometry.area
    return {(str(c), k): (v / land[c], v / whole[k]) for (c, k), v in j.groupby(["zcta", key]).part.sum().items()}


def town_name(label):
    return " ".join(label.split())


KIND = {"Township": "municipio de {}", "Borough": "borough de {}", "Town": "pueblo de {}", "City": "ciudad de {}", "Village": "villa de {}"}
SAID = {"ARSENIC": ("arsenic (As)", "arsénico (As)"), "PFAS": ("PFAS", "PFAS"), "NITRATE": ("nitrate", "nitrato"), "GROSS_ALPHA": ("gross alpha radiation", "radiación alfa total"),
        "URANIUM": ("uranium (U)", "uranio (U)"), "FECAL_COLIFORM": ("germs from waste", "gérmenes de desechos")}
FEW, NOT_ASKED = "Less than ten wells sampled", "Testing not required under PWTA"


def result(text):
    """'13.8%, 174 wells sampled' as (13.8, 174); None where the state gives no number. Any other words stop the run."""
    if text in (FEW, NOT_ASKED):
        return None
    if not (hit := re.fullmatch(r"([\d.]+)%, ([\d,]+) wells sampled", text or "")):
        sys.exit(f"wells: words nobody has read the meaning of: {text!r}")
    return float(hit[1]), int(hit[2].replace(",", ""))


def pct(v):
    return f"{v:g}%"


def town_lines(r):
    """The town's line in both languages, or None when the state gives no number at all."""
    got = {k: result(r[k]) for k in TESTS}
    if not any(got.values()):
        return None
    name = town_name(r["MUN_LABEL"])
    over = [k for k in TESTS if got[k] and k != "FECAL_COLIFORM"]
    en, es = f"{name}: ", f"{name}: "
    if over:
        en += "wells over the state limit: " + ", ".join(f"{SAID[k][0]} {pct(got[k][0])} of {got[k][1]:,} tested" for k in over) + ". "
        es += "pozos por encima del límite del estado: " + ", ".join(f"{SAID[k][1]} {pct(got[k][0])} de {got[k][1]:,} analizados" for k in over) + ". "
    if g := got["FECAL_COLIFORM"]:
        en += f"Germs from waste (fecal coliform or E. coli) were in {pct(g[0])} of {g[1]:,}. "
        es += f"Había gérmenes de desechos (coliformes fecales o E. coli) en {pct(g[0])} de {g[1]:,}. "
    few, no = [k for k in TESTS if r[k] == FEW], [k for k in TESTS if r[k] == NOT_ASKED]
    if few:
        en += f"Too few wells were tested to say for {m.and_en(SAID[k][0] for k in few)}. "
        es += f"Se analizaron muy pocos pozos para decirlo sobre {m.and_es(SAID[k][1] for k in few)}. "
    if no:
        en += f"The law doesn't ask for a test there for {m.and_en(SAID[k][0] for k in no)}. "
        es += f"La ley no pide allí la prueba de {m.and_es(SAID[k][1] for k in no)}. "
    return en.strip(), es.strip()


def in_towns(rows):
    """{town code: ZIP code areas}: the town is a tenth of the area's land or more, or half of the town or more lies in the area."""
    out = collections.defaultdict(set)
    for (c, k), (a, b) in share_of(rows, "MUN_CODE").items():
        if a >= .1 or b >= .5:
            out[k].add(c)
    return out


def wells():
    rows = NJ.raw_json("wells.json")
    at, facts, told = in_towns(rows), [], set()
    src = ("Reported by NJDEP. Town matched to this ZIP code by Ground Truth.", "Informado por el NJDEP. Municipio emparejado con este código postal por Ground Truth.")
    for r in sorted(rows, key=lambda r: (r["MUN_LABEL"], r["COUNTY"])):
        if (said := town_lines(r)) and at[r["MUN_CODE"]]:
            told |= at[r["MUN_CODE"]]
            facts.append(m.fact("welltown_" + r["MUN_CODE"], "well", P_WELLS, dict.fromkeys(at[r["MUN_CODE"]], 1), (said[0], "", src[0]), (said[1], "", src[1])))
    print(f"wells: {len(facts)} of {len(rows)} towns have a number, shown in {len(told)} ZIP code areas; most towns in one: {max(collections.Counter(z for f in facts for z in f['zips']).values())}")
    about = m.fact("welltowns", "well", P_WELLS, dict.fromkeys(told, 1),
        ("New Jersey adds up private well tests by town, not by ZIP code. Below are the towns that make up this ZIP code area, as Ground Truth matched them by land.",
         "New Jersey's own limit for arsenic (As) is 5 parts per billion, half the federal 10. The others: nitrate 10 parts per million, gross alpha 15 picocuries per liter, uranium (U) 30 parts per billion, and "
         "for PFAS, PFOA 14, PFOS 13 and PFNA 13 parts per trillion. The table was edited on November 5, 2026, and doesn't give the years of the tests. State law has asked for these tests since September 2002, "
         "mostly when a home is sold. A town's number can't tell you what is in your well. Only a test of your own water can.", f"Reported by {DEP}. Towns matched by Ground Truth."),
        ("Nueva Jersey suma las pruebas de pozos privados por municipio, no por código postal. Abajo están los municipios que forman la zona de este código postal, como los emparejó Ground Truth según el terreno.",
         "El límite propio de Nueva Jersey para el arsénico (As) es de 5 partes por mil millones, la mitad de las 10 federales. Los otros: nitrato 10 partes por millón, radiación alfa total 15 picocurios por litro, uranio (U) 30 partes "
         "por mil millones, y para los PFAS, PFOA 14, PFOS 13 y PFNA 13 partes por billón. La tabla se editó el 5 de noviembre de 2026 y no da los años de las pruebas. La ley del estado pide estas pruebas desde septiembre de 2002, "
         "sobre todo cuando se vende una casa. El número de un municipio no puede decirle qué hay en su pozo. Solo una prueba de su propia agua puede.", f"Informado por {DEPS}. Municipios emparejados por Ground Truth."))
    none = m.fact("welltowns_none", "well", P_WELLS, {z: 1 for z in every() if z not in told},
        ("New Jersey's table of private well tests has no percent for the towns in this ZIP code area, because fewer than ten wells were tested.", "That isn't a sign that a well here is safe. Only a test of your own water can tell.", src[0]),
        ("La tabla de Nueva Jersey sobre pruebas de pozos privados no da un porcentaje para los municipios de la zona de este código postal, porque se analizaron menos de diez pozos.", "Eso no quiere decir que un pozo aquí sea seguro. Solo una prueba de su propia agua puede decirlo.", src[1]))
    return [about, *facts, none]


# ---------- the state's lines about polluted groundwater
def ground():
    g = m.frame(NJ, NJ.raw_json("well-areas.json"))
    part = {z: max(1, round(100 * v)) for z, v in m.share(NJ, g).items() if v >= .005}
    cea = [{**r, "k": str(i)} for i, r in enumerate(NJ.raw_json("cea.json"))]
    many = collections.defaultdict(set)
    for (c, k), (a, b) in share_of(cea, "k").items():
        if b >= .1:
            many[c].add(k)
    print(f"well pollution areas in {len(part)} ZIP code areas, groundwater limits (CEA) in {len(many)}")
    return [
        m.fact("well_areas", "well", P_AREAS, part,
            ("About {n}% of the land in this ZIP code area is inside places where the state says private wells are known to be polluted.",
             "The state says to avoid putting in a new well there without protection. Its edges are rough and can change. If your well is in or near one, ask the state's private well staff at 609-292-2957 which tests to run.", BY + "a map of the New Jersey Department of Environmental Protection (NJDEP)."),
            ("Cerca del {n}% del terreno en la zona de este código postal está dentro de lugares donde el estado dice que hay pozos privados contaminados.",
             "El estado dice que se evite hacer allí un pozo nuevo sin protección. Sus bordes son aproximados y pueden cambiar. Si su pozo está dentro o cerca, pregunte al personal de pozos privados del estado, al 609-292-2957, qué pruebas hacer.", POR + f"un mapa {DE}.")),
        m.fact("groundwater_limits", "well", P_CEA, {z: len(v) for z, v in many.items()},
            ({"one": "The state's map has 1 area here where the groundwater doesn't meet the state's standards.", "many": "The state's map has {n} areas here where the groundwater doesn't meet the state's standards."},
             "Each one goes with a cleanup case, and most are small. In many of them the state limits new wells. This is about water underground, not water from a public system.", BY + "a map of the New Jersey Department of Environmental Protection (NJDEP)."),
            ({"one": "El mapa del estado tiene 1 zona aquí donde el agua subterránea no cumple las normas del estado.", "many": "El mapa del estado tiene {n} zonas aquí donde el agua subterránea no cumple las normas del estado."},
             "Cada una va con un caso de limpieza, y la mayoría son pequeñas. En muchas el estado limita los pozos nuevos. Esto trata del agua bajo tierra, no del agua de un sistema público.", POR + f"un mapa {DE}."))]


# ---------- lead pipes, by water system
def pipes():
    rows, facts = NJ.raw_json("pipes.json"), []
    known("pipes, year", {r["SUBMISSION_YEAR"] for r in rows}, {2022, 2023, 2024})
    newest = {}
    for r in rows:
        if r["PWID"] not in newest or r["SUBMISSION_YEAR"] > newest[r["PWID"]]["SUBMISSION_YEAR"]:
            newest[r["PWID"]] = r
    systems, at = {r["pwsid"]: r for r in NJ.load("water-systems.json")["rows"]}, collections.defaultdict(set)
    for r in NJ.load("zcta-water.json")["rows"]:
        for s in r["systems"]:
            if s.get("inside", 0) >= .05 or ("inside" not in s and s.get("share", 1) >= .05):
                at[s["pwsid"]].add(r["zcta"])
    for p in sorted(at, key=lambda p: (-(systems[p]["population"] or 0), p)):
        r = newest.get(p)
        v = {k: int((r or {}).get(k) or 0) for k in ("LSLI", "LSGA", "LSGO", "LSUN", "LSNL")}
        if not sum(v.values()):
            continue
        name, y = m.nice_name(nj_names.spelled(systems[p]["name"])), r["SUBMISSION_YEAR"]
        en = f"{name}, {y} count: {v['LSLI']:,} lead (Pb), {v['LSGA']:,} galvanized steel, {v['LSUN']:,} unknown and {v['LSNL']:,} not lead."
        es = f"{name}, cuenta de {y}: {v['LSLI']:,} de plomo (Pb), {v['LSGA']:,} de acero galvanizado, {v['LSUN']:,} sin saber y {v['LSNL']:,} que no son de plomo."
        if v["LSGO"]:
            en += f" It also listed {v['LSGO']:,} with a short lead connector."
            es += f" También anotó {v['LSGO']:,} con un conector corto de plomo."
        facts.append(m.fact("pipes_" + p, "water", P_PIPES, dict.fromkeys(at[p], 1), (en, "", "Reported by the water system, listed by NJDEP."), (es, "", "Informado por el sistema de agua, en la lista del NJDEP.")))
    print(f"pipes: {len(newest)} systems in the state's table, {len(facts)} shown, by year {collections.Counter(newest[f['key'][6:]]['SUBMISSION_YEAR'] for f in facts)}")
    told = {z for f in facts for z in f["zips"]}
    about = m.fact("pipes", "water", P_PIPES, dict.fromkeys(told, 1),
        ("What the pipes from the street to the home are made of, as each main water system here counted them for the state:",
         "New Jersey counts galvanized steel with lead, because lead can stick inside it. State law says all of these must be replaced within 10 years of July 2021. The systems send new counts each July, so ask yours what your own line is made of. The state's lead office is at 609-292-5550.", f"Reported by the water systems to {DEP}."),
        ("De qué son las tuberías que van de la calle a la casa, según la cuenta que cada sistema de agua principal de aquí dio al estado:",
         "Nueva Jersey cuenta el acero galvanizado junto con el plomo, porque el plomo puede pegarse por dentro. La ley del estado dice que todas deben cambiarse en 10 años desde julio de 2021. Los sistemas mandan cuentas nuevas cada julio, así que pregunte al suyo de qué es su tubería. La oficina del plomo del estado está en el 609-292-5550.", f"Informado por los sistemas de agua {AL}."))
    return [about, *facts]


# ---------- points: how many in each ZIP code area
def per_zip(what, rows, key):
    """{ZIP code area: how many}, each number once. A point in no area counts for the closest one within half a mile."""
    ok, one = m.usable(NJ), {}
    for r in rows:
        one.setdefault(key(r), r)
    use = [(str(k), float(r["lat"]), float(r["lon"])) for k, r in one.items() if ok(r["lat"], r["lon"])]
    z = {c: len(v) for c, v in m.by_zip(NJ, use).items()}
    print(f"{what}: {len(rows):,} rows, {len(one):,} different, {len(one) - len(use)} with no usable place, {sum(z.values()):,} in {len(z)} ZIP code areas, most in {sorted(z.items(), key=lambda x: -x[1])[:5]}")
    return z


def going(kind):
    """Urgent cases of one kind that the state doesn't mark as taken care of ("Receptor Addressed")."""
    return [r for r in NJ.raw_json("urgent.json") if r["IEC_TYPE"] == kind and r["RECEPTOR_STATUS"] != "Receptor Addressed"]


case = lambda r: (r["PREF_ID_NUM"], r["IEC_NUM"], r["lat"], r["lon"])
spot = lambda r: (r["PI_NUMBER"], r["lat"], r["lon"])


def sites():
    rows, urgent = NJ.raw_json("sites.json"), NJ.raw_json("urgent.json")
    known("sites, status", {r["STATUS"] for r in rows}, {"Active", "Active - UHOT", "Active - Post Rem", "Pending"})
    known("urgent, kind", {r["IEC_TYPE"] for r in urgent}, {"Vapor Intrusion", "Potable Well Contamination", "Direct Contact"})
    known("urgent, status", {r["RECEPTOR_STATUS"] for r in urgent}, {"In Progress", "Operations and Maintenance", "Receptor Addressed"})
    src = (BY + "a list of the New Jersey Department of Environmental Protection (NJDEP).", POR + f"una lista {DE}.")
    return [
        m.fact("urgent_wells", "well", P_URGENT, per_zip("urgent well cases", going("Potable Well Contamination"), case),
            ({"one": "The state lists 1 urgent case here of pollution in drinking water wells that still needs work or upkeep.", "many": "The state lists {n} urgent cases here of pollution in drinking water wells that still need work or upkeep."},
             "The point on the map is where the pollution began, when that is known, so the wells can be a little way off. If you have a well nearby, ask the state's private well staff at 609-292-2957 which tests to run.", src[0]),
            ({"one": "El estado tiene en su lista 1 caso urgente aquí de contaminación en pozos de agua potable que todavía necesita trabajo o mantenimiento.", "many": "El estado tiene en su lista {n} casos urgentes aquí de contaminación en pozos de agua potable que todavía necesitan trabajo o mantenimiento."},
             "El punto en el mapa es donde empezó la contaminación, cuando se sabe, así que los pozos pueden estar un poco lejos. Si tiene un pozo cerca, pregunte al personal de pozos privados del estado, al 609-292-2957, qué pruebas hacer.", src[1])),
        m.fact("urgent_vapor", "nearby", P_URGENT, per_zip("urgent vapor cases", going("Vapor Intrusion"), case),
            ({"one": "The state lists 1 urgent case here of chemical vapors that can move from the ground into a building, and that still needs work or upkeep.", "many": "The state lists {n} urgent cases here of chemical vapors that can move from the ground into a building, and that still need work or upkeep."},
             "To ask about a case near you, call the state's cleanup community line at 800-253-5647 and press 4.", src[0]),
            ({"one": "El estado tiene en su lista 1 caso urgente aquí de vapores químicos que pueden pasar del suelo a un edificio, y que todavía necesita trabajo o mantenimiento.", "many": "El estado tiene en su lista {n} casos urgentes aquí de vapores químicos que pueden pasar del suelo a un edificio, y que todavía necesitan trabajo o mantenimiento."},
             "Para preguntar por un caso cerca de usted, llame a la línea del estado para la comunidad, 800-253-5647, y marque 4.", src[1])),
        m.fact("known_sites", "nearby", P_SITES, per_zip("known contaminated sites", [r for r in rows if r["STATUS"] != "Pending"], spot),
            ({"one": "1 place in this ZIP code area is active on the state's list of known contaminated sites.", "many": "{n} places in this ZIP code area are active on the state's list of known contaminated sites."},
             "Pollution above the state's standards was confirmed in the soil or groundwater there. The list keeps places where the cleanup is done but a permit still runs, so being on it doesn't mean that people are exposed now.", src[0]),
            ({"one": "1 lugar en la zona de este código postal está activo en la lista del estado de sitios contaminados conocidos.", "many": "{n} lugares en la zona de este código postal están activos en la lista del estado de sitios contaminados conocidos."},
             "Allí se confirmó contaminación en el suelo o el agua subterránea por encima de las normas del estado. La lista conserva lugares donde la limpieza terminó pero un permiso sigue vigente, así que estar en ella no quiere decir que haya personas expuestas ahora.", src[1])),
        m.fact("njdep_credit", "nearby", ITEM + "e9d0d1fa66a744709c8ea15c59c8d8e3", every(),
            ("This report uses New Jersey's own map data. The state asks everyone who does to print this:", CREDIT, f"Terms of {DEP}. Each figure from its maps links to the state's page for that map."),
            ("Este informe usa los datos de mapas de Nueva Jersey. El estado pide a todos los que los usan que pongan esta frase en inglés:", CREDIT + " (Quiere decir que el estado no ha revisado este informe ni lo respalda.)", f"Condiciones {DE}. Cada cifra de sus mapas lleva a la página del estado sobre ese mapa."))]


# ---------- streams, lakes and bays: New Jersey grades small stream areas, not lengths of stream
def stream_areas(rows):
    """{ZIP code area: the stream areas in it}: a tenth of the ZIP code area's land or more, or a quarter of the stream area or more."""
    out = collections.defaultdict(set)
    for (c, k), (a, b) in share_of(rows, "assessmentunitidentifier").items():
        if a >= .1 or b >= .25:
            out[c].add(k)
    return {c: len(v) for c, v in out.items()}


def waters():
    rows = NJ.raw_json("waters.json")
    known("waters, report", {str(r["reportingcycle"]) for r in rows}, {str(CYCLE)})
    known("waters, germs", {str(r["pathogens"]) for r in rows}, {"Cause", "Meeting Criteria", "Insufficient Information", "None"})
    known("waters, fish", {str(r["fishconsumption_use"]) for r in rows}, {"Not Supporting", "Fully Supporting", "Not Assessed", "Insufficient Information"})
    bad, germs, eat = stream_areas(rows), stream_areas([r for r in rows if r["pathogens"] == "Cause"]), stream_areas([r for r in rows if r["fishconsumption_use"] == "Not Supporting"])
    print(f"stream areas in trouble: in {len(bad)} ZIP code areas; for germs in {len(germs)}; for eating the fish in {len(eat)}")
    src = (BY + f"New Jersey's {CYCLE} report on its waters, on EPA's map.", POR + f"el informe de {CYCLE} de Nueva Jersey sobre sus aguas, en el mapa de la EPA.")
    return [
        m.fact("waters_impaired", "nearby", P_WATERS, bad,
            ({"one": "The water in 1 stream area here falls short of the state's goals.", "many": "The water in {n} stream areas here falls short of the state's goals."},
             "New Jersey grades about 950 small areas, each with the streams, lakes or bay in it. Most of them fail for at least one use, like swimming, fish life or eating the fish. This isn't about your tap.", src[0]),
            ({"one": "El agua de 1 zona de arroyos aquí no cumple las metas del estado.", "many": "El agua de {n} zonas de arroyos aquí no cumple las metas del estado."},
             "Nueva Jersey califica unas 950 zonas pequeñas, cada una con sus arroyos, lagos o bahía. La mayoría falla en al menos un uso, como nadar, la vida de los peces o comer el pescado. No se trata del agua de su llave.", src[1])),
        m.fact("waters_germs", "nearby", P_WATERS, germs,
            ({"one": "The state found too many germs in the water of 1 stream area here.", "many": "The state found too many germs in the water of {n} stream areas here."},
             "These germs point to waste from people or animals. Keep river and creek water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it.", src[0]),
            ({"one": "El estado encontró demasiados gérmenes en el agua de 1 zona de arroyos aquí.", "many": "El estado encontró demasiados gérmenes en el agua de {n} zonas de arroyos aquí."},
             "Estos gérmenes son señal de desechos de personas o animales. No deje que el agua de ríos y arroyos le entre a la boca ni a heridas, sobre todo después de la lluvia, y lávese las manos después de tocarla.", src[1])),
        m.fact("waters_fish", "nearby", P_WATERS, eat,
            ({"one": "1 stream area here fails the state's goal for fish that are safe to eat.", "many": "{n} stream areas here fail the state's goal for fish that are safe to eat."},
             "This count doesn't say how much is safe to eat. About half of the areas on the list weren't checked well enough to say, so a place with no number here can still have advice. Look up your water in the state's fish guide before you eat your catch.", src[0]),
            ({"one": "1 zona de arroyos aquí no cumple la meta del estado para que el pescado sea seguro de comer.", "many": "{n} zonas de arroyos aquí no cumplen la meta del estado para que el pescado sea seguro de comer."},
             "Esta cuenta no dice cuánto es seguro comer. Cerca de la mitad de las zonas de la lista no se revisaron lo suficiente para saberlo, así que un lugar sin número aquí también puede tener consejos. Busque su agua en la guía del estado sobre el pescado antes de comer lo que pesque.", src[1]))]


# ---------- dams
RATINGS = {"Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated", "Not Available", "None", ""}
WEAK = {"Poor", "Unsatisfactory"}


def placed(name, rows, miles=0.5):
    """Points for local-sites.json, each with the ZIP code area it is in."""
    ok = m.usable(NJ)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(NJ, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    return sorted(({"lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use), key=lambda x: (x["lat"], x["lon"]))


def dams():
    rows = NJ.raw_json("dams.json")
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
    day = NJ.day().name
    src = lambda n, u, page="": {"name": n, "url": u, "pulled": day}
    a, b, c, d, e, f = m.parts(pipes, wells, ground, sites, waters, dams)
    N = "New Jersey Department of Environmental Protection, "
    facts = m.write(NJ, [*a, *b, *c, *d, *e], f, [src(N + "Private Well Testing Act results by municipality", P_WELLS), src(N + "Service line inventory of public community water systems", P_PIPES),
        src(N + "Known Contaminated Site List", P_SITES), src(N + "Immediate Environmental Concern sites", P_URGENT), src(N + "Currently Known Extent of groundwater contamination", P_AREAS),
        src(N + "Classification Exception Areas and Well Restriction Areas", P_CEA), src(f"EPA ATTAINS, New Jersey's {CYCLE} Integrated Report", WATERS), src("U.S. Army Corps of Engineers, National Inventory of Dams", DAMS)],
        f"Read on {day}. Towns, stream areas and groundwater areas are laid over each ZIP code area by Ground Truth. A point in no area is counted for the closest one within half a mile. No site or dam is named. {CREDIT}")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell([x for x in facts if not x["key"].startswith(("welltown_", "pipes_"))] + [x for x in facts if x["key"].startswith(("welltown_", "pipes_"))][::60])


# ---------- check: other code
def check():
    import shapely, shapely.ops, collections as C
    ours = {"609-292-2957", "609-292-5550", "800-253-5647"}
    bad, f = m.plain_checks(NJ, forbidden=("PI_NAME", "ADDRESS", "OTHER_NAMES", "OWNER"))
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    bad = m.only_our_phones(NJ, bad, ours)
    r = m.rings(NJ)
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
            one.setdefault(key(x), (float(x["lon"] or 0), float(x["lat"] or 0)))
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
    compare("known_sites", spots([x for x in NJ.raw_json("sites.json") if x["STATUS"].startswith("Active")], spot), near)
    urgent = [x for x in NJ.raw_json("urgent.json") if x["RECEPTOR_STATUS"] in ("In Progress", "Operations and Maintenance")]
    compare("urgent_wells", spots([x for x in urgent if "Well" in x["IEC_TYPE"]], case), lambda n: 1 if n > 3 else 0)
    compare("urgent_vapor", spots([x for x in urgent if "Vapor" in x["IEC_TYPE"]], case), lambda n: 1 if n > 3 else 0)

    # areas: cut in degrees. A share of a small place is the same in degrees as in meters
    def laid(rows, key):
        whole, got = C.defaultdict(float), C.defaultdict(float)
        for x in rows:
            if x["g"]:
                g = shapely.make_valid(shapely.from_wkt(x["g"]))
                whole[x[key]] += g.area
                for k in tree.query(g, predicate="intersects"):
                    got[codes[k], x[key]] += shapely.intersection(g, tree.geometries[k]).area
        return {(c, k): (v / poly[c].area, v / whole[k]) for (c, k), v in got.items()}

    def count(rows, key, a, b):
        c = C.Counter()
        for (z, _), (x, y) in laid(rows, key).items():
            c[z] += x >= a or y >= b
        return {z: n for z, n in c.items() if n}
    w = NJ.raw_json("waters.json")
    some = lambda n: max(1, .1 * n)
    compare("waters_impaired", count(w, "assessmentunitidentifier", .1, .25), some)
    compare("waters_germs", count([x for x in w if x["pathogens"] == "Cause"], "assessmentunitidentifier", .1, .25), some)
    compare("waters_fish", count([x for x in w if x["fishconsumption_use"][:3] == "Not" and "Sup" in x["fishconsumption_use"]], "assessmentunitidentifier", .1, .25), some)
    compare("groundwater_limits", count([{**x, "k": i} for i, x in enumerate(NJ.raw_json("cea.json"))], "k", 9, .1), lambda n: max(2, .06 * n))
    every_area, again = shapely.union_all([shapely.make_valid(shapely.from_wkt(x["g"])) for x in NJ.raw_json("well-areas.json") if x["g"]]), {}
    for c, g in poly.items():
        if (v := shapely.intersection(every_area, g).area / g.area) >= .005:
            again[c] = max(1, round(100 * v))
    compare("well_areas", again, lambda n: 1)

    # towns: which ones, and that every number in a line is the state's own
    rows, at = {x["MUN_CODE"]: x for x in NJ.raw_json("wells.json")}, C.defaultdict(set)
    if len(rows) != 564:
        bad.append(f"wells: {len(rows)} towns, New Jersey has 564")
    for (z, k), (x, y) in laid(rows.values(), "MUN_CODE").items():
        if x >= .1 or y >= .5:
            at[k].add(z)
    off, wrong = {}, []
    for k, x in rows.items():
        fact, have = f.get("welltown_" + k), any("%" in x[t] for t in TESTS)
        if bool(fact) != (have and bool(at[k])):
            wrong.append((k, "a line that should or shouldn't be there"))
        elif fact:
            if d := set(fact["zips"]) ^ at[k]:
                off[k] = sorted(d)
            nums = [n for t in TESTS if "%" in x[t] for n in re.findall(r"[\d.,]*\d%?", x[t])]
            for l in ("en", "es"):
                said = fact[l]["one"].split(": ", 1)[1]
                if sorted(n.replace(",", "") for n in re.findall(r"[\d.,]*\d%?", said)) != sorted(re.sub(r"\.0%", "%", n.replace(",", "")) for n in nums):
                    wrong.append((k, l, said, nums))
    print(f"towns: {sum(k.startswith('welltown_') for k in f)} with a line, {len(off)} with another set of ZIP codes {dict(list(off.items())[:5])}, {len(wrong)} wrong {wrong[:3]}")
    if len(off) > 6 or any(len(v) > 1 for v in off.values()) or wrong:
        bad.append("towns: see above")
    told = {z for k, x in f.items() if k.startswith("welltown_") for z in x["zips"]}
    allz = {x["zcta"] for x in NJ.load("zcta.json")["rows"]}
    if told & set(f["welltowns_none"]["zips"]) or told | set(f["welltowns_none"]["zips"]) != allz or set(f["njdep_credit"]["zips"]) != allz:
        bad.append("towns: a ZIP code area has neither a town's line nor the line that says there is none, or no credit")

    # pipes: the numbers in each line, from the newest year
    best = {}
    for x in sorted(NJ.raw_json("pipes.json"), key=lambda x: x["SUBMISSION_YEAR"]):
        best[x["PWID"]] = x
    pw = [k for k in f if k.startswith("pipes_")]
    for k in pw:
        x = best[k[6:]]
        want = sorted(f"{x[c] or 0:,}" for c in ("LSLI", "LSGA", "LSUN", "LSNL", *(["LSGO"] if x["LSGO"] else [])))
        for l, cut in (("en", " count: "), ("es", f"cuenta de {x['SUBMISSION_YEAR']}: ")):
            if sorted(re.findall(r"\d[\d,]*", f[k][l]["one"].split(cut, 1)[1].replace(", ", " ; "))) != want or str(x["SUBMISSION_YEAR"]) not in f[k][l]["one"]:
                bad.append(f"{k}: {f[k][l]['one']} and {want}")
    print(f"pipes: {len(pw)} systems")

    sites = {g["key"]: g["sites"] for g in json.loads((NJ.out / "local-sites.json").read_text())["groups"]}
    if set(sites) != {"dams_high", "dams_poor"} or any("name" in x for v in sites.values() for x in v):
        bad.append(f"local-sites.json: other groups than expected, or a name: {sorted(sites)}")
    where = lambda k: {(x["lat"], x["lon"]) for x in sites[k]}
    if not where("dams_poor") < where("dams_high"):
        bad.append("a dam rated poor isn't among the ones where a break could kill")
    astray = [x for v in sites.values() for x in v for c in x.get("zips", []) if poly[c].distance(shapely.Point(x["lon"], x["lat"])) > .01]
    print(f"dams: {len(sites['dams_high'])}, {len(sites['dams_poor'])} of them rated poor or unsatisfactory, {len(astray)} not where they say")
    if astray:
        bad.append(f"dams: {astray[:3]}")
    for part, whole in (("waters_germs", "waters_impaired"), ("waters_fish", "waters_impaired")):
        if over := {c for c, v in f[part]["zips"].items() if v > f[whole]["zips"].get(c, 0)}:
            bad.append(f"more in {part} than in {whole}: {sorted(over)[:5]}")
    # places a person knows: Frenchtown, Verona, Newark's Ironbound
    for z, key, yes in (("08825", "welltown_1011", True), ("07044", "welltowns_none", True), ("07105", "known_sites", True), ("07105", "pipes_NJ0714001", True)):
        if (z in f.get(key, {"zips": {}})["zips"]) != yes:
            bad.append(f"{z} {'is missing from' if yes else 'should not be in'} {key}")
    if f["njdep_credit"]["en"]["note"] != CREDIT or not CREDIT.startswith("This report was developed using New Jersey Department of Environmental Protection Geographic Information System digital data, but"):
        bad.append("the state's credit sentence was changed")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


def app(dest):
    m.to_app(NJ, dest)
    p = Path(dest) / "NJ/lands.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    if not d["rows"]:  # check-data asks an empty file to say why
        d["meta"]["none"] = "In the Census Bureau's file, no reservation or tribal trust land covers 1% or more of a ZIP code area in New Jersey. Smaller pieces are left out."
        p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": app}[sys.argv[1]](*sys.argv[2:])
