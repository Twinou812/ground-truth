"""Florida's own records. Run after the shared build has made site-data/FL/site/, and after fl_people.py write.

  .venv/bin/python -B -I pipeline-fl/fl.py fetch    # downloads into data/raw/FL-local/<date>/
  .venv/bin/python -B -I pipeline-fl/fl.py build    # writes site-data/FL/local/ (or into the folder in GT_OUT)
  .venv/bin/python -B -I pipeline-fl/fl.py check    # counts everything again another way
  .venv/bin/python -B -I pipeline-fl/fl.py app release/public/data    # puts the shared files and these into the app

What it makes:
- local-facts.json: the state's water areas where a stream, lake, bay or piece of coast misses the state's goals (EPA's copy of the state's 2024 list).
  Florida draws its whole list as areas that also take in the land that drains to the water. There are no lines to measure, so these are counts, not miles.
- local-sites.json: dams where a break could kill someone, and the ones of those rated poor or unsatisfactory (Army Corps of Engineers). No dam is named.

Both are federal open data. Not here, because nobody looked for them yet: the state's own cleanup places, fuel tanks and well tests.
"""
import collections, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import akaz_tools, ky_tools as m  # noqa: E402
akaz_tools.get.__defaults__ = (1,)          # one try: a server that refuses is not asked again

FL = m.State("FL", 32617)      # UTM zone 17 North, meters. In the far west of the Panhandle it is 0.4 percent off, which nobody would see here
EPA = "https://gispub.epa.gov/arcgis/rest/services/OW/ATTAINS_Assessment/MapServer"
AREAS = EPA + "/2"
DAMS = "https://geospatial.sec.usace.army.mil/dls/rest/services/NID/National_Inventory_of_Dams_Public_Service/FeatureServer/0"

# How many rows each had on December 30, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"areas.json": 2813, "dams.json": 104}
CYCLE = 2024
IMPAIRED = "state='FL' AND isimpaired='Y'"
HIGH = "STATE='Florida' AND HAZARD_POTENTIAL='High'"


def sized(name, rows):
    n = SEEN[name]
    if not .8 * n <= len(rows) <= 1.2 * n + 3:
        sys.exit(f"{name}: {len(rows):,} rows now, {n:,} on December 30, 2026. Look before going on")
    return rows


def fetch():
    J = m.as_wkt
    water = ["assessmentunitidentifier", "assessmentunitname", "reportingcycle", "pathogens"]
    pt = lambda url, fields, where="1=1": lambda: m.rows_of(url, fields, where, page=1000, geometry=5)
    take = {
        "dams.json": pt(DAMS, ["FEDERAL_ID", "CONDITION_ASSESSMENT", "LAST_INSPECTION_DATE"], HIGH),
        "areas.json": lambda: J(m.rows_of(AREAS, water, IMPAIRED, page=50, coarse=0.0001)),
    }
    m.fetch(FL, {n: (lambda n=n, f=f: sized(n, f())) for n, f in take.items()})


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


MILE = 1609.344
# pages for people, each opened on December 30, 2026
P_WATERS = "https://floridadep.gov/dear/watershed-assessment-section/content/assessment-lists"
P_DAMS = "https://nid.sec.usace.army.mil/"
BY, POR = "Worked out by Ground Truth from ", "Calculado por Ground Truth con "

# ---------- lakes and streams
def pieces():
    """[(area id, its shape in degrees)], one for each area on the state's list; an area drawn in parts is put together."""
    import shapely
    parts = collections.defaultdict(list)
    for r in FL.raw_json("areas.json"):
        if r["g"]:
            parts[r["assessmentunitidentifier"]].append(shapely.make_valid(shapely.from_wkt(r["g"])))
    return {u: shapely.union_all(gs) for u, gs in parts.items()}


ACRE = 4046.86
def in_zip(part, whole):
    return part >= 100 * ACRE or part >= .1 * whole          # at least 100 acres of it, or a tenth of a small one: less may be only the edge of an outline


def waters():
    import geopandas as gpd
    ar = FL.raw_json("areas.json")
    known("waters, report", {str(r["reportingcycle"]) for r in ar}, {str(CYCLE)})
    known("waters, germs", {str(r["pathogens"]) for r in ar}, {"Cause", "Meeting Criteria", "Insufficient Information", "None", "Observed Effect"})
    one = pieces()
    g = gpd.GeoDataFrame({"unit": list(one)}, geometry=list(one.values()), crs=4326).to_crs(32617)
    whole = g.set_index("unit").geometry.area
    j = gpd.overlay(g, m.zones(FL)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.area
    germ = {r["assessmentunitidentifier"] for r in ar if r["pathogens"] == "Cause"}
    bad, germs = collections.Counter(), collections.Counter()
    for (u, c), part in j.groupby(["unit", "zcta"]).part.sum().items():
        if in_zip(part, whole[u]):
            bad[str(c)] += 1
            germs[str(c)] += u in germ
    germs = +germs
    print(f"water areas on the list: {len(one):,}, {len(germ):,} for germs; in {len(bad)} ZIP code areas, for germs in {len(germs)}")
    src = (BY + f"the state's {CYCLE} list, on EPA's map. The state's 2026 report isn't on that map yet. Read on December 30, 2026.", POR + f"la lista de {CYCLE} de Florida, en el mapa de la EPA. El informe del estado de 2026 todavía no está en ese mapa. Leída el 30 de diciembre de 2026.")
    return [
        m.fact("waters_impaired", "nearby", P_WATERS, dict(bad),
            ({"one": "1 water area that reaches into this ZIP code falls short of the state's goals.", "many": "{n} water areas that reach into this ZIP code fall short of the state's goals."},
             "Each one is a stream, lake, bay or piece of coast, drawn with the land that drains to it. So the water itself may be a few miles away. Each misses for at least one use, like swimming, fish life or eating the fish. This isn't about your tap.", src[0]),
            ({"one": "1 zona de agua que llega a este código postal no cumple las metas del estado.", "many": "{n} zonas de agua que llegan a este código postal no cumplen las metas del estado."},
             "Cada una es un arroyo, lago, bahía o parte de la costa, dibujada junto con la tierra que desagua ahí. Así que el agua puede estar a unas millas. Cada una falla en al menos un uso, como nadar, la vida de los peces o comer el pescado. No se trata del agua de su llave.", src[1])),
        m.fact("waters_germs", "nearby", P_WATERS, dict(germs),
            ({"one": "The state found too many germs in 1 water area that reaches into this ZIP code.", "many": "The state found too many germs in {n} water areas that reach into this ZIP code."},
             "These germs point to waste from people or animals. Keep river, creek and canal water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it.", src[0]),
            ({"one": "El estado encontró demasiados gérmenes en 1 zona de agua que llega a este código postal.", "many": "El estado encontró demasiados gérmenes en {n} zonas de agua que llegan a este código postal."},
             "Estos gérmenes son señal de desechos de personas o animales. No deje que el agua de ríos, arroyos y canales le entre a la boca ni a heridas, sobre todo después de la lluvia, y lávese las manos después de tocarla.", src[1]))]


# ---------- dams
RATINGS = {"Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated", "Not Available", "None", ""}
WEAK = {"Poor", "Unsatisfactory"}


def placed(name, rows, miles=0.5):
    """Points for local-sites.json, each with the ZIP code area it is in."""
    ok = m.usable(FL)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(FL, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    return sorted(({"lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use), key=lambda x: (x["lat"], x["lon"]))


def dams():
    rows = FL.raw_json("dams.json")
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
    day = FL.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    b, d = m.parts(waters, dams)
    facts = m.write(FL, b, d, [src(f"EPA ATTAINS, Florida's {CYCLE} Integrated Report", AREAS), src("U.S. Army Corps of Engineers, National Inventory of Dams", DAMS)],
        f"Read on {day}. A water area counts for a ZIP code with 100 acres of it or a tenth of it. A point in no ZIP code area counts for the closest one within half a mile. No dam is named.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts)


# ---------- check: other code
def check():
    import shapely, collections as C
    bad, f = m.plain_checks(FL, forbidden=("NAME", "OTHER_NAMES", "OWNER"))
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    bad = m.only_our_phones(FL, bad, set())
    r = m.rings(FL)
    poly = {c: shapely.make_valid(shapely.MultiPolygon([(p[0], p[1:]) for p in ps if len(p[0]) > 3])) for c, ps in r.items()}
    codes, tree = list(poly), shapely.STRtree(list(poly.values()))

    def compare(key, again, room):
        have = f[key]["zips"]
        off = {c: (have.get(c, 0), round(again.get(c, 0), 2)) for c in {*have, *again} if abs(have.get(c, 0) - again.get(c, 0)) > room(max(have.get(c, 0), again.get(c, 0)))}
        print(f"{key}: {len(have)} ZIP code areas, {sum(have.values()):,} in all; counted again {sum(again.values()):,.0f}; {len(off)} differ {dict(list(off.items())[:6])}")
        if off:
            bad.append(f"{key}: {len(off)} areas differ: {dict(list(off.items())[:10])}")

    # places a person knows: the Miami River and the Hillsborough River below the dam are on the list for germs
    for z in ("33125", "33602"):
        if z not in f["waters_germs"]["zips"]:
            bad.append(f"{z} is missing from waters_germs")
    # water areas, cut in degrees, with acres by the formula for a globe
    from math import cos, radians
    germ, got, sick = {x["assessmentunitidentifier"] for x in FL.raw_json("areas.json") if x["pathogens"] == "Cause"}, C.Counter(), C.Counter()
    for u, g in pieces().items():
        size = 111320 ** 2 * cos(radians(g.centroid.y))
        for k in tree.query(g, predicate="intersects"):
            part = shapely.intersection(g, tree.geometries[k]).area
            if part * size >= 100 * 4046.86 or part >= .1 * g.area:
                got[codes[k]] += 1
                sick[codes[k]] += u in germ
    compare("waters_impaired", got, lambda n: max(1, .05 * n))
    compare("waters_germs", +sick, lambda n: max(1, .05 * n))

    sites = {g["key"]: g["sites"] for g in json.loads((FL.out / "local-sites.json").read_text())["groups"]}
    if set(sites) != {"dams_high", "dams_poor"} or any("name" in x for v in sites.values() for x in v):
        bad.append(f"local-sites.json: other groups than expected, or a name: {sorted(sites)}")
    at = lambda k: {(x["lat"], x["lon"]) for x in sites[k]}
    if not at("dams_poor") < at("dams_high"):
        bad.append("a dam rated poor isn't among the ones where a break could kill")
    wrong = [x for v in sites.values() for x in v for c in x.get("zips", []) if poly[c].distance(shapely.Point(x["lon"], x["lat"])) > .01]
    print(f"dams: {len(sites['dams_high'])}, {len(sites['dams_poor'])} of them rated poor or unsatisfactory, {len(wrong)} not where they say")
    if wrong:
        bad.append(f"dams: {wrong[:3]}")
    for part, whole in (("waters_germs", "waters_impaired"),):
        if over := {c for c, v in f[part]["zips"].items() if v > f[whole]["zips"].get(c, 0)}:
            bad.append(f"more in {part} than in {whole}: {sorted(over)[:5]}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


def app(dest):
    m.to_app(FL, dest)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": app}[sys.argv[1]](*sys.argv[2:])
