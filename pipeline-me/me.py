"""Maine's own records. Run after the shared build has made site-data/ME/site/, and after me_people.py write.

  .venv/bin/python -B -I pipeline-me/me.py fetch    # downloads into data/raw/ME-local/<date>/
  .venv/bin/python -B -I pipeline-me/me.py build    # writes site-data/ME/local/ (or into the folder in GT_OUT)
  .venv/bin/python -B -I pipeline-me/me.py check    # counts everything again another way
  .venv/bin/python -B -I pipeline-me/me.py app release-maine/public/data    # puts the shared files and these into the app

What it makes:
- local-facts.json: streams and lakes that miss the state's goals (EPA's copy of the state's 2024 report, which the state's page still calls a draft).
- local-sites.json: dams where a break could kill someone, and the ones of those rated poor or unsatisfactory (Army Corps of Engineers);
  and the places on the state's remediation list that aren't closed (1,047 places in 1,318 of the 4,038 rows; one place can be in several programs), from the state's own map layer. No site is named.

The first two are federal open data. The state's map layer says "No restrictions" as its licence (its item page on ArcGIS, read December 30, 2026) and asks for
the credit "Maine Department of Environmental Protection". maine.gov itself says "All rights reserved" and grants nothing in writing.
Not here: oil spills and fuel tank cleanups, well tests by town, lead pipes. www.maine.gov refuses scripts (403), so its pages are read by hand in a browser.
"""
import collections, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import akaz_tools, ky_tools as m  # noqa: E402
akaz_tools.get.__defaults__ = (1,)          # one try: a server that refuses is not asked again

ME = m.State("ME", 32619)      # UTM zone 19 North, meters. It covers all of Maine
EPA = "https://gispub.epa.gov/arcgis/rest/services/OW/ATTAINS_Assessment/MapServer"
STREAMS, AREAS = EPA + "/1", EPA + "/2"
DAMS = "https://geospatial.sec.usace.army.mil/dls/rest/services/NID/National_Inventory_of_Dams_Public_Service/FeatureServer/0"

# How many rows each had on December 30, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"streams.json": 143, "areas.json": 114, "dams.json": 79, "sites.json": 4038}
CYCLE = 2024
IMPAIRED = "state='ME' AND isimpaired='Y'"
HIGH = "STATE='Maine' AND HAZARD_POTENTIAL='High'"
REMO = "https://gis.maine.gov/mapservices/rest/services/dep/Remediation_Sites/MapServer/0"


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
    water = ["assessmentunitidentifier", "reportingcycle", "pathogens", "polychlorinated_biphenyls_pcbs", "fish_consumption_advisory", "mercury"]
    pt = lambda url, fields, where="1=1": lambda: m.rows_of(url, fields, where, page=1000, geometry=5)
    take = {
        "dams.json": pt(DAMS, ["FEDERAL_ID", "CONDITION_ASSESSMENT", "LAST_INSPECTION_DATE"], HIGH),
        "areas.json": lambda: J(m.rows_of(AREAS, water, IMPAIRED, page=50, coarse=0.0001)),
        "streams.json": lambda: J(lines(STREAMS, water, IMPAIRED, 500)),
    }
    take["sites.json"] = pt(REMO, ["SITENUMBER", "PROGRAM", "STATUS", "SUBSTATUS", "COUNTY"])
    m.fetch(ME, {n: (lambda n=n, f=f: sized(n, f())) for n, f in take.items()})


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


MILE = 1609.344
# pages for people, each opened on December 30, 2026
P_WATERS = "https://www.maine.gov/dep/water/monitoring/305b/index.html"
P_DAMS = "https://nid.sec.usace.army.mil/"
BY, POR = "Worked out by Ground Truth from ", "Calculado por Ground Truth con "

# ---------- lakes and streams
def miles_in(rows):
    """{ZIP code area: miles of these lines in it}. A line that is there twice counts once."""
    import geopandas as gpd
    one = list({r["g"]: r for r in rows if r["g"]}.values())
    j = gpd.overlay(m.frame(ME, one, kind="LineString")[["id", "geometry"]], m.zones(ME)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.length / MILE
    return {str(c): float(v) for c, v in j.groupby("zcta").part.sum().items()}


def whole_miles(got):
    return {c: max(1, round(v)) for c, v in got.items() if v >= .25}          # under a quarter of a mile may be only the edge of an outline


def waters():
    import geopandas as gpd
    st, ar = ME.raw_json("streams.json"), ME.raw_json("areas.json")
    known("waters, report", {str(r["reportingcycle"]) for r in st + ar}, {str(CYCLE)})
    known("waters, germs", {str(r["pathogens"]) for r in st + ar}, {"Cause", "Meeting Criteria", "Insufficient Information", "None"})
    bad, germs = miles_in(st), miles_in([r for r in st if r["pathogens"] == "Cause"])
    ar = list({(r["assessmentunitidentifier"], r["g"]): r for r in ar if r["g"]}.values())          # some lakes and sounds are in the layer twice
    g = m.frame(ME, ar, ("assessmentunitidentifier",)).rename(columns={"assessmentunitidentifier": "unit"})
    whole = g.geometry.area.groupby(g.unit).sum()
    j = gpd.overlay(g[["unit", "geometry"]], m.zones(ME)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.area
    open_water = collections.defaultdict(set)
    for (u, c), part in j.groupby(["unit", "zcta"]).part.sum().items():
        if part >= 40469 or part >= .1 * whole[u]:          # at least 10 acres of it, or a tenth of a small one
            open_water[str(c)].add(u)
    print(f"streams in trouble: {sum(bad.values()):,.0f} miles in {len(bad)} ZIP code areas; for germs {sum(germs.values()):,.0f}; lakes and coast waters in {len(open_water)}")
    src = (BY + f"the state's draft {CYCLE} report on its waters, on EPA's map. Read on December 30, 2026.", POR + f"el borrador del informe de {CYCLE} de Maine sobre sus aguas, en el mapa de la EPA. Leído el 30 de diciembre de 2026.")
    return [
        m.fact("streams_impaired", "nearby", P_WATERS, whole_miles(bad),
            ({"one": "About 1 mile of river or stream in this ZIP code area falls short of the state's goals.", "many": "About {n} miles of river and stream in this ZIP code area fall short of the state's goals."},
             "Each stretch misses for at least one use, like swimming, fish life, eating the fish or as a source of drinking water before treatment. This isn't about your tap. The state checks some streams and not others.", src[0]),
            ({"one": "Cerca de 1 milla de río o arroyo en la zona de este código postal no cumple las metas del estado.", "many": "Cerca de {n} millas de ríos y arroyos en la zona de este código postal no cumplen las metas del estado."},
             "Cada tramo falla en al menos un uso, como nadar, la vida de los peces, comer el pescado o servir de fuente de agua potable antes del tratamiento. No se trata del agua de su llave. El estado revisa algunos arroyos y otros no.", src[1])),
        m.fact("streams_germs", "nearby", P_WATERS, whole_miles(germs),
            ({"one": "The state found too many germs in about 1 mile of river or stream in this ZIP code area.", "many": "The state found too many germs in about {n} miles of river and stream in this ZIP code area."},
             "These germs point to waste from people or animals. Keep river and stream water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it.", src[0]),
            ({"one": "El estado encontró demasiados gérmenes en cerca de 1 milla de río o arroyo en la zona de este código postal.", "many": "El estado encontró demasiados gérmenes en cerca de {n} millas de ríos y arroyos en la zona de este código postal."},
             "Estos gérmenes son señal de desechos de personas o animales. No deje que el agua de ríos y arroyos le entre a la boca ni a heridas, sobre todo después de la lluvia, y lávese las manos después de tocarla.", src[1])),
        m.fact("waters_impaired", "nearby", P_WATERS, {c: len(v) for c, v in open_water.items()},
            ({"one": "1 lake or piece of coast water in this ZIP code area falls short of the state's goals.", "many": "{n} lakes or pieces of coast water in this ZIP code area fall short of the state's goals."},
             "The state's list doesn't cover every lake, sound or beach. This isn't about your tap.", src[0]),
            ({"one": "1 lago o parte del agua de la costa en la zona de este código postal no cumple las metas del estado.", "many": "{n} lagos o partes del agua de la costa en la zona de este código postal no cumplen las metas del estado."},
             "La lista del estado no cubre todos los lagos, bahías ni playas. No se trata del agua de su llave.", src[1]))]


# ---------- dams
RATINGS = {"Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated", "Not Available", "None", ""}
WEAK = {"Poor", "Unsatisfactory"}


def placed(name, rows, miles=0.5):
    """Points for local-sites.json, each with the ZIP code area it is in."""
    ok = m.usable(ME)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(ME, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    return sorted(({"lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use), key=lambda x: (x["lat"], x["lon"]))


def dams():
    rows = ME.raw_json("dams.json")
    known("dams, rating", {str(r["CONDITION_ASSESSMENT"] or "").strip() for r in rows}, RATINGS)
    rows = list({(r["FEDERAL_ID"], r["lat"], r["lon"]): r for r in rows}.values())
    weak = [r for r in rows if str(r["CONDITION_ASSESSMENT"] or "").strip() in WEAK]
    act = "Ask your town or county emergency manager if your home is in a dam's flood path, and sign up for alerts. If you're told to leave, go to high ground right away."
    haz = "Pregunte a la oficina de emergencias de su pueblo o condado si su casa está en el camino del agua, e inscríbase para recibir alertas. Si le dicen que salga, vaya de inmediato a un lugar alto."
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


# ---------- the state's remediation sites
P_SITES = "https://www.maine.gov/dep/maps-data/data.html"
OPEN = {"INVESTIGATION STAGE", "REMEDIATION STAGE"}
DONE = {"REMEDY IN PLACE: CLOSED", "COMPLAINT INVESTIGATED", "TRANSFERRED TO OTHER DIVISION"}
SITE_PHONE = "207-287-7688"


def site_rows():
    """The state's open cleanup places: under investigation or being cleaned up, in the state's own words for the status."""
    rows = ME.raw_json("sites.json")
    known("state sites, status", {str(r["STATUS"]).strip().upper() for r in rows}, OPEN | DONE)
    if len({r["SITENUMBER"] for r in rows}) != len(rows):
        print("state sites: some numbers are there twice:", len(rows) - len({r["SITENUMBER"] for r in rows}))
    use = [r for r in rows if str(r["STATUS"]).strip().upper() in OPEN]
    return list({(r["SITENUMBER"], r["lat"], r["lon"]): r for r in use}.values())


def state_sites():
    return [{"key": "state_sites", "section": "nearby", "miles": 3, "url": P_SITES,
        "en": {"title": "Places on the state's cleanup list that aren't closed, within {mi} miles:", "title_zip": "Places on the state's cleanup list that aren't closed, in this ZIP code area or within {mi} miles of its middle:", "item": "{miles} miles away",
               "note": "The state's words for these are \"investigation stage\" or \"remediation stage\": someone is still checking for pollution there or cleaning it up, or it waits its turn. A few turn out clean. Being near one doesn't mean that it reaches your home. We leave out the ones that the state calls closed, though some of those still have rules on what can be done there. Oil spills and leaking fuel tanks aren't on this list. On a well near one? Ask the state what is known there: 207-287-7688, on weekdays.",
               "source": "Maine Department of Environmental Protection, remediation sites. Read on December 30, 2026. Ground Truth picked the ones that aren't closed and worked out the distances. A place can be on EPA's list too."},
        "es": {"title": "Lugares de la lista de limpieza del estado que no están cerrados, a {mi} millas o menos:", "title_zip": "Lugares de la lista de limpieza del estado que no están cerrados, en la zona de este código postal o a {mi} millas o menos de su centro:", "item": "a {miles} millas",
               "note": "El estado los llama \"investigation stage\" (en investigación) o \"remediation stage\" (en limpieza): todavía se busca contaminación ahí o se limpia, o el lugar espera su turno. Algunos resultan limpios. Estar cerca de uno no quiere decir que llegue a su casa. No mostramos los que el estado llama cerrados, aunque algunos de esos todavía tienen reglas sobre lo que se puede hacer ahí. Los derrames de petróleo y los tanques de combustible con fugas no están en esta lista. ¿Tiene un pozo cerca de uno? Pregunte al estado qué se sabe ahí: 207-287-7688, entre semana.",
               "source": "Departamento de Protección Ambiental de Maine, remediation sites. Leído el 30 de diciembre de 2026. Ground Truth escogió los que no están cerrados y calculó las distancias. Un lugar puede estar también en la lista de la EPA."},
        "sites": placed("the state's open cleanup sites", site_rows())}]


def build():
    day = ME.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    b, d = m.parts(waters, lambda: state_sites() + dams())
    facts = m.write(ME, b, d, [src(f"EPA ATTAINS, Maine's {CYCLE} Integrated Report", STREAMS), src("U.S. Army Corps of Engineers, National Inventory of Dams", DAMS), src("Maine Department of Environmental Protection, remediation sites", REMO)],
        f"Read on {day}. Miles of stream are measured inside each ZIP code area. A point in no ZIP code area counts for the closest one within half a mile. No dam and no polluted place is named.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts)


# ---------- check: other code
def check():
    import shapely, collections as C
    bad, f = m.plain_checks(ME, forbidden=("NAME", "OTHER_NAMES", "OWNER"))
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    bad = m.only_our_phones(ME, bad, {SITE_PHONE})
    r = m.rings(ME)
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
    st = ME.raw_json("streams.json")
    mile = lambda n: max(1.01, .02 * n)
    compare("streams_impaired", miles(st), mile)
    compare("streams_germs", miles([x for x in st if x["pathogens"] == "Cause"]), mile)
    # lakes: the share of each one in each area, cut in degrees
    units, big, got = C.defaultdict(list), {}, C.defaultdict(set)
    for x in ME.raw_json("areas.json"):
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

    sites = {g["key"]: g["sites"] for g in json.loads((ME.out / "local-sites.json").read_text())["groups"]}
    if set(sites) != {"state_sites", "dams_high", "dams_poor"} or any("name" in x for v in sites.values() for x in v):
        bad.append(f"local-sites.json: other groups than expected, or a name: {sorted(sites)}")
    # the state's sites, by county: each one's county in the state's table must hold the point (within 2 miles, since the state says its spots are general)
    from shapely.geometry import shape
    names = {c["properties"]["name"].upper(): shape(c["geometry"]) for c in json.loads((ME.out.parent / "site" / "counties.json").read_text())["features"]}
    rows = [r for r in ME.raw_json("sites.json") if r["STATUS"].strip().upper().split()[0] in ("INVESTIGATION", "REMEDIATION")]
    ok = [r for r in rows if r["lat"] and r["lon"] and 42.9 < float(r["lat"]) < 47.6 and -71.2 < float(r["lon"]) < -66.8]
    one = {(r["SITENUMBER"], r["lat"], r["lon"]) for r in ok}          # a place in two programs has two rows
    if len(sites["state_sites"]) != len(one):
        bad.append(f"state_sites: {len(sites['state_sites'])} places, {len(one)} when counted again")
    county = lambda r: str(r["COUNTY"] or "").strip().upper()
    if lost := {county(x) for x in rows} - set(names):
        print("state sites: counties we don't know:", sorted(lost))
    far = [(x["SITENUMBER"], x["COUNTY"]) for x in ok if county(x) in names and names[county(x)].distance(shapely.Point(float(x["lon"]), float(x["lat"]))) > .03]
    print("state sites more than about 2 miles outside the county in the state's table:", far)
    if len(far) > 5:
        bad.append(f"state_sites: {len(far)} points far from their county")
    print("state sites:", len(rows), "open;", dict(C.Counter(x["STATUS"] for x in rows)))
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
    # places a person knows: Sabattus Pond (Sabattus and Greene) and China Lake bloom green in most summers and have long been on the state's list
    for z, key, yes in (("04280", "waters_impaired", True), ("04236", "waters_impaired", True), ("04358", "waters_impaired", True)):
        if (z in f.get(key, {"zips": {}})["zips"]) != yes:
            bad.append(f"{z} {'is missing from' if yes else 'should not be in'} {key}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


def app(dest):
    m.to_app(ME, dest)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": app}[sys.argv[1]](*sys.argv[2:])
