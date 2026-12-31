"""North Carolina's own records. Run after the shared build has made site-data/NC/site/.

  .venv/bin/python -I pipeline-nc/nc.py fetch    # downloads into data/raw/NC-local/<date>/
  .venv/bin/python -I pipeline-nc/nc.py build    # writes site-data/NC/local/ (or into the folder in GT_OUT)
  .venv/bin/python -I pipeline-nc/nc.py check    # counts everything again another way
  .venv/bin/python -I pipeline-nc/nc.py app release/public/data    # puts the shared files and these into the app

What it makes:
- local-facts.json, one number for a ZIP code area: miles of streams in trouble (all, and for germs), lakes and coastal waters in trouble, hog farms and other animal farms with a
  waste permit, fuel tank leaks still open, old waste sites, old landfills, dry cleaner cleanups, sewage spills.
- local-sites.json: places where coal ash was used as fill, dams where a break could kill someone, and the ones of those rated poor or unsatisfactory.

It needs ky_tools.py and akaz_tools.py beside it (Kentucky's, unchanged), and geopandas, which is in the server's .venv.

Privacy: every field asked for is named here, and none holds a person's or a company's name, street or phone. The state's layers and its farm list do have such fields (Owner, Incident_Name,
SITENAME, Reporting_Party, the farm's name): never ask these servers for outFields=*, and never save the farm list itself. No farm, tank, site, spill or dam gets a name in the report.
"""
import collections, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ky_tools as m  # noqa: E402

NC = m.State("NC", 32617)      # UTM zone 17 North, meters. At the Outer Banks it is 0.3 percent off, which is 8 feet in half a mile
DEQ = "https://services2.arcgis.com/kCu40SDxsCGcuUWO/ArcGIS/rest/services"
EPA = "https://gispub.epa.gov/arcgis/rest/services/OW/ATTAINS_Assessment/MapServer"
STREAMS, AREAS = EPA + "/1", EPA + "/2"
of = lambda name: f"{DEQ}/{name}/FeatureServer/0"
TANKS, WASTE, DUMPS, CLEANERS = of("UST_Incidents"), of("Inactive_Hazardous_Sites"), of("Pre_Regulatory_Landfill_Sites"), of("DryCleaning_Remediation_Program")
ASH, DAMS = of("SW_CoalAshStructuralFills_View"), of("dam_inv_20201012")
SPILLS = of("Sanitary_Sewer_Overflows_September_2022_through_December_2025")
FARMS = "https://www.deq.nc.gov/listpermittedanimalfacilities20260423xlsx/open"

# How many rows each had on December 29, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"streams.json": 1397, "areas.json": 991, "farms.json": 2344, "tanks.json": 4160, "waste.json": 2093, "dumps.json": 667, "cleaners.json": 598, "ash.json": 70, "dams.json": 1555, "spills.json": 3208}
SMALL = {}
CYCLE = 2022
IMPAIRED = "state='NC' AND isimpaired='Y'"
HIGH = "DAM_HAZARD_POTENTIAL_DESCRIPTI='High' AND DAM_STATUS='IMPOUNDING'"


def sized(name, rows):
    n, room = SEEN[name], SMALL.get(name, .2)
    if not (1 - room) * n <= len(rows) <= (1 + room) * n + 3:
        sys.exit(f"{name}: {len(rows):,} rows now, {n:,} on December 29, 2026. Look before going on")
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


def farm_rows(data):
    """The state's list of permitted animal farms, as a workbook: only the permit's number and kind, the animals, how many are allowed, the lagoons and the place.
    The other columns hold the farm's and the owner's name and address, and are never read."""
    import io, re, zipfile
    import xml.etree.ElementTree as E
    n = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    z = zipfile.ZipFile(io.BytesIO(data))
    words = ["".join(t.text or "" for t in si.iter(n + "t")) for si in E.fromstring(z.read("xl/sharedStrings.xml")).findall(n + "si")]
    want = {"A": ("Permit Number", "permit"), "F": ("Regulated Activity", "animals"), "G": ("Allowable Count", "allowed"), "H": ("Number Of Lagoons", "lagoons"), "N": ("Location Lat Num", "lat"), "O": ("Location Long Num", "lon")}
    rows, head, day = [], None, None
    for r in E.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(n + "row"):
        got = {}
        for c in r.findall(n + "c"):
            v, col = c.find(n + "v"), re.match("[A-Z]+", c.get("r"))[0]
            if v is not None and col in want:
                got[col] = (words[int(v.text)] if c.get("t") == "s" else v.text).strip()
        if day is None and "A" in got:
            day = got["A"]
        elif head is None and got.get("A") == "Permit Number":
            head = got
        elif head and got.get("A"):
            rows.append({ours: got.get(col) for col, (_, ours) in want.items()})
    if day != "List of Permitted Animal Facilities: April 23, 2026" or head != {c: w for c, (w, _) in want.items()}:
        sys.exit(f"farms: another list or other columns than on December 29, 2026: {day}, {head}")
    for r in rows:
        for k in ("lat", "lon"):
            r[k] = float(r[k]) if r[k] else None
    return rows


def farms():
    import urllib.request
    with urllib.request.urlopen(urllib.request.Request(FARMS, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as f:
        return farm_rows(f.read())


def fetch():
    J = m.as_wkt
    water = ["assessmentunitidentifier", "reportingcycle", "pathogens"]
    pt = lambda url, fields, where="1=1": lambda: m.rows_of(url, fields, where, page=1000, geometry=5)
    take = {
        "farms.json": farms,
        "tanks.json": pt(TANKS, ["Incident_Number", "Status", "Regulated"], "Status='Open'"),
        "waste.json": pt(WASTE, ["EPAID"]),
        "dumps.json": pt(DUMPS, ["EPAID", "STATUS"]),
        "cleaners.json": pt(CLEANERS, ["Site_ID", "LocType", "Status"]),
        "ash.json": pt(ASH, ["Location_ID", "Status"]),
        "spills.json": pt(SPILLS, ["OBJECTID", "incident_number", "start_date"]),
        "dams.json": pt(DAMS, ["STATE_ID", "CONDITION_ASSESSMENT", "LAST_INSPECTION_DATE"], HIGH),
        "areas.json": lambda: J(m.rows_of(AREAS, water, IMPAIRED, page=50, coarse=0.0001)),
        "streams.json": lambda: J(lines(STREAMS, water, IMPAIRED, 500)),
    }
    m.fetch(NC, {n: (lambda n=n, f=f: sized(n, f())) for n, f in take.items()})


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


MILE = 1609.344
D = "https://www.deq.nc.gov/about/divisions/"
# pages for people, each opened on December 29, 2026
P_WATERS = D + "water-resources/water-planning/modeling-assessment/water-quality-data-assessment/integrated-report-files"
P_FARMS = D + "water-resources/water-quality-permitting/animal-feeding-operations/animal-facility-map"
P_TANKS = D + "waste-management/underground-storage-tank-section"
P_WASTE = D + "waste-management/superfund-section/inactive-hazardous-sites-program"
P_DUMPS = P_WASTE + "/pre-regulatory-landfill-program"
P_CLEANERS = "https://www.deq.nc.gov/about/divisions/waste-management/superfund-section/dry-cleaning-solvent-cleanup-act-program"
P_ASH = "https://www.deq.nc.gov/news/key-issues/coal-ash-structural-fills"
P_SPILLS = D + "water-resources/water-quality-permitting/collection-systems/sewer-system-overflow-information/frequently-asked-questions-sanitary-sewer-overflows-ssos"
P_DAMS = D + "energy-mineral-and-land-resources/dam-safety"
# The only phone numbers these files may hold, each an office's own line on a state page read on December 29, 2026
FARM_LINE, WASTE_LINE, AFTER_HOURS = "919-707-9129", "919-707-8200", "800-858-0368"
BY, POR = "Worked out by Ground Truth from ", "Calculado por Ground Truth con "
A, A_ES = "the North Carolina Department of Environmental Quality", "del Departamento de Calidad Ambiental de Carolina del Norte"


# ---------- lakes and streams
def miles_in(rows):
    """{ZIP code area: miles of these lines in it}. A line that is there twice counts once."""
    import geopandas as gpd
    one = list({r["g"]: r for r in rows if r["g"]}.values())
    j = gpd.overlay(m.frame(NC, one, kind="LineString")[["id", "geometry"]], m.zones(NC)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.length / MILE
    return {str(c): float(v) for c, v in j.groupby("zcta").part.sum().items()}


def whole_miles(got):
    return {c: max(1, round(v)) for c, v in got.items() if v >= .25}          # under a quarter of a mile may be only the edge of an outline


def waters():
    import geopandas as gpd
    st, ar = NC.raw_json("streams.json"), NC.raw_json("areas.json")
    known("waters, report", {str(r["reportingcycle"]) for r in st + ar}, {str(CYCLE)})
    known("waters, germs", {str(r["pathogens"]) for r in st + ar}, {"Cause", "Meeting Criteria", "Insufficient Information", "None"})
    bad, germs = miles_in(st), miles_in([r for r in st if r["pathogens"] == "Cause"])
    g = m.frame(NC, ar, ("assessmentunitidentifier",)).rename(columns={"assessmentunitidentifier": "unit"})
    whole = g.geometry.area.groupby(g.unit).sum()
    j = gpd.overlay(g[["unit", "geometry"]], m.zones(NC)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.area
    open_water = collections.defaultdict(set)
    for (u, c), part in j.groupby(["unit", "zcta"]).part.sum().items():
        if part >= 40469 or part >= .1 * whole[u]:          # at least 10 acres of it, or a tenth of a small one
            open_water[str(c)].add(u)
    print(f"streams in trouble: {sum(bad.values()):,.0f} miles in {len(bad)} ZIP code areas; for germs {sum(germs.values()):,.0f}; lakes, rivers and sounds in {len(open_water)}")
    src = (BY + A + f"'s {CYCLE} report on its waters, on EPA's map.", POR + f"el informe de {CYCLE} sobre las aguas del estado, " + A_ES + ", en el mapa de la EPA.")
    return [
        m.fact("streams_impaired", "nearby", P_WATERS, whole_miles(bad),
            ({"one": "About 1 mile of river or stream in this ZIP code area falls short of the state's goals.", "many": "About {n} miles of river and stream in this ZIP code area fall short of the state's goals."},
             "Each stretch fails for at least one use, like fish life or swimming. This isn't about your tap. The most common reasons in North Carolina are germs, and too few of the fish and small animals that live in clean streams. The list is from 2022.", src[0]),
            ({"one": "Cerca de 1 milla de río o arroyo en la zona de este código postal no cumple las metas del estado.", "many": "Cerca de {n} millas de ríos y arroyos en la zona de este código postal no cumplen las metas del estado."},
             "Cada tramo falla en al menos un uso, como la vida de los peces o nadar. No se trata del agua de su llave. Las razones más comunes en Carolina del Norte son los gérmenes, y que hay muy pocos de los peces y animales pequeños que viven en arroyos limpios. La lista es de 2022.", src[1])),
        m.fact("streams_germs", "nearby", P_WATERS, whole_miles(germs),
            ({"one": "The state found too many germs in about 1 mile of river or stream in this ZIP code area.", "many": "The state found too many germs in about {n} miles of river and stream in this ZIP code area."},
             "These germs point to waste from people or animals. Keep river and creek water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it.", src[0]),
            ({"one": "El estado encontró demasiados gérmenes en cerca de 1 milla de río o arroyo en la zona de este código postal.", "many": "El estado encontró demasiados gérmenes en cerca de {n} millas de ríos y arroyos en la zona de este código postal."},
             "Estos gérmenes son señal de desechos de personas o animales. No deje que el agua de ríos y arroyos le entre a la boca ni a heridas, sobre todo después de la lluvia, y lávese las manos después de tocarla.", src[1])),
        m.fact("waters_impaired", "nearby", P_WATERS, {c: len(v) for c, v in open_water.items()},
            ({"one": "1 lake, wide river or part of a sound in this ZIP code area falls short of the state's goals.", "many": "{n} lakes, wide rivers or parts of sounds in this ZIP code area fall short of the state's goals."},
             "On the coast the usual reason is germs that make oysters and clams unsafe to take. Before you gather shellfish, check the state's map of closed waters. This isn't about your tap. The list is from 2022.", src[0]),
            ({"one": "1 lago, río ancho o parte de un estuario en la zona de este código postal no cumple las metas del estado.", "many": "{n} lagos, ríos anchos o partes de estuarios en la zona de este código postal no cumplen las metas del estado."},
             "En la costa, la razón más común son gérmenes que hacen que no sea seguro recoger ostras y almejas. Antes de recoger mariscos, revise el mapa del estado de aguas cerradas. No se trata del agua de su llave. La lista es de 2022.", src[1]))]


# ---------- points: how many in each ZIP code area
def per_zip(what, rows, key):
    """{ZIP code area: how many}, each number once. A point in no area counts for the closest one within half a mile."""
    ok, one = m.usable(NC), {}
    for r in rows:
        one.setdefault(r[key], r)
    use = [(k, float(r["lat"]), float(r["lon"])) for k, r in one.items() if ok(r["lat"], r["lon"])]
    z = {c: len(v) for c, v in m.by_zip(NC, use).items()}
    print(f"{what}: {len(rows):,} rows, {len(one):,} different, {len(one) - len(use)} with no usable place, {sum(z.values()):,} in {len(z)} ZIP code areas, most in {sorted(z.items(), key=lambda x: -x[1])[:5]}")
    return z


def animals():
    rows = NC.raw_json("farms.json")
    kind = lambda r: "hogs" if r["animals"].startswith("Swine") else "other"
    known("farms, animals", {str(r["animals"]).split(" - ")[0].strip() for r in rows}, {"Swine", "Cattle", "Catlle", "Wet Poultry", "Horses", "Sheep", "Agricultural Animal Waste", "Animal Waste (Non-Farm Activities)", "Animals Other"})
    farm = [r for r in rows if r["animals"].split(" - ")[0].strip() in {"Swine", "Cattle", "Catlle", "Wet Poultry", "Horses", "Sheep"}]
    hogs = {r["permit"] for r in farm if kind(r) == "hogs"}
    z = per_zip("hog farms", [r for r in farm if kind(r) == "hogs"], "permit")
    o = per_zip("other animal farms", [r for r in farm if r["permit"] not in hogs], "permit")
    src = (BY + A + "'s list of permitted animal farms, April 23, 2026.", POR + "la lista " + A_ES + " de granjas de animales con permiso, del 23 de abril de 2026.")
    return [
        m.fact("hog_farms", "nearby", P_FARMS, z,
            ({"one": "The state lists 1 hog farm with a waste permit in this ZIP code area.", "many": "The state lists {n} hog farms with a waste permit in this ZIP code area."},
             f"Most keep the waste in open ponds, called lagoons, and spray it on fields. The number says nothing about how well one is run. If you have a well nearby, test it each year for germs and nitrate (NO3). To report waste in a ditch or creek, call the state: {FARM_LINE}, or {AFTER_HOURS} after hours.", src[0]),
            ({"one": "El estado tiene en su lista 1 granja de cerdos con permiso de desechos en la zona de este código postal.", "many": "El estado tiene en su lista {n} granjas de cerdos con permiso de desechos en la zona de este código postal."},
             f"La mayoría guarda los desechos en estanques abiertos, llamados lagunas, y los rocía en los campos. El número no dice nada de qué tan bien se maneja cada una. Si tiene un pozo cerca, analícelo cada año para gérmenes y nitrato (NO3). Para avisar de desechos en una zanja o un arroyo, llame al estado: {FARM_LINE}, o {AFTER_HOURS} fuera de horario.", src[1])),
        m.fact("other_animal_farms", "nearby", P_FARMS, o,
            ({"one": "The state lists 1 other animal farm with a waste permit in this ZIP code area.", "many": "The state lists {n} other animal farms with a waste permit in this ZIP code area."},
             "These are mostly cattle, and egg farms that keep wet waste. Chicken and turkey farms that keep dry waste aren't on this list, so there may be more farms than it shows.", src[0]),
            ({"one": "El estado tiene en su lista 1 granja más de animales con permiso de desechos en la zona de este código postal.", "many": "El estado tiene en su lista {n} granjas más de animales con permiso de desechos en la zona de este código postal."},
             "La mayoría son de ganado, y granjas de huevo que guardan desechos líquidos. Las granjas de pollos y pavos que guardan desechos secos no están en esta lista, así que puede haber más granjas de las que muestra.", src[1]))]


def land():
    known("tanks", {str(r["Status"]) for r in NC.raw_json("tanks.json")}, {"Open"})
    tanks = per_zip("open tank leaks", NC.raw_json("tanks.json"), "Incident_Number")
    waste = per_zip("old waste sites", NC.raw_json("waste.json"), "EPAID")
    known("old landfills", {str(r["STATUS"]) for r in NC.raw_json("dumps.json")}, {"Activity Pending", "Investigation", "No Further Action", "Remediation"})
    dumps = per_zip("old landfills", [r for r in NC.raw_json("dumps.json") if r["STATUS"] != "No Further Action"], "EPAID")
    known("dry cleaners", {str(r["LocType"]) for r in NC.raw_json("cleaners.json")}, {"Contaminated", "Not A Site", "Investigation"})
    shops = per_zip("dry cleaners", shop_rows(), "Site_ID")
    spills = per_zip("sewage spills", NC.raw_json("spills.json"), "OBJECTID")
    s = (lambda en: BY + A + "'s " + en), (lambda es: POR + es + " " + A_ES + ".")
    return [
        m.fact("tank_leaks", "nearby", P_TANKS, tanks,
            ({"one": "The state has 1 fuel tank leak or spill still open in this ZIP code area.", "many": "The state has {n} fuel tank leaks and spills still open in this ZIP code area."},
             f"Most are from gas stations or old home heating oil tanks. Open means that the state hasn't closed the file. It doesn't say how far the fuel spread. City water is tested on its own. If you use a well close to one, ask what is known: {WASTE_LINE}.", s[0]("list of tank incidents.")),
            ({"one": "El estado tiene 1 fuga o derrame de tanque de combustible todavía abierto en la zona de este código postal.", "many": "El estado tiene {n} fugas y derrames de tanques de combustible todavía abiertos en la zona de este código postal."},
             f"La mayoría son de gasolineras o de tanques viejos de aceite de calefacción de casas. Abierto quiere decir que el estado no ha cerrado el caso. No dice hasta dónde llegó el combustible. El agua de la ciudad se analiza aparte. Si usa un pozo cerca de uno, pregunte qué se sabe: {WASTE_LINE}.", s[1]("la lista de incidentes de tanques"))),
        m.fact("old_waste_sites", "nearby", P_WASTE, waste,
            ({"one": "The state lists 1 old waste or spill site in this ZIP code area.", "many": "The state lists {n} old waste or spill sites in this ZIP code area."},
             f"These are places where harmful chemicals were spilled, dumped or left behind, often long ago. The map doesn't say which are cleaned up. If you use a well close to one, ask what is known: {WASTE_LINE}.", s[0]("list of inactive hazardous sites.")),
            ({"one": "El estado tiene en su lista 1 sitio viejo de desechos o derrames en la zona de este código postal.", "many": "El estado tiene en su lista {n} sitios viejos de desechos o derrames en la zona de este código postal."},
             f"Son lugares donde se derramaron, tiraron o dejaron químicos dañinos, muchas veces hace tiempo. El mapa no dice cuáles ya se limpiaron. Si usa un pozo cerca de uno, pregunte qué se sabe: {WASTE_LINE}.", s[1]("la lista de sitios peligrosos inactivos"))),
        m.fact("old_landfills", "nearby", P_DUMPS, dumps,
            ({"one": "The state lists 1 old dump from before 1983 in this ZIP code area that it isn't finished with.", "many": "The state lists {n} old dumps from before 1983 in this ZIP code area that it isn't finished with."},
             "Dumps like this closed before today's rules for liners and covers. The state is checking them one by one, and most are still waiting. Don't dig there or drill a well close by without asking first.", s[0]("list of landfills from before the rules.")),
            ({"one": "El estado tiene en su lista 1 basurero viejo de antes de 1983 en la zona de este código postal con el que no ha terminado.", "many": "El estado tiene en su lista {n} basureros viejos de antes de 1983 en la zona de este código postal con los que no ha terminado."},
             "Los basureros así cerraron antes de las reglas de hoy sobre forros y cubiertas. El estado los revisa uno por uno, y la mayoría sigue en espera. No cave ahí ni perfore un pozo cerca sin preguntar primero.", s[1]("la lista de basureros de antes de las reglas"))),
        m.fact("dry_cleaners", "nearby", P_CLEANERS, shops,
            ({"one": "The state's cleanup program lists 1 dry cleaner site with pollution in this ZIP code area.", "many": "The state's cleanup program lists {n} dry cleaner sites with pollution in this ZIP code area."},
             "Old cleaning fluid can soak into the ground and stay in groundwater, and its fumes can get into buildings close by. The state is checking or cleaning these. Ones that it has finished aren't counted.", s[0]("map of dry cleaner cleanups.")),
            ({"one": "El programa de limpieza del estado tiene en su lista 1 tintorería con contaminación en la zona de este código postal.", "many": "El programa de limpieza del estado tiene en su lista {n} tintorerías con contaminación en la zona de este código postal."},
             "El líquido viejo de limpieza en seco puede filtrarse al suelo y quedarse en el agua subterránea, y sus vapores pueden entrar en edificios cercanos. El estado las está revisando o limpiando. No se cuentan las que ya terminó.", s[1]("el mapa de limpiezas de tintorerías"))),
        m.fact("sewage_spills", "nearby", P_SPILLS, spills,
            ({"one": "1 sewage spill in this ZIP code area was reported on the state's map, September 2022 through 2025.", "many": "{n} sewage spills in this ZIP code area were reported on the state's map, September 2022 through 2025."},
             f"Spills come from broken or blocked pipes and from heavy rain. The map holds what was sent in, so it may miss some. Stay out of a creek after a spill. To report one, call the state's regional office, or {AFTER_HOURS} after hours.", s[0]("map of sewer overflows.")),
            ({"one": "En el mapa del estado se reportó 1 derrame de aguas negras en la zona de este código postal, de septiembre de 2022 a 2025.", "many": "En el mapa del estado se reportaron {n} derrames de aguas negras en la zona de este código postal, de septiembre de 2022 a 2025."},
             f"Los derrames vienen de tubos rotos o tapados y de lluvias fuertes. El mapa tiene lo que se envió, así que pueden faltar algunos. No entre a un arroyo después de un derrame. Para reportar uno, llame a la oficina regional del estado, o al {AFTER_HOURS} fuera de horario.", s[1]("el mapa de derrames de alcantarillado")))]


def shop_rows():
    """Dry cleaner sites with pollution that the state isn't finished with."""
    return [r for r in NC.raw_json("cleaners.json") if r["LocType"] == "Contaminated" and r["Status"] not in ("NFA", "Certified")]


# ---------- dams
RATINGS = {"Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated", "Not Available", "None", ""}
WEAK = {"Poor", "Unsatisfactory"}


def placed(name, rows, miles=0.5):
    """Points for local-sites.json, each with the ZIP code area it is in."""
    ok = m.usable(NC)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(NC, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    return sorted(({"lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use), key=lambda x: (x["lat"], x["lon"]))


def dams():
    rows = NC.raw_json("dams.json")
    known("dams, rating", {str(r["CONDITION_ASSESSMENT"] or "").strip() for r in rows}, RATINGS)
    rows = list({(r["STATE_ID"], r["lat"], r["lon"]): r for r in rows}.values())
    weak = [r for r in rows if str(r["CONDITION_ASSESSMENT"] or "").strip() in WEAK]
    ash = NC.raw_json("ash.json")
    known("coal ash fills", {str(r["Status"]) for r in ash}, {"Closed"})
    act = "Ask your county emergency manager if your home is in a dam's flood path, and sign up for alerts. If you're told to leave, go to high ground right away."
    haz = "Pregunte a la oficina de emergencias de su condado si su casa está en el camino del agua, e inscríbase para recibir alertas. Si le dicen que salga, vaya de inmediato a un lugar alto."
    group = lambda key, sec, mi, url, en, es, note, nota, src, fuente, rows: {"key": key, "section": sec, "miles": mi, "url": url,
        "en": {"title": f"{en}, within {{mi}} miles:", "title_zip": f"{en}, in this ZIP code area or within {{mi}} miles of its middle:", "item": "{miles} miles away", "note": note, "source": src},
        "es": {"title": f"{es}, a {{mi}} millas o menos:", "title_zip": f"{es}, en la zona de este código postal o a {{mi}} millas o menos de su centro:", "item": "a {miles} millas", "note": nota, "source": fuente},
        "sites": placed(key, rows)}
    dam = ("North Carolina Department of Environmental Quality, dam inventory.", "Departamento de Calidad Ambiental de Carolina del Norte, inventario de presas.")
    return [group("coal_ash_fills", "nearby", 5, P_ASH, "Places where coal ash was used as fill", "Lugares donde se usó ceniza de carbón como relleno",
                  "Ash from power plants was packed under roads, parking lots and buildings, mostly before 2014. It can hold arsenic (As) and other metals. The state says fills from before 1994 didn't have to be reported, so some aren't on its map. If you find gray powdery dirt where you dig, stop, keep children off it, and call the state: " + WASTE_LINE + ".",
                  "La ceniza de plantas de luz se compactó bajo calles, estacionamientos y edificios, casi siempre antes de 2014. Puede tener arsénico (As) y otros metales. El estado dice que antes de 1994 no había que reportar estos rellenos, así que algunos no están en su mapa. Si al cavar encuentra tierra gris en polvo, pare, aleje a los niños y llame al estado: " + WASTE_LINE + ".",
                  "North Carolina Department of Environmental Quality, coal ash structural fills.", "Departamento de Calidad Ambiental de Carolina del Norte, rellenos de ceniza de carbón.", ash),
            group("dams_high", "safe", 5, P_DAMS, "Dams where a break could kill someone", "Presas donde una rotura podría matar a alguien",
                  "That's about what lies below the dam. It doesn't mean that the dam is weak, and being close doesn't mean you're below it. " + act + " We leave out names, because some dams carry a family's name.",
                  "Eso depende de lo que hay río abajo de la presa. No quiere decir que la presa sea débil, y estar cerca no quiere decir que usted viva río abajo. " + haz + " No ponemos nombres, porque algunas presas llevan el apellido de una familia.", *dam, rows),
            group("dams_poor", "safe", 5, P_DAMS, "Dams like that rated poor or unsatisfactory at their last listed inspection", "Presas de ese tipo calificadas como malas o no satisfactorias en su última inspección de la lista",
                  "The state's list says a safety problem was found. It may have been worked on since. " + act,
                  "La lista del estado dice que se encontró un problema de seguridad. Puede que ya se haya trabajado en él. " + haz, *dam, weak)]


def build():
    day = NC.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    a, b, c, d = m.parts(waters, animals, land, dams)
    w = "North Carolina DEQ, "
    facts = m.write(NC, [*a, *b, *c], d, [src(f"EPA ATTAINS, North Carolina's {CYCLE} Integrated Report", STREAMS), src(w + "permitted animal facilities, April 23, 2026", FARMS), src(w + "storage tank incidents", TANKS),
        src(w + "inactive hazardous sites", WASTE), src(w + "pre-regulatory landfills", DUMPS), src(w + "dry-cleaning remediation", CLEANERS), src(w + "sanitary sewer overflows, September 2022 through December 2025", SPILLS),
        src(w + "coal ash structural fills", ASH), src(w + "dam inventory", DAMS)],
        f"Read on {day}. Miles of stream are measured inside each ZIP code area. A point in no area is counted for the closest one within half a mile. No farm, tank, site, spill or dam is named.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts)


# ---------- check: other code
def check():
    import shapely, shapely.ops, collections as C
    bad, f = m.plain_checks(NC, forbidden=("Incident_Name", "SITENAME", "Site_Name", "Dam_Name", "Reporting_Party", "OWNER"))
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    bad = m.only_our_phones(NC, bad, {FARM_LINE, WASTE_LINE, AFTER_HOURS})
    r = m.rings(NC)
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
    farm = [r for r in NC.raw_json("farms.json") if "Waste" not in r["animals"] and r["animals"] != "Animals Other"]
    hogs = {r["permit"] for r in farm if r["animals"][:5] == "Swine"}
    compare("hog_farms", spots([r for r in farm if r["permit"] in hogs], "permit"), near)
    compare("other_animal_farms", spots([r for r in farm if r["permit"] not in hogs], "permit"), near)
    compare("tank_leaks", spots(NC.raw_json("tanks.json"), "Incident_Number"), near)
    compare("old_waste_sites", spots(NC.raw_json("waste.json"), "EPAID"), near)
    compare("old_landfills", spots([r for r in NC.raw_json("dumps.json") if r["STATUS"][:2] != "No"], "EPAID"), near)
    compare("dry_cleaners", spots(shop_rows(), "Site_ID"), near)
    compare("sewage_spills", spots(NC.raw_json("spills.json"), "OBJECTID"), near)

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
    st = NC.raw_json("streams.json")
    mile = lambda n: max(1.01, .02 * n)
    compare("streams_impaired", miles(st), mile)
    compare("streams_germs", miles([x for x in st if x["pathogens"] == "Cause"]), mile)
    # lakes and sounds: the share of each one in each area, cut in degrees
    units, big, got = C.defaultdict(list), {}, C.defaultdict(set)
    for x in NC.raw_json("areas.json"):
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

    sites = {g["key"]: g["sites"] for g in json.loads((NC.out / "local-sites.json").read_text())["groups"]}
    if set(sites) != {"coal_ash_fills", "dams_high", "dams_poor"} or any("name" in x for v in sites.values() for x in v):
        bad.append(f"local-sites.json: other groups than expected, or a name: {sorted(sites)}")
    at = lambda k: {(x["lat"], x["lon"]) for x in sites[k]}
    if not at("dams_poor") < at("dams_high"):
        bad.append("a dam rated poor isn't among the ones where a break could kill")
    wrong = [x for v in sites.values() for x in v for c in x.get("zips", []) if poly[c].distance(shapely.Point(x["lon"], x["lat"])) > .01]
    print(f"dams: {len(sites['dams_high'])}, {len(sites['dams_poor'])} of them rated poor or unsatisfactory, {len(wrong)} not where they say")
    if wrong:
        bad.append(f"dams: {wrong[:3]}")
    for part, whole in (("streams_germs", "streams_impaired"),):
        if over := {c for c, v in f[part]["zips"].items() if v > f[whole]["zips"].get(c, 0)}:
            bad.append(f"more in {part} than in {whole}: {sorted(over)[:5]}")
    # places a person knows: Duplin and Sampson counties are the center of hog farming, downtown Raleigh and Charlotte have none; both have old dry cleaners
    for z, key, yes in (("28349", "hog_farms", True), ("28328", "hog_farms", True), ("27601", "hog_farms", False), ("28202", "hog_farms", False), ("28801", "tank_leaks", True), ("28570", "waters_impaired", True)):
        if (z in f[key]["zips"]) != yes:
            bad.append(f"{z} {'is missing from' if yes else 'should not be in'} {key}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": lambda dest: m.to_app(NC, dest)}[sys.argv[1]](*sys.argv[2:])
