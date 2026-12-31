"""Idaho's own records. Run after the shared build has made site-data/ID/site/, and after id_people.py write.

  .venv/bin/python -I pipeline-id/idaho.py fetch    # downloads into data/raw/ID-local/<date>/
  .venv/bin/python -I pipeline-id/idaho.py build    # writes site-data/ID/local/ (or into the folder in GT_OUT)
  .venv/bin/python -I pipeline-id/idaho.py check    # counts everything again another way
  .venv/bin/python -I pipeline-id/idaho.py app release/public/data    # puts the shared files and these into the app

What it makes:
- local-facts.json, one number for a ZIP code area: miles of streams in trouble (all, for germs, for mercury, for other metals) and lakes in trouble.
- local-sites.json: dams where a break could kill someone, and the ones of those rated poor or unsatisfactory.

It needs ky_tools.py and akaz_tools.py beside it (Kentucky's, unchanged), and geopandas, which is in the server's .venv.

Only federal records. The state's own files (private well samples, ZIP code counts of wells, nitrate areas, fish list) wait for a yes from the Idaho Department of Environmental Quality:
none of its pages we read says how its data may be used again. Don't add them before that. One column of its ZIP code well counts, the one whose name ends in _vi, also doesn't match its own samples.

Privacy: every field asked for is named here, and none holds a person's or a company's name, street or phone. The Army Corps' dam list has names of dams and kinds of owners: never ask for
outFields=*. No dam or stream gets a name in the report.
"""
import collections, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ky_tools as m  # noqa: E402

ID = m.State("ID", 32611)      # UTM zone 11 North, meters. The far east of Idaho lies in zone 12: lengths there are off by less than 1 part in 500
EPA = "https://gispub.epa.gov/arcgis/rest/services/OW/ATTAINS_Assessment/MapServer"
STREAMS, AREAS = EPA + "/1", EPA + "/2"
DAMS = "https://geospatial.sec.usace.army.mil/dls/rest/services/NID/National_Inventory_of_Dams_Public_Service/FeatureServer/0"

# How many rows each had on December 29, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"streams.json": 2209, "areas.json": 63, "dams.json": 106}
CYCLE = 2024
IMPAIRED = "state='ID' AND isimpaired='Y'"
HIGH = "STATE='Idaho' AND HAZARD_POTENTIAL='High'"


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


def fetch():
    J = m.as_wkt
    water = ["assessmentunitidentifier", "reportingcycle", "pathogens", "mercury", "metals_other_than_mercury"]
    pt = lambda url, fields, where="1=1": lambda: m.rows_of(url, fields, where, page=1000, geometry=5)
    take = {
        "dams.json": pt(DAMS, ["FEDERAL_ID", "CONDITION_ASSESSMENT", "LAST_INSPECTION_DATE"], HIGH),
        "areas.json": lambda: J(m.rows_of(AREAS, water, IMPAIRED, page=50, coarse=0.0001)),
        "streams.json": lambda: J(lines(STREAMS, water, IMPAIRED, 500)),
    }
    m.fetch(ID, {n: (lambda n=n, f=f: sized(n, f())) for n, f in take.items()})


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


MILE = 1609.344
# pages for people, each opened on December 29, 2026
P_WATERS = "https://www.deq.idaho.gov/water-quality/surface-water/monitoring-and-assessment/"
P_DAMS = "https://nid.sec.usace.army.mil/"
BY, POR = "Worked out by Ground Truth from ", "Calculado por Ground Truth con "


# ---------- lakes and streams
def miles_in(rows):
    """{ZIP code area: miles of these lines in it}. A line that is there twice counts once."""
    import geopandas as gpd
    one = list({r["g"]: r for r in rows if r["g"]}.values())
    j = gpd.overlay(m.frame(ID, one, kind="LineString")[["id", "geometry"]], m.zones(ID)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.length / MILE
    return {str(c): float(v) for c, v in j.groupby("zcta").part.sum().items()}


def whole_miles(got):
    return {c: max(1, round(v)) for c, v in got.items() if v >= .25}          # under a quarter of a mile may be only the edge of an outline


WORDS = {"Cause", "Meeting Criteria", "None"}


def waters():
    import geopandas as gpd
    st, ar = ID.raw_json("streams.json"), ID.raw_json("areas.json")
    known("waters, report", {str(r["reportingcycle"]) for r in st + ar}, {str(CYCLE)})
    for k in ("pathogens", "mercury", "metals_other_than_mercury"):
        known(f"waters, {k}", {str(r[k]) for r in st + ar}, WORDS)
    bad, germs, mercury, metals = miles_in(st), *(miles_in([r for r in st if r[k] == "Cause"]) for k in ("pathogens", "mercury", "metals_other_than_mercury"))
    g = m.frame(ID, ar, ("assessmentunitidentifier",)).rename(columns={"assessmentunitidentifier": "unit"})
    whole = g.geometry.area.groupby(g.unit).sum()
    j = gpd.overlay(g[["unit", "geometry"]], m.zones(ID)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.area
    open_water = collections.defaultdict(set)
    for (u, c), part in j.groupby(["unit", "zcta"]).part.sum().items():
        if part >= 40469 or part >= .1 * whole[u]:          # at least 10 acres of it, or a tenth of a small one
            open_water[str(c)].add(u)
    print(f"streams in trouble: {sum(bad.values()):,.0f} miles in {len(bad)} ZIP code areas; for germs {sum(germs.values()):,.0f}; for mercury {sum(mercury.values()):,.0f}; for other metals {sum(metals.values()):,.0f}; lakes in {len(open_water)}")
    src = (BY + f"Idaho's {CYCLE} report on its waters, on EPA's map.", POR + f"el informe de {CYCLE} de Idaho sobre sus aguas, en el mapa de la EPA.")
    return [
        m.fact("streams_impaired", "nearby", P_WATERS, whole_miles(bad),
            ({"one": "About 1 mile of river or stream in this ZIP code area falls short of the state's goals.", "many": "About {n} miles of river and stream in this ZIP code area fall short of the state's goals."},
             "Each stretch fails for at least one use, like swimming or fish life. This isn't about your tap. The most common reasons in Idaho are water that is too warm for fish, and too much mud and silt.", src[0]),
            ({"one": "Cerca de 1 milla de río o arroyo en la zona de este código postal no cumple las metas del estado.", "many": "Cerca de {n} millas de ríos y arroyos en la zona de este código postal no cumplen las metas del estado."},
             "Cada tramo falla en al menos un uso, como nadar o la vida de los peces. No se trata del agua de su llave. Las razones más comunes en Idaho son agua demasiado tibia para los peces, y demasiado lodo.", src[1])),
        m.fact("streams_germs", "nearby", P_WATERS, whole_miles(germs),
            ({"one": "The state found too many germs in about 1 mile of river or stream in this ZIP code area.", "many": "The state found too many germs in about {n} miles of river and stream in this ZIP code area."},
             "These germs point to waste from people or animals. Keep river and creek water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it.", src[0]),
            ({"one": "El estado encontró demasiados gérmenes en cerca de 1 milla de río o arroyo en la zona de este código postal.", "many": "El estado encontró demasiados gérmenes en cerca de {n} millas de ríos y arroyos en la zona de este código postal."},
             "Estos gérmenes son señal de desechos de personas o animales. No deje que el agua de ríos y arroyos le entre a la boca ni a heridas, sobre todo después de la lluvia, y lávese las manos después de tocarla.", src[1])),
        m.fact("streams_mercury", "nearby", P_WATERS, whole_miles(mercury),
            ({"one": "The state found too much mercury (Hg) in about 1 mile of river or stream in this ZIP code area.", "many": "The state found too much mercury (Hg) in about {n} miles of river and stream in this ZIP code area."},
             "Mercury builds up in fish. This count doesn't say how much fish is safe to eat, so look up your spot on the state's fish list before you eat your catch.", src[0]),
            ({"one": "El estado encontró demasiado mercurio (Hg) en cerca de 1 milla de río o arroyo en la zona de este código postal.", "many": "El estado encontró demasiado mercurio (Hg) en cerca de {n} millas de ríos y arroyos en la zona de este código postal."},
             "El mercurio se acumula en los peces. Esta cuenta no dice cuánto pescado es seguro comer, así que busque su lugar en la lista del estado antes de comer lo que pesque.", src[1])),
        m.fact("streams_metals", "nearby", P_WATERS, whole_miles(metals),
            ({"one": "The state found too much metal other than mercury (Hg) in about 1 mile of river or stream in this ZIP code area.", "many": "The state found too much metal other than mercury (Hg) in about {n} miles of river and stream in this ZIP code area."},
             "EPA's map doesn't say which metal, or where it comes from. Metals settle in mud and on beaches. Wash hands and toys after you play by the water, and don't let small children put mud or sand in their mouths.", src[0]),
            ({"one": "El estado encontró demasiado de un metal que no es mercurio (Hg) en cerca de 1 milla de río o arroyo en la zona de este código postal.", "many": "El estado encontró demasiado de un metal que no es mercurio (Hg) en cerca de {n} millas de ríos y arroyos en la zona de este código postal."},
             "El mapa de la EPA no dice qué metal es, ni de dónde viene. Los metales se quedan en el lodo y en las playas. Lave las manos y los juguetes después de jugar junto al agua, y no deje que los niños pequeños se metan lodo o arena a la boca.", src[1])),
        m.fact("waters_impaired", "nearby", P_WATERS, {c: len(v) for c, v in open_water.items()},
            ({"one": "1 lake or reservoir in this ZIP code area falls short of the state's goals.", "many": "{n} lakes or reservoirs in this ZIP code area fall short of the state's goals."},
             "The reason can be mercury (Hg), too much plant food that feeds algae, or low oxygen. A part of a big lake can count as one. This isn't about your tap.", src[0]),
            ({"one": "1 lago o embalse en la zona de este código postal no cumple las metas del estado.", "many": "{n} lagos o embalses en la zona de este código postal no cumplen las metas del estado."},
             "La razón puede ser mercurio (Hg), demasiados nutrientes que alimentan las algas, o poco oxígeno. Una parte de un lago grande puede contar como uno. No se trata del agua de su llave.", src[1]))]


# ---------- dams
RATINGS = {"Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated", "Not Available", "None", ""}
WEAK = {"Poor", "Unsatisfactory"}


def placed(name, rows, miles=0.5):
    """Points for local-sites.json, each with the ZIP code area it is in."""
    ok = m.usable(ID)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(ID, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    return sorted(({"lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use), key=lambda x: (x["lat"], x["lon"]))


def dams():
    rows = ID.raw_json("dams.json")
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
    day = ID.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    a, d = m.parts(waters, dams)
    facts = m.write(ID, a, d, [src(f"EPA ATTAINS, Idaho's {CYCLE} Integrated Report", STREAMS),
        src("U.S. Army Corps of Engineers, National Inventory of Dams", DAMS)],
        f"Read on {day}. Miles of stream are measured inside each ZIP code area. No stream or dam is named.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts)


# ---------- check: other code
def check():
    import shapely, shapely.ops, collections as C
    bad, f = m.plain_checks(ID, forbidden=("NAME", "OTHER_NAMES", "City", "OWNER"))
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    bad = m.only_our_phones(ID, bad, set())
    r = m.rings(ID)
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
    st = ID.raw_json("streams.json")
    mile = lambda n: max(1.01, .02 * n)
    compare("streams_impaired", miles(st), mile)
    compare("streams_germs", miles([x for x in st if str(x["pathogens"]) == "Cause"]), mile)
    compare("streams_mercury", miles([x for x in st if str(x["mercury"])[:2] == "Ca"]), mile)
    compare("streams_metals", miles([x for x in st if str(x["metals_other_than_mercury"])[:2] == "Ca"]), mile)
    # lakes: the share of each one in each area, cut in degrees
    units, big, got = C.defaultdict(list), {}, C.defaultdict(set)
    for x in ID.raw_json("areas.json"):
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

    sites = {g["key"]: g["sites"] for g in json.loads((ID.out / "local-sites.json").read_text())["groups"]}
    if set(sites) != {"dams_high", "dams_poor"} or any("name" in x for v in sites.values() for x in v):
        bad.append(f"local-sites.json: other groups than expected, or a name: {sorted(sites)}")
    at = lambda k: {(x["lat"], x["lon"]) for x in sites[k]}
    if not at("dams_poor") < at("dams_high"):
        bad.append("a dam rated poor isn't among the ones where a break could kill")
    wrong = [x for v in sites.values() for x in v for c in x.get("zips", []) if poly[c].distance(shapely.Point(x["lon"], x["lat"])) > .01]
    print(f"dams: {len(sites['dams_high'])}, {len(sites['dams_poor'])} of them rated poor or unsatisfactory, {len(wrong)} not where they say")
    if wrong:
        bad.append(f"dams: {wrong[:3]}")
    for part, whole in ((k, "streams_impaired") for k in ("streams_germs", "streams_mercury", "streams_metals")):
        if over := {c for c, v in f[part]["zips"].items() if v > f[whole]["zips"].get(c, 0)}:
            bad.append(f"more in {part} than in {whole}: {sorted(over)[:5]}")
    # places a person knows: Kellogg and Coeur d'Alene have old mine metals in the river, Coeur d'Alene Lake has mercury, and the Boise River at Caldwell has germs
    for z, key, yes in (("83837", "streams_metals", True), ("83814", "streams_metals", True), ("83814", "streams_mercury", True), ("83605", "streams_germs", True), ("83703", "streams_metals", False)):
        if (z in f[key]["zips"]) != yes:
            bad.append(f"{z} {'is missing from' if yes else 'should not be in'} {key}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


def app(dest):
    m.to_app(ID, dest)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": app}[sys.argv[1]](*sys.argv[2:])
