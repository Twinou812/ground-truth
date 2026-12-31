"""Pennsylvania's own records. Run after the shared build has made site-data/PA/site/.

  .venv/bin/python -I pipeline-pa/pa.py fetch    # downloads into data/raw/PA-local/<date>/
  .venv/bin/python -I pipeline-pa/pa.py build    # writes site-data/PA/local/ (or into the folder in GT_OUT)
  .venv/bin/python -I pipeline-pa/pa.py check    # counts everything again another way
  .venv/bin/python -I pipeline-pa/pa.py app release/public/data    # puts the shared files and these into the app

What it makes:
- local-facts.json, one number for a ZIP code area: miles of streams in trouble (all, for germs, and for old mine water), lakes in trouble, land over or near mapped mines, old mine
  hazards not marked as fixed, big shale gas wells, other working oil and gas wells, old wells with no plug on record, state cleanups with groundwater.
- local-sites.json: dams where a break could kill someone, and the ones of those whose last inspection rated them poor or unsatisfactory.

It needs ky_tools.py and akaz_tools.py beside it (Kentucky's, unchanged), and geopandas, which is in the server's .venv.

Privacy: every field asked for is named here, and none holds a person's or a company's name, street or phone. The state's layers do have such fields (OPERATOR, WELL_NAME, CLIENT_NAME,
SF_NAME, TANK_OWNER_NAME): never ask these servers for outFields=*. No well, mine, dam or cleanup gets a name in the report.
"""
import collections, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ky_tools as m  # noqa: E402

PA = m.State("PA", 32618)      # UTM zone 18 North, meters. At the Ohio line it is 0.3 percent off, which is 8 feet in half a mile
DEP = "https://gis.dep.pa.gov/depgisprd/rest/services"
MAP = DEP + "/emappa/eMapPA_External_Extraction/MapServer"
EPA = "https://gispub.epa.gov/arcgis/rest/services/OW/ATTAINS_Assessment/MapServer"
STREAMS, LAKES = EPA + "/1", EPA + "/2"
DRAINAGE = MAP + "/107"
MINED = DEP + "/MineSubsidenceInsurance/MSI_SubsidenceRiskMiningConfirmed/MapServer/0"
AML_POINTS, AML_AREAS = MAP + "/23", MAP + "/51"
SHALE, WELLS, OLD_WELLS = MAP + "/53", MAP + "/54", MAP + "/62"
CLEANUPS = MAP + "/18"
DAMS = "https://geospatial.sec.usace.army.mil/dls/rest/services/NID/National_Inventory_of_Dams_Public_Service/FeatureServer/0"

# How many rows each had on December 29, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"streams.json": 61043, "lakes.json": 101, "drainage.json": 12950, "mined.json": 34, "aml-points.json": 13041, "aml-areas.json": 22434, "shale.json": 13871, "wells.json": 91032,
        "old-wells.json": 27465, "cleanups.json": 5452, "dams.json": 788}
SMALL = {"mined.json": .6}
CYCLE = 2026
IMPAIRED = "state='PA' AND isimpaired='Y'"
MINE_WATER = "SOURCE_CAUSE LIKE '%MINE DRAINAGE%'"
WORKING = "WELL_STATUS='Active'"
HIGH = "STATE='Pennsylvania' AND HAZARD_POTENTIAL='High'"


def sized(name, rows):
    n, room = SEEN[name], SMALL.get(name, .2)
    if not (1 - room) * n <= len(rows) <= (1 + room) * n + 3:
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
    water = ["assessmentunitidentifier", "reportingcycle", "pathogens"]
    hazard = ["SF_ID", "SF_STATUS", "SF_PRIORITY", "SF_TYPE"]
    pt = lambda url, fields, where="1=1": lambda: m.rows_of(url, fields, where, page=1000, geometry=5)
    take = {
        "mined.json": lambda: J(m.rows_of(MINED, ["ID", "DESCRIPTION"], page=5, coarse=0.0001)),
        "aml-points.json": pt(AML_POINTS, hazard),
        "aml-areas.json": lambda: J(m.rows_of(AML_AREAS, hazard, page=1000, coarse=0.0001)),
        "shale.json": pt(SHALE, ["PERMIT_NUMBER"], WORKING),
        "old-wells.json": pt(OLD_WELLS, ["PERMIT_NUMBER", "WELL_STATUS", "DATE_PLUGGED"]),
        "cleanups.json": pt(CLEANUPS, ["PRIMARY_FACILITY_ID", "SITE_STATUS", "SUB_FACILITY_STATUS"]),
        "drainage.json": lambda: J(lines(DRAINAGE, ["INT_ASSESSMENT_UNIT_ID", "COMID", "SOURCE_CAUSE"], MINE_WATER, 1000)),
        "wells.json": pt(WELLS, ["PERMIT_NUMBER"], WORKING),
        "dams.json": lambda: m.rows_of(DAMS, ["NIDID", "CONDITION_ASSESSMENT", "CONDITION_ASSESS_DATE"], HIGH, page=1000, geometry=5),
        "lakes.json": lambda: J(m.rows_of(LAKES, water, IMPAIRED, page=50, coarse=0.0001)),
        "streams.json": lambda: J(lines(STREAMS, water, IMPAIRED, 2000)),
    }
    m.fetch(PA, {n: (lambda n=n, f=f: sized(n, f())) for n, f in take.items()})



def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


MILE = 1609.344
# pages for people
P_WATERS = "https://www.pa.gov/agencies/dep/programs-and-services/water/clean-water/water-quality/integrated-water-report"
P_MINED = "https://gis.dep.pa.gov/msiRisk/"
P_AML = "https://www.pa.gov/agencies/dep/programs-and-services/mining/abandoned-mine-reclamation"
P_GAS = "https://gis.dep.pa.gov/PaOilAndGasMapping/"
P_OLD = "https://www.pa.gov/agencies/dep/programs-and-services/oil-and-gas/legacy-wells"
P_CLEAN = "https://www.pa.gov/agencies/dep/programs-and-services/land/land-recycling-program"
P_DAMS = "https://nid.sec.usace.army.mil/"
# The only phone numbers these files may hold, each an office's own line on a state page read on December 29, 2026
MSI_LINE, SPILL_LINE = "888-357-2674", "1-800-541-2050"
BY, POR = "Worked out by Ground Truth from ", "Calculado por Ground Truth con "
A, A_ES = "the Pennsylvania Department of Environmental Protection", "del Departamento de Protección Ambiental de Pensilvania"


# ---------- lakes and streams
def miles_in(rows):
    """{ZIP code area: miles of these lines in it}. A line that is there twice counts once."""
    import geopandas as gpd
    one = list({r["g"]: r for r in rows if r["g"]}.values())
    j = gpd.overlay(m.frame(PA, one, kind="LineString")[["id", "geometry"]], m.zones(PA)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.length / MILE
    return {str(c): float(v) for c, v in j.groupby("zcta").part.sum().items()}


def whole_miles(got):
    return {c: max(1, round(v)) for c, v in got.items() if v >= .25}          # under a quarter of a mile may be only the edge of an outline


def waters():
    import geopandas as gpd
    st, lk = PA.raw_json("streams.json"), PA.raw_json("lakes.json")
    known("lakes and streams, report", {str(r["reportingcycle"]) for r in st + lk}, {str(CYCLE)})
    known("lakes and streams, germs", {str(r["pathogens"]) for r in st + lk}, {"Cause", "Meeting Criteria", "None"})
    dr = PA.raw_json("drainage.json")
    bad, germs, mine = miles_in(st), miles_in([r for r in st if r["pathogens"] == "Cause"]), miles_in(dr)
    g = m.frame(PA, lk, ("assessmentunitidentifier",)).rename(columns={"assessmentunitidentifier": "unit"})
    whole = g.geometry.area.groupby(g.unit).sum()
    j = gpd.overlay(g[["unit", "geometry"]], m.zones(PA)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.area
    lakes = collections.defaultdict(set)
    for (u, c), part in j.groupby(["unit", "zcta"]).part.sum().items():
        if part >= 40469 or part >= .1 * whole[u]:          # at least 10 acres of a lake, or a tenth of a small one
            lakes[str(c)].add(u)
    print(f"streams in trouble: {sum(bad.values()):,.0f} miles in {len(bad)} ZIP code areas; for germs {sum(germs.values()):,.0f}; for old mine water {sum(mine.values()):,.0f} in {len(mine)}; lakes in {len(lakes)}")
    src = (BY + A + f"'s {CYCLE} report on lakes and streams, on EPA's map.", POR + f"el informe de {CYCLE} sobre lagos y arroyos " + A_ES + ", en el mapa de la EPA.")
    own = (BY + A + "'s map of streams that fall short.", POR + "el mapa " + A_ES + " de arroyos que no cumplen las metas.")
    return [
        m.fact("streams_impaired", "nearby", P_WATERS, whole_miles(bad),
            ({"one": "About 1 mile of river or stream in this ZIP code area falls short of the state's goals.", "many": "About {n} miles of river and stream in this ZIP code area fall short of the state's goals."},
             "Each stretch fails for at least one use, like fish life or swimming. This isn't about your tap. Common reasons in Pennsylvania are dirt washed off fields and streets, and old mine water.", src[0]),
            ({"one": "Cerca de 1 milla de río o arroyo en la zona de este código postal no cumple las metas del estado.", "many": "Cerca de {n} millas de ríos y arroyos en la zona de este código postal no cumplen las metas del estado."},
             "Cada tramo falla en al menos un uso, como la vida de los peces o nadar. No se trata del agua de su llave. Las razones comunes en Pensilvania son la tierra que la lluvia arrastra de campos y calles, y el agua de minas viejas.", src[1])),
        m.fact("streams_germs", "nearby", P_WATERS, whole_miles(germs),
            ({"one": "The state found too many germs from waste in about 1 mile of river or stream in this ZIP code area.", "many": "The state found too many germs from waste in about {n} miles of river and stream in this ZIP code area."},
             "They come from the waste of people or animals. Keep river and creek water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it.", src[0]),
            ({"one": "El estado encontró demasiados gérmenes de desechos en cerca de 1 milla de río o arroyo de la zona de este código postal.", "many": "El estado encontró demasiados gérmenes de desechos en cerca de {n} millas de ríos y arroyos de la zona de este código postal."},
             "Vienen de los desechos de personas o animales. No deje que el agua de ríos y arroyos le entre a la boca ni a heridas, sobre todo después de la lluvia, y lávese las manos después de tocarla.", src[1])),
        m.fact("streams_mine_water", "nearby", P_WATERS, whole_miles(mine),
            ({"one": "The state lists old mine water as a cause of trouble in about 1 mile of stream in this ZIP code area.", "many": "The state lists old mine water as a cause of trouble in about {n} miles of stream in this ZIP code area."},
             "Water that runs through old mines can come out sour and full of iron (Fe) and other metals. It often stains rocks orange. Don't drink from a stream or spring like that, and keep children and dogs out of it. If you have a well nearby, test it for metals.", own[0]),
            ({"one": "El estado anota el agua de minas viejas como causa de problemas en cerca de 1 milla de arroyo de la zona de este código postal.", "many": "El estado anota el agua de minas viejas como causa de problemas en cerca de {n} millas de arroyos de la zona de este código postal."},
             "El agua que pasa por minas viejas puede salir ácida y con mucho hierro (Fe) y otros metales. Muchas veces mancha las piedras de color naranja. No tome de un arroyo o manantial así, y no deje entrar a niños ni perros. Si tiene un pozo cerca, analícelo para metales.", own[1])),
        m.fact("lakes_impaired", "nearby", P_WATERS, {c: len(v) for c, v in lakes.items()},
            ({"one": "1 lake in this ZIP code area falls short of the state's goals.", "many": "{n} lakes in this ZIP code area fall short of the state's goals."},
             "A lake can fail for fish that aren't fit to eat often, for too much plant food in the water, or for another use. This isn't about your tap. Check the state's fish advice before you eat what you catch.", src[0]),
            ({"one": "1 lago en la zona de este código postal no cumple las metas del estado.", "many": "{n} lagos en la zona de este código postal no cumplen las metas del estado."},
             "Un lago puede fallar por peces que no conviene comer seguido, por demasiados nutrientes en el agua o por otro uso. No se trata del agua de su llave. Revise los consejos del estado sobre el pescado antes de comer lo que pesque.", src[1]))]


# ---------- points: how many in each ZIP code area
def per_zip(what, rows, key):
    """{ZIP code area: how many}, each number once. A point in no area counts for the closest one within half a mile."""
    ok, one = m.usable(PA), {}
    for r in rows:
        one.setdefault(r[key], r)
    use = [(k, float(r["lat"]), float(r["lon"])) for k, r in one.items() if ok(r["lat"], r["lon"])]
    z = {c: len(v) for c, v in m.by_zip(PA, use).items()}
    print(f"{what}: {len(rows):,} rows, {len(one):,} different, {len(one) - len(use)} with no usable place, {sum(z.values()):,} in {len(z)} ZIP code areas, most in {sorted(z.items(), key=lambda x: -x[1])[:5]}")
    return z


DANGER = {"Health or Safety Impact", "Extreme Health or Safety Impact"}
AML_WORDS = {"Abandoned", "Reclamation Complete"}
PRIORITIES = DANGER | {"Environmental Impact", "Priority has not been determined", "No Priority assigned", "Priority B Water Supplies (WS)", "None", ""}


def hazards():
    """Old mine hazards that the state's list doesn't mark as done, as points: [{SF_ID, lat, lon}]"""
    import shapely
    rows = PA.raw_json("aml-points.json"), PA.raw_json("aml-areas.json")
    known("old mines, status", {str(r["SF_STATUS"]) for x in rows for r in x}, AML_WORDS)
    known("old mines, priority", {str(r["SF_PRIORITY"]) for x in rows for r in x}, PRIORITIES)
    out = []
    for r in rows[0] + rows[1]:
        if r["SF_STATUS"] == "Abandoned" and r["SF_PRIORITY"] in DANGER:
            if "g" in r:
                if not r["g"]:
                    continue
                p = shapely.make_valid(shapely.from_wkt(r["g"])).representative_point()
                r = {**r, "lat": p.y, "lon": p.x}
            out.append(r)
    return out


def mines():
    land = m.share(PA, m.frame(PA, PA.raw_json("mined.json")))
    part = {c: max(1, round(100 * v)) for c, v in land.items() if v >= .005}
    print(f"land over or near mapped mines: {len(part)} ZIP code areas, {sum(v >= 50 for v in part.values())} with half or more")
    old = per_zip("old mine hazards", hazards(), "SF_ID")
    return [
        m.fact("mined_land", "safe", P_MINED, part,
            ("About {n}% of the land in this ZIP code area is over or near an old or working mine that the state has on record.",
             f"The ground over a mine can sink, sometimes many years later. That is rare for any one house. Normal home insurance usually leaves it out. The state sells its own policy: {MSI_LINE}. The state's map lets you look up one address. Mines nobody mapped aren't counted.", BY + A + "'s map of where the ground could sink from mining, for coal and clay mines."),
            ("Cerca del {n}% del terreno en la zona de este código postal está sobre una mina vieja o activa que el estado tiene registrada, o cerca de una.",
             f"El suelo sobre una mina puede hundirse, a veces muchos años después. Para una casa en particular, eso es raro. El seguro normal de casa casi nunca lo cubre. El estado vende su propia póliza: {MSI_LINE}. En el mapa del estado puede buscar una dirección. Las minas que nadie puso en un mapa no se cuentan.", POR + "el mapa " + A_ES + " de dónde el suelo podría hundirse por minas de carbón y arcilla.")),
        m.fact("old_mine_hazards", "safe", P_AML, old,
            ({"one": "The state's list has 1 old mine hazard in this ZIP code area that isn't marked as fixed.", "many": "The state's list has {n} old mine hazards in this ZIP code area that aren't marked as fixed."},
             "These are spots the state rates as a danger to health or safety, such as open shafts, high rock walls, waste piles or sinking ground. Some may have been worked on since. Stay out of old mines and off old mine land, and tell children why.", BY + A + "'s list of abandoned mine lands."),
            ({"one": "La lista del estado tiene 1 peligro de minas viejas en la zona de este código postal que no está marcado como arreglado.", "many": "La lista del estado tiene {n} peligros de minas viejas en la zona de este código postal que no están marcados como arreglados."},
             "Son puntos que el estado califica como un peligro para la salud o la seguridad, como pozos de mina abiertos, paredes altas de roca, montones de desechos o suelo que se hunde. Puede que ya se haya trabajado en algunos. No entre a minas viejas ni a sus terrenos, y explique a los niños por qué.", POR + "la lista " + A_ES + " de terrenos de minas abandonadas."))]


def gas():
    shale = per_zip("shale gas wells", PA.raw_json("shale.json"), "PERMIT_NUMBER")
    small = per_zip("other working wells", PA.raw_json("wells.json"), "PERMIT_NUMBER")
    rows = PA.raw_json("old-wells.json")
    known("old wells, status", {str(r["WELL_STATUS"]) for r in rows}, {"DEP Abandoned List", "DEP Orphan List", "Abandoned"})
    left = [r for r in rows if not r["DATE_PLUGGED"]]
    print(f"old wells: {len(rows) - len(left)} of {len(rows):,} have a day they were plugged and are left out")
    old = per_zip("old wells", left, "PERMIT_NUMBER")
    src = (BY + A + "'s list of oil and gas wells.", POR + "la lista " + A_ES + " de pozos de petróleo y gas.")
    return [
        m.fact("shale_wells", "nearby", P_GAS, shale,
            ({"one": "The state lists 1 active shale gas well in this ZIP code area.", "many": "The state lists {n} active shale gas wells in this ZIP code area."},
             f"These are the big wells that use fracking. Several often share one pad. If you have a water well nearby, get it tested, and keep the result. If your water changes, or you see or smell a problem at a well, call the state at any hour: {SPILL_LINE}.", src[0]),
            ({"one": "El estado tiene en su lista 1 pozo activo de gas de esquisto en la zona de este código postal.", "many": "El estado tiene en su lista {n} pozos activos de gas de esquisto en la zona de este código postal."},
             f"Son los pozos grandes que usan la fracturación hidráulica (fracking). Muchas veces hay varios en un mismo sitio. Si tiene un pozo de agua cerca, mándelo analizar y guarde el resultado. Si su agua cambia, o si ve o huele un problema en un pozo, llame al estado a cualquier hora: {SPILL_LINE}.", src[1])),
        m.fact("other_wells", "nearby", P_GAS, small,
            ({"one": "The state lists 1 other active oil or gas well in this ZIP code area.", "many": "The state lists {n} other active oil and gas wells in this ZIP code area."},
             "These are smaller wells, and many are old. Some no longer make much oil or gas. The number says nothing about how well one is kept.", src[0]),
            ({"one": "El estado tiene en su lista 1 pozo activo más de petróleo o gas en la zona de este código postal.", "many": "El estado tiene en su lista {n} pozos activos más de petróleo y gas en la zona de este código postal."},
             "Son pozos más chicos, y muchos son viejos. Algunos ya casi no producen. El número no dice nada de qué tan bien se cuida cada uno.", src[1])),
        m.fact("old_wells", "nearby", P_OLD, old,
            ({"one": "The state lists 1 abandoned oil or gas well in this ZIP code area with no plug on record.", "many": "The state lists {n} abandoned oil and gas wells in this ZIP code area with no plug on record."},
             f"An old well that was never sealed can leak gas or let salty water into the ground. The state says many more were never listed. If you find a pipe or a hole that bubbles, hisses or smells, keep flames away, move off, and call: {SPILL_LINE}.", src[0]),
            ({"one": "El estado tiene en su lista 1 pozo abandonado de petróleo o gas en la zona de este código postal, sin registro de que se haya sellado.", "many": "El estado tiene en su lista {n} pozos abandonados de petróleo y gas en la zona de este código postal, sin registro de que se hayan sellado."},
             f"Un pozo viejo que nunca se selló puede dejar escapar gas o meter agua salada al subsuelo. El estado dice que hay muchos más que nunca se anotaron. Si encuentra un tubo o un hoyo que burbujea, silba o huele, aleje cualquier llama, retírese y llame: {SPILL_LINE}.", src[1]))]


def cleanups():
    z = per_zip("cleanups with groundwater", PA.raw_json("cleanups.json"), "PRIMARY_FACILITY_ID")
    return [m.fact("groundwater_cleanups", "nearby", P_CLEAN, z,
        ({"one": "The state's cleanup program lists 1 place in this ZIP code area where groundwater is or was part of the cleanup.", "many": "The state's cleanup program lists {n} places in this ZIP code area where groundwater is or was part of the cleanup."},
         "Owners clean up old spills under this program, and many are done. The map doesn't say which, or how far anything spread. City water is tested on its own. If you use a well near one, ask the state's regional office what is known.", BY + A + "'s map of land recycling cleanups."),
        ({"one": "El programa de limpieza del estado tiene en su lista 1 lugar en la zona de este código postal donde el agua subterránea es o fue parte de la limpieza.", "many": "El programa de limpieza del estado tiene en su lista {n} lugares en la zona de este código postal donde el agua subterránea es o fue parte de la limpieza."},
         "En este programa los dueños limpian derrames viejos, y muchos ya terminaron. El mapa no dice cuáles, ni hasta dónde llegó la contaminación. El agua de la ciudad se analiza aparte. Si usa un pozo cerca de uno, pregunte a la oficina regional del estado qué se sabe.", POR + "el mapa " + A_ES + " de limpiezas de terrenos."))]


# ---------- dams
RATINGS = {"Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated", "Not Available", "None", ""}
WEAK = {"Poor", "Unsatisfactory"}


def placed(name, rows, miles=0.5):
    """Points for local-sites.json, each with the ZIP code area it is in."""
    ok = m.usable(PA)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(PA, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    return sorted(({"lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use), key=lambda x: (x["lat"], x["lon"]))


def dams():
    rows = PA.raw_json("dams.json")
    known("dams, rating", {str(r["CONDITION_ASSESSMENT"] or "").strip() for r in rows}, RATINGS)
    rows = list({(r["NIDID"], r["lat"], r["lon"]): r for r in rows}.values())
    weak = [r for r in rows if str(r["CONDITION_ASSESSMENT"] or "").strip() in WEAK]
    act = "Ask your county emergency manager if your home is in a dam's flood path, and sign up for alerts. If you're told to leave, go to high ground right away."
    haz = "Pregunte a la oficina de emergencias de su condado si su casa está en el camino del agua, e inscríbase para recibir alertas. Si le dicen que salga, vaya de inmediato a un lugar alto."
    group = lambda key, en, es, note, nota, rows: {"key": key, "section": "safe", "miles": 5, "url": P_DAMS,
        "en": {"title": f"{en}, within {{mi}} miles:", "title_zip": f"{en}, in this ZIP code area or within {{mi}} miles of its middle:", "item": "{miles} miles away", "note": note,
               "source": "U.S. Army Corps of Engineers, National Inventory of Dams."},
        "es": {"title": f"{es}, a {{mi}} millas o menos:", "title_zip": f"{es}, en la zona de este código postal o a {{mi}} millas o menos de su centro:", "item": "a {miles} millas", "note": nota,
               "source": "Cuerpo de Ingenieros del Ejército de EE. UU., Inventario Nacional de Presas."},
        "sites": placed(key, rows)}
    return [group("dams_high", "Dams where a break could kill someone", "Presas donde una rotura podría matar a alguien",
                  "That's about who lives below the dam. It doesn't mean that the dam is weak, and being close doesn't mean you're below it. " + act + " We leave out names, because some dams carry a family's name.",
                  "Eso depende de quién vive río abajo de la presa. No quiere decir que la presa sea débil, y estar cerca no quiere decir que usted viva río abajo. " + haz + " No ponemos nombres, porque algunas presas llevan el apellido de una familia.", rows),
            group("dams_poor", "Dams like that rated poor or unsatisfactory at their last listed inspection", "Presas de ese tipo calificadas como malas o no satisfactorias en su última inspección de la lista",
                  "The federal list says a safety problem was found. It may have been worked on since, and some of these inspections are years old. " + act,
                  "La lista federal dice que se encontró un problema de seguridad. Puede que ya se haya trabajado en él, y algunas de estas inspecciones son de hace años. " + haz, weak)]


def build():
    day = PA.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    a, b, c, d, e = m.parts(waters, mines, gas, cleanups, dams)
    w = "Pennsylvania DEP, "
    facts = m.write(PA, [*a, *b, *c, *d], e, [src(f"EPA ATTAINS, Pennsylvania's {CYCLE} Integrated Report", STREAMS), src(w + "non-attaining streams", DRAINAGE), src(w + "mine subsidence risk, mining confirmed", MINED),
        src(w + "abandoned mine land features", AML_POINTS), src(w + "unconventional wells", SHALE), src(w + "conventional wells", WELLS), src(w + "abandoned and orphaned wells", OLD_WELLS),
        src(w + "land recycling cleanup locations, groundwater", CLEANUPS), src("U.S. Army Corps of Engineers, National Inventory of Dams", DAMS)],
        f"Read on {day}. Miles of stream are measured inside each ZIP code area. A point in no area is counted for the closest one within half a mile. No well, mine, dam or cleanup is named.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts)


# ---------- check: other code
def check():
    import shapely, shapely.ops, collections as C
    bad, f = m.plain_checks(PA, forbidden=("OPERATOR", "WELL_NAME", "CLIENT_NAME", "SF_NAME", "OWNER"))
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    bad = m.only_our_phones(PA, bad, {MSI_LINE, SPILL_LINE, SPILL_LINE[2:]})
    r = m.rings(PA)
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
    compare("shale_wells", spots(PA.raw_json("shale.json"), "PERMIT_NUMBER"), near)
    compare("other_wells", spots(PA.raw_json("wells.json"), "PERMIT_NUMBER"), near)
    compare("old_wells", spots([x for x in PA.raw_json("old-wells.json") if not x["DATE_PLUGGED"]], "PERMIT_NUMBER"), near)
    compare("groundwater_cleanups", spots(PA.raw_json("cleanups.json"), "PRIMARY_FACILITY_ID"), near)
    compare("old_mine_hazards", spots(hazards(), "SF_ID"), near)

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
    st = PA.raw_json("streams.json")
    mile = lambda n: max(1.01, .02 * n)
    compare("streams_impaired", miles(st), mile)
    compare("streams_germs", miles([x for x in st if x["pathogens"] == "Cause"]), mile)
    compare("streams_mine_water", miles(PA.raw_json("drainage.json")), mile)

    # mined land: a grid of points in each area, no cutting of shapes
    def flat(g):          # every plain outline in a shape, however deep it sits
        return [g] if g.geom_type == "Polygon" else [q for p in getattr(g, "geoms", ()) for q in flat(p)]
    small = shapely.STRtree([p for x in PA.raw_json("mined.json") if x["g"] for p in flat(shapely.make_valid(shapely.from_wkt(x["g"])))])
    again = {}
    for c, g in poly.items():
        a, b, x, y = g.bounds
        n = 45
        pts = shapely.points([(a + (x - a) * (i + .5) / n, b + (y - b) * (j + .5) / n) for i in range(n) for j in range(n)])
        shapely.prepare(g)
        pts = pts[shapely.contains(g, pts)]
        if len(pts):
            again[c] = 100 * len(set(small.query(pts, predicate="within")[0])) / len(pts)
    compare("mined_land", {c: v for c, v in again.items() if v > 0}, lambda n: 6)

    sites = {g["key"]: g["sites"] for g in json.loads((PA.out / "local-sites.json").read_text())["groups"]}
    if set(sites) != {"dams_high", "dams_poor"} or any("name" in x for v in sites.values() for x in v):
        bad.append(f"local-sites.json: other groups than expected, or a name: {sorted(sites)}")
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
    # places a person knows: Scranton, Centralia's neighbor Ashland and Washington sit over coal mines, Gettysburg and Philadelphia don't; Dimock and Washington County have shale wells, Lancaster none; Bradford is the old oil town
    for z, key, yes in (("18504", "mined_land", True), ("17921", "mined_land", True), ("15301", "mined_land", True), ("17325", "mined_land", False), ("19103", "mined_land", False), ("18844", "shale_wells", True),
                        ("15301", "shale_wells", True), ("17603", "shale_wells", False), ("16701", "old_wells", True), ("16701", "other_wells", True), ("19103", "old_wells", False)):
        if (z in f[key]["zips"]) != yes:
            bad.append(f"{z} {'is missing from' if yes else 'should not be in'} {key}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


CANT_BE = {"PA4110043": 1_000_000}      # East Taylor Municipal Authority: EPA's file has 30,037,000 ppb of lead for 2000, which is 3 percent lead. A slip in the file.


def lead(folder):
    """Takes out a lead result that can't be real. The report says so in a note (content/states/PA/state.json). Run it again after every rebuild."""
    p = Path(folder) / "water-systems.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    for r in d["rows"]:
        lc = r.get("lead_copper") or {}
        v = lc.get("lead_90th_ppb")
        if v is None or v < 1_000_000:
            continue
        if r["pwsid"] not in CANT_BE:
            sys.exit(f"{r['pwsid']}: {v} ppb of lead can't be right: read it, and say so in a note")
        r["lead_copper"] = None
        print(f"  {r['pwsid']} {r['name']}: {v:,.0f} ppb of lead taken out")
    p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "lead": lead, "app": lambda dest: m.to_app(PA, dest)}[sys.argv[1]](*sys.argv[2:])
