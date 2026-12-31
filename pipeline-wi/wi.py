"""Wisconsin's own records. Run after the shared build has made site-data/WI/site/, and after wi_people.py write.

  .venv/bin/python -I pipeline-wi/wi.py fetch    # downloads into data/raw/WI-local/<date>/
  .venv/bin/python -I pipeline-wi/wi.py build    # writes site-data/WI/local/ (or into the folder in GT_OUT)
  .venv/bin/python -I pipeline-wi/wi.py check    # counts everything again another way
  .venv/bin/python -I pipeline-wi/wi.py app release/public/data    # puts the shared files and these into the app

What it makes:
- local-facts.json, one number for a ZIP code area: rivers, streams and lakes on the state's list for too many germs, lakes on it for too much algae, cleanup cases still open, cases closed with duties
  that stay with the land, and places that pollution from another property reached.
- local-sites.json: dams where a break could kill someone, and the ones of those rated poor or unsatisfactory.

It needs ky_tools.py and akaz_tools.py beside it (Kentucky's, unchanged), and geopandas, which is in the server's .venv.

The state's layers come from the map server of the Wisconsin Department of Natural Resources (DNR). Its legal page has warranties and disclaimers only: it neither forbids reuse nor grants it. It also
says that the department doesn't review summaries made with AI, so the app says these words and counts are Ground Truth's own.

Privacy: every field asked for is named here, and none holds a person's or a company's name, street or phone. The cleanup layers have names and addresses (ACTIVITY_DETAIL_NAME, PARENT_NAME, LOC_ADDR), and
the Army Corps' dam list has names of dams: never ask for outFields=*. No place gets a name in the report, and the report never says who caused anything.
"""
import collections, json, math, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ky_tools as m  # noqa: E402

WI = m.State("WI", 32616)      # UTM zone 16 North, meters
G = "https://dnrmaps.wi.gov/arcgis/rest/services/"
STREAMS, LAKES = G + "WT_SWDV/WY_CONDITION_ASSESSMENTS/MapServer/16", G + "WT_SWDV/WY_CONDITION_ASSESSMENTS/MapServer/17"
R = G + "RR_Sites_Map/RR_PUBLIC_MAPSERVICES_CORE_EXT/MapServer/"
OPEN, DUTIES, REACHED = R + "101", R + "105", R + "220"
DAMS = "https://geospatial.sec.usace.army.mil/dls/rest/services/NID/National_Inventory_of_Dams_Public_Service/FeatureServer/0"

# How many rows each had on December 30, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"streams.json": 1279, "lakes.json": 458, "open.json": 2653, "duties.json": 11782, "reached.json": 4297, "dams.json": 197}
HIGH = "STATE='Wisconsin' AND HAZARD_POTENTIAL='High'"
WATER = ["ASSESSMENT_UNIT_SEQ_NO", "IMPAIRED_WATER_STATUS", "IMPAIRED_WATER_POLLUTANT", "ALL_IMPAIRMENTS"]


def sized(name, rows):
    n = SEEN[name]
    if not .8 * n <= len(rows) <= 1.2 * n + 3:
        sys.exit(f"{name}: {len(rows):,} rows now, {n:,} on December 30, 2026. Look before going on")
    return rows


def paths_of(url, fields, page=200):
    """Every row of a layer of lines: [(attributes, shape)]. ky_tools.shapes() reads areas and points only."""
    import shapely
    oid, names = m.about(url)
    if gone := [f for f in fields if f.lower() not in names]:
        sys.exit(f"{url}: no field called {gone}")
    want, rows = m.ask(url, where="OBJECTID>0", returnCountOnly="true")["count"], []
    while len(rows) < want:
        got = m.ask(url, where="OBJECTID>0", outFields=",".join([oid, *(names[f.lower()] for f in fields)]), orderByFields=oid, resultOffset=len(rows), resultRecordCount=page,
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


def patient():
    """About half the time the state's map server answers "Failed to execute query" to a question it answers a second later, as if one of two machines behind it were broken. So a question it fails is asked
    again, with a rest in between, twelve times at most. Any other error stops the run, and so does a count that doesn't match."""
    once = m.t.ask

    def ask(layer, **q):
        for i in range(12):
            try:
                return once(layer, **q)
            except SystemExit as e:
                if "Failed to execute query" not in str(e) or i == 11:
                    raise
                time.sleep(2)
    m.t.ask = m.ask = ask


def twice(url, field):
    """The layer of places reached from next door gives 13 of its own row numbers to two rows, which ky_tools takes for a page sent twice. So it is read here in two orders, and both must give the same rows."""
    want, reads = m.ask(url, where="1=1", returnCountOnly="true")["count"], []
    oid, _ = m.about(url)
    for order in (f"{oid},{field}", f"{field},{oid}"):
        rows = []
        while len(rows) < want:
            got = m.ask(url, where="1=1", outFields=field, orderByFields=order, resultOffset=len(rows), resultRecordCount=1000, returnGeometry="true", outSR=4326, geometryPrecision=5)["features"]
            if not got:
                break
            rows += [{field: r["attributes"][field], "lat": (r.get("geometry") or {}).get("y"), "lon": (r.get("geometry") or {}).get("x")} for r in got]
        reads.append(sorted(rows, key=str))
    if len(reads[0]) != want or reads[0] != reads[1]:
        sys.exit(f"{url}: the server counts {want} rows; two readings gave {len(reads[0])} and {len(reads[1])}, or not the same ones")
    return reads[0]


def fetch():
    patient()
    spots = lambda u: m.rows_of(u, ["DETAIL_SEQ_NO"], page=1000, geometry=5)
    take = {
        "dams.json": lambda: m.rows_of(DAMS, ["FEDERAL_ID", "CONDITION_ASSESSMENT", "LAST_INSPECTION_DATE"], HIGH, page=1000, geometry=5),
        "streams.json": lambda: m.as_wkt(paths_of(STREAMS, WATER)),
        "lakes.json": lambda: m.as_wkt(m.rows_of(LAKES, WATER, "OBJECTID>0", page=50, coarse=0.0001)),
        "open.json": lambda: spots(OPEN), "duties.json": lambda: spots(DUTIES), "reached.json": lambda: twice(REACHED, "DETAIL_SEQ_NO"),
    }
    m.fetch(WI, {n: (lambda n=n, f=f: sized(n, f())) for n, f in take.items()})


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


# pages for people, each opened on December 30, 2026
D = "https://dnr.wisconsin.gov/topic/"
P_WATERS, P_ALGAE, P_SITES = D + "SurfaceWater/ConditionLists.html", "https://www.dhs.wisconsin.gov/algae/index.htm", D + "Brownfields/botw.html"
P_DAMS = "https://nid.sec.usace.army.mil/"
BY, POR = "Worked out by Ground Truth from ", "Calculado por Ground Truth con "
A, A_ES = "the Wisconsin Department of Natural Resources (DNR)", "del Departamento de Recursos Naturales de Wisconsin (DNR)"
READ, LEIDO = "Read on December 30, 2026.", "Leído el 30 de diciembre de 2026."


# ---------- rivers, streams and lakes
def words(v):
    return {w.strip() for w in str(v or "").split(",")}


def off_list(r):
    """Taken off the list for good. "Water Delisted, 303d Listed" is a water that came off for one thing and is still on for another, so it stays."""
    return words(r["IMPAIRED_WATER_STATUS"]) & {"Delist", "Water Delisted"} and not words(r["IMPAIRED_WATER_STATUS"]) & {"303d Listed", "TMDL Approved"}


def germs(r):
    return "Recreational Restrictions - Pathogens" in words(r["ALL_IMPAIRMENTS"]) and bool(words(r["IMPAIRED_WATER_POLLUTANT"]) & {"E. coli", "Fecal Coliform"}) and not off_list(r)


def algae(r):
    return bool(words(r["ALL_IMPAIRMENTS"]) & {"Excess Algal Growth", "Recreational Restrictions - Blue Green Algae"}) and not off_list(r)


def touching(rows, kind, least):
    """{ZIP code area: the waters (by the state's number for each stretch) with at least `least` meters or square meters in it, or a tenth of a small one}"""
    import geopandas as gpd
    g = m.frame(WI, rows, ("ASSESSMENT_UNIT_SEQ_NO",), kind).rename(columns={"ASSESSMENT_UNIT_SEQ_NO": "unit"})
    size = (lambda x: x.geometry.length) if kind == "LineString" else (lambda x: x.geometry.area)
    whole = size(g).groupby(g.unit).sum()
    j = gpd.overlay(g[["unit", "geometry"]], m.zones(WI)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = size(j)
    out = collections.defaultdict(set)
    for (u, c), part in j.groupby(["unit", "zcta"]).part.sum().items():
        if part >= least or part >= .1 * whole[u]:
            out[str(c)].add(int(u))
    return out


def waters():
    st, la = WI.raw_json("streams.json"), WI.raw_json("lakes.json")
    z, z2 = touching([r for r in st if germs(r)], "LineString", 400), touching([r for r in la if germs(r)], "Polygon", 40469)
    both = {c: len(z.get(c, set()) | z2.get(c, set())) for c in {*z, *z2}}
    green = {c: len(v) for c, v in touching([r for r in la if algae(r)], "Polygon", 40469).items()}
    print(f"waters with too many germs: {sum(map(germs, st))} stretches and {sum(map(germs, la))} lakes, in {len(both)} ZIP code areas; lakes with too much algae: {sum(map(algae, la))}, in {len(green)}")
    src = (BY + "the map of impaired waters of " + A + ". " + READ, POR + "el mapa de aguas en mal estado " + A_ES + ". " + LEIDO)
    return [m.fact("waters_germs", "nearby", P_WATERS, both,
        ({"one": "The state lists 1 stretch of river, stream or shore in this ZIP code area for too many germs.", "many": "The state lists {n} stretches of river, stream or shore in this ZIP code area for too many germs."},
         "The germs point to waste from people or animals. Keep that water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it. The state checks some waters and not others, so a water that isn't counted here may not have been tested. This isn't about your tap.", src[0]),
        ({"one": "El estado tiene en su lista 1 tramo de río, arroyo u orilla en la zona de este código postal por demasiados gérmenes.", "many": "El estado tiene en su lista {n} tramos de río, arroyo u orilla en la zona de este código postal por demasiados gérmenes."},
         "Los gérmenes son señal de desechos de personas o animales. No deje que esa agua le entre a la boca ni a heridas, sobre todo después de la lluvia, y lávese las manos después de tocarla. El estado revisa unas aguas y otras no, así que un agua que no se cuenta aquí puede no haberse analizado. No se trata del agua de su llave.", src[1])),
        m.fact("lakes_algae", "nearby", P_ALGAE, green,
        ({"one": "The state lists 1 lake in this ZIP code area for too much algae.", "many": "The state lists {n} lakes in this ZIP code area for too much algae."},
         "Some algae blooms make toxins, and you can't tell by looking. In Wisconsin they mostly come from the middle of June to the middle of September. If the water looks like pea soup or has scum on it, stay out, and keep children and dogs out. Being on the list doesn't mean there is a bloom today, and other lakes can have one too.", src[0]),
        ({"one": "El estado tiene en su lista 1 lago en la zona de este código postal por demasiadas algas.", "many": "El estado tiene en su lista {n} lagos en la zona de este código postal por demasiadas algas."},
         "Algunas algas producen toxinas, y no se nota a simple vista. En Wisconsin aparecen sobre todo de mediados de junio a mediados de septiembre. Si el agua parece sopa de guisantes o tiene nata encima, no entre, y no deje entrar a niños ni perros. Estar en la lista no quiere decir que haya algas tóxicas hoy, y otros lagos también pueden tenerlas.", src[1]))]


# ---------- points: how many in each ZIP code area
def per_zip(what, rows, key="DETAIL_SEQ_NO"):
    """{ZIP code area: how many}, each number once. A point in no area counts for the closest one within half a mile."""
    ok, one = m.usable(WI), {}
    for r in rows:
        one.setdefault(r[key], r)
    use = [(k, float(r["lat"]), float(r["lon"])) for k, r in one.items() if ok(r["lat"], r["lon"])]
    z = {c: len(v) for c, v in m.by_zip(WI, use).items()}
    print(f"{what}: {len(rows):,} rows, {len(one):,} different, {len(one) - len(use)} with no usable place, {sum(z.values()):,} in {len(z)} ZIP code areas, most in {sorted(z.items(), key=lambda x: -x[1])[:5]}")
    return z


def cleanup():
    src = (BY + "the map of cleanup cases of " + A + ". " + READ, POR + "el mapa de casos de limpieza " + A_ES + ". " + LEIDO)
    look, mire = "The state's cleanup lookup has the file on each one.", "El buscador de limpiezas del estado tiene el expediente de cada uno."
    return [m.fact("cleanup_open", "nearby", P_SITES, per_zip("cleanup, open", WI.raw_json("open.json")),
        ({"one": "1 cleanup case is still open in this ZIP code area.", "many": "{n} cleanup cases are still open in this ZIP code area."},
         "These are places where soil or groundwater was polluted, many of them by old fuel tanks, and the study or the cleanup isn't finished. One property can have more than one case. An open case doesn't mean that people are exposed now, and the count says nothing about who caused it. " + look, src[0]),
        ({"one": "1 caso de limpieza sigue abierto en la zona de este código postal.", "many": "{n} casos de limpieza siguen abiertos en la zona de este código postal."},
         "Son lugares donde se contaminó el suelo o el agua subterránea, muchos por tanques viejos de combustible, y el estudio o la limpieza no ha terminado. Una propiedad puede tener más de un caso. Un caso abierto no quiere decir que haya personas expuestas ahora, y el número no dice nada de quién lo causó. " + mire, src[1])),
        m.fact("cleanup_duties", "nearby", P_SITES, per_zip("cleanup, duties that stay", WI.raw_json("duties.json")),
        ({"one": "1 cleanup case in this ZIP code area came with rules that stay with the land.", "many": "{n} cleanup cases in this ZIP code area came with rules that stay with the land."},
         "The state calls them continuing obligations. They mostly mean that some pollution may still be in the ground. The two most common rules are to handle dug-up soil the right way, and to ask the state before a well is drilled. They pass to each new owner, so ask about them before you buy, dig or drill. " + look, src[0]),
        ({"one": "1 caso de limpieza en la zona de este código postal tiene reglas que se quedan con el terreno.", "many": "{n} casos de limpieza en la zona de este código postal tienen reglas que se quedan con el terreno."},
         "El estado las llama \"continuing obligations\" (obligaciones que continúan). Casi siempre quieren decir que puede quedar contaminación en el suelo. Las dos reglas más comunes son manejar bien la tierra que se excava, y pedir permiso al estado antes de perforar un pozo. Pasan a cada dueño nuevo, así que pregunte por ellas antes de comprar, excavar o perforar. " + mire, src[1])),
        m.fact("cleanup_reached", "nearby", P_SITES, per_zip("cleanup, reached from next door", WI.raw_json("reached.json")),
        ({"one": "The state lists 1 place in this ZIP code area that pollution from another property reached.", "many": "The state lists {n} places in this ZIP code area that pollution from another property reached."},
         "It can be a yard, a business or a street. It was found and reported to the state, and the case may be closed by now. It says nothing about the people who own or live on that land: the pollution came from somewhere else. " + look, src[0]),
        ({"one": "El estado tiene en su lista 1 lugar en la zona de este código postal al que llegó contaminación de otra propiedad.", "many": "El estado tiene en su lista {n} lugares en la zona de este código postal a los que llegó contaminación de otra propiedad."},
         "Puede ser un patio, un negocio o una calle. Se encontró y se reportó al estado, y el caso puede estar ya cerrado. No dice nada de quienes son dueños o viven en ese terreno: la contaminación vino de otro lado. " + mire, src[1]))]


# ---------- dams
RATINGS = {"Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated", "Not Available", "None", ""}
WEAK = {"Poor", "Unsatisfactory"}


def placed(name, rows, miles=0.5):
    """Points for local-sites.json, each with the ZIP code area it is in."""
    ok = m.usable(WI)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(WI, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    return sorted(({"lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use), key=lambda x: (x["lat"], x["lon"]))


def dams():
    rows = WI.raw_json("dams.json")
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
    day = WI.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    a, b, d = m.parts(waters, cleanup, dams)
    w = "Wisconsin Department of Natural Resources, "
    facts = m.write(WI, [*a, *b], d, [src(w + "impaired rivers and streams", STREAMS), src(w + "impaired lakes", LAKES), src(w + "open cleanup cases", OPEN), src(w + "cases with continuing obligations", DUTIES),
        src(w + "places affected by contamination from another property", REACHED), src("U.S. Army Corps of Engineers, National Inventory of Dams", DAMS)],
        f"Read on {day}. A point in no ZIP code area is counted for the closest one within half a mile. A stretch of water counts where at least 400 meters of it, 10 acres of a lake, or a tenth of a small one lies in the area. No water, cleanup or dam is named.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts)


# ---------- check: other code
def check():
    import shapely, collections as C
    bad, f = m.plain_checks(WI, forbidden=("NAME", "OTHER_NAMES", "City", "OWNER", "ACTIVITY_DETAIL_NAME", "PARENT_NAME", "LOC_ADDR", "WATERBODY_NAME"))
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    r = m.rings(WI)
    poly = {c: shapely.make_valid(shapely.MultiPolygon([(p[0], p[1:]) for p in ps if len(p[0]) > 3])) for c, ps in r.items()}
    codes, tree = list(poly), shapely.STRtree(list(poly.values()))

    def compare(key, again, room):
        have = f[key]["zips"]
        off = {c: (have.get(c, 0), again.get(c, 0)) for c in {*have, *again} if abs(have.get(c, 0) - again.get(c, 0)) > room(max(have.get(c, 0), again.get(c, 0)))}
        print(f"{key}: {len(have)} ZIP code areas, {sum(have.values()):,} in all; counted again {sum(again.values()):,}; {len(off)} differ {dict(list(off.items())[:6])}")
        if off:
            bad.append(f"{key}: {len(off)} areas differ: {dict(list(off.items())[:10])}")

    def spots(rows, key="DETAIL_SEQ_NO"):
        out, seen = C.Counter(), set()
        for x in rows:
            if x[key] in seen or not x["lat"] or not 42 < x["lat"] < 47.6 or not -93.5 < x["lon"] < -86.2:
                continue
            seen.add(x[key])
            p = shapely.Point(x["lon"], x["lat"])
            k = [i for i in tree.query(p) if tree.geometries[i].covers(p)]
            i = k[0] if k else tree.nearest(p)
            if k or tree.geometries[i].distance(p) < .5 / 60:
                out[codes[i]] += 1
        return out
    near = lambda n: 1 if n < 20 else .05 * n
    for key, name in (("cleanup_open", "open"), ("cleanup_duties", "duties"), ("cleanup_reached", "reached")):
        compare(key, spots(WI.raw_json(name + ".json")), near)
    # waters: the same shares, measured in degrees with east and west squeezed
    k = math.cos(math.radians(44.5))
    sq = lambda g: shapely.transform(g, lambda xy: xy * [k, 1])
    flat = [sq(poly[c]) for c in codes]
    zt = shapely.STRtree(flat)
    deg = 111_195.0

    def again(rows, line):
        units, got = C.defaultdict(list), C.defaultdict(set)
        for x in rows:
            if x["g"]:
                units[x["ASSESSMENT_UNIT_SEQ_NO"]].append(sq(shapely.make_valid(shapely.from_wkt(x["g"]))))
        for u, gs in units.items():
            g = shapely.union_all(gs)
            size = (lambda s: s.length * deg) if line else (lambda s: s.area * deg * deg)
            for i in zt.query(g, predicate="intersects"):
                part = size(shapely.intersection(g, flat[i]))
                if part >= (400 if line else 40469) or part >= .1 * size(g):
                    got[codes[i]].add(u)
        return got
    st, la = WI.raw_json("streams.json"), WI.raw_json("lakes.json")
    on = lambda x: x["IMPAIRED_WATER_STATUS"] not in ("Delist", "Water Delisted", "Water Delisted, Pollutant Removed")
    path = lambda x: "Pathogens" in str(x["ALL_IMPAIRMENTS"]) and any(w in str(x["IMPAIRED_WATER_POLLUTANT"]) for w in ("E. coli", "Fecal")) and on(x)
    a, b = again([x for x in st if path(x)], True), again([x for x in la if path(x)], False)
    compare("waters_germs", C.Counter({c: len(a.get(c, set()) | b.get(c, set())) for c in {*a, *b}}), lambda n: 1)
    g = again([x for x in la if any(w in str(x["ALL_IMPAIRMENTS"]) for w in ("Excess Algal", "Blue Green")) and on(x)], False)
    compare("lakes_algae", C.Counter({c: len(v) for c, v in g.items()}), lambda n: 1)

    sites = {g["key"]: g["sites"] for g in json.loads((WI.out / "local-sites.json").read_text())["groups"]}
    if set(sites) != {"dams_high", "dams_poor"} or any("name" in x for v in sites.values() for x in v):
        bad.append(f"local-sites.json: other groups than expected, or a name: {sorted(sites)}")
    at = lambda k: {(x["lat"], x["lon"]) for x in sites[k]}
    if not at("dams_poor") < at("dams_high"):
        bad.append("a dam rated poor isn't among the ones where a break could kill")
    wrong = [x for v in sites.values() for x in v for c in x.get("zips", []) if poly[c].distance(shapely.Point(x["lon"], x["lat"])) > .01]
    print(f"dams: {len(sites['dams_high'])}, {len(sites['dams_poor'])} of them rated poor or unsatisfactory, {len(wrong)} not where they say")
    if wrong:
        bad.append(f"dams: {wrong[:3]}")
    # places a person knows: downtown Milwaukee and Madison have cleanup cases; Tainter Lake (54730, 54751) and Lake Kegonsa (53589) are known for algae
    for z, key, yes in (("53204", "cleanup_open", True), ("53703", "cleanup_open", True), ("53204", "waters_germs", True), ("54730", "lakes_algae", True)):
        if (z in f[key]["zips"]) != yes:
            bad.append(f"{z} {'is missing from' if yes else 'should not be in'} {key}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


def app(dest):
    m.to_app(WI, dest)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": app}[sys.argv[1]](*sys.argv[2:])
