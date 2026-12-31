"""Colorado's own records. Run after the shared build has made site-data/CO/site/, and after co_people.py write.

  .venv/bin/python -B -I pipeline-co/co.py fetch    # downloads into data/raw/CO-local/<date>/
  .venv/bin/python -B -I pipeline-co/co.py build    # writes site-data/CO/local/ (or into the folder in GT_OUT)
  .venv/bin/python -B -I pipeline-co/co.py check    # counts everything again another way
  .venv/bin/python -B -I pipeline-co/co.py app release/public/data    # puts the shared files and these into the app

What it makes:
- local-facts.json: streams and lakes that miss the state's goals (EPA's copy of the state's 2024 list), and from the state health department's (CDPHE) open map layers
  the voluntary cleanup approvals, limits on land use, closed landfills and corrective action sites in each ZIP code area.
- local-sites.json: dams where a break could kill someone, and the ones of those rated poor or unsatisfactory.

Terms. CDPHE's open data portal gives a warning about accuracy and no licence. Nothing forbids reuse, and nothing grants it. The state was not asked yet.
Privacy: the layers hold site names, addresses, staff and applicants. Every field asked for is named here, and none of those is.
Not used: cdphe.colorado.gov (it refused a script on December 30, 2026), leaking fuel tanks (another department, not read) and oil and gas wells (that server's robots.txt closes its
/documents/ folder, where the files are).
"""
import collections, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import akaz_tools, ky_tools as m  # noqa: E402
akaz_tools.get.__defaults__ = (1,)          # one try: a server that refuses is not asked again

CO = m.State("CO", 32613)      # UTM zone 13 North, meters. In the far west it is 0.2 percent off, which nobody would see here
EPA = "https://gispub.epa.gov/arcgis/rest/services/OW/ATTAINS_Assessment/MapServer"
STREAMS, AREAS = EPA + "/1", EPA + "/2"
DAMS = "https://geospatial.sec.usace.army.mil/dls/rest/services/NID/National_Inventory_of_Dams_Public_Service/FeatureServer/0"
G = "https://services3.arcgis.com/66aUo8zsujfVXRIT/arcgis/rest/services/"
VCUP, LIMITS = G + "Voluntary_Cleanup_and_Redevelopment_Program_%28VCUP%29_new/FeatureServer/0", G + "Institutional_Controls_PROD_local/FeatureServer/0"
DUMPS, ACTION = G + "ClosedLandfillsColorado/FeatureServer/0", G + "RCRA_corrective_action/FeatureServer/0"

# How many rows each had on December 30, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"streams.json": 1625, "areas.json": 342, "dams.json": 474, "vcup.json": 1706, "limits.json": 341, "dumps.json": 244, "action.json": 184}
CYCLE = 2024
IMPAIRED = "state='CO' AND isimpaired='Y'"
HIGH = "STATE='Colorado' AND HAZARD_POTENTIAL='High'"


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


def fetch():
    J = m.as_wkt
    water = ["assessmentunitidentifier", "reportingcycle", "pathogens", "metals_other_than_mercury"]
    pt = lambda url, fields, where="1=1": lambda: m.rows_of(url, fields, where, page=1000, geometry=5)
    take = {
        "dams.json": pt(DAMS, ["FEDERAL_ID", "CONDITION_ASSESSMENT", "LAST_INSPECTION_DATE"], HIGH),
        "vcup.json": pt(VCUP, ["RV_Nmbr", "AppStatus", "Applctn"]),
        "dumps.json": pt(DUMPS, ["Known_Suspect_Release"]),
        "action.json": pt(ACTION, ["status", "gw_impacts_Y_or_N", "offsite_impacts_Y_or_N"]),
        "limits.json": lambda: J(m.rows_of(LIMITS, ["IC_Type", "Approved"], page=100, coarse=0.00002)),
        "areas.json": lambda: J(m.rows_of(AREAS, water, IMPAIRED, page=50, coarse=0.0001)),
        "streams.json": lambda: J(lines(STREAMS, water, IMPAIRED, 500)),
    }
    m.fetch(CO, {n: (lambda n=n, f=f: sized(n, f())) for n, f in take.items()})


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


MILE = 1609.344
# pages for people, each opened on December 30, 2026
H = "https://cdphe.colorado.gov/"
P_WATERS, P_MAP, P_VCUP, P_LIMITS = H + "impaired-waters", H + "hm/gis-data", H + "hm/voluntary-cleanup", H + "hm/covenants"
P_DAMS = "https://nid.sec.usace.army.mil/"
BY, POR = "Worked out by Ground Truth from ", "Calculado por Ground Truth con "

# ---------- the state's cleanup layers
ASK, PIDA = "To see a site's file, call the state's records office: 303-692-3331.", "Para ver el expediente de un sitio, llame a la oficina de registros del estado: 303-692-3331."
A, A_ES = "the Colorado Department of Public Health and Environment (CDPHE)", "del Departamento de Salud Pública y Medio Ambiente de Colorado (CDPHE)"


def per_zip(what, rows):
    """{ZIP code area: how many}. A point in no area counts for the closest one within half a mile."""
    ok = m.usable(CO)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    z = {c: len(v) for c, v in m.by_zip(CO, use).items()}
    print(f"{what}: {len(rows):,}, {len(rows) - len(use)} with no usable place, {sum(z.values()):,} in {len(z)} ZIP code areas, most in {sorted(z.items(), key=lambda x: -x[1])[:5]}")
    return z


def limits_in(rows):
    """{ZIP code area: how many of these pieces of land lie in it, by at least a tenth}. One drawn twice in the same place counts once."""
    import geopandas as gpd
    g = m.frame(CO, list({r["g"]: r for r in rows if r["g"]}.values()))[["geometry"]].reset_index(drop=True)
    g["n"], whole = g.index, g.geometry.area
    j = gpd.overlay(g, m.zones(CO)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.area
    out = collections.Counter(str(c) for (n, c), v in j.groupby(["n", "zcta"]).part.sum().items() if v >= .1 * whole[n])
    print(f"land with limits: {len(rows)} rows, {len(g)} different, in {len(out)} ZIP code areas")
    return dict(out)


def cleanup():
    vc, du, ac, li = (CO.raw_json(f"{n}.json") for n in ("vcup", "dumps", "action", "limits"))
    known("voluntary cleanup, status", {str(r["AppStatus"] or "").strip() for r in vc}, {"APPROVAL", "WITHDRAWN", "DENIAL", "PENDING", "INELIGIBLE", ""})
    known("voluntary cleanup, kind", {r["Applctn"] for r in vc}, {"NAD", "VCUP"})
    known("corrective action, status", {r["status"] for r in ac}, {"open"})
    known("land with limits, kind", {r["IC_Type"] for r in li}, {"Notice of Environmental Use Restrictions", "Environmental Covenant", "Intergovernmental Agreement"})
    src = lambda what, que, day, dia: (f"{BY}{what} of {A}, last changed {day}. Read on December 30, 2026.", f"{POR}{que} {A_ES}, cambiado por última vez el {dia}. Leído el 30 de diciembre de 2026.")
    dec = ("December 9, 2026", "9 de diciembre de 2026")
    a, b = src("the map of voluntary cleanups", "el mapa de limpiezas voluntarias", *dec), src("the map of land use limits", "el mapa de límites al uso del terreno", *dec)
    c, d = src("the map of closed landfills", "el mapa de basureros cerrados", "January 27, 2025", "27 de enero de 2025"), src("the map of corrective action sites", "el mapa de sitios de acción correctiva", *dec)
    return [
        m.fact("cleanup_action", "nearby", P_MAP, per_zip("corrective action", ac),
            ({"one": "1 place that handled hazardous waste is under an open state cleanup in this ZIP code area.", "many": "{n} places that handled hazardous waste are under an open state cleanup in this ZIP code area."},
             f"An open cleanup doesn't mean that people are exposed now, and the count says nothing about who caused it. {ASK}", d[0]),
            ({"one": "1 lugar que manejaba desechos peligrosos tiene una limpieza estatal abierta en la zona de este código postal.", "many": "{n} lugares que manejaban desechos peligrosos tienen una limpieza estatal abierta en la zona de este código postal."},
             f"Una limpieza abierta no quiere decir que haya personas expuestas ahora, y el número no dice nada de quién la causó. {PIDA}", d[1])),
        m.fact("cleanup_voluntary", "nearby", P_VCUP, per_zip("voluntary cleanup, approved", [r for r in vc if r["AppStatus"] == "APPROVAL"]),
            ({"one": "The state approved 1 voluntary cleanup request in this ZIP code area.", "many": "The state approved {n} voluntary cleanup requests in this ZIP code area."},
             f"An owner asks the state to approve a cleanup plan, or to agree that no more action is needed. One place can have several. Approved doesn't mean that the work is done: the state says that is up to the owner. {ASK}", a[0]),
            ({"one": "El estado aprobó 1 solicitud de limpieza voluntaria en la zona de este código postal.", "many": "El estado aprobó {n} solicitudes de limpieza voluntaria en la zona de este código postal."},
             f"El dueño pide al estado que apruebe un plan de limpieza, o que acepte que no hace falta hacer más. Un lugar puede tener varias. Aprobada no quiere decir que el trabajo esté hecho: el estado dice que eso le toca al dueño. {PIDA}", a[1])),
        m.fact("cleanup_limits", "nearby", P_LIMITS, limits_in(li),
            ({"one": "1 piece of land in this ZIP code area has limits on its use because pollution was left in place.", "many": "{n} pieces of land in this ZIP code area have limits on their use because pollution was left in place."},
             f"A limit can cover digging, wells or building homes. Look at the state's map before you buy, dig or drill. {ASK}", b[0]),
            ({"one": "1 terreno en la zona de este código postal tiene límites de uso porque quedó contaminación.", "many": "{n} terrenos en la zona de este código postal tienen límites de uso porque quedó contaminación."},
             f"Un límite puede ser sobre excavar, perforar pozos o construir casas. Mire el mapa del estado antes de comprar, excavar o perforar. {PIDA}", b[1])),
        m.fact("landfills_closed", "nearby", P_MAP, per_zip("closed landfills", du),
            ({"one": "1 closed landfill is on the state's map in this ZIP code area.", "many": "{n} closed landfills are on the state's map in this ZIP code area."},
             f"Old landfills can give off gas or leak into groundwater for years. For most, the map doesn't say if a leak is known. {ASK}", c[0]),
            ({"one": "En el mapa del estado hay 1 basurero cerrado en la zona de este código postal.", "many": "En el mapa del estado hay {n} basureros cerrados en la zona de este código postal."},
             f"Los basureros viejos pueden soltar gas o contaminar el agua subterránea por años. En la mayoría, el mapa no dice si se sabe de una fuga. {PIDA}", c[1]))]


# ---------- lakes and streams
def miles_in(rows):
    """{ZIP code area: miles of these lines in it}. A line that is there twice counts once."""
    import geopandas as gpd
    one = list({r["g"]: r for r in rows if r["g"]}.values())
    j = gpd.overlay(m.frame(CO, one, kind="LineString")[["id", "geometry"]], m.zones(CO)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.length / MILE
    return {str(c): float(v) for c, v in j.groupby("zcta").part.sum().items()}


def whole_miles(got):
    return {c: max(1, round(v)) for c, v in got.items() if v >= .25}          # under a quarter of a mile may be only the edge of an outline


def waters():
    import geopandas as gpd
    st, ar = CO.raw_json("streams.json"), CO.raw_json("areas.json")
    known("waters, report", {str(r["reportingcycle"]) for r in st + ar}, {str(CYCLE)})
    for f in ("pathogens", "metals_other_than_mercury"):
        known(f"waters, {f}", {str(r[f]) for r in st + ar}, {"Cause", "Meeting Criteria", "Insufficient Information", "None"})
    bad, germs, metal = miles_in(st), miles_in([r for r in st if r["pathogens"] == "Cause"]), miles_in([r for r in st if r["metals_other_than_mercury"] == "Cause"])
    ar = list({(r["assessmentunitidentifier"], r["g"]): r for r in ar if r["g"]}.values())          # some lakes and bays are in the layer twice
    g = m.frame(CO, ar, ("assessmentunitidentifier",)).rename(columns={"assessmentunitidentifier": "unit"})
    whole = g.geometry.area.groupby(g.unit).sum()
    j = gpd.overlay(g[["unit", "geometry"]], m.zones(CO)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.area
    open_water = collections.defaultdict(set)
    for (u, c), part in j.groupby(["unit", "zcta"]).part.sum().items():
        if part >= 40469 or part >= .1 * whole[u]:          # at least 10 acres of it, or a tenth of a small one
            open_water[str(c)].add(u)
    print(f"streams in trouble: {sum(bad.values()):,.0f} miles in {len(bad)} ZIP code areas; for germs {sum(germs.values()):,.0f}; for metals {sum(metal.values()):,.0f}; lakes in {len(open_water)}")
    src = (BY + f"the state's {CYCLE} report on its waters, on EPA's map. Read on December 30, 2026.", POR + f"el informe de {CYCLE} de Colorado sobre sus aguas, en el mapa de la EPA. Leído el 30 de diciembre de 2026.")
    return [
        m.fact("streams_impaired", "nearby", P_WATERS, whole_miles(bad),
            ({"one": "About 1 mile of river or stream in this ZIP code area falls short of the state's goals.", "many": "About {n} miles of river and stream in this ZIP code area fall short of the state's goals."},
             "Each stretch misses for at least one use, like swimming, fish life or as a source of drinking water before treatment. This isn't about your tap. The state checks some streams and not others.", src[0]),
            ({"one": "Cerca de 1 milla de río o arroyo en la zona de este código postal no cumple las metas del estado.", "many": "Cerca de {n} millas de ríos y arroyos en la zona de este código postal no cumplen las metas del estado."},
             "Cada tramo falla en al menos un uso, como nadar, la vida de los peces o servir de fuente de agua potable antes del tratamiento. No se trata del agua de su llave. El estado revisa algunos arroyos y otros no.", src[1])),
        m.fact("streams_germs", "nearby", P_WATERS, whole_miles(germs),
            ({"one": "The state found too many germs in about 1 mile of river or stream in this ZIP code area.", "many": "The state found too many germs in about {n} miles of river and stream in this ZIP code area."},
             "These germs point to waste from people or animals. Keep river and creek water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it.", src[0]),
            ({"one": "El estado encontró demasiados gérmenes en cerca de 1 milla de río o arroyo en la zona de este código postal.", "many": "El estado encontró demasiados gérmenes en cerca de {n} millas de ríos y arroyos en la zona de este código postal."},
             "Estos gérmenes son señal de desechos de personas o animales. No deje que el agua de ríos y arroyos le entre a la boca ni a heridas, sobre todo después de la lluvia, y lávese las manos después de tocarla.", src[1])),
        m.fact("streams_metals", "nearby", P_WATERS, whole_miles(metal),
            ({"one": "The state found too much of one or more metals in about 1 mile of river or stream in this ZIP code area.", "many": "The state found too much of one or more metals in about {n} miles of river and stream in this ZIP code area."},
             "Metals can come from the rock and from old mines. The map doesn't say which metal or which source. Don't drink stream water, even clear water, and keep children from playing in orange or rusty mud. A camping filter for germs may not take out metals.", src[0]),
            ({"one": "El estado encontró demasiada cantidad de uno o más metales en cerca de 1 milla de río o arroyo en la zona de este código postal.", "many": "El estado encontró demasiada cantidad de uno o más metales en cerca de {n} millas de ríos y arroyos en la zona de este código postal."},
             "Los metales pueden venir de la roca y de minas viejas. El mapa no dice qué metal ni de dónde viene. No tome agua de los arroyos, aunque se vea clara, y no deje que los niños jueguen en lodo naranja u oxidado. Un filtro de campamento para gérmenes puede no quitar los metales.", src[1])),
        m.fact("waters_impaired", "nearby", P_WATERS, {c: len(v) for c, v in open_water.items()},
            ({"one": "1 lake or reservoir in this ZIP code area falls short of the state's goals.", "many": "{n} lakes or reservoirs in this ZIP code area fall short of the state's goals."},
             "The reason can be metals, too much algae or too little oxygen for fish. This isn't about your tap.", src[0]),
            ({"one": "1 lago o embalse en la zona de este código postal no cumple las metas del estado.", "many": "{n} lagos o embalses en la zona de este código postal no cumplen las metas del estado."},
             "La razón puede ser metales, demasiadas algas o muy poco oxígeno para los peces. No se trata del agua de su llave.", src[1]))]


# ---------- dams
RATINGS = {"Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated", "Not Available", "None", ""}
WEAK = {"Poor", "Unsatisfactory"}


def placed(name, rows, miles=0.5):
    """Points for local-sites.json, each with the ZIP code area it is in."""
    ok = m.usable(CO)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(CO, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    return sorted(({"lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use), key=lambda x: (x["lat"], x["lon"]))


def dams():
    rows = CO.raw_json("dams.json")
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
    day = CO.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    a, b, d = m.parts(cleanup, waters, dams)
    facts = m.write(CO, [*a, *b], d, [*(src(f"Colorado Department of Public Health and Environment, {k}", u) for k, u in (("corrective action sites", ACTION), ("voluntary cleanup", VCUP), ("covenants and use restrictions", LIMITS), ("closed landfills", DUMPS))),
        src(f"EPA ATTAINS, Colorado's {CYCLE} Integrated Report", STREAMS), src("U.S. Army Corps of Engineers, National Inventory of Dams", DAMS)],
        f"Read on {day}. Ground Truth uses data gathered by CDPHE, but isn't affiliated with CDPHE, and CDPHE has not verified that the information is used appropriately. Miles of stream are measured inside each ZIP code area. A point in no ZIP code area counts for the closest one within half a mile. No site or dam is named.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts)


# ---------- check: other code
def check():
    import shapely, collections as C
    bad, f = m.plain_checks(CO, forbidden=("NAME", "OTHER_NAMES", "ADDRESS", "Address", "Site", "Applcnt", "facility_names", "Facility_Name", "staff_assigned", "OWNER"))
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    bad = m.only_our_phones(CO, bad, {"303-692-3331"})
    r = m.rings(CO)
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
            if isinstance(x["lat"], str) or not x["lat"] or not 36.9 < x["lat"] < 41.1 or not -109.2 < x["lon"] < -102:
                continue
            p = shapely.Point(x["lon"], x["lat"])
            k = [i for i in tree.query(p) if tree.geometries[i].covers(p)]
            i = k[0] if k else tree.nearest(p)
            if k or tree.geometries[i].distance(p) < .5 / 60:
                out[codes[i]] += 1
        return out
    near = lambda n: 1 if n < 20 else .05 * n
    compare("cleanup_action", spots(CO.raw_json("action.json")), near)
    compare("cleanup_voluntary", spots([x for x in CO.raw_json("vcup.json") if (x["AppStatus"] or "")[:4] == "APPR"]), near)
    compare("landfills_closed", spots(CO.raw_json("dumps.json")), near)
    land = C.Counter()
    for w in {x["g"] for x in CO.raw_json("limits.json") if x["g"]}:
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
    st = CO.raw_json("streams.json")
    mile = lambda n: max(1.01, .02 * n)
    compare("streams_impaired", miles(st), mile)
    compare("streams_germs", miles([x for x in st if x["pathogens"] == "Cause"]), mile)
    compare("streams_metals", miles([x for x in st if x["metals_other_than_mercury"] == "Cause"]), mile)
    # lakes: the share of each one in each area, cut in degrees
    units, big, got = C.defaultdict(list), {}, C.defaultdict(set)
    for x in CO.raw_json("areas.json"):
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

    sites = {g["key"]: g["sites"] for g in json.loads((CO.out / "local-sites.json").read_text())["groups"]}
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
    # places a person knows: Leadville and Silverton have old mines, Commerce City has cleanups; the plains around Holly have no voluntary cleanup to speak of
    for z, key, yes in (("80461", "streams_metals", True), ("81433", "streams_metals", True), ("80022", "cleanup_action", True), ("80202", "cleanup_voluntary", True), ("81047", "cleanup_action", False)):
        if (z in f.get(key, {"zips": {}})["zips"]) != yes:
            bad.append(f"{z} {'is missing from' if yes else 'should not be in'} {key}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


def app(dest):
    m.to_app(CO, dest)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": app}[sys.argv[1]](*sys.argv[2:])
