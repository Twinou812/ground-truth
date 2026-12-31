"""Wyoming's own records. Run after the shared build has made site-data/WY/site/.

  .venv/bin/python -I pipeline-wy/wy.py fetch    # downloads into data/raw/WY-local/<date>/
  .venv/bin/python -I pipeline-wy/wy.py build    # writes site-data/WY/local/ (or into the folder in GT_OUT)
  .venv/bin/python -I pipeline-wy/wy.py check    # counts everything again another way
  .venv/bin/python -I pipeline-wy/wy.py app release/public/data    # puts the shared files and these into the app

What it makes:
- local-facts.json, one number for a ZIP code area: lakes and stream sections in trouble (all, and for E. coli), old mining areas on the state's list.
- local-sites.json: waters with an algae warning in 2026 (toxin found; bloom seen), old pollution that the state itself cleans up or watches, dams where a break could kill
  someone, and the ones of those whose last inspection rated them poor or unsatisfactory.

What it doesn't make, on December 29, 2026: oil and gas wells. The Oil and Gas Conservation Commission's own page said "Our data systems are currently down", and its map server didn't
answer. The state's map servers for spills, storage tanks and water wells didn't answer either. The report says so. When they are back, add them here the way pipeline-sd/sd.py does.

It needs ky_tools.py and akaz_tools.py beside it (Kentucky's, unchanged), and geopandas, which is in the server's .venv.

Privacy: every field asked for is named here, and none holds a person's name, street or phone. No dam, mine or cleanup gets a name in the report, because some carry a family's or
a shop's name; lakes do. Never ask these servers for outFields=*.
"""
import collections, csv, datetime as dt, html, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ky_tools as m  # noqa: E402

WY = m.State("WY", 32613)      # UTM zone 13 North, meters. In the far west it is 0.3 percent off, which is 8 feet in half a mile
DEQ = "https://services6.arcgis.com/TtxLb6QYNGSSARuk/arcgis/rest/services"
EPA = "https://gispub.epa.gov/arcgis/rest/services/OW/ATTAINS_Assessment/MapServer"
STREAMS, LAKES = EPA + "/1", EPA + "/2"
MINES = DEQ + "/Statewide_eAMLIS_PADs_view/FeatureServer/72"
ORPHANS = DEQ + "/OSRP/FeatureServer/2"
BLOOMS = DEQ + "/WebMap_WDEQ_WQD_ALL_HCB_Advisories/FeatureServer/0"
DAMS = "https://geospatial.sec.usace.army.mil/dls/rest/services/NID/National_Inventory_of_Dams_Public_Service/FeatureServer/0"
# pages for people
P_WATERS = "https://deq.wyoming.gov/water-quality/watershed-protection/water-quality-assessment/"
P_ALGAE = "https://deq.wyoming.gov/harmful-cyanobacterial-blooms/"
P_MINES = "https://deq.wyoming.gov/aml/subsidence-insurance/"
P_ORPHANS = "https://deq.wyoming.gov/shwd/orphan-site/"
P_DAMS = "https://nid.sec.usace.army.mil/"
BULLETIN = "https://content.govdelivery.com/accounts/WYDEQ/bulletins/430db3f"
# The only phone numbers these files may hold, each an office's own line on a state page read on December 29, 2026
DEQ_LINE, MINE_LINE, SPILL_LINE = "307-777-7937", "1-800-510-0283", "307-777-7501"

# How many rows each had on December 29, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"streams.json": 134, "lakes.json": 7, "mines.json": 294, "orphans.json": 19, "dams.json": 102, "blooms.json": 88}
SMALL = {"lakes.json": .6, "orphans.json": .4, "blooms.json": .4}
IMPAIRED = "state='WY' AND organizationid='WYDEQ' AND isimpaired='Y'"
CYCLE = 2024
HIGH = "STATE='Wyoming' AND HAZARD_POTENTIAL='High'"
# LaPrele Dam, near Douglas: rated unsatisfactory on the federal list, and taken down in 2025. https://cowboystatedaily.com/2025/04/30/
GONE = {"WY00204"}
RATINGS = {"Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated", "Not Available", "None", ""}
WEAK = {"Poor", "Unsatisfactory"}
# The state's bulletin of October 28, 2026, "Current HCB Recreational Use Advisories": every warning of 2026 that was still up. Its names, and the ones on the state's map of 2017 to 2025.
MAP_NAME = {"Big Sandy Reservoir": "Big Sandy", "Grayrocks Reservoir": "Greyrocks Reservoir", "Granite Reservoir: West Causeway": "Granite Springs Reservoir", "Viva Naughton Reservoir": "Viva Naughton",
            "Wheatland Reservoir #1": "Wheatland Reservoir No. 1", "Wheatland Reservoir #3": "Wheatland Reservoir No. 3", "Wind River": "Wind River - Below Dam"}
SHOW = {"Granite Reservoir: West Causeway": "Granite Springs Reservoir", "Wind River": "Wind River, below Boysen Dam"}
SHOW_ES = {"Wind River, below Boysen Dam": "Wind River, below Boysen Dam"}
# Not on the state's map: their place is from the Geological Survey's list of names (GNIS), which has one of each in the right county
GNIS = {"Deaver Reservoir": (44.90104, -108.63752), "Louis Lake": (42.59549, -108.84733)}
# The bulletin names these, and nothing says surely where they are. Both lakes are in the Wind River Range, far from any road
NO_PLACE = {"Blue Lake (Wind River Range)", "Unnamed Lake- Wind River Range (42.808, -109.327)", "South Worland Pond"}


def sized(name, rows):
    n, room = SEEN[name], SMALL.get(name, .2)
    if not (1 - room) * n <= len(rows) <= (1 + room) * n + 3:
        sys.exit(f"{name}: {len(rows):,} rows now, {n:,} on December 29, 2026. Look before going on")
    return rows


def lines(url, fields, where, page=200):
    """Like ky_tools.shapes(), for a layer of lines."""
    import shapely
    oid, names = m.about(url)
    if gone := [f for f in fields if f.lower() not in names]:
        sys.exit(f"{url}: no field called {gone}")
    want, rows = m.ask(url, where=where, returnCountOnly="true")["count"], []
    while len(rows) < want:
        got = m.ask(url, where=where, outFields=",".join([oid, *(names[f.lower()] for f in fields)]), orderByFields=oid, resultOffset=len(rows), resultRecordCount=page,
                    returnGeometry="true", outSR=4326, geometryPrecision=5, maxAllowableOffset=0.0002)["features"]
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


def table(text):
    """The bulletin's table: [(water, place on the shore, Bloom or Toxin, date)]. Four cells to a row, after the four headings."""
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", text)
    cells = [" ".join(html.unescape(re.sub(r"<[^>]+>", " ", c)).split()) for c in re.findall(r"(?is)<t[dh]\b[^>]*>((?:(?!<t[dh]\b).)*?)</t[dh]>", text)]
    start = cells.index("Date Issued") + 1
    out = []
    while start + 3 < len(cells) and re.fullmatch(r"\d{1,2}/\d{1,2}/20\d\d", cells[start + 3]):
        out.append(tuple(cells[start:start + 4]))
        start += 4
    return out


def fetch():
    J = m.as_wkt
    water = ["assessmentunitidentifier", "assessmentunitname", "reportingcycle", "ircategory", "pathogens"]
    m.fetch(WY, {
        "streams.json": lambda: J(sized("streams.json", lines(STREAMS, water, IMPAIRED))),
        "lakes.json": lambda: J(sized("lakes.json", m.rows_of(LAKES, water, IMPAIRED, page=50, coarse=0.0002))),
        "mines.json": lambda: J(sized("mines.json", m.rows_of(MINES, ["AMLSiteNo", "eAMLISNo", "Notes"], page=100, coarse=0.0001))),
        "orphans.json": lambda: J(sized("orphans.json", m.rows_of(ORPHANS, ["SiteNum"], page=50, coarse=0.00005))),
        "dams.json": lambda: sized("dams.json", m.rows_of(DAMS, ["NIDID", "CONDITION_ASSESSMENT", "CONDITION_ASSESS_DATE"], HIGH, page=500, geometry=5)),
        "blooms.json": lambda: sized("blooms.json", m.rows_of(BLOOMS, ["Waterbody_Name", "Latitude", "Longitude"], page=500)),
        "bulletin.json": lambda: table(m.get(BULLETIN).decode("utf-8", "replace") if isinstance(m.get(BULLETIN), bytes) else m.get(BULLETIN)),
    })


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


def placed(name, rows, miles=0.5):
    """Points for local-sites.json, each with the ZIP code area it is in."""
    ok = m.usable(WY)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(WY, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    out = [{**({"name": rows[i]["name"]} if "name" in rows[i] else {}), "lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use]
    return sorted(out, key=lambda x: (x["lat"], x["lon"]))


BY = "Worked out by Ground Truth from "
POR = "Calculado por Ground Truth con "
A = "the Wyoming Department of Environmental Quality"
A_ES = "del Departamento de Calidad Ambiental de Wyoming"


# ---------- lakes and streams
def waters():
    import geopandas as gpd
    st, lk = WY.raw_json("streams.json"), WY.raw_json("lakes.json")
    known("lakes and streams, report", {str(r["reportingcycle"]) for r in st + lk}, {str(CYCLE)})
    known("lakes and streams, germs", {str(r["pathogens"]) for r in st + lk}, {"Cause", "None"})
    germs = {r["assessmentunitidentifier"] for r in st + lk if r["pathogens"] == "Cause"}

    def touch(only=None):
        out, z = collections.defaultdict(set), m.zones(WY)[["zcta", "geometry"]]
        for rows, kind in ((st, "LineString"), (lk, "Polygon")):
            rows = [r for r in rows if only is None or r["assessmentunitidentifier"] in only]
            if not rows:
                continue
            g = m.frame(WY, rows, ("assessmentunitidentifier",), kind=kind).rename(columns={"assessmentunitidentifier": "unit"})
            size = (lambda s: s.length) if kind == "LineString" else (lambda s: s.area)
            whole = size(g.geometry).groupby(g.unit).sum()
            j = gpd.overlay(g[["unit", "geometry"]], z, keep_geom_type=True)
            j["part"] = size(j.geometry)
            for (u, c), part in j.groupby(["unit", "zcta"]).part.sum().items():
                # at least 200 meters of a stream; at least 10 acres of a lake, or a tenth of a small one
                if part >= 200 if kind == "LineString" else part >= 40469 or part >= .1 * whole[u]:
                    out[str(c)].add(u)
        return {c: len(v) for c, v in out.items()}
    both, bad = touch(), touch(germs)
    print(f"lakes and streams in trouble: {len(st)} stream sections and {len(lk)} lakes in {len(both)} ZIP code areas; {len(germs)} with germs, in {len(bad)}")
    who = (BY + A + f"'s {CYCLE} report on lakes and streams, on EPA's map.", POR + f"el informe de {CYCLE} sobre lagos y arroyos " + A_ES + ", en el mapa de la EPA.")
    return [m.fact("waters_impaired", "nearby", P_WATERS, both,
                ({"one": "1 lake or stretch of river or creek in this ZIP code area falls short of the state's goals.", "many": "{n} lakes and stretches of river or creek in this ZIP code area fall short of the state's goals."},
                 "Each one fails for at least one use, like fish life or swimming. This isn't about your tap. The state has checked only some of its waters, so one that isn't counted may never have been looked at. Waters on the Wind River Reservation are for the tribes and EPA to check, not the state.", who[0]),
                ({"one": "1 lago o tramo de río o arroyo en la zona de este código postal no cumple las metas del estado.", "many": "{n} lagos y tramos de ríos o arroyos en la zona de este código postal no cumplen las metas del estado."},
                 "Cada uno falla en al menos un uso, como la vida de los peces o nadar. No se trata del agua de su llave. El estado ha revisado solo algunas de sus aguas, así que una que no está en la cuenta puede no haberse revisado nunca. Las aguas de la Reserva Wind River les toca revisarlas a las tribus y a la EPA, no al estado.", who[1])),
            m.fact("waters_germs", "nearby", P_WATERS, bad,
                ({"one": "The state found too many germs from waste in 1 lake or stretch of river or creek in this ZIP code area.", "many": "The state found too many germs from waste in {n} lakes and stretches of river or creek in this ZIP code area."},
                 "The usual sign is E. coli, which comes from the waste of people or animals. Keep river and creek water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it.", who[0]),
                ({"one": "El estado encontró demasiados gérmenes de desechos en 1 lago o tramo de río o arroyo de la zona de este código postal.", "many": "El estado encontró demasiados gérmenes de desechos en {n} lagos y tramos de ríos o arroyos de la zona de este código postal."},
                 "La señal de siempre es la E. coli, que viene de los desechos de personas o animales. No deje que el agua de ríos y arroyos le entre a la boca ni a heridas, sobre todo después de la lluvia, y lávese las manos después de tocarla.", who[1]))]


def warned():
    """{water: did a test find toxin} from the bulletin's table."""
    rows = [tuple(r) for r in WY.raw_json("bulletin.json")]
    known("algae, kind of warning", {r[2] for r in rows}, {"Bloom", "Toxin"})
    if len(rows) < 60 or {r[3][-4:] for r in rows} != {"2026"}:
        sys.exit(f"algae: the bulletin's table has {len(rows)} rows, years {({r[3][-4:] for r in rows})}. On December 29, 2026 it had 66, all of 2026")
    out = {}
    for name, _, kind, _ in rows:
        out[name] = out.get(name, False) or kind == "Toxin"
    return out


def algae():
    place = {" ".join(str(r["Waterbody_Name"]).split()): (r["Latitude"], r["Longitude"]) for r in reversed(WY.raw_json("blooms.json")) if r["Latitude"] and r["Longitude"]}
    got, miss = {True: [], False: []}, []
    for name, toxin in sorted(warned().items()):
        at = place.get(MAP_NAME.get(name, name)) or GNIS.get(name)
        if at:
            got[toxin].append({"name": SHOW.get(name, name).replace("Reservoir #", "Reservoir No. "), "lat": at[0], "lon": at[1]})
        else:
            miss.append(name)
    print(f"algae warnings of 2026: toxin at {[r['name'] for r in got[True]]}, bloom at {len(got[False])} more; no place: {miss}")
    known("algae, waters with no place", miss, NO_PLACE)
    more = "If the water looks like green paint, pea soup or grass clippings, stay out, and keep children, dogs and farm animals out. Don't drink it: boiling or filtering doesn't take the toxin out. If anyone touched it, rinse with clean tap water. The state's list today is at WyoHCBs.org."
    mas = "Si el agua parece pintura verde, sopa de chícharos o pasto cortado, no entre, y no deje entrar a niños, perros ni animales de granja. No la tome: hervirla o filtrarla no quita la toxina. Si alguien la tocó, enjuáguese con agua limpia de la llave. La lista del estado al día está en WyoHCBs.org."
    src = ("Wyoming Department of Environmental Quality and Department of Health, warnings still up on October 28, 2026.", "Departamento de Calidad Ambiental y Departamento de Salud de Wyoming, avisos vigentes el 28 de octubre de 2026.")
    group = lambda key, en, es, first, primero, rows: {"key": key, "section": "nearby", "miles": 15, "card": "algae-toxins", "url": P_ALGAE,
        "en": {"title": f"{en}, within {{mi}} miles:", "title_zip": f"{en}, in this ZIP code area or within {{mi}} miles of its middle:", "item": "{name}, {miles} miles away", "note": first + " " + more, "source": src[0]},
        "es": {"title": f"{es}, a {{mi}} millas o menos:", "title_zip": f"{es}, en la zona de este código postal o a {{mi}} millas o menos de su centro:", "item": "{name}, a {miles} millas", "note": primero + " " + mas, "source": src[1]},
        "sites": placed(key, rows)}
    return [group("algae_toxin_2026", "Waters where the state's tests found too much algae toxin in 2026", "Aguas donde las pruebas del estado encontraron demasiada toxina de algas en 2026",
                  "The toxin was over the state's limit for swimming in at least one spot. That was one season: it doesn't say how the water is today.", "La toxina pasó el límite del estado para nadar en al menos un punto. Eso fue en una temporada: no dice cómo está el agua hoy.", got[True]),
            group("algae_bloom_2026", "Waters where the state warned of an algae bloom in 2026", "Aguas donde el estado avisó de algas dañinas en 2026",
                  "These algae can make toxin. A warning like this doesn't say that toxin was found, and most lakes aren't checked.", "Estas algas pueden producir toxina. Un aviso así no dice que se encontró toxina, y la mayoría de los lagos no se revisan.", got[False])]


# ---------- old mines and old pollution
def mines():
    """The state's areas with old mine problems, each counted where at least an acre of it lies, or half of a small one."""
    import geopandas as gpd
    rows = [r for r in WY.raw_json("mines.json") if "deleted" not in str(r["Notes"] or "").lower()]
    g = m.frame(WY, rows)
    g["whole"] = g.geometry.area
    j = gpd.overlay(g[["id", "whole", "geometry"]], m.zones(WY)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.area
    j = j.groupby(["id", "zcta"]).agg(part=("part", "sum"), whole=("whole", "first")).reset_index()
    z = {str(k): int(v) for k, v in j[(j.part >= 4047) | (j.part >= .5 * j.whole)].groupby("zcta").size().items()}
    print(f"old mining areas: {len(rows)}, in {len(z)} ZIP code areas, most in {sorted(z.items(), key=lambda x: -x[1])[:6]}")
    return [m.fact("old_mines", "safe", P_MINES, z,
        ({"one": "The state's list of old mine lands has 1 area in this ZIP code area.", "many": "The state's list of old mine lands has {n} areas in this ZIP code area."},
         f"These are places mined before today's cleanup laws, where the state has found or fixed problems such as open shafts or sinking ground. The list doesn't say which are done, and it isn't a map of every tunnel. Stay out of old mines. Normal home insurance usually leaves out mine sinking. The state sells its own policy for homes over old coal mines: {MINE_LINE}.", BY + A + "'s map of abandoned mine lands."),
        ({"one": "La lista del estado de terrenos de minas viejas tiene 1 zona en este código postal.", "many": "La lista del estado de terrenos de minas viejas tiene {n} zonas en este código postal."},
         f"Son lugares donde hubo minas antes de las leyes de limpieza de hoy, y donde el estado ha encontrado o arreglado problemas como pozos abiertos o hundimientos. La lista no dice cuáles ya están listas, y no es un mapa de todos los túneles. No entre a minas viejas. El seguro normal de casa casi nunca cubre hundimientos de minas. El estado vende su propia póliza para casas sobre minas viejas de carbón: {MINE_LINE}.", POR + "el mapa de minas abandonadas " + A_ES + "."))]


def orphan_points(miles=.25):
    """One point for each site: outlines that touch or lie within a quarter of a mile of each other are parts of one."""
    import geopandas as gpd, shapely
    g = m.frame(WY, WY.raw_json("orphans.json"))
    left, out = list(g.geometry), []
    while left:
        bunch = [left.pop()]
        while near := [i for i, x in enumerate(left) if any(x.distance(b) < miles * 1609.344 for b in bunch)]:
            bunch += [left.pop(i) for i in reversed(near)]
        out.append(shapely.union_all(bunch).representative_point())
    return [{"lat": p.y, "lon": p.x} for p in gpd.GeoSeries(out, crs=WY.epsg).to_crs(4326)]


def orphans():
    return [{"key": "state_cleanups", "section": "nearby", "miles": 2, "url": P_ORPHANS,
        "en": {"title": "Old pollution that the state itself is handling, within {mi} miles:", "title_zip": "Old pollution that the state itself is handling, in this ZIP code area or within {mi} miles of its middle:", "item": "{miles} miles away",
               "note": f"The state calls these orphan sites: it decided that nobody was left who could be made to clean them up. Most have cleaning solvents or fuel in the soil or the groundwater. The state's map is from January 2024 and doesn't say which are finished. City water is tested on its own. If you use a well near one, or your home sits over one, ask the state what is known there: {DEQ_LINE}, on weekdays.",
               "source": "Wyoming Department of Environmental Quality, map of orphan sites, January 2024. Parts of one site count once."},
        "es": {"title": "Contaminación vieja de la que se encarga el propio estado, a {mi} millas o menos:", "title_zip": "Contaminación vieja de la que se encarga el propio estado, en la zona de este código postal o a {mi} millas o menos de su centro:", "item": "a {miles} millas",
               "note": f"El estado los llama sitios huérfanos: decidió que ya no quedaba nadie a quien obligar a limpiarlos. La mayoría tiene solventes de limpieza o combustible en la tierra o en el agua subterránea. El mapa del estado es de enero de 2024 y no dice cuáles ya terminaron. El agua de la ciudad se analiza aparte. Si usa un pozo cerca de uno, o su casa está encima, pregunte al estado qué se sabe ahí: {DEQ_LINE}, entre semana.",
               "source": "Departamento de Calidad Ambiental de Wyoming, mapa de sitios huérfanos, enero de 2024. Las partes de un mismo sitio cuentan una vez."},
        "sites": placed("state cleanups", orphan_points())}]


# ---------- dams
def dam_rows():
    rows = WY.raw_json("dams.json")
    known("dams, rating", {str(r["CONDITION_ASSESSMENT"] or "").strip() for r in rows}, RATINGS)
    here = {r["NIDID"] for r in rows}
    if not GONE <= here:
        print(f"  dams taken down that the federal list no longer has: {sorted(GONE - here)}. Take them out of GONE")
    one = {}
    for r in rows:
        if r["NIDID"] not in GONE:
            one.setdefault((r["NIDID"], r["lat"], r["lon"]), r)
    return list(one.values())


def dams():
    rows = dam_rows()
    weak = [r for r in rows if str(r["CONDITION_ASSESSMENT"] or "").strip() in WEAK]
    act = "Ask your county emergency manager if your home is in a dam's flood path, and sign up for alerts. If you're told to leave, go to high ground right away."
    haz = "Pregunte a la oficina de emergencias de su condado si su casa está en el camino del agua, e inscríbase para recibir alertas. Si le dicen que salga, vaya de inmediato a un lugar alto."
    group = lambda key, en, es, note, nota, rows: {"key": key, "section": "safe", "miles": 5, "url": P_DAMS,
        "en": {"title": f"{en}, within {{mi}} miles:", "title_zip": f"{en}, in this ZIP code area or within {{mi}} miles of its middle:", "item": "{miles} miles away", "note": note,
               "source": "U.S. Army Corps of Engineers, National Inventory of Dams."},
        "es": {"title": f"{es}, a {{mi}} millas o menos:", "title_zip": f"{es}, en la zona de este código postal o a {{mi}} millas o menos de su centro:", "item": "a {miles} millas", "note": nota,
               "source": "Cuerpo de Ingenieros del Ejército de EE. UU., Inventario Nacional de Presas."},
        "sites": placed(key, rows)}
    return [group("dams_poor", "Dams like that rated poor or unsatisfactory at their last listed inspection", "Presas de ese tipo calificadas como malas o no satisfactorias en su última inspección de la lista",
                  "The federal list says a safety problem was found. It may have been worked on since, and some of these inspections are years old. " + act,
                  "La lista federal dice que se encontró un problema de seguridad. Puede que ya se haya trabajado en él, y algunas de estas inspecciones son de hace años. " + haz, weak),
            group("dams_high", "Dams where a break could kill someone", "Presas donde una rotura podría matar a alguien",
                  "That's about who lives below the dam. It doesn't mean that the dam is weak, and being close doesn't mean you're below it. " + act + " We leave out names, because some dams carry a family's name.",
                  "Eso depende de quién vive río abajo de la presa. No quiere decir que la presa sea débil, y estar cerca no quiere decir que usted viva río abajo. " + haz + " No ponemos nombres, porque algunas presas llevan el apellido de una familia.", rows)][::-1]


def build():
    day = WY.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    a, b, c, d, e = m.parts(waters, mines, algae, orphans, dams)
    facts, groups = [*a, *b], [*c, *d, *e]
    w = "Wyoming DEQ, "
    facts = m.write(WY, facts, groups, [src(f"EPA ATTAINS, Wyoming's {CYCLE} Integrated Report", STREAMS), src(w + "abandoned mine land problem areas", MINES), src(w + "harmful cyanobacteria bloom advisories, bulletin of October 28, 2026", BULLETIN),
        src(w + "map of bloom advisories, 2017 to 2025 (for the places)", BLOOMS), src(w + "orphan sites", ORPHANS), src("U.S. Army Corps of Engineers, National Inventory of Dams", DAMS)],
        f"Read on {day}. Lakes, streams and mining areas are counted in every ZIP code area that holds enough of them. A point in no area is counted for the closest one within half a mile. LaPrele Dam, taken down in 2025, is left out. "
        "No place is known for three small waters with a bloom warning in 2026. Wyoming's own servers for oil and gas wells, spills, storage tanks and water wells didn't answer on December 29, 2026.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts)
    for g in groups:
        for l in ("en", "es"):
            print(f"  {g['key']}: {g[l]['title_zip']} | {g[l]['item']} | {g[l]['note']} [{g[l]['source']}]")


# ---------- check: other code
def check():
    import shapely
    bad, f = m.plain_checks(WY, forbidden=("OWNER", "PAD_Name", "SiteName", "PM"))
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    bad = m.only_our_phones(WY, bad, {DEQ_LINE, MINE_LINE, SPILL_LINE, MINE_LINE[2:]})
    r, zs = m.rings(WY), {z["zcta"]: z for z in WY.load("zcta.json")["rows"]}
    poly = {c: shapely.make_valid(shapely.MultiPolygon([(p[0], p[1:]) for p in ps if len(p[0]) > 3])) for c, ps in r.items()}
    sites = {g["key"]: g for g in json.loads((WY.out / "local-sites.json").read_text())["groups"]}
    # lines and areas again, in degrees, with plain shapely and no projection: a ZIP code area that differs by more than one, or that only one count has with a good part of the water, is wrong
    def again(rows, unit, need):
        out = collections.defaultdict(set)
        tree, codes = shapely.STRtree(list(poly.values())), list(poly)
        for i, x in enumerate(rows):
            if not x["g"]:
                continue
            g = shapely.make_valid(shapely.from_wkt(x["g"]))
            for k in tree.query(g, predicate="intersects"):
                part = shapely.intersection(g, poly[codes[k]])
                if need(part, g):
                    out[codes[k]].add(x[unit] if unit else i)
        return {c: len(v) for c, v in out.items()}
    st, lk = WY.raw_json("streams.json"), WY.raw_json("lakes.json")
    deg = 1 / 98000        # a degree here is 81 to 111 kilometers; 98 is about the middle for lengths, 81 x 111 for areas
    line = lambda p, g: p.length > 200 * deg
    area = lambda p, g: p.area > 4047 / (81000 * 111000) or p.area >= .5 * g.area
    lake = lambda p, g: p.area > 40469 / (81000 * 111000) or p.area >= .1 * g.area
    merge = lambda a, b: {c: a.get(c, 0) + b.get(c, 0) for c in {*a, *b}}
    germ = lambda rows: [x for x in rows if x["pathogens"] == "Cause"]
    old = [x for x in WY.raw_json("mines.json") if "deleted" not in str(x["Notes"] or "").lower()]
    for key, n in (("waters_impaired", merge(again(st, "assessmentunitidentifier", line), again(lk, "assessmentunitidentifier", lake))), ("waters_germs", merge(again(germ(st), "assessmentunitidentifier", line), again(germ(lk), "assessmentunitidentifier", lake))),
                   ("old_mines", again(old, None, area))):
        have = f[key]["zips"]
        differ = {c: (have.get(c, 0), n.get(c, 0)) for c in {*have, *n} if have.get(c, 0) != n.get(c, 0)}
        print(f"{key} counted again in {len(poly)} ZIP code areas: {len(have)} have some, {len(differ)} differ {dict(list(differ.items())[:8])}; most: { {c: have[c] for c in sorted(have, key=have.get)[-5:]} }")
        if off := {c: v for c, v in differ.items() if abs(v[0] - v[1]) > 1}:
            bad.append(f"{key}: the file and the second count differ by more than one: {off}")
        if len(differ) > .1 * max(10, len(have)):
            bad.append(f"{key}: too many areas differ: {differ}")
    # each place again: is it inside the ZIP code area it says?
    for key, g in sites.items():
        off = [x for x in g["sites"] for c in x.get("zips", []) if c not in zs or not m.inside(r[c], x["lat"], x["lon"]) and poly[c].distance(shapely.Point(x["lon"], x["lat"])) > .01]
        none = [x for x in g["sites"] if not x.get("zips") and any(m.inside(r[c], x["lat"], x["lon"]) for c in r)]
        print(f"{key}: {len(g['sites'])} places, {len(off)} not where they say, {len(none)} with no ZIP code that lie in one")
        if off or none:
            bad.append(f"{key}: {off[:3]} {none[:3]}")
        if any(("name" in x) != key.startswith("algae") for x in g["sites"]):
            bad.append(f"{key}: names only for lakes and rivers")
    if set(sites) != {"algae_toxin_2026", "algae_bloom_2026", "state_cleanups", "dams_high", "dams_poor"}:
        bad.append(f"local-sites.json: other groups than expected: {sorted(sites)}")
    spots = lambda k: {(x["lat"], x["lon"]) for x in sites[k]["sites"]}
    if not spots("dams_poor") < spots("dams_high"):
        bad.append("a dam rated poor isn't among the ones where a break could kill")
    names = [x["name"] for k in ("algae_toxin_2026", "algae_bloom_2026") for x in sites[k]["sites"]]
    if len(names) != len(set(names)) or not {"Boysen Reservoir", "Glendo Reservoir"} <= {x["name"] for x in sites["algae_toxin_2026"]["sites"]}:
        bad.append(f"algae: a water twice, or Boysen or Glendo missing: {sorted(names)}")
    # LaPrele stood 15 miles west of Douglas
    if any(abs(x["lat"] - 42.73) < .06 and abs(x["lon"] + 105.61) < .06 for x in sites["dams_high"]["sites"]):
        bad.append("LaPrele Dam, taken down in 2025, is still there")
    if over := {c for c, v in f["waters_germs"]["zips"].items() if v > f["waters_impaired"]["zips"].get(c, 0)}:
        bad.append(f"more waters with germs than waters in trouble in {sorted(over)[:5]}")
    for key, url, where, name in (("streams", STREAMS, IMPAIRED, "streams"), ("lakes", LAKES, IMPAIRED, "lakes"), ("old mining areas", MINES, "1=1", "mines"), ("orphan sites", ORPHANS, "1=1", "orphans"), ("dams", DAMS, HIGH, "dams")):
        server, ours = m.ask(url, where=where, returnCountOnly="true")["count"], len(WY.raw_json(name + ".json"))
        print(f"{key}: {ours:,} here, the server counts {server:,} now")
        if abs(server - ours) > max(4, 0.03 * ours):
            bad.append(f"{key}: the server and the download don't agree")
    # places a person knows: Rock Springs and Hanna sit over old coal mines, Jackson and Powell don't; Cheyenne's Crow Creek has germs
    for z, key, yes in (("82901", "old_mines", True), ("82327", "old_mines", True), ("82435", "old_mines", False), ("82001", "waters_germs", True)):
        if z in zs and (z in f[key]["zips"]) != yes:
            bad.append(f"{z} {'is missing from' if yes else 'should not be in'} {key}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": lambda dest: m.to_app(WY, dest)}[sys.argv[1]](*sys.argv[2:])
