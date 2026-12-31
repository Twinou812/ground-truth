"""Illinois' own records. Run after the shared build has made site-data/IL/site/, and after il_people.py write.

  .venv/bin/python -I pipeline-il/illinois.py fetch    # downloads into data/raw/IL-local/<date>/
  .venv/bin/python -I pipeline-il/illinois.py build    # writes site-data/IL/local/ (or into the folder in GT_OUT)
  .venv/bin/python -I pipeline-il/illinois.py check    # counts everything again another way
  .venv/bin/python -I pipeline-il/illinois.py app release/public/data    # puts the shared files and these into the app

What it makes:
- local-facts.json, one number for a ZIP code area: miles of rivers and streams with too many germs or with fish that hold PCBs, Lake Michigan beaches with too many germs, areas where a town limits the use
  of ground water, and coal ash ponds.
- local-sites.json: dams where a break could kill someone. The federal list shows no rating for nearly all of them (250 of 253), so the app doesn't say how strong they are.

It needs ky_tools.py and akaz_tools.py beside it (Kentucky's, unchanged), and geopandas, which is in the server's .venv.

Federal records, and two layers of the Illinois Environmental Protection Agency's public map server: Groundwater Ordinance and CfpAshPonds. The agency's disclaimer gives its records "as is" and says
nothing against using them again. The layers themselves have no text about reuse: that is on the list of calls. The credit is in the line itself.

Privacy: every field asked for is named here, and none holds a person's or a company's name, street or phone. The Army Corps' dam list has names of dams and kinds of owners: never ask for
outFields=*. The ash pond layer has names of companies and what they were billed: never ask for those either. No dam, stream, beach or pond gets a name in the report.
"""
import collections, json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ky_tools as m  # noqa: E402

IL = m.State("IL", 32616)      # UTM zone 16 North, meters. The far west lies in zone 15: lengths there are off by less than 1 part in 1,000
EPA = "https://gispub.epa.gov/arcgis/rest/services/OW/ATTAINS_Assessment/MapServer"
STREAMS = EPA + "/1"
STATE = "https://geoservices.epa.illinois.gov/arcgis/rest/services"
ORDINANCE, ASH = STATE + "/Boundaries/GroundwaterOrdinance/MapServer/0", STATE + "/Water/CfpAshPonds/MapServer/0"
DAMS = "https://geospatial.sec.usace.army.mil/dls/rest/services/NID/National_Inventory_of_Dams_Public_Service/FeatureServer/0"

# How many rows each had on December 30, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"rivers.json": 1011, "ordinance.json": 859, "ash.json": 76, "dams.json": 253}
CYCLE = 2024
IMPAIRED = "state='IL' AND isimpaired='Y'"
HIGH = "STATE='Illinois' AND HAZARD_POTENTIAL='High'"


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
    water = ["assessmentunitidentifier", "reportingcycle", "pathogens", "polychlorinated_biphenyls_pcbs"]
    take = {
        "dams.json": lambda: m.rows_of(DAMS, ["FEDERAL_ID", "CONDITION_ASSESSMENT", "LAST_INSPECTION_DATE"], HIGH, page=1000, geometry=5),
        "rivers.json": lambda: J(lines(STREAMS, water, IMPAIRED, 50)),
        "ordinance.json": lambda: J(m.rows_of(ORDINANCE, ["OrdinanceDate"], "1=1", page=50, coarse=0.00002)),
        "ash.json": lambda: J(m.rows_of(ASH, ["PondID"], "1=1", page=50, coarse=0.00002)),
    }
    m.fetch(IL, {n: (lambda n=n, f=f: sized(n, f())) for n, f in take.items()})


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


MILE = 1609.344
# pages for people, each opened on December 30, 2026
P_WATERS = "https://epa.illinois.gov/topics/water-quality/watershed-management/tmdls/303d-list.html"
P_ORD = "https://epa.illinois.gov/topics/cleanup-programs/bol-database/groundwater-ordinance-status.html"
P_ASH = "https://epa.illinois.gov/topics/waste-management/waste-disposal/ccr-surface-impoundments.html"
P_DAMS = "https://nid.sec.usace.army.mil/"
BY, POR = "Worked out by Ground Truth from ", "Calculado por Ground Truth con "


# ---------- lakes and streams
def miles_in(rows):
    """{ZIP code area: miles of these lines in it}. A line that is there twice counts once."""
    import geopandas as gpd
    one = list({r["g"]: r for r in rows if r["g"]}.values())
    j = gpd.overlay(m.frame(IL, one, kind="LineString")[["id", "geometry"]], m.zones(IL)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.length / MILE
    return {str(c): float(v) for c, v in j.groupby("zcta").part.sum().items()}


def whole_miles(got):
    return {c: max(1, round(v)) for c, v in got.items() if v >= .25}          # under a quarter of a mile may be only the edge of an outline


WORDS = {"Cause", "Meeting Criteria", "None", "Insufficient Information"}


def beaches(rows):
    """{ZIP code area: how many of these beaches touch it, or lie within 100 meters of it}. The map draws a beach as a short line along the shore."""
    import geopandas as gpd
    g = m.frame(IL, rows, ("assessmentunitidentifier",), kind="LineString").rename(columns={"assessmentunitidentifier": "unit"})
    z = m.zones(IL)[["zcta", "geometry"]].copy()
    z["geometry"] = z.geometry.buffer(100)
    out = collections.defaultdict(set)
    for u, c in gpd.sjoin(g[["unit", "geometry"]], z, predicate="intersects")[["unit", "zcta"]].itertuples(index=False):
        out[str(c)].add(u)
    return {c: len(v) for c, v in out.items()}


LAKE = "IL_Q"          # the state's numbers for Lake Michigan's shore start this way


def waters():
    st = IL.raw_json("rivers.json")
    known("waters, report", {str(r["reportingcycle"]) for r in st}, {str(CYCLE)})
    for k in ("pathogens", "polychlorinated_biphenyls_pcbs"):
        known(f"waters, {k}", {str(r[k]) for r in st}, WORDS)
    shore = [r for r in st if r["assessmentunitidentifier"].startswith(LAKE) and r["pathogens"] == "Cause"]
    st = [r for r in st if not r["assessmentunitidentifier"].startswith(LAKE)]
    germs, pcbs = (miles_in([r for r in st if r[k] == "Cause"]) for k in ("pathogens", "polychlorinated_biphenyls_pcbs"))
    sand = beaches(shore)
    print(f"rivers: too many germs in {sum(germs.values()):,.0f} miles, {len(germs)} ZIP code areas; PCBs in fish {sum(pcbs.values()):,.0f} miles, {len(pcbs)}; {len(shore)} beaches with germs, {len(sand)} areas")
    src = (BY + f"Illinois' {CYCLE} report on its waters, on EPA's map.", POR + f"el informe de {CYCLE} de Illinois sobre sus aguas, en el mapa de la EPA.")
    return [
        m.fact("beaches_germs", "nearby", P_WATERS, sand,
            ({"one": "The state lists 1 Lake Michigan beach in or beside this ZIP code area for too many germs.", "many": "The state lists {n} Lake Michigan beaches in or beside this ZIP code area for too many germs."},
             "The list is from 2024, so it doesn't say how the water is today. Look for the beach's flag or sign before you swim, stay out for a day or two after heavy rain, and don't swallow the water. This isn't about your tap.", src[0]),
            ({"one": "El estado tiene en su lista 1 playa del lago Michigan, en la zona de este código postal o junto a ella, por demasiados gérmenes.", "many": "El estado tiene en su lista {n} playas del lago Michigan, en la zona de este código postal o junto a ella, por demasiados gérmenes."},
             "La lista es de 2024, así que no dice cómo está el agua hoy. Busque la bandera o el letrero de la playa antes de nadar, no entre por uno o dos días después de lluvias fuertes, y no trague el agua. No se trata del agua de su llave.", src[1])),
        m.fact("rivers_germs", "nearby", P_WATERS, whole_miles(germs),
            ({"one": "The state found too many germs in about 1 mile of river or stream in this ZIP code area.", "many": "The state found too many germs in about {n} miles of river or stream in this ZIP code area."},
             "These germs point to waste from people or animals. Keep river water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it. The state hasn't tested every stream.", src[0]),
            ({"one": "El estado encontró demasiados gérmenes en cerca de 1 milla de río o arroyo en la zona de este código postal.", "many": "El estado encontró demasiados gérmenes en cerca de {n} millas de río o arroyo en la zona de este código postal."},
             "Estos gérmenes son señal de desechos de personas o animales. No deje que el agua del río le entre a la boca ni a heridas, sobre todo después de la lluvia, y lávese las manos después de tocarla. El estado no ha analizado todos los arroyos.", src[1])),
        m.fact("rivers_pcbs", "nearby", P_WATERS, whole_miles(pcbs),
            ({"one": "The state found too much of the old chemicals called PCBs in about 1 mile of river or stream in this ZIP code area.", "many": "The state found too much of the old chemicals called PCBs in about {n} miles of river or stream in this ZIP code area."},
             "PCBs build up in fish. This count doesn't say how much fish is safe to eat, so look up your spot on the state's fish list before you eat your catch.", src[0]),
            ({"one": "El estado encontró demasiado de las sustancias químicas viejas llamadas PCB en cerca de 1 milla de río o arroyo en la zona de este código postal.", "many": "El estado encontró demasiado de las sustancias químicas viejas llamadas PCB en cerca de {n} millas de río o arroyo en la zona de este código postal."},
             "Los PCB se acumulan en los peces. Esta cuenta no dice cuánto pescado es seguro comer, así que busque su lugar en la lista del estado antes de comer lo que pesque.", src[1]))]


# ---------- places where a town limits the use of ground water, and coal ash ponds
def touched(rows):
    """{ZIP code area: how many of these areas have at least 2 acres in it, or half of themselves}. The same outline twice counts once."""
    import geopandas as gpd
    g = m.frame(IL, [{**r, "row": i} for i, r in enumerate({r["g"]: r for r in rows if r["g"]}.values())], ("row",))
    whole = g.geometry.area.groupby(g.row).sum()
    j = gpd.overlay(g[["row", "geometry"]], m.zones(IL)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.area
    out = collections.defaultdict(set)
    for (u, c), part in j.groupby(["row", "zcta"]).part.sum().items():
        if part >= 2 * 4046.86 or part >= .5 * whole[u]:
            out[str(c)].add(u)
    return {c: len(v) for c, v in out.items()}


def ground():
    rows, ash = IL.raw_json("ordinance.json"), IL.raw_json("ash.json")
    z, a = touched(rows), touched(ash)
    print(f"towns' limits on ground water: {len(rows)}, in {len(z)} ZIP code areas; coal ash ponds: {len(ash)}, in {len(a)}")
    return [m.fact("groundwater_limits", "nearby", P_ORD, z,
        ({"one": "The state's map shows 1 area in this ZIP code area where a local rule limits the use of ground water.", "many": "The state's map shows {n} areas in this ZIP code area where a local rule limits the use of ground water."},
         "Towns pass these rules, often where old spills or industry left chemicals in the ground, so that no one drinks from a well there. It isn't about your tap. If you have a well in town, or want one, ask your town and your local health department first, and don't drink from it until it's tested.",
         BY + "the Illinois Environmental Protection Agency's map of groundwater ordinances."),
        ({"one": "El mapa del estado muestra 1 lugar en la zona de este código postal donde una regla local limita el uso del agua subterránea.", "many": "El mapa del estado muestra {n} lugares en la zona de este código postal donde una regla local limita el uso del agua subterránea."},
         "Los pueblos aprueban estas reglas, muchas veces donde derrames o industrias viejas dejaron sustancias químicas en la tierra, para que nadie beba de un pozo ahí. No se trata del agua de su llave. Si tiene un pozo en el pueblo, o quiere uno, pregunte primero a su municipio y a su departamento de salud local, y no beba de él hasta que lo analicen.",
         POR + "el mapa de reglas locales sobre agua subterránea de la Agencia de Protección Ambiental de Illinois.")),
        m.fact("ash_ponds", "nearby", P_ASH, a,
        ({"one": "The state's map shows 1 coal ash pond in this ZIP code area.", "many": "The state's map shows {n} coal ash ponds in this ZIP code area."},
         "These ponds hold what's left after a power plant burns coal. The state says metals can leak from them into ground water. The map doesn't say that any one of them leaks. If you have a well near one, ask your local health department what to test for. The state's page lists each plant's permits and public notices.",
         BY + "the Illinois Environmental Protection Agency's map of coal ash ponds."),
        ({"one": "El mapa del estado muestra 1 estanque de ceniza de carbón en la zona de este código postal.", "many": "El mapa del estado muestra {n} estanques de ceniza de carbón en la zona de este código postal."},
         "Estos estanques guardan lo que queda cuando una planta eléctrica quema carbón. El estado dice que de ellos pueden pasar metales al agua subterránea. El mapa no dice que alguno en especial tenga fugas. Si tiene un pozo cerca de uno, pregunte a su departamento de salud local qué analizar. La página del estado tiene los permisos y avisos públicos de cada planta.",
         POR + "el mapa de estanques de ceniza de carbón de la Agencia de Protección Ambiental de Illinois."))]


# ---------- dams
RATINGS = {"Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated", "Not Available", "None", ""}


def placed(name, rows, miles=0.5):
    """Points for local-sites.json, each with the ZIP code area it is in."""
    ok = m.usable(IL)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(IL, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    return sorted(({"lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use), key=lambda x: (x["lat"], x["lon"]))


def dams():
    rows = IL.raw_json("dams.json")
    known("dams, rating", {str(r["CONDITION_ASSESSMENT"] or "").strip() for r in rows}, RATINGS)
    rows = list({(r["FEDERAL_ID"], r["lat"], r["lon"]): r for r in rows}.values())
    if (rated := sum(str(r["CONDITION_ASSESSMENT"] or "").strip() not in {"Not Available", "Not Rated", "None", ""} for r in rows)) > 25:
        sys.exit(f"dams: {rated} have a rating now, and only 3 did on December 30, 2026. The note says that nearly none has one")
    act = "Ask your county emergency manager if your home is in a dam's flood path, and sign up for alerts. If you're told to leave, go to high ground right away."
    haz = "Pregunte a la oficina de emergencias de su condado si su casa está en el camino del agua, e inscríbase para recibir alertas. Si le dicen que salga, vaya de inmediato a un lugar alto."
    group = lambda key, sec, mi, url, en, es, note, nota, src, fuente, rows: {"key": key, "section": sec, "miles": mi, "url": url,
        "en": {"title": f"{en}, within {{mi}} miles:", "title_zip": f"{en}, in this ZIP code area or within {{mi}} miles of its middle:", "item": "{miles} miles away", "note": note, "source": src},
        "es": {"title": f"{es}, a {{mi}} millas o menos:", "title_zip": f"{es}, en la zona de este código postal o a {{mi}} millas o menos de su centro:", "item": "a {miles} millas", "note": nota, "source": fuente},
        "sites": placed(key, rows)}
    dam = ("U.S. Army Corps of Engineers, National Inventory of Dams.", "Cuerpo de Ingenieros del Ejército de EE. UU., Inventario Nacional de Presas.")
    return [group("dams_high", "safe", 5, P_DAMS, "Dams where a break could kill someone", "Presas donde una rotura podría matar a alguien",
                  "That's about what lies below the dam. It doesn't mean that the dam is weak, and being close doesn't mean you're below it. For nearly every dam in Illinois, the federal list doesn't show how it was rated. " + act + " We leave out names, because some dams carry a family's name.",
                  "Eso depende de lo que hay río abajo de la presa. No quiere decir que la presa sea débil, y estar cerca no quiere decir que usted viva río abajo. De casi todas las presas de Illinois, la lista federal no muestra qué calificación tienen. " + haz + " No ponemos nombres, porque algunas presas llevan el apellido de una familia.", *dam, rows)]


def build():
    day = IL.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    a, b, d = m.parts(waters, ground, dams)
    facts = m.write(IL, [*a, *b], d, [src(f"EPA ATTAINS, Illinois' {CYCLE} Integrated Report", STREAMS),
        src("Illinois Environmental Protection Agency, Groundwater Ordinance areas", ORDINANCE), src("Illinois Environmental Protection Agency, coal ash ponds", ASH),
        src("U.S. Army Corps of Engineers, National Inventory of Dams", DAMS)],
        f"Read on {day}. Miles of river are measured inside each ZIP code area. No river, beach, pond or dam is named.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts)


# ---------- check: other code
def check():
    import shapely, shapely.ops, collections as C
    bad, f = m.plain_checks(IL, forbidden=("NAME", "OTHER_NAMES", "City", "OWNER"))
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    bad = m.only_our_phones(IL, bad, set())
    r = m.rings(IL)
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
    full = IL.raw_json("rivers.json")
    st = [x for x in full if x["assessmentunitidentifier"][:4] != "IL_Q"]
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
    for key, file in (("groundwater_limits", "ordinance.json"), ("ash_ponds", "ash.json")):
        got, seen = C.defaultdict(set), {x["g"]: x for x in IL.raw_json(file)}
        for u, z, part, whole, _, acre in pieces([{**x, "row": i} for i, x in enumerate(seen.values())], "row"):
            if part >= 2 * acre or part >= .5 * whole:
                got[z].add(u)
        compare(key, {c: len(v) for c, v in got.items()}, lambda n: max(1, .1 * n))
    got = C.defaultdict(set)
    for x in full:
        if x["assessmentunitidentifier"][:4] == "IL_Q" and x["pathogens"] == "Cause" and x["g"]:
            for k in tree.query(shapely.from_wkt(x["g"]).buffer(.0011), predicate="intersects"):
                got[codes[k]].add(x["assessmentunitidentifier"])
    compare("beaches_germs", {c: len(v) for c, v in got.items()}, lambda n: 1)

    sites = {g["key"]: g["sites"] for g in json.loads((IL.out / "local-sites.json").read_text())["groups"]}
    if set(sites) != {"dams_high"} or any("name" in x for v in sites.values() for x in v):
        bad.append(f"local-sites.json: other groups than expected, or a name: {sorted(sites)}")
    wrong = [x for v in sites.values() for x in v for c in x.get("zips", []) if poly[c].distance(shapely.Point(x["lon"], x["lat"])) > .01]
    print(f"dams: {len(sites['dams_high'])}, {len(wrong)} not where they say")
    if wrong:
        bad.append(f"dams: {wrong[:3]}")
    # places a person knows: Joliet has the Des Plaines River and ash ponds, Evanston's beaches are on the state's list, and Quincy, on the Mississippi, has neither beaches nor ash ponds
    for z, key, yes in (("60436", "rivers_pcbs", True), ("60201", "beaches_germs", True), ("60436", "ash_ponds", True), ("62301", "beaches_germs", False), ("62301", "ash_ponds", False), ("62703", "ash_ponds", False)):
        if (z in f[key]["zips"]) != yes:
            bad.append(f"{z} {'is missing from' if yes else 'should not be in'} {key}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


def app(dest):
    m.to_app(IL, dest)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": app}[sys.argv[1]](*sys.argv[2:])
