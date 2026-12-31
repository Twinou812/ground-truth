"""Georgia's own records. Run after the shared build has made site-data/GA/site/, and after ga_people.py write.

  .venv/bin/python -B -I pipeline-ga/ga.py fetch    # downloads into data/raw/GA-local/<date>/
  .venv/bin/python -B -I pipeline-ga/ga.py build    # writes site-data/GA/local/ (or into the folder in GT_OUT)
  .venv/bin/python -B -I pipeline-ga/ga.py check    # counts everything again another way
  .venv/bin/python -B -I pipeline-ga/ga.py app release/public/data    # puts the shared files and these into the app

What it makes:
- local-facts.json: streams and lakes that miss the state's goals (EPA's copy of the state's 2026 list).
- local-sites.json: dams where a break could kill someone, and the ones of those rated poor or unsatisfactory (Army Corps of Engineers);
  and the polluted places on the state's Hazardous Site Inventory (440, revised July 2026), from the coordinates in the state's own table. No site is named.
  The table is not fetched here: save it by hand from HSI_FILE as data/raw/GA-local/<date>/hsi.xlsx.

The first two are federal open data. Georgia's own sites give no reuse terms: nothing forbids it and nothing grants it, and the state was not asked yet.
The state says its map shows a general location only and gives no warranty; the page says so.
Not here: fuel tank cleanups, state PFAS results and the lead pipe dashboard (a vendor's site, terms not read).
"""
import collections, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import akaz_tools, ky_tools as m  # noqa: E402
akaz_tools.get.__defaults__ = (1,)          # one try: a server that refuses is not asked again

GA = m.State("GA", 32617)      # UTM zone 17 North, meters. In the far west it is 0.2 percent off, which nobody would see here
EPA = "https://gispub.epa.gov/arcgis/rest/services/OW/ATTAINS_Assessment/MapServer"
STREAMS, AREAS = EPA + "/1", EPA + "/2"
DAMS = "https://geospatial.sec.usace.army.mil/dls/rest/services/NID/National_Inventory_of_Dams_Public_Service/FeatureServer/0"

# How many rows each had on December 30, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"streams.json": 3067, "areas.json": 88, "dams.json": 555}
CYCLE = 2026
IMPAIRED = "state='GA' AND isimpaired='Y'"
HIGH = "STATE='Georgia' AND HAZARD_POTENTIAL='High'"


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
    m.fetch(GA, {n: (lambda n=n, f=f: sized(n, f())) for n, f in take.items()})


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


MILE = 1609.344
# pages for people, each opened on December 30, 2026
P_WATERS = "https://epd.georgia.gov/https%3A/epd.georgia.gov/assessment/water-quality-georgia"
P_DAMS = "https://nid.sec.usace.army.mil/"
BY, POR = "Worked out by Ground Truth from ", "Calculado por Ground Truth con "

# ---------- lakes and streams
def miles_in(rows):
    """{ZIP code area: miles of these lines in it}. A line that is there twice counts once."""
    import geopandas as gpd
    one = list({r["g"]: r for r in rows if r["g"]}.values())
    j = gpd.overlay(m.frame(GA, one, kind="LineString")[["id", "geometry"]], m.zones(GA)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.length / MILE
    return {str(c): float(v) for c, v in j.groupby("zcta").part.sum().items()}


def whole_miles(got):
    return {c: max(1, round(v)) for c, v in got.items() if v >= .25}          # under a quarter of a mile may be only the edge of an outline


def waters():
    import geopandas as gpd
    st, ar = GA.raw_json("streams.json"), GA.raw_json("areas.json")
    known("waters, report", {str(r["reportingcycle"]) for r in st + ar}, {str(CYCLE)})
    known("waters, germs", {str(r["pathogens"]) for r in st + ar}, {"Cause", "Meeting Criteria", "Insufficient Information", "None"})
    bad, germs = miles_in(st), miles_in([r for r in st if r["pathogens"] == "Cause"])
    ar = list({(r["assessmentunitidentifier"], r["g"]): r for r in ar if r["g"]}.values())          # some lakes and sounds are in the layer twice
    g = m.frame(GA, ar, ("assessmentunitidentifier",)).rename(columns={"assessmentunitidentifier": "unit"})
    whole = g.geometry.area.groupby(g.unit).sum()
    j = gpd.overlay(g[["unit", "geometry"]], m.zones(GA)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.area
    open_water = collections.defaultdict(set)
    for (u, c), part in j.groupby(["unit", "zcta"]).part.sum().items():
        if part >= 40469 or part >= .1 * whole[u]:          # at least 10 acres of it, or a tenth of a small one
            open_water[str(c)].add(u)
    print(f"streams in trouble: {sum(bad.values()):,.0f} miles in {len(bad)} ZIP code areas; for germs {sum(germs.values()):,.0f}; lakes and coast waters in {len(open_water)}")
    src = (BY + f"the state's {CYCLE} report on its waters, on EPA's map. Read on December 30, 2026.", POR + f"el informe de {CYCLE} de Georgia sobre sus aguas, en el mapa de la EPA. Leído el 30 de diciembre de 2026.")
    return [
        m.fact("streams_impaired", "nearby", P_WATERS, whole_miles(bad),
            ({"one": "About 1 mile of river or stream in this ZIP code area falls short of the state's goals.", "many": "About {n} miles of river and stream in this ZIP code area fall short of the state's goals."},
             "Each stretch misses for at least one use, like swimming, fish life, eating the fish or as a source of drinking water before treatment. This isn't about your tap. The state checks some streams and not others.", src[0]),
            ({"one": "Cerca de 1 milla de río o arroyo en la zona de este código postal no cumple las metas del estado.", "many": "Cerca de {n} millas de ríos y arroyos en la zona de este código postal no cumplen las metas del estado."},
             "Cada tramo falla en al menos un uso, como nadar, la vida de los peces, comer el pescado o servir de fuente de agua potable antes del tratamiento. No se trata del agua de su llave. El estado revisa algunos arroyos y otros no.", src[1])),
        m.fact("streams_germs", "nearby", P_WATERS, whole_miles(germs),
            ({"one": "The state found too many germs in about 1 mile of river or stream in this ZIP code area.", "many": "The state found too many germs in about {n} miles of river and stream in this ZIP code area."},
             "These germs point to waste from people or animals. Keep river and creek water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it.", src[0]),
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
    ok = m.usable(GA)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(GA, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    return sorted(({"lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use), key=lambda x: (x["lat"], x["lon"]))


def dams():
    rows = GA.raw_json("dams.json")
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


# ---------- the state's Hazardous Site Inventory
HSI_PAGE = "https://epd.georgia.gov/about-us/land-protection-branch/hazardous-waste/hazardous-site-inventory"
HSI_FILE = "https://epd.georgia.gov/document/document/hazardous-site-inventory-2026/download"
HSI_COLS = {"HSI ID": "id", "Latitude": "lat", "Longitude": "lon", "County": "county", "Class": "class"}
HSI_N = 440


def hsi_rows():
    """The rows of the state's table, read with the standard library only."""
    import re, zipfile
    import xml.etree.ElementTree as E
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    z = zipfile.ZipFile(GA.day() / "hsi.xlsx")
    words = ["".join(t.text or "" for t in si.iter(ns + "t")) for si in E.fromstring(z.read("xl/sharedStrings.xml"))]
    grid = []
    for row in E.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(ns + "row"):
        cells = {}
        for c in row.iter(ns + "c"):
            v = c.find(ns + "v")
            if v is not None:
                cells[re.match("[A-Z]+", c.get("r"))[0]] = words[int(v.text)] if c.get("t") == "s" else v.text
        grid.append(cells)
    at = {HSI_COLS[v]: k for k, v in grid[0].items() if v in HSI_COLS}
    if len(at) != len(HSI_COLS):
        sys.exit(f"hsi.xlsx: columns changed: {grid[0]}")
    rows = [{k: r.get(c, "").strip() for k, c in at.items()} for r in grid[1:] if r.get(at["id"])]
    if len({r["id"] for r in rows}) != len(rows) or len(rows) != HSI_N:
        sys.exit(f"hsi.xlsx: {len(rows)} rows, {HSI_N} in July 2026's table. Look before going on")
    known("hazardous sites, class", {r["class"] for r in rows}, {"I", "II", "III", "IV", "V"})
    return rows


def state_sites():
    return [{"key": "state_sites", "section": "nearby", "miles": 3, "url": HSI_PAGE,
        "en": {"title": "Polluted places on the state's cleanup list, within {mi} miles:", "title_zip": "Polluted places on the state's cleanup list, in this ZIP code area or within {mi} miles of its middle:", "item": "{miles} miles away",
               "note": "The state lists a place when a chemical leaked or was dumped there in more than a set amount. Some are being cleaned up now, and some still wait for a closer look. Being near one doesn't mean that it reaches your home. The state says its spots are general and may not be exact. On a well near one? Ask the state what is known there: 404-657-8600, on weekdays.",
               "source": "Georgia Environmental Protection Division, Hazardous Site Inventory, revised July 2026. Read on December 30, 2026. Ground Truth worked out the distances. A place can be on EPA's list too."},
        "es": {"title": "Lugares contaminados de la lista de limpieza del estado, a {mi} millas o menos:", "title_zip": "Lugares contaminados de la lista de limpieza del estado, en la zona de este código postal o a {mi} millas o menos de su centro:", "item": "a {miles} millas",
               "note": "El estado pone un lugar en la lista cuando ahí se derramó o se tiró un químico en más de cierta cantidad. Algunos se están limpiando ahora, y otros todavía esperan una revisión. Estar cerca de uno no quiere decir que llegue a su casa. El estado dice que sus puntos son generales y pueden no ser exactos. ¿Tiene un pozo cerca de uno? Pregunte al estado qué se sabe ahí: 404-657-8600, entre semana.",
               "source": "División de Protección Ambiental de Georgia, Hazardous Site Inventory, revisado en julio de 2026. Leído el 30 de diciembre de 2026. Ground Truth calculó las distancias. Un lugar puede estar también en la lista de la EPA."},
        "sites": placed("the state's hazardous sites", hsi_rows())}]


def build():
    day = GA.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    b, d = m.parts(waters, lambda: state_sites() + dams())
    facts = m.write(GA, b, d, [src(f"EPA ATTAINS, Georgia's {CYCLE} Integrated Report", STREAMS), src("U.S. Army Corps of Engineers, National Inventory of Dams", DAMS), src("Georgia EPD, Hazardous Site Inventory, revised July 2026", HSI_FILE)],
        f"Read on {day}. Miles of stream are measured inside each ZIP code area. A point in no ZIP code area counts for the closest one within half a mile. No dam and no polluted place is named.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts)


# ---------- check: other code
def check():
    import shapely, collections as C
    bad, f = m.plain_checks(GA, forbidden=("NAME", "OTHER_NAMES", "OWNER"))
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    bad = m.only_our_phones(GA, bad, {"404-657-8600"})
    r = m.rings(GA)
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
    st = GA.raw_json("streams.json")
    mile = lambda n: max(1.01, .02 * n)
    compare("streams_impaired", miles(st), mile)
    compare("streams_germs", miles([x for x in st if x["pathogens"] == "Cause"]), mile)
    # lakes: the share of each one in each area, cut in degrees
    units, big, got = C.defaultdict(list), {}, C.defaultdict(set)
    for x in GA.raw_json("areas.json"):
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

    sites = {g["key"]: g["sites"] for g in json.loads((GA.out / "local-sites.json").read_text())["groups"]}
    if set(sites) != {"state_sites", "dams_high", "dams_poor"} or any("name" in x for v in sites.values() for x in v):
        bad.append(f"local-sites.json: other groups than expected, or a name: {sorted(sites)}")
    # the state's sites, by county: each one's county in the state's table must hold the point (within 2 miles, since the state says its spots are general)
    from shapely.geometry import shape
    names = {c["properties"]["name"].upper(): shape(c["geometry"]) for c in json.loads((GA.out.parent / "site" / "counties.json").read_text())["features"]}
    rows = hsi_rows()
    if len(sites["state_sites"]) != HSI_N or sorted((round(float(x["lat"]), 4), round(float(x["lon"]), 4)) for x in rows) != sorted((x["lat"], x["lon"]) for x in sites["state_sites"]):
        bad.append(f"state_sites: {len(sites['state_sites'])} places, not the table's {HSI_N}")
    far = [(x["id"], x["county"]) for x in rows if x["county"].upper() in names and names[x["county"].upper()].distance(shapely.Point(float(x["lon"]), float(x["lat"]))) > .03]
    print("state sites more than about 2 miles outside the county in the state's table:", far)
    if len(far) > 5:
        bad.append(f"state_sites: {len(far)} points far from their county")
    if lost := {x["county"] for x in rows if x["county"].upper() not in names}:
        bad.append(f"state_sites: counties we don't know: {sorted(lost)}")
    print("state sites:", len(rows), "in", len({x["county"] for x in rows}), "counties, by class", dict(C.Counter(x["class"] for x in rows)))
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
    # places a person knows: Atlanta's creeks have been listed for germs for decades
    for z, key, yes in (("30318", "streams_germs", True), ("30316", "streams_germs", True)):
        if (z in f.get(key, {"zips": {}})["zips"]) != yes:
            bad.append(f"{z} {'is missing from' if yes else 'should not be in'} {key}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


def app(dest):
    m.to_app(GA, dest)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": app}[sys.argv[1]](*sys.argv[2:])
