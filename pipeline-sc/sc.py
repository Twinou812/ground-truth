"""South Carolina's own records. Run after the shared build has made site-data/SC/site/, and after sc_people.py write.

  .venv/bin/python -I pipeline-sc/sc.py fetch    # downloads into data/raw/SC-local/<date>/
  .venv/bin/python -I pipeline-sc/sc.py build    # writes site-data/SC/local/ (or into the folder in GT_OUT)
  .venv/bin/python -I pipeline-sc/sc.py check    # counts everything again another way
  .venv/bin/python -I pipeline-sc/sc.py app release/public/data    # puts the shared files and these into the app

What it makes:
- local-facts.json, one number for a ZIP code area: spots where the state found too many germs for swimming, how much of the area's coast water is closed for picking shellfish, and hog, poultry and other
  animal farms with a permit in effect.
- local-sites.json: dams where a break could kill someone, and the ones of those rated poor or unsatisfactory.

It needs ky_tools.py and akaz_tools.py beside it (Kentucky's, unchanged), and geopandas, which is in the server's .venv.

South Carolina's list of waters in trouble is a list of sampling spots, not of miles or drainage areas. So the lines here count spots.

The state's layers come from the map server of the S.C. Department of Environmental Services. Its open data page says the data "is intended for public use" and gives no warranty. The page asks for no
credit line; the app credits the department in the line itself and in About.

Privacy: every field asked for is named here, and none holds a person's or a company's name, street or phone. The farm layer has the farm's name and address (SiteName, SiteAddr), and the Army Corps' dam
list has names of dams and kinds of owners: never ask for outFields=*. The list of waters describes each spot in words, and some name a person's dock or bridge: DESCRIPT is never asked for. The state's
layer of private wells tested for PFAS is never used. No farm, stream or dam gets a name in the report.
"""
import collections, json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ky_tools as m  # noqa: E402

SC = m.State("SC", 32617)      # UTM zone 17 North, meters
G = "https://gis.des.sc.gov/gisserver/rest/services/water/"
SPOTS, SHELL, FARMS = G + "Water_Assessments/MapServer/2", G + "Water_Assessments/MapServer/15", G + "Water_Permits_ePermitting/MapServer/8"
DAMS = "https://geospatial.sec.usace.army.mil/dls/rest/services/NID/National_Inventory_of_Dams_Public_Service/FeatureServer/0"

# How many rows each had on December 30, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"spots.json": 305, "shellfish.json": 711, "farms.json": 879, "dams.json": 679}
SWIM = "STATUS='IMPAIRED' AND USE_ LIKE '%REC%' AND (ECOLI='ECOLI' OR ENTERO='ENTERO' OR FC='FC')"
ON = "PrmtRefPrmtStatDescr='In Effect'"
HIGH = "STATE='South Carolina' AND HAZARD_POTENTIAL='High'"


def sized(name, rows):
    n = SEEN[name]
    if not .8 * n <= len(rows) <= 1.2 * n + 3:
        sys.exit(f"{name}: {len(rows):,} rows now, {n:,} on December 30, 2026. Look before going on")
    return rows


def fetch():
    take = {
        "dams.json": lambda: m.rows_of(DAMS, ["FEDERAL_ID", "CONDITION_ASSESSMENT", "LAST_INSPECTION_DATE"], HIGH, page=1000, geometry=5),
        "spots.json": lambda: m.rows_of(SPOTS, ["STATION", "IMPAIRMENT", "USE_"], SWIM, page=1000, geometry=5),
        "shellfish.json": lambda: m.as_wkt(m.rows_of(SHELL, ["C2026"], "1=1", page=100, coarse=0.00005)),
        "farms.json": lambda: m.rows_of(FARMS, ["PrmtPrmtNum", "PrmtPrmtTypeDescr", "PrmtRefPrmtCatgDescr"], ON + " AND PrmtRefPrmtCatgDescr LIKE 'WTR-Agricultural Facility%'", page=1000, geometry=5),
    }
    m.fetch(SC, {n: (lambda n=n, f=f: sized(n, f())) for n, f in take.items()})


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


# pages for people, each opened on December 30, 2026
D = "https://des.sc.gov/programs/bureau-water/"
P_SPOTS, P_SHELL, P_FARMS = D + "south-carolina-303d-list-impaired-waters-tmdls", D + "aquatic-science/shellfish-monitoring-program-overview/shellfish-management-areas-and-classification-system", D + "agricultural-permits"
P_DAMS = "https://nid.sec.usace.army.mil/"
SHELL_LINE, SPILL_LINE = "1-800-285-1618", "888-481-0125"
BY, POR = "Worked out by Ground Truth from ", "Calculado por Ground Truth con "
A, A_ES = "the S.C. Department of Environmental Services", "del Departamento de Servicios Ambientales de Carolina del Sur (SCDES)"


def per_zip(what, rows, key):
    """{ZIP code area: how many}, each number once. A point in no area counts for the closest one within half a mile."""
    ok, one = m.usable(SC), {}
    for r in rows:
        one.setdefault(r[key], r)
    use = [(k, float(r["lat"]), float(r["lon"])) for k, r in one.items() if ok(r["lat"], r["lon"])]
    z = {c: len(v) for c, v in m.by_zip(SC, use).items()}
    print(f"{what}: {len(rows):,} rows, {len(one):,} different, {len(one) - len(use)} with no usable place, {sum(z.values()):,} in {len(z)} ZIP code areas, most in {sorted(z.items(), key=lambda x: -x[1])[:5]}")
    return z


# ---------- creeks, rivers, lakes and beaches
GERMS = ("E_COLI", "ENTERO", "FECAL")


def waters():
    rows = SC.raw_json("spots.json")
    known("waters, use", {str(r["USE_"]).strip() for r in rows}, {"REC", "AL/REC", "FISH/REC", "AL/FISH/REC"})
    if odd := [r["STATION"] for r in rows if not any(g in str(r["IMPAIRMENT"]) for g in GERMS)]:
        sys.exit(f"waters: marked for germs, but the reason names none: {odd[:5]}")
    z = per_zip("spots with too many germs", rows, "STATION")
    return [m.fact("spots_germs", "nearby", P_SPOTS, z,
        ({"one": "The state found too many germs for swimming at 1 spot it tests in this ZIP code area.", "many": "The state found too many germs for swimming at {n} spots it tests in this ZIP code area."},
         "These spots are on creeks, rivers, lakes or beaches. The germs point to waste from people or animals. Keep that water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it. "
         "A spot can be missing here because it wasn't tested, or because a cleanup plan for it was already approved. This isn't about your tap.",
         BY + A + ", 2024 list of impaired waters. It uses tests from 2018 to 2022."),
        ({"one": "El estado encontró demasiados gérmenes para nadar en 1 lugar que analiza en la zona de este código postal.", "many": "El estado encontró demasiados gérmenes para nadar en {n} lugares que analiza en la zona de este código postal."},
         "Estos lugares están en arroyos, ríos, lagos o playas. Los gérmenes son señal de desechos de personas o animales. No deje que esa agua le entre a la boca ni a heridas, sobre todo después de la lluvia, y lávese las manos después de tocarla. "
         "Un lugar puede faltar aquí porque no se analizó, o porque ya se aprobó un plan para limpiarlo. No se trata del agua de su llave.",
         POR + "la lista de 2024 de aguas en mal estado " + A_ES + ". Usa pruebas de 2018 a 2022."))]


# ---------- shellfish
CLASSES = {"A", "P", "R"}


def closed_rows():
    rows = [{**r, "piece": i} for i, r in enumerate(SC.raw_json("shellfish.json"))]
    known("shellfish, class in 2026", {str(r["C2026"]) for r in rows}, CLASSES)
    return [r for r in rows if r["C2026"] in ("P", "R")]


def beds(rows):
    """{ZIP code area: how many of these pieces of water touch it or lie within a tenth of a mile}. ZIP code areas stop at the shore in many places, so touching is not enough."""
    import geopandas as gpd
    g = m.frame(SC, rows, ("piece",))
    z = m.zones(SC)[["zcta", "geometry"]].copy()
    z["geometry"] = z.geometry.buffer(160.9344)
    j = gpd.sjoin(g[["piece", "geometry"]], z, predicate="intersects")
    return {str(c): int(n) for c, n in j.groupby("zcta").piece.nunique().items()}


def shellfish():
    rows = closed_rows()
    z = beds(rows)
    print(f"shellfish: {len(rows)} pieces of water normally closed, in or next to {len(z)} ZIP code areas")
    return [m.fact("shellfish_closed", "nearby", P_SHELL, z,
        ({"one": "In or next to this ZIP code area, 1 piece of coast water is normally closed for picking oysters, clams and mussels.", "many": "In or next to this ZIP code area, {n} pieces of coast water are normally closed for picking oysters, clams and mussels."},
         f"The state closes some because tests found too many germs, and others because they are next to a marina or a sewage plant's pipe. Open water can close for a while too, often after heavy rain. Before you pick any, look at the state's map or call {SHELL_LINE}.",
         BY + A + ", 2026 classes of shellfish water (\"restricted\" and \"prohibited\")."),
        ({"one": "En la zona de este código postal o al lado, 1 parte del agua de la costa está normalmente cerrada para recoger ostras, almejas y mejillones.", "many": "En la zona de este código postal o al lado, {n} partes del agua de la costa están normalmente cerradas para recoger ostras, almejas y mejillones."},
         f"El estado cierra algunas porque las pruebas encontraron demasiados gérmenes, y otras porque están junto a una marina o al tubo de una planta de aguas negras. El agua abierta también se puede cerrar por un tiempo, muchas veces después de lluvia fuerte. Antes de recoger, mire el mapa del estado o llame al {SHELL_LINE}.",
         POR + "las clases de 2026 de las aguas de mariscos " + A_ES + " (\"restricted\" y \"prohibited\")."))]


# ---------- animal farms
BIRDS, OTHERS = {"Poultry", "Turkey", "Pigeon Quail"}, {"Dairy", "Beef", "Horse", "Stockyard"}
NOT_FARMS = {"Agricultural Wastewater Facility", "Composting Facility", "Miscellaneous"}


def kind(r):
    t = str(r["PrmtPrmtTypeDescr"])
    return "hogs" if "Swine Facility" in t else "birds" if t in BIRDS else "other" if t in OTHERS else "none" if t in NOT_FARMS else t


def animals():
    rows = SC.raw_json("farms.json")
    known("farms, kind", {kind(r) for r in rows}, {"hogs", "birds", "other", "none"})
    z = {k: per_zip(k, [r for r in rows if kind(r) == k], "PrmtPrmtNum") for k in ("hogs", "birds", "other")}
    src = (BY + A + "' list of permits for animal farms, those marked in effect. Read on December 30, 2026.", POR + "la lista de permisos de granjas de animales " + A_ES + ", los que están en vigor. Leída el 30 de diciembre de 2026.")
    say = f"To report waste in a ditch or creek, call the state at any hour: {SPILL_LINE}."
    diga = f"Para avisar de desechos en una zanja o un arroyo, llame al estado a cualquier hora: {SPILL_LINE}."
    well, pozo = "If you have a well nearby, test it each year for germs and nitrate (NO3). ", "Si tiene un pozo cerca, analícelo cada año para gérmenes y nitrato (NO3). "
    count, cuenta = "The number says nothing about how well one is run. ", "El número no dice nada de qué tan bien se maneja cada una. "
    en = lambda w: {"one": f"The state lists 1 {w} farm with a permit in this ZIP code area.", "many": f"The state lists {{n}} {w} farms with a permit in this ZIP code area."}
    es = lambda w: {"one": f"El estado tiene en su lista 1 granja de {w} con permiso en la zona de este código postal.", "many": f"El estado tiene en su lista {{n}} granjas de {w} con permiso en la zona de este código postal."}
    return [m.fact("hog_farms", "nearby", P_FARMS, z["hogs"], (en("hog"), count + well + say, src[0]), (es("cerdos"), cuenta + pozo + diga, src[1])),
            m.fact("poultry_farms", "nearby", P_FARMS, z["birds"], (en("chicken, turkey or other bird"), "Their used bedding is often spread on fields. " + count + well + say, src[0]),
                   (es("pollos, pavos u otras aves"), "La cama usada de las aves se esparce muchas veces en los campos. " + cuenta + pozo + diga, src[1])),
            m.fact("other_animal_farms", "nearby", P_FARMS, z["other"], (en("dairy, beef or other animal"), count + well + say, src[0]), (es("vacas u otros animales"), cuenta + pozo + diga, src[1]))]


# ---------- dams
RATINGS = {"Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated", "Not Available", "None", ""}
WEAK = {"Poor", "Unsatisfactory"}


def placed(name, rows, miles=0.5):
    """Points for local-sites.json, each with the ZIP code area it is in."""
    ok = m.usable(SC)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(SC, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    return sorted(({"lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use), key=lambda x: (x["lat"], x["lon"]))


def dams():
    rows = SC.raw_json("dams.json")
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
    day = SC.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    a, b, c, d = m.parts(waters, shellfish, animals, dams)
    w = "S.C. Department of Environmental Services, "
    facts = m.write(SC, [*a, *b, *c], d, [src(w + "impaired waters, 2024 303(d) list", SPOTS), src(w + "shellfish harvest classifications, 2026", SHELL), src(w + "agricultural permits", FARMS),
        src("U.S. Army Corps of Engineers, National Inventory of Dams", DAMS)],
        f"Read on {day}. A point in no ZIP code area is counted for the closest one within half a mile. No farm, stream or dam is named.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts)


# ---------- check: other code
def check():
    import shapely, collections as C
    bad, f = m.plain_checks(SC, forbidden=("NAME", "OTHER_NAMES", "City", "OWNER", "SiteName", "SiteAddr", "DESCRIPT"))
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    bad = m.only_our_phones(SC, bad, {SHELL_LINE.removeprefix("1-"), SPILL_LINE})
    r = m.rings(SC)
    poly = {c: shapely.make_valid(shapely.MultiPolygon([(p[0], p[1:]) for p in ps if len(p[0]) > 3])) for c, ps in r.items()}
    codes, tree = list(poly), shapely.STRtree(list(poly.values()))

    def compare(key, again, room):
        have = f[key]["zips"]
        off = {c: (have.get(c, 0), again.get(c, 0)) for c in {*have, *again} if abs(have.get(c, 0) - again.get(c, 0)) > room(max(have.get(c, 0), again.get(c, 0)))}
        print(f"{key}: {len(have)} ZIP code areas, {sum(have.values()):,} in all; counted again {sum(again.values()):,}; {len(off)} differ {dict(list(off.items())[:6])}")
        if off:
            bad.append(f"{key}: {len(off)} areas differ: {dict(list(off.items())[:10])}")

    def spots(rows, key):
        out, seen = C.Counter(), set()
        for x in rows:
            if x[key] in seen or not x["lat"] or not 31 < x["lat"] < 36.5 or not -84.5 < x["lon"] < -77.5:
                continue
            seen.add(x[key])
            p = shapely.Point(x["lon"], x["lat"])
            k = [i for i in tree.query(p) if tree.geometries[i].covers(p)]
            i = k[0] if k else tree.nearest(p)
            if k or tree.geometries[i].distance(p) < .5 / 60:
                out[codes[i]] += 1
        return out
    near = lambda n: 1 if n < 20 else .05 * n
    compare("spots_germs", spots(SC.raw_json("spots.json"), "STATION"), near)
    fr = SC.raw_json("farms.json")
    compare("hog_farms", spots([x for x in fr if "(Swine)" in x["PrmtRefPrmtCatgDescr"]], "PrmtPrmtNum"), near)
    compare("poultry_farms", spots([x for x in fr if x["PrmtPrmtTypeDescr"] in ("Poultry", "Turkey", "Pigeon Quail")], "PrmtPrmtNum"), near)
    compare("other_animal_farms", spots([x for x in fr if x["PrmtPrmtTypeDescr"] in ("Dairy", "Beef", "Horse", "Stockyard")], "PrmtPrmtNum"), near)
    # shellfish: the same distance, measured in degrees with east and west squeezed
    k = math.cos(math.radians(32.8))
    sq = lambda g: shapely.transform(g, lambda xy: xy * [k, 1])
    zt = shapely.STRtree([sq(poly[c]) for c in codes])
    got = C.Counter()
    for x in SC.raw_json("shellfish.json"):
        if x["C2026"] != "A" and x["g"]:
            for i in zt.query(sq(shapely.make_valid(shapely.from_wkt(x["g"]))), predicate="dwithin", distance=.1 / 69.0):
                got[codes[i]] += 1
    compare("shellfish_closed", got, lambda n: max(1, .08 * n))

    sites = {g["key"]: g["sites"] for g in json.loads((SC.out / "local-sites.json").read_text())["groups"]}
    if set(sites) != {"dams_high", "dams_poor"} or any("name" in x for v in sites.values() for x in v):
        bad.append(f"local-sites.json: other groups than expected, or a name: {sorted(sites)}")
    at = lambda k: {(x["lat"], x["lon"]) for x in sites[k]}
    if not at("dams_poor") < at("dams_high"):
        bad.append("a dam rated poor isn't among the ones where a break could kill")
    wrong = [x for v in sites.values() for x in v for c in x.get("zips", []) if poly[c].distance(shapely.Point(x["lon"], x["lat"])) > .01]
    print(f"dams: {len(sites['dams_high'])}, {len(sites['dams_poor'])} of them rated poor or unsatisfactory, {len(wrong)} not where they say")
    if wrong:
        bad.append(f"dams: {wrong[:3]}")
    # places a person knows: Beaufort and Mount Pleasant have oyster beds, Greenville and Columbia have no sea; downtown Columbia and Charleston have no hog or chicken farms
    for z, key, yes in (("29907", "shellfish_closed", True), ("29464", "shellfish_closed", True), ("29601", "shellfish_closed", False), ("29201", "shellfish_closed", False), ("29201", "poultry_farms", False), ("29401", "hog_farms", False)):
        if (z in f[key]["zips"]) != yes:
            bad.append(f"{z} {'is missing from' if yes else 'should not be in'} {key}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


def app(dest):
    m.to_app(SC, dest)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": app}[sys.argv[1]](*sys.argv[2:])
