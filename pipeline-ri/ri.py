"""Rhode Island's own records. Run after the shared build has made site-data/RI/site/, and after ri_people.py write.

  .venv/bin/python -B -I pipeline-ri/ri.py fetch    # downloads into data/raw/RI-local/<date>/
  .venv/bin/python -B -I pipeline-ri/ri.py build    # writes site-data/RI/local/ (or into the folder in GT_OUT)
  .venv/bin/python -B -I pipeline-ri/ri.py check    # counts everything again another way
  .venv/bin/python -B -I pipeline-ri/ri.py app release/public/data    # puts the shared files and these into the app

What it makes:
- local-facts.json: the state health department's (RIDOH) three areas where home wells should get extra tests (arsenic, beryllium, PFAS), as the share of each ZIP code area; streams and lakes in trouble.
- local-sites.json: dams where a break could kill someone, and the ones of those rated poor or unsatisfactory.

Terms. The state's website policy says that its information "may be distributed or copied", with credit. The three layers are RIDOH's own, open on ArcGIS Online. No name, address or owner is asked for.
Not used: the environment department's map server (risegis.ri.gov), which nobody has cleared yet, and the lead pipe map.
"""
import collections, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import akaz_tools, ky_tools as m  # noqa: E402
akaz_tools.get.__defaults__ = (1,)          # one try: a server that refuses is not asked again

RI = m.State("RI", 32130)      # Rhode Island State Plane, meters
EPA = "https://gispub.epa.gov/arcgis/rest/services/OW/ATTAINS_Assessment/MapServer"
STREAMS, AREAS = EPA + "/1", EPA + "/2"
DAMS = "https://geospatial.sec.usace.army.mil/dls/rest/services/NID/National_Inventory_of_Dams_Public_Service/FeatureServer/0"
WELL = "https://services1.arcgis.com/dkWT1XL4nglP5MLP/arcgis/rest/services/Special_Testing_Areas_{}/FeatureServer/0"
AREA = {"arsenic": "Arsenic", "beryllium": "Beryllium", "pfas": "PFAS"}

# How many rows each had on December 30, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"streams.json": 194, "areas.json": 172, "dams.json": 95, "wells-arsenic.json": 1, "wells-beryllium.json": 1, "wells-pfas.json": 1}
CYCLE = 2024
IMPAIRED = "state='RI' AND isimpaired='Y'"
HIGH = "STATE='Rhode Island' AND HAZARD_POTENTIAL='High'"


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
    water = ["assessmentunitidentifier", "reportingcycle", "pathogens", "fishconsumption_use"]
    pt = lambda url, fields, where="1=1": lambda: m.rows_of(url, fields, where, page=1000, geometry=5)
    take = {
        "dams.json": pt(DAMS, ["FEDERAL_ID", "CONDITION_ASSESSMENT", "LAST_INSPECTION_DATE"], HIGH),
        **{f"wells-{k}.json": (lambda v=v: J(m.rows_of(WELL.format(v), ["OBJECTID"], coarse=0.0001))) for k, v in AREA.items()},
        "areas.json": lambda: J(m.rows_of(AREAS, water, IMPAIRED, page=50, coarse=0.0001)),
        "streams.json": lambda: J(lines(STREAMS, water, IMPAIRED, 500)),
    }
    m.fetch(RI, {n: (lambda n=n, f=f: sized(n, f())) for n, f in take.items()})


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


MILE = 1609.344
# pages for people, each opened on December 30, 2026
P_WATERS = "https://dem.ri.gov/environmental-protection-bureau/water-resources/research-monitoring/water-quality-resources/integrated-reports"
P_FISH = "https://health.ri.gov/mercury-poisoning/fish"
P_WELLS = "https://health.ri.gov/private-wells/testing-your-well-water"
P_DAMS = "https://nid.sec.usace.army.mil/"
BY, POR = "Worked out by Ground Truth from ", "Calculado por Ground Truth con "






# ---------- private wells, by town
def share_of(rows, key):
    """{(ZIP code area, key): (part of the ZIP area, part of the shape)} for areas laid over each other."""
    import geopandas as gpd
    g, z = m.frame(RI, rows, (key,)), m.zones(RI)[["zcta", "geometry"]]
    whole, land = g.geometry.area.groupby(g[key]).sum(), dict(zip(z.zcta, z.geometry.area))
    j = gpd.overlay(g[[key, "geometry"]], z, keep_geom_type=True)
    j["part"] = j.geometry.area
    return {(str(c), k): (v / land[c], v / whole[k]) for (c, k), v in j.groupby(["zcta", key]).part.sum().items()}


# ---------- the state's areas where home wells should get extra tests
HEALTH = {
    "arsenic": (("arsenic", "Arsenic can come from old orchards, factories and treated wood. The limit for public water is 10 parts per billion."), ("arsénico", "El arsénico puede venir de huertos viejos, fábricas y madera tratada. El límite para el agua pública es de 10 partes por mil millones.")),
    "beryllium": (("beryllium", "Beryllium comes from the rock. The limit for public water is 4 parts per billion."), ("berilio", "El berilio viene de la roca. El límite para el agua pública es de 4 partes por mil millones.")),
    "pfas": (("PFAS (forever chemicals)", "Rhode Island's limit for public water is 20 parts per trillion for six PFAS added together."), ("PFAS (químicos eternos)", "El límite de Rhode Island para el agua pública es de 20 partes por billón para seis PFAS sumados.")),
}


def wells():
    out = []
    for k, ((en, more), (es, mas)) in HEALTH.items():
        got = {c: max(1, round(100 * a)) for (c, _), (a, _) in share_of([{**r, "k": k} for r in RI.raw_json(f"wells-{k}.json")], "k").items() if a >= .005}
        print(f"wells, {k}: {len(got)} ZIP code areas, {sum(v >= 50 for v in got.values())} of them by half or more")
        out.append(m.fact(f"well_area_{k}", "well", P_WELLS, got,
            ({"one": f"Part of this ZIP code area is where the state says home wells should also be tested for {en}: about 1% of the land.", "many": f"Part of this ZIP code area is where the state says home wells should also be tested for {en}: about {{n}}% of the land."},
             f"{more} The map shows where to test. It doesn't say that your well has it. The state's page has a map to look up your address.", BY + "a map from the Rhode Island Department of Health (RIDOH), last changed April 3, 2025. Read on December 30, 2026."),
            ({"one": f"En parte de la zona de este código postal, el estado dice que los pozos de las casas también deben analizarse para {es}: cerca del 1% del terreno.", "many": f"En parte de la zona de este código postal, el estado dice que los pozos de las casas también deben analizarse para {es}: cerca del {{n}}% del terreno."},
             f"{mas} El mapa muestra dónde hacer la prueba. No dice que su pozo lo tenga. La página del estado tiene un mapa para buscar su dirección.", POR + "un mapa del Departamento de Salud de Rhode Island (RIDOH), cambiado por última vez el 3 de abril de 2025. Leído el 30 de diciembre de 2026.")))
    return out


# ---------- lakes and streams
def miles_in(rows):
    """{ZIP code area: miles of these lines in it}. A line that is there twice counts once."""
    import geopandas as gpd
    one = list({r["g"]: r for r in rows if r["g"]}.values())
    j = gpd.overlay(m.frame(RI, one, kind="LineString")[["id", "geometry"]], m.zones(RI)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.length / MILE
    return {str(c): float(v) for c, v in j.groupby("zcta").part.sum().items()}


def whole_miles(got):
    return {c: max(1, round(v)) for c, v in got.items() if v >= .25}          # under a quarter of a mile may be only the edge of an outline


def fish(r):
    return r["fishconsumption_use"] == "Not Supporting"


def waters():
    import geopandas as gpd
    st, ar = RI.raw_json("streams.json"), RI.raw_json("areas.json")
    known("waters, report", {str(r["reportingcycle"]) for r in st + ar}, {str(CYCLE)})
    known("waters, germs", {str(r["pathogens"]) for r in st + ar}, {"Cause", "Meeting Criteria", "Insufficient Information", "None"})
    known("waters, fish", {str(r["fishconsumption_use"]) for r in st + ar}, {"Not Supporting", "Fully Supporting", "Not Assessed", "Insufficient Information"})
    bad, germs, eat = miles_in(st), miles_in([r for r in st if r["pathogens"] == "Cause"]), miles_in([r for r in st if fish(r)])
    ar = list({(r["assessmentunitidentifier"], r["g"]): r for r in ar if r["g"]}.values())          # some lakes and bays are in the layer twice
    g = m.frame(RI, ar, ("assessmentunitidentifier",)).rename(columns={"assessmentunitidentifier": "unit"})
    whole = g.geometry.area.groupby(g.unit).sum()
    j = gpd.overlay(g[["unit", "geometry"]], m.zones(RI)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.area
    open_water = collections.defaultdict(set)
    for (u, c), part in j.groupby(["unit", "zcta"]).part.sum().items():
        if part >= 40469 or part >= .1 * whole[u]:          # at least 10 acres of it, or a tenth of a small one
            open_water[str(c)].add(u)
    print(f"streams in trouble: {sum(bad.values()):,.0f} miles in {len(bad)} ZIP code areas; for germs {sum(germs.values()):,.0f}; for the fish {sum(eat.values()):,.0f}; lakes in {len(open_water)}")
    src = (BY + f"the state's {CYCLE} report on its waters, on EPA's map.", POR + f"el informe de {CYCLE} de Rhode Island sobre sus aguas, en el mapa de la EPA.")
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
             "This doesn't say how much is safe to eat, and at some waters the state says to eat no fish. Most streams were never checked for this, so a place with no number here can still have advice. Read the state's fish advice before you eat your catch.", src[0]),
            ({"one": "Cerca de 1 milla de río o arroyo en la zona de este código postal no cumple la meta del estado para que el pescado sea seguro de comer.", "many": "Cerca de {n} millas de ríos y arroyos en la zona de este código postal no cumplen la meta del estado para que el pescado sea seguro de comer."},
             "Esto no dice cuánto es seguro comer, y en algunas aguas el estado dice que no se coma ningún pescado. La mayoría de los arroyos nunca se revisó para esto, así que un lugar sin número aquí también puede tener consejos. Lea los consejos del estado sobre el pescado antes de comer lo que pesque.", src[1])),
        m.fact("waters_impaired", "nearby", P_WATERS, {c: len(v) for c, v in open_water.items()},
            ({"one": "1 lake, pond or bay in this ZIP code area falls short of the state's goals.", "many": "{n} lakes, ponds or bays in this ZIP code area fall short of the state's goals."},
             "The reason can be germs, harmful chemicals in the fish, or too much algae. A harbor or a part of a bay can count as one. This isn't about your tap.", src[0]),
            ({"one": "1 lago, laguna o bahía en la zona de este código postal no cumple las metas del estado.", "many": "{n} lagos, lagunas o bahías en la zona de este código postal no cumplen las metas del estado."},
             "La razón puede ser gérmenes, químicos dañinos en los peces o demasiadas algas. Un puerto o parte de una bahía puede contar como uno. No se trata del agua de su llave.", src[1]))]


# ---------- dams
RATINGS = {"Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated", "Not Available", "None", ""}
WEAK = {"Poor", "Unsatisfactory"}


def placed(name, rows, miles=0.5):
    """Points for local-sites.json, each with the ZIP code area it is in."""
    ok = m.usable(RI)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(RI, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    return sorted(({"lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use), key=lambda x: (x["lat"], x["lon"]))


def dams():
    rows = RI.raw_json("dams.json")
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
    day = RI.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    a, b, d = m.parts(wells, waters, dams)
    facts = m.write(RI, [*a, *b], d, [*(src(f"Rhode Island Department of Health, special testing areas for home wells, {v}", WELL.format(v)) for v in AREA.values()),
        src(f"EPA ATTAINS, Rhode Island's {CYCLE} Integrated Report", STREAMS), src("U.S. Army Corps of Engineers, National Inventory of Dams", DAMS)],
        f"Read on {day}. Areas and miles of stream are measured inside each ZIP code area. No site or dam is named.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts)


# ---------- check: other code
def check():
    import shapely, collections as C
    bad, f = m.plain_checks(RI, forbidden=("NAME", "OTHER_NAMES", "ADDRESS", "SITE_INFO", "OWNER"))
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    bad = m.only_our_phones(RI, bad, set())
    r = m.rings(RI)
    poly = {c: shapely.make_valid(shapely.MultiPolygon([(p[0], p[1:]) for p in ps if len(p[0]) > 3])) for c, ps in r.items()}
    codes, tree = list(poly), shapely.STRtree(list(poly.values()))

    def compare(key, again, room):
        have = f[key]["zips"]
        off = {c: (have.get(c, 0), round(again.get(c, 0), 2)) for c in {*have, *again} if abs(have.get(c, 0) - again.get(c, 0)) > room(max(have.get(c, 0), again.get(c, 0)))}
        print(f"{key}: {len(have)} ZIP code areas, {sum(have.values()):,} in all; counted again {sum(again.values()):,.0f}; {len(off)} differ {dict(list(off.items())[:6])}")
        if off:
            bad.append(f"{key}: {len(off)} areas differ: {dict(list(off.items())[:10])}")

    # well areas: the share again, cut in degrees (at one latitude the squeeze is the same above and below the line)
    for k in AREA:
        g = shapely.union_all([shapely.make_valid(shapely.from_wkt(x["g"])) for x in RI.raw_json(f"wells-{k}.json")])
        share = {codes[i]: 100 * shapely.intersection(g, tree.geometries[i]).area / tree.geometries[i].area for i in tree.query(g, predicate="intersects")}
        compare(f"well_area_{k}", {c: v for c, v in share.items() if v >= .5}, lambda n: 1.1)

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
    st = RI.raw_json("streams.json")
    mile = lambda n: max(1.01, .02 * n)
    compare("streams_impaired", miles(st), mile)
    compare("streams_germs", miles([x for x in st if x["pathogens"] == "Cause"]), mile)
    compare("streams_fish", miles([x for x in st if x["fishconsumption_use"][:3] == "Not" and "Sup" in x["fishconsumption_use"]]), mile)
    # lakes: the share of each one in each area, cut in degrees
    units, big, got = C.defaultdict(list), {}, C.defaultdict(set)
    for x in RI.raw_json("areas.json"):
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

    sites = {g["key"]: g["sites"] for g in json.loads((RI.out / "local-sites.json").read_text())["groups"]}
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
    # places a person knows: the Woonasquatucket runs through Olneyville (02909), the Pawcatuck through Westerly; Block Island has no beryllium area
    for z, key, yes in (("02909", "streams_impaired", True), ("02891", "streams_impaired", True), ("02816", "well_area_beryllium", True), ("02807", "well_area_beryllium", False)):
        if (z in f.get(key, {"zips": {}})["zips"]) != yes:
            bad.append(f"{z} {'is missing from' if yes else 'should not be in'} {key}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


def app(dest):
    m.to_app(RI, dest)
    p = Path(dest) / "RI/facilities.json"  # EPA's file has a typing slip in one Superfund site's name; EPA's own page for it says Picillo Farm
    p.write_text(p.read_text(encoding="utf-8").replace('"PPICILLO PIG FARM', '"PICILLO PIG FARM'), encoding="utf-8")


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": app}[sys.argv[1]](*sys.argv[2:])
