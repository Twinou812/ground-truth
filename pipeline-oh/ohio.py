"""Ohio's own records. Run after the shared build has made site-data/OH/site/, and after oh_people.py write.

  .venv/bin/python -I pipeline-oh/ohio.py fetch    # downloads into data/raw/OH-local/<date>/
  .venv/bin/python -I pipeline-oh/ohio.py build    # writes site-data/OH/local/ (or into the folder in GT_OUT)
  .venv/bin/python -I pipeline-oh/ohio.py check    # counts everything again another way
  .venv/bin/python -I pipeline-oh/ohio.py app release/public/data    # puts the shared files and these into the app

What it makes:
- local-facts.json, one number for a ZIP code area: drainage areas where the state found too many germs, miles of the big rivers with too many germs or with fish that hold PCBs, and areas where the
  state agreed that no one drinks the ground water.
- local-sites.json: dams where a break could kill someone, and the ones of those rated poor or unsatisfactory.

It needs ky_tools.py and akaz_tools.py beside it (Kentucky's, unchanged), and geopandas, which is in the server's .venv.

Ohio reports on its small streams by drainage area (all the land that drains to one stretch of creek), and only its big rivers by the mile. So the lines here count areas for the first and miles for
the second, and never add them.

Federal records, and one layer of the Ohio Environmental Protection Agency: Urban Setting Designation areas. Its license asks for credit, word for word: "Acknowledgement of the Ohio Environmental
Protection Agency, Division of Environmental Response and Revitalization as a data source would be appreciated in products developed from these data, and such acknowledgement as is standard for
citation purposes. Users of this data should be aware that inconsistencies and inaccuracies may exist if these data are compared to data from other time periods due to changes in methods of data
collection and mapping." The app credits it in the line itself and in About. The layers for forever chemicals, spills and fish have nothing in writing about reuse: don't add them before the agency
says yes. The agency says that it hasn't checked where every sewer overflow on its map is, so that map is a link only.

Privacy: every field asked for is named here, and none holds a person's or a company's name, street or phone. The Army Corps' dam list has names of dams and kinds of owners: never ask for
outFields=*. The state's layer has names and streets of properties: never ask for those either. No dam, stream or property gets a name in the report.
"""
import collections, json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ky_tools as m  # noqa: E402

OH = m.State("OH", 32617)      # UTM zone 17 North, meters. The far west lies in zone 16: lengths there are off by less than 1 part in 1,000
EPA = "https://gispub.epa.gov/arcgis/rest/services/OW/ATTAINS_Assessment/MapServer"
STREAMS, AREAS = EPA + "/1", EPA + "/2"
USD = "https://geo.epa.ohio.gov/arcgis/rest/services/LandUse/USD/MapServer/1"
DAMS = "https://geospatial.sec.usace.army.mil/dls/rest/services/NID/National_Inventory_of_Dams_Public_Service/FeatureServer/0"

# How many rows each had on December 30, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"rivers.json": 53, "basins.json": 1410, "usd.json": 124, "dams.json": 421}
CYCLE = 2024
IMPAIRED = "state='OH' AND isimpaired='Y'"
HIGH = "STATE='Ohio' AND HAZARD_POTENTIAL='High'"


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
    water = ["assessmentunitidentifier", "reportingcycle", "pathogens", "polychlorinated_biphenyls_pcbs", "recreation_use"]
    take = {
        "dams.json": lambda: m.rows_of(DAMS, ["FEDERAL_ID", "CONDITION_ASSESSMENT", "LAST_INSPECTION_DATE"], HIGH, page=1000, geometry=5),
        "basins.json": lambda: J(m.rows_of(AREAS, water, IMPAIRED, page=50, coarse=0.0002)),
        "rivers.json": lambda: J(lines(STREAMS, water, IMPAIRED, 50)),
        "usd.json": lambda: J(m.rows_of(USD, ["projectid", "usd_status", "usd_approved_date"], "1=1", page=50, coarse=0.00005)),
    }
    m.fetch(OH, {n: (lambda n=n, f=f: sized(n, f())) for n, f in take.items()})


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


MILE = 1609.344
# pages for people, each opened on December 30, 2026
P_WATERS = "https://epa.ohio.gov/monitor-pollution/maps-and-advisories/integrated-water-quality-report-2022"
P_USD = "https://epa.ohio.gov/divisions-and-offices/environmental-response-revitalization/derr-programs/voluntary-action-program"
P_DAMS = "https://nid.sec.usace.army.mil/"
BY, POR = "Worked out by Ground Truth from ", "Calculado por Ground Truth con "


# ---------- lakes and streams
def miles_in(rows):
    """{ZIP code area: miles of these lines in it}. A line that is there twice counts once."""
    import geopandas as gpd
    one = list({r["g"]: r for r in rows if r["g"]}.values())
    j = gpd.overlay(m.frame(OH, one, kind="LineString")[["id", "geometry"]], m.zones(OH)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.length / MILE
    return {str(c): float(v) for c, v in j.groupby("zcta").part.sum().items()}


def whole_miles(got):
    return {c: max(1, round(v)) for c, v in got.items() if v >= .25}          # under a quarter of a mile may be only the edge of an outline


WORDS = {"Cause", "Meeting Criteria", "None", "Insufficient Information"}


def reach(rows, key):
    """{ZIP code area: how many of these areas cover a tenth of it, or have a tenth of themselves in it}. A sliver at the edge doesn't count."""
    import geopandas as gpd
    g = m.frame(OH, rows, (key,)).rename(columns={key: "unit"})
    z = m.zones(OH)[["zcta", "geometry"]]
    whole, area = g.geometry.area.groupby(g.unit).sum(), dict(zip(z.zcta, z.geometry.area))
    j = gpd.overlay(g[["unit", "geometry"]], z, keep_geom_type=True)
    j["part"] = j.geometry.area
    out = collections.defaultdict(set)
    for (u, c), part in j.groupby(["unit", "zcta"]).part.sum().items():
        if part >= .1 * area[c] or part >= .1 * whole[u]:
            out[str(c)].add(u)
    return {c: len(v) for c, v in out.items()}


def waters():
    st, ar = OH.raw_json("rivers.json"), OH.raw_json("basins.json")
    ar = [r for r in ar if not r["assessmentunitidentifier"].startswith("OHLE")]          # Lake Erie itself: seven big pieces, all open water
    known("waters, report", {str(r["reportingcycle"]) for r in st + ar}, {str(CYCLE)})
    for k in ("pathogens", "polychlorinated_biphenyls_pcbs"):
        known(f"waters, {k}", {str(r[k]) for r in st + ar}, WORDS)
    germs, pcbs = (miles_in([r for r in st if r[k] == "Cause"]) for k in ("pathogens", "polychlorinated_biphenyls_pcbs"))
    basins = reach([r for r in ar if r["pathogens"] == "Cause"], "assessmentunitidentifier")
    print(f"big rivers: too many germs in {sum(germs.values()):,.0f} miles, {len(germs)} ZIP code areas; PCBs in fish {sum(pcbs.values()):,.0f} miles, {len(pcbs)}; drainage areas with germs reach {len(basins)}")
    src = (BY + f"Ohio's {CYCLE} report on its waters, on EPA's map.", POR + f"el informe de {CYCLE} de Ohio sobre sus aguas, en el mapa de la EPA.")
    wash = "These germs point to waste from people or animals. Keep creek water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it."
    lave = "Estos gérmenes son señal de desechos de personas o animales. No deje que el agua de los arroyos le entre a la boca ni a heridas, sobre todo después de la lluvia, y lávese las manos después de tocarla."
    return [
        m.fact("basins_germs", "nearby", P_WATERS, basins,
            ({"one": "The state found too many germs in the creeks and streams of 1 drainage area that reaches into this ZIP code area.", "many": "The state found too many germs in the creeks and streams of {n} drainage areas that reach into this ZIP code area."},
             "A drainage area is all the land that drains to one stretch of creek. The state grades the whole area at once, so this doesn't say which creek. " + wash + " This isn't about your tap.", src[0]),
            ({"one": "El estado encontró demasiados gérmenes en los arroyos de 1 cuenca pequeña que llega a la zona de este código postal.", "many": "El estado encontró demasiados gérmenes en los arroyos de {n} cuencas pequeñas que llegan a la zona de este código postal."},
             "Una cuenca es toda la tierra que desagua en un mismo tramo de arroyo. El estado califica toda la cuenca a la vez, así que esto no dice qué arroyo. " + lave + " No se trata del agua de su llave.", src[1])),
        m.fact("rivers_germs", "nearby", P_WATERS, whole_miles(germs),
            ({"one": "The state found too many germs in about 1 mile of a big river in this ZIP code area.", "many": "The state found too many germs in about {n} miles of big river in this ZIP code area."},
             "These germs point to waste from people or animals. Keep river water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it.", src[0]),
            ({"one": "El estado encontró demasiados gérmenes en cerca de 1 milla de un río grande en la zona de este código postal.", "many": "El estado encontró demasiados gérmenes en cerca de {n} millas de río grande en la zona de este código postal."},
             "Estos gérmenes son señal de desechos de personas o animales. No deje que el agua del río le entre a la boca ni a heridas, sobre todo después de la lluvia, y lávese las manos después de tocarla.", src[1])),
        m.fact("rivers_pcbs", "nearby", P_WATERS, whole_miles(pcbs),
            ({"one": "The state found too much of the old chemicals called PCBs in about 1 mile of a big river in this ZIP code area.", "many": "The state found too much of the old chemicals called PCBs in about {n} miles of big river in this ZIP code area."},
             "PCBs build up in fish. This count doesn't say how much fish is safe to eat, so look up your spot on the state's fish list before you eat your catch.", src[0]),
            ({"one": "El estado encontró demasiado de las sustancias químicas viejas llamadas PCB en cerca de 1 milla de un río grande en la zona de este código postal.", "many": "El estado encontró demasiado de las sustancias químicas viejas llamadas PCB en cerca de {n} millas de río grande en la zona de este código postal."},
             "Los PCB se acumulan en los peces. Esta cuenta no dice cuánto pescado es seguro comer, así que busque su lugar en la lista del estado antes de comer lo que pesque.", src[1]))]


# ---------- places where no one drinks the ground water
def granted():
    """The areas the state has granted: marked G, with an approval date. The letters aren't explained on the map. On December 30, 2026 three rows marked G had no date and three with a date were
    marked W or P, so those six are left out."""
    rows = [{**r, "row": i} for i, r in enumerate(OH.raw_json("usd.json"))]
    known("ground water areas, status", {str(r["usd_status"]) for r in rows}, {"G", "W", "P"})
    if len(odd := [r["projectid"] for r in rows if (r["usd_status"] == "G") != bool(r["usd_approved_date"])]) > 6:
        sys.exit(f"status and approval date don't agree in more rows than before: {odd}")
    return [r for r in rows if r["usd_status"] == "G" and r["usd_approved_date"]]


def touched(rows):
    """{ZIP code area: how many of these areas have at least 2 acres in it, or half of themselves}. Two outlines that touch the same ground count as two."""
    import geopandas as gpd
    g = m.frame(OH, rows, ("row",))
    whole = g.geometry.area.groupby(g.row).sum()
    j = gpd.overlay(g[["row", "geometry"]], m.zones(OH)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.area
    out = collections.defaultdict(set)
    for (u, c), part in j.groupby(["row", "zcta"]).part.sum().items():
        if part >= 2 * 4046.86 or part >= .5 * whole[u]:
            out[str(c)].add(u)
    return {c: len(v) for c, v in out.items()}


def ground():
    z = touched(granted())
    print(f"places where no one drinks the ground water: {len(granted())}, in {len(z)} ZIP code areas")
    return [m.fact("groundwater_unused", "nearby", P_USD, z,
        ({"one": "In 1 part of this ZIP code area, the state agreed that ground water doesn't have to be cleaned to drinking water limits.", "many": "In {n} parts of this ZIP code area, the state agreed that ground water doesn't have to be cleaned to drinking water limits."},
         "That's because homes there get water from a public system, and no one is expected to drink the ground water. It can hold chemicals from old industry. It isn't about your tap. If you have a well in the city, or want one, ask your local health department first, and don't drink from it until it's tested.",
         BY + "the Ohio Environmental Protection Agency, Division of Environmental Response and Revitalization, map of Urban Setting Designations."),
        ({"one": "En 1 parte de la zona de este código postal, el estado aceptó que el agua subterránea no se tiene que limpiar hasta los límites del agua para beber.", "many": "En {n} partes de la zona de este código postal, el estado aceptó que el agua subterránea no se tiene que limpiar hasta los límites del agua para beber."},
         "Eso es porque las casas de ahí reciben agua de un sistema público, y no se espera que nadie beba el agua subterránea. Puede tener sustancias químicas de industrias viejas. No se trata del agua de su llave. Si tiene un pozo en la ciudad, o quiere uno, pregunte primero a su departamento de salud local, y no beba de él hasta que lo analicen.",
         POR + "el mapa de Urban Setting Designations de la Agencia de Protección Ambiental de Ohio, División de Respuesta Ambiental y Revitalización."))]


# ---------- dams
RATINGS = {"Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated", "Not Available", "None", ""}
WEAK = {"Poor", "Unsatisfactory"}


def placed(name, rows, miles=0.5):
    """Points for local-sites.json, each with the ZIP code area it is in."""
    ok = m.usable(OH)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(OH, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    return sorted(({"lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use), key=lambda x: (x["lat"], x["lon"]))


def dams():
    rows = OH.raw_json("dams.json")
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
    day = OH.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    a, b, d = m.parts(waters, ground, dams)
    facts = m.write(OH, [*a, *b], d, [src(f"EPA ATTAINS, Ohio's {CYCLE} Integrated Report", STREAMS),
        src("Ohio Environmental Protection Agency, Division of Environmental Response and Revitalization, Urban Setting Designation areas", USD),
        src("U.S. Army Corps of Engineers, National Inventory of Dams", DAMS)],
        f"Read on {day}. Miles of river are measured inside each ZIP code area. No river, property or dam is named.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts)


# ---------- check: other code
def check():
    import shapely, shapely.ops, collections as C
    bad, f = m.plain_checks(OH, forbidden=("NAME", "OTHER_NAMES", "City", "OWNER"))
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    bad = m.only_our_phones(OH, bad, set())
    r = m.rings(OH)
    poly = {c: shapely.make_valid(shapely.MultiPolygon([(p[0], p[1:]) for p in ps if len(p[0]) > 3])) for c, ps in r.items()}
    codes, tree = list(poly), shapely.STRtree(list(poly.values()))

    def compare(key, again, room):
        have = f[key]["zips"]
        off = {c: (have.get(c, 0), round(again.get(c, 0), 2)) for c in {*have, *again} if abs(have.get(c, 0) - again.get(c, 0)) > room(max(have.get(c, 0), again.get(c, 0)))}
        print(f"{key}: {len(have)} ZIP code areas, {sum(have.values()):,} in all; counted again {sum(again.values()):,.0f}; {len(off)} differ {dict(list(off.items())[:6])}")
        if off:
            bad.append(f"{key}: {len(off)} areas differ: {dict(list(off.items())[:10])}")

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
    st = OH.raw_json("rivers.json")
    mile = lambda n: max(1.01, .02 * n)
    compare("rivers_germs", miles([x for x in st if str(x["pathogens"])[:2] == "Ca"]), mile)
    compare("rivers_pcbs", miles([x for x in st if str(x["polychlorinated_biphenyls_pcbs"])[:2] == "Ca"]), mile)

    # areas: the share of each one in each ZIP code area, cut in degrees
    def pieces(rows, key):
        units = C.defaultdict(list)
        for x in rows:
            if x["g"]:
                units[x[key]].append(shapely.make_valid(shapely.from_wkt(x["g"])))
        for u, gs in units.items():
            g = shapely.union_all(gs)
            acre = 4046.86 / (111320 ** 2 * math.cos(math.radians(g.centroid.y)))
            for k in tree.query(g, predicate="intersects"):
                yield u, codes[k], shapely.intersection(g, tree.geometries[k]).area, g.area, tree.geometries[k].area, acre
    got = C.defaultdict(set)
    for u, z, part, whole, zone, _ in pieces([x for x in OH.raw_json("basins.json") if x["pathogens"] == "Cause" and x["assessmentunitidentifier"][:4] != "OHLE"], "assessmentunitidentifier"):
        if max(part / whole, part / zone) >= .1:
            got[z].add(u)
    compare("basins_germs", {c: len(v) for c, v in got.items()}, lambda n: 1)
    got = C.defaultdict(set)
    for u, z, part, whole, _, acre in pieces([{**x, "row": i} for i, x in enumerate(OH.raw_json("usd.json")) if x["usd_status"] == "G" and x["usd_approved_date"]], "row"):
        if part >= 2 * acre or part >= .5 * whole:
            got[z].add(u)
    compare("groundwater_unused", {c: len(v) for c, v in got.items()}, lambda n: 1)

    sites = {g["key"]: g["sites"] for g in json.loads((OH.out / "local-sites.json").read_text())["groups"]}
    if set(sites) != {"dams_high", "dams_poor"} or any("name" in x for v in sites.values() for x in v):
        bad.append(f"local-sites.json: other groups than expected, or a name: {sorted(sites)}")
    at = lambda k: {(x["lat"], x["lon"]) for x in sites[k]}
    if not at("dams_poor") < at("dams_high"):
        bad.append("a dam rated poor isn't among the ones where a break could kill")
    wrong = [x for v in sites.values() for x in v for c in x.get("zips", []) if poly[c].distance(shapely.Point(x["lon"], x["lat"])) > .01]
    print(f"dams: {len(sites['dams_high'])}, {len(sites['dams_poor'])} of them rated poor or unsatisfactory, {len(wrong)} not where they say")
    if wrong:
        bad.append(f"dams: {wrong[:3]}")
    # places a person knows: downtown Cleveland and Dayton have big rivers, and the state's ground water map covers much of inner Cleveland. Put-in-Bay is an island with neither
    for z, key, yes in (("44113", "rivers_germs", True), ("45402", "rivers_pcbs", True), ("44115", "groundwater_unused", True), ("43456", "rivers_germs", False), ("43456", "groundwater_unused", False), ("43215", "basins_germs", True)):
        if (z in f[key]["zips"]) != yes:
            bad.append(f"{z} {'is missing from' if yes else 'should not be in'} {key}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


def app(dest):
    m.to_app(OH, dest)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": app}[sys.argv[1]](*sys.argv[2:])
