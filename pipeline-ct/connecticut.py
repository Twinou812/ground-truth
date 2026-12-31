"""Connecticut's own records. Run after the shared build has made site-data/CT/site/.

  .venv/bin/python -I pipeline-ct/connecticut.py fetch    # downloads into data/raw/CT-local/<date>/
  .venv/bin/python -I pipeline-ct/connecticut.py build    # writes site-data/CT/local/ (or into the folder in GT_OUT)
  .venv/bin/python -I pipeline-ct/connecticut.py check    # counts everything again another way
  .venv/bin/python -I pipeline-ct/connecticut.py app release/public/data    # puts the shared files and these into the app

What it makes:
- local-facts.json, one number for a ZIP code area: miles of streams in trouble (all, for germs, and for eating the fish), lakes and bays in trouble, sites with a tank leak case still open,
  and sites with a "significant environmental hazard" notice still open.
- local-sites.json: dams where a break could kill someone, and the ones of those rated poor or unsatisfactory.

It needs ky_tools.py and akaz_tools.py beside it (Kentucky's, unchanged), and geopandas, which is in the server's .venv.

The state's map of water service areas (maps.dph.ct.gov) waits for a yes from the Department of Public Health. Don't add it before that.
The site list on data.ct.gov is marked Public Domain. Its property transfer, PCB inspection and voluntary rows are paperwork on a sale or a visit, not proof of pollution: they aren't counted.

Privacy: every field asked for is named here, and none holds a person's or a company's name, street or phone. The site list has case_name and case_address, and the dam list has names and kinds of
owners: never ask for them. No site or dam gets a name in the report. A server that refuses is asked once, not again.
"""
import collections, json, sys, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import akaz_tools, ky_tools as m  # noqa: E402
akaz_tools.get.__defaults__ = (1,)          # one try: a server that refuses is not asked again

CT = m.State("CT", 32618)      # UTM zone 18 North, meters. All of Connecticut lies in it
EPA = "https://gispub.epa.gov/arcgis/rest/services/OW/ATTAINS_Assessment/MapServer"
STREAMS, AREAS = EPA + "/1", EPA + "/2"
SITES = "https://data.ct.gov/resource/xcxg-6jqp.json"
DAMS = "https://geospatial.sec.usace.army.mil/dls/rest/services/NID/National_Inventory_of_Dams_Public_Service/FeatureServer/0"

# How many rows each had on December 29, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"streams.json": 740, "areas.json": 434, "sites.json": 21298, "dams.json": 282}
CYCLE = 2024
IMPAIRED = "state='CT' AND isimpaired='Y'"
HIGH = "STATE='Connecticut' AND HAZARD_POTENTIAL='High'"


def sized(name, rows):
    n = SEEN[name]
    if not .8 * n <= len(rows) <= 1.2 * n + 3:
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


def site_list():
    """Tank leak and hazard cases on the state's list, a page at a time. Only the site's number, the kind of case, where it stands and the spot."""
    where, rows = "case_program in('LUST','Significant Environmental Hazard (SEH)')", []
    ask = lambda **q: json.loads(akaz_tools.get(SITES + "?" + urllib.parse.urlencode({"$where": where, **q})))
    want = int(ask(**{"$select": "count(*) as n"})[0]["n"])
    while len(rows) < want:
        got = ask(**{"$select": "site_id_site_id,case_program,case_status,cleanup_stage,site_id_latitude,site_id_longitude", "$order": ":id", "$limit": 10000, "$offset": len(rows)})
        if not got:
            break
        rows += got
    if len(rows) != want:
        sys.exit(f"{SITES}: the server counts {want} rows, sent {len(rows)}")
    return [{"site": r["site_id_site_id"], "program": "tank" if r["case_program"] == "LUST" else "hazard", "status": r.get("case_status", ""), "stage": r.get("cleanup_stage", ""),
             "lat": r.get("site_id_latitude"), "lon": r.get("site_id_longitude")} for r in rows]


def fetch():
    J = m.as_wkt
    water = ["assessmentunitidentifier", "reportingcycle", "pathogens", "fishconsumption_use"]
    pt = lambda url, fields, where="1=1": lambda: m.rows_of(url, fields, where, page=1000, geometry=5)
    take = {
        "sites.json": site_list,
        "dams.json": pt(DAMS, ["FEDERAL_ID", "CONDITION_ASSESSMENT", "LAST_INSPECTION_DATE"], HIGH),
        "areas.json": lambda: J(m.rows_of(AREAS, water, IMPAIRED, page=50, coarse=0.0001)),
        "streams.json": lambda: J(lines(STREAMS, water, IMPAIRED, 500)),
    }
    m.fetch(CT, {n: (lambda n=n, f=f: sized(n, f())) for n, f in take.items()})


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


MILE = 1609.344
# pages for people, each opened on December 29, 2026
P_WATERS = "https://portal.ct.gov/deep/water/water-quality/water-quality-305b-report-to-congress"
P_FISH = "https://portal.ct.gov/fish"
P_SITES = "https://portal.ct.gov/deep/remediation--site-clean-up/list-of-contaminated-or-potentially-contaminated-sites-in-connecticut"
P_HAZARD = "https://portal.ct.gov/deep/remediation--site-clean-up/significant-environmental-hazard-program/significant-environmental-hazards"
P_DAMS = "https://nid.sec.usace.army.mil/"
BY, POR = "Worked out by Ground Truth from ", "Calculado por Ground Truth con "


# ---------- lakes and streams
def miles_in(rows):
    """{ZIP code area: miles of these lines in it}. A line that is there twice counts once."""
    import geopandas as gpd
    one = list({r["g"]: r for r in rows if r["g"]}.values())
    j = gpd.overlay(m.frame(CT, one, kind="LineString")[["id", "geometry"]], m.zones(CT)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.length / MILE
    return {str(c): float(v) for c, v in j.groupby("zcta").part.sum().items()}


def whole_miles(got):
    return {c: max(1, round(v)) for c, v in got.items() if v >= .25}          # under a quarter of a mile may be only the edge of an outline


def fish(r):
    return r["fishconsumption_use"] == "Not Supporting"


def waters():
    import geopandas as gpd
    st, ar = CT.raw_json("streams.json"), CT.raw_json("areas.json")
    known("waters, report", {str(r["reportingcycle"]) for r in st + ar}, {str(CYCLE)})
    known("waters, germs", {str(r["pathogens"]) for r in st + ar}, {"Cause", "Meeting Criteria", "Insufficient Information", "None"})
    known("waters, fish", {str(r["fishconsumption_use"]) for r in st + ar}, {"Not Supporting", "Fully Supporting", "Not Assessed", "Insufficient Information"})
    bad, germs, eat = miles_in(st), miles_in([r for r in st if r["pathogens"] == "Cause"]), miles_in([r for r in st if fish(r)])
    ar = list({(r["assessmentunitidentifier"], r["g"]): r for r in ar if r["g"]}.values())          # some lakes and bays are in the layer twice
    g = m.frame(CT, ar, ("assessmentunitidentifier",)).rename(columns={"assessmentunitidentifier": "unit"})
    whole = g.geometry.area.groupby(g.unit).sum()
    j = gpd.overlay(g[["unit", "geometry"]], m.zones(CT)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.area
    open_water = collections.defaultdict(set)
    for (u, c), part in j.groupby(["unit", "zcta"]).part.sum().items():
        if part >= 40469 or part >= .1 * whole[u]:          # at least 10 acres of it, or a tenth of a small one
            open_water[str(c)].add(u)
    print(f"streams in trouble: {sum(bad.values()):,.0f} miles in {len(bad)} ZIP code areas; for germs {sum(germs.values()):,.0f}; for the fish {sum(eat.values()):,.0f}; lakes in {len(open_water)}")
    src = (BY + f"Connecticut's {CYCLE} report on its waters, on EPA's map.", POR + f"el informe de {CYCLE} de Connecticut sobre sus aguas, en el mapa de la EPA.")
    return [
        m.fact("streams_impaired", "nearby", P_WATERS, whole_miles(bad),
            ({"one": "About 1 mile of river or stream in this ZIP code area falls short of the state's goals.", "many": "About {n} miles of river and stream in this ZIP code area fall short of the state's goals."},
             "Each stretch fails for at least one use, like swimming, fish life or eating the fish. This isn't about your tap. The most common reason in Connecticut is germs.", src[0]),
            ({"one": "Cerca de 1 milla de río o arroyo en la zona de este código postal no cumple las metas del estado.", "many": "Cerca de {n} millas de ríos y arroyos en la zona de este código postal no cumplen las metas del estado."},
             "Cada tramo falla en al menos un uso, como nadar, la vida de los peces o comer el pescado. No se trata del agua de su llave. La razón más común en Connecticut son los gérmenes.", src[1])),
        m.fact("streams_germs", "nearby", P_WATERS, whole_miles(germs),
            ({"one": "The state found too many germs in about 1 mile of river or stream in this ZIP code area.", "many": "The state found too many germs in about {n} miles of river and stream in this ZIP code area."},
             "These germs point to waste from people or animals. Keep river and creek water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it.", src[0]),
            ({"one": "El estado encontró demasiados gérmenes en cerca de 1 milla de río o arroyo en la zona de este código postal.", "many": "El estado encontró demasiados gérmenes en cerca de {n} millas de ríos y arroyos en la zona de este código postal."},
             "Estos gérmenes son señal de desechos de personas o animales. No deje que el agua de ríos y arroyos le entre a la boca ni a heridas, sobre todo después de la lluvia, y lávese las manos después de tocarla.", src[1])),
        m.fact("streams_fish", "nearby", P_FISH, whole_miles(eat),
            ({"one": "About 1 mile of river or stream in this ZIP code area fails the state's goal for fish that are safe to eat.", "many": "About {n} miles of river and stream in this ZIP code area fail the state's goal for fish that are safe to eat."},
             "This counts stretches with their own fish warning. It doesn't say how much is safe to eat, and at some waters the state says to eat no fish. A mercury (Hg) limit covers most freshwater fish in the whole state, so a place with no number here still has advice. Look up your spot in the state's fish guide before you eat your catch.", src[0]),
            ({"one": "Cerca de 1 milla de río o arroyo en la zona de este código postal no cumple la meta del estado para que el pescado sea seguro de comer.", "many": "Cerca de {n} millas de ríos y arroyos en la zona de este código postal no cumplen la meta del estado para que el pescado sea seguro de comer."},
             "Aquí se cuentan los tramos con su propia advertencia sobre el pescado. No dice cuánto es seguro comer, y en algunas aguas el estado dice que no se coma ningún pescado. Un límite por mercurio (Hg) cubre casi todo el pescado de agua dulce del estado, así que un lugar sin número aquí también tiene consejos. Busque su lugar en la guía del estado sobre el pescado antes de comer lo que pesque.", src[1])),
        m.fact("waters_impaired", "nearby", P_WATERS, {c: len(v) for c, v in open_water.items()},
            ({"one": "1 lake, pond or bay in this ZIP code area falls short of the state's goals.", "many": "{n} lakes, ponds or bays in this ZIP code area fall short of the state's goals."},
             "The reason can be germs, harmful chemicals in the fish, or too much algae. A harbor or a stretch of Long Island Sound can count as one. This isn't about your tap.", src[0]),
            ({"one": "1 lago, laguna o bahía en la zona de este código postal no cumple las metas del estado.", "many": "{n} lagos, lagunas o bahías en la zona de este código postal no cumplen las metas del estado."},
             "La razón puede ser gérmenes, químicos dañinos en los peces o demasiadas algas. Un puerto o un tramo del estrecho de Long Island puede contar como uno. No se trata del agua de su llave.", src[1]))]


# ---------- points: how many in each ZIP code area
def per_zip(what, rows, key):
    """{ZIP code area: how many}, each number once. A point in no area counts for the closest one within half a mile."""
    ok, one = m.usable(CT), {}
    for r in rows:
        one.setdefault(r[key], r)
    use = [(k, float(r["lat"]), float(r["lon"])) for k, r in one.items() if ok(r["lat"], r["lon"])]
    z = {c: len(v) for c, v in m.by_zip(CT, use).items()}
    print(f"{what}: {len(rows):,} rows, {len(one):,} different, {len(one) - len(use)} with no usable place, {sum(z.values()):,} in {len(z)} ZIP code areas, most in {sorted(z.items(), key=lambda x: -x[1])[:5]}")
    return z


def still_open(program):
    """Sites with a case of this kind the state hasn't closed. A site with two open cases is one site."""
    return [r for r in CT.raw_json("sites.json") if r["program"] == program and r["status"] == "Open" and not r["stage"].startswith("Cleanup Complete")]


def sites():
    rows = CT.raw_json("sites.json")
    known("sites, status", {r["status"] for r in rows}, STATUS)
    known("sites, stage", {r["stage"] for r in rows}, STAGES)
    src = (BY + "the state's list of contaminated or potentially contaminated sites.", POR + "la lista del estado de sitios contaminados o que podrían estarlo.")
    return [
        m.fact("tank_leaks_open", "nearby", P_SITES, per_zip("open tank leaks", still_open("tank"), "site"),
            ({"one": "The state has a tank leak case still open at 1 place in this ZIP code area.", "many": "The state has tank leak cases still open at {n} places in this ZIP code area."},
             "These are often gas or heating oil tanks. At most of the open ones in Connecticut the dirt is cleaned up and the state is still watching the water underground. Being on the list doesn't mean your water is affected. If you have a private well near an old gas station, ask your local health department which tests to run.", src[0]),
            ({"one": "El estado tiene un caso de fuga de tanque todavía abierto en 1 lugar en la zona de este código postal.", "many": "El estado tiene casos de fuga de tanque todavía abiertos en {n} lugares en la zona de este código postal."},
             "Muchas veces son tanques de gasolina o de aceite de calefacción. En la mayoría de los abiertos en Connecticut la tierra ya se limpió y el estado sigue vigilando el agua subterránea. Estar en la lista no quiere decir que su agua esté afectada. Si tiene un pozo privado cerca de una gasolinera vieja, pregunte a su departamento de salud local qué pruebas hacer.", src[1])),
        m.fact("hazard_notices_open", "nearby", P_HAZARD, per_zip("open hazard notices", still_open("hazard"), "site"),
            ({"one": "1 place in this ZIP code area has a \"significant environmental hazard\" notice the state still lists as open.", "many": "{n} places in this ZIP code area have a \"significant environmental hazard\" notice the state still lists as open."},
             "State law asks for this notice when pollution is found in or near a drinking water well, near the top of the soil, in groundwater close to a building, or flowing to a river, above set levels. Open doesn't always mean that people are exposed now. The state's page explains each kind and links to the list.", src[0]),
            ({"one": "1 lugar en la zona de este código postal tiene un aviso de \"peligro ambiental significativo\" que el estado todavía tiene como abierto.", "many": "{n} lugares en la zona de este código postal tienen un aviso de \"peligro ambiental significativo\" que el estado todavía tiene como abierto."},
             "La ley del estado pide este aviso cuando se encuentra contaminación en un pozo de agua potable o cerca de uno, casi en la superficie del suelo, en agua subterránea cerca de un edificio o corriendo hacia un río, por encima de ciertos niveles. Abierto no siempre quiere decir que haya personas expuestas ahora. La página del estado explica cada tipo y lleva a la lista.", src[1]))]


# "Escalated" (3 hazard rows) isn't explained on the state's pages, so those rows aren't counted as open
STATUS = {"Open", "Resolved", "Resolved with LTS", "Escalated"}
STAGES = {"", "Investigation Started", "Investigation Completed", "Cleanup Started", "Soil Cleanup Complete - GWM Ongoing", "Cleanup Complete - No LTS", "Cleanup Complete - LTS"}


# ---------- dams
RATINGS = {"Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated", "Not Available", "None", ""}
WEAK = {"Poor", "Unsatisfactory"}


def placed(name, rows, miles=0.5):
    """Points for local-sites.json, each with the ZIP code area it is in."""
    ok = m.usable(CT)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(CT, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    return sorted(({"lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use), key=lambda x: (x["lat"], x["lon"]))


def dams():
    rows = CT.raw_json("dams.json")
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
    day = CT.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    a, b, d = m.parts(waters, sites, dams)
    facts = m.write(CT, [*a, *b], d, [src(f"EPA ATTAINS, Connecticut's {CYCLE} Integrated Report", STREAMS), src("Connecticut Department of Energy and Environmental Protection, List of Contaminated or Potentially Contaminated Sites", SITES),
        src("U.S. Army Corps of Engineers, National Inventory of Dams", DAMS)],
        f"Read on {day}. Miles of stream are measured inside each ZIP code area. A point in no area is counted for the closest one within half a mile. No site or dam is named.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts)


# ---------- check: other code
def check():
    import shapely, shapely.ops, collections as C
    bad, f = m.plain_checks(CT, forbidden=("NAME", "OTHER_NAMES", "case_name", "case_address", "OWNER"))
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    bad = m.only_our_phones(CT, bad, set())
    r = m.rings(CT)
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
    rows = CT.raw_json("sites.json")
    for key, kind in (("tank_leaks_open", "tank"), ("hazard_notices_open", "hazard")):
        compare(key, spots([r for r in rows if r["program"] == kind and r["status"][:4] == "Open" and "Cleanup Complete - " not in r["stage"].replace("Soil Cleanup", "Soil")], "site"), near)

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
    st = CT.raw_json("streams.json")
    mile = lambda n: max(1.01, .02 * n)
    compare("streams_impaired", miles(st), mile)
    compare("streams_germs", miles([x for x in st if x["pathogens"] == "Cause"]), mile)
    compare("streams_fish", miles([x for x in st if x["fishconsumption_use"][:3] == "Not" and "Sup" in x["fishconsumption_use"]]), mile)
    # lakes: the share of each one in each area, cut in degrees
    units, big, got = C.defaultdict(list), {}, C.defaultdict(set)
    for x in CT.raw_json("areas.json"):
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

    sites = {g["key"]: g["sites"] for g in json.loads((CT.out / "local-sites.json").read_text())["groups"]}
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
    # places a person knows: Manchester's Union Pond and Hockanum River, and Willimantic's rivers, have fish no one should eat; the Naugatuck runs through Waterbury
    for z, key, yes in (("06042", "streams_fish", True), ("06226", "streams_fish", True), ("06702", "streams_impaired", True), ("06511", "tank_leaks_open", True)):
        if (z in f[key]["zips"]) != yes:
            bad.append(f"{z} {'is missing from' if yes else 'should not be in'} {key}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


def app(dest):
    m.to_app(CT, dest)
    p = Path(dest) / "CT/lands.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    if not d["rows"]:  # check-data asks an empty file to say why
        d["meta"]["none"] = "In the Census Bureau's file, no reservation or tribal trust land covers 1% or more of a ZIP code area in Connecticut. Smaller pieces are left out."
        p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": app}[sys.argv[1]](*sys.argv[2:])
