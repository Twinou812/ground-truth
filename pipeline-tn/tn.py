"""Tennessee's own records. Run after the shared build has made site-data/TN/site/, and after tn_people.py write.

  .venv/bin/python -B -I pipeline-tn/tn.py fetch    # downloads into data/raw/TN-local/<date>/
  .venv/bin/python -B -I pipeline-tn/tn.py build    # writes site-data/TN/local/ (or into the folder in GT_OUT)
  .venv/bin/python -B -I pipeline-tn/tn.py check    # counts everything again another way
  .venv/bin/python -B -I pipeline-tn/tn.py app release/public/data    # puts the shared files and these into the app

What it makes:
- local-facts.json, one number for a ZIP code area: waters that don't meet the state's standards, cleanup sites open and closed, and oil, gas and test wells.
- local-sites.json: dams where a break could kill someone, and the ones of those rated poor or unsatisfactory.

It needs ky_tools.py and akaz_tools.py beside it (Kentucky's, unchanged), and geopandas, which is in the server's .venv.

The state's layers come from the map server of the Tennessee Department of Environment and Conservation (TDEC). Nothing on tn.gov forbids reuse, and nothing grants it. The state was not asked yet.

The cleanup layer has no kind of pollution, no date, and "Unknown" under site controls for every one of its 3,791 sites. So the report gives counts only, and says what is missing.

Privacy: every field asked for is named here, and none holds a person's or a company's name, street or phone. The layers have names (PRIMARY_NAME, OPERATOR_NAME, WELL_NAME_AND_NO), and the Army Corps' dam list
has names of dams: never ask for outFields=*. No place gets a name in the report, and the report never says who caused anything.
"""
import collections, json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ky_tools as m  # noqa: E402

TN = m.State("TN", 32616)      # UTM zone 16 North, meters
G = "https://tdeconline.tn.gov/arcgis/rest/services/"
STREAMS, LAKES = G + "DWR_WQA/MapServer/0", G + "DWR_Public/MapServer/11"
SITES, WELLS = G + "DOR_Sites/MapServer/0", G + "Oil_and_Gas2/MapServer/0"
DAMS = "https://geospatial.sec.usace.army.mil/dls/rest/services/NID/National_Inventory_of_Dams_Public_Service/FeatureServer/0"

# How many rows each had on December 30, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"streams.json": 5821, "lakes.json": 218, "sites.json": 3791, "wells.json": 16621, "dams.json": 275}
HIGH = "STATE='Tennessee' AND HAZARD_POTENTIAL='High'"
UNIT = "SOURCE_FEATUREID"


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
    want, rows = m.ask(url, where="1=1", returnCountOnly="true")["count"], []
    while len(rows) < want:
        got = m.ask(url, where="1=1", outFields=",".join([oid, *(names[f.lower()] for f in fields)]), orderByFields=oid, resultOffset=len(rows), resultRecordCount=page,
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
    take = {
        "dams.json": lambda: m.rows_of(DAMS, ["FEDERAL_ID", "CONDITION_ASSESSMENT", "LAST_INSPECTION_DATE"], HIGH, page=1000, geometry=5),
        "sites.json": lambda: m.rows_of(SITES, ["FACILITY_ID", "STATUS", "SITE_CONTROLS"], page=1000, geometry=5),
        "wells.json": lambda: m.rows_of(WELLS, ["PERMIT_NO", "PURPOSE_OF_WELL"], page=1000, geometry=5),
        "streams.json": lambda: m.as_wkt(paths_of(STREAMS, [UNIT, "ATTAINMENT", "CYCLE", "ASSESSMENT_UNIT_NAME", "LOCATION_DESCRIPTION"])),
        "lakes.json": lambda: m.as_wkt(m.rows_of(LAKES, [UNIT, "ATTAINMENT_DESC", "WATER_TYPE", "WATER_NAME"], page=50, coarse=0.0001)),
    }
    m.fetch(TN, {n: (lambda n=n, f=f: sized(n, f())) for n, f in take.items()})


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


# pages for people, each opened on December 30, 2026
P_WATERS = "https://www.tn.gov/environment/program-areas/wr-water-resources/water-quality/water-quality-reports---publications.html"
P_SITES = "https://www.tn.gov/environment/program-areas/rem-remediation.html"
P_WELLS = "https://www.tn.gov/environment/mineral-geologic/oil-gas.html"
P_DAMS = "https://nid.sec.usace.army.mil/"
BY, POR = "Worked out by Ground Truth from ", "Calculado por Ground Truth con "
A, A_ES = "the Tennessee Department of Environment and Conservation (TDEC)", "del Departamento de Medio Ambiente y Conservación de Tennessee (TDEC)"
READ, LEIDO = "Read on December 30, 2026.", "Leído el 30 de diciembre de 2026."


# ---------- rivers, streams and lakes
RESULTS = {"Not Supporting", "Not Supporting (Evaluated)", "Fully Supporting", "Fully Supporting (Evaluated)", "Not Assessed", "Threatened"}


def failing(rows, field):
    known("waters", {r[field] for r in rows}, RESULTS)
    return [r for r in rows if r[field].startswith("Not Supporting")]


def touching(rows, kind, least):
    """{ZIP code area: the waters (by the state's number for each stretch) with at least `least` meters or square meters in it, or a tenth of a small one}"""
    import geopandas as gpd
    g = m.frame(TN, rows, (UNIT,), kind).rename(columns={UNIT: "unit"})
    size = (lambda x: x.geometry.length) if kind == "LineString" else (lambda x: x.geometry.area)
    whole = size(g).groupby(g.unit).sum()
    j = gpd.overlay(g[["unit", "geometry"]], m.zones(TN)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = size(j)
    out = collections.defaultdict(set)
    for (u, c), part in j.groupby(["unit", "zcta"]).part.sum().items():
        if part >= least or part >= .1 * whole[u]:
            out[str(c)].add(u)
    return out


def waters():
    st, la = failing(TN.raw_json("streams.json"), "ATTAINMENT"), failing(TN.raw_json("lakes.json"), "ATTAINMENT_DESC")
    a, b = touching(st, "LineString", 400), touching(la, "Polygon", 40469)
    both = {c: len(a.get(c, set()) | b.get(c, set())) for c in {*a, *b}}
    print(f"waters that don't meet the standards: {len({r[UNIT] for r in st + la})}, in {len(both)} ZIP code areas")
    src = (BY + "the 2024 water quality map of " + A + ". " + READ, POR + "el mapa de calidad del agua de 2024 " + A_ES + ". " + LEIDO)
    return [m.fact("waters_failing", "nearby", P_WATERS, both,
        ({"one": "The state lists 1 stretch of river, stream or lake in this ZIP code area that doesn't meet its standards.", "many": "The state lists {n} stretches of river, stream or lake in this ZIP code area that don't meet its standards."},
         "The map doesn't give the reason in a way we can sort. It can be germs, dirt, damaged banks or something else. Keep creek water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it. The state hasn't checked every water, so one that isn't counted here may not have been tested. This isn't about your tap.", src[0]),
        ({"one": "El estado tiene en su lista 1 tramo de río, arroyo o lago en la zona de este código postal que no cumple sus normas.", "many": "El estado tiene en su lista {n} tramos de río, arroyo o lago en la zona de este código postal que no cumplen sus normas."},
         "El mapa no da la razón de una forma que podamos clasificar. Pueden ser gérmenes, tierra, orillas dañadas u otra cosa. No deje que el agua de los arroyos le entre a la boca ni a heridas, sobre todo después de la lluvia, y lávese las manos después de tocarla. El estado no ha revisado todas las aguas, así que una que no se cuenta aquí puede no haberse analizado. No se trata del agua de su llave.", src[1]))]


# ---------- points: how many in each ZIP code area
def per_zip(what, rows, key):
    """{ZIP code area: how many}, each number once. A point in no area counts for the closest one within half a mile."""
    ok, one = m.usable(TN), {}
    for r in rows:
        one.setdefault(r[key], r)
    use = [(k, float(r["lat"]), float(r["lon"])) for k, r in one.items() if ok(r["lat"], r["lon"])]
    z = {c: len(v) for c, v in m.by_zip(TN, use).items()}
    print(f"{what}: {len(rows):,} rows, {len(one):,} different, {len(one) - len(use)} with no usable place, {sum(z.values()):,} in {len(z)} ZIP code areas, most in {sorted(z.items(), key=lambda x: -x[1])[:5]}")
    return z


STATUS = {"Open", "Closed", "Refer to Other Number", "Withdrawn", "Other Agency", "DCERP Enforcement"}


def cleanup():
    rows = TN.raw_json("sites.json")
    known("cleanup, status", {r["STATUS"] for r in rows}, STATUS)
    known("cleanup, site controls", {r["SITE_CONTROLS"] for r in rows}, {"Unknown"})      # if this ever changes, the lines below must change with it
    part = lambda s: per_zip(f"cleanup, {s}", [r for r in rows if r["STATUS"] == s], "FACILITY_ID")
    src = (BY + "the map of remediation sites of " + A + ". " + READ, POR + "el mapa de sitios de limpieza " + A_ES + ". " + LEIDO)
    lack, falta = "The state's map doesn't say what was found, when, or who may be affected.", "El mapa del estado no dice qué se encontró, cuándo, ni a quién puede afectar."
    ask, pida = "To see a file, call the state's Division of Remediation: 615-532-0900.", "Para ver un expediente, llame a la División de Remediación del estado: 615-532-0900."
    return [m.fact("cleanup_open", "nearby", P_SITES, part("Open"),
        ({"one": "1 state cleanup site is open in this ZIP code area.", "many": "{n} state cleanup sites are open in this ZIP code area."},
         f"{lack} An open site doesn't mean that people are exposed now, and the count says nothing about who caused it. {ask}", src[0]),
        ({"one": "1 sitio de limpieza del estado está abierto en la zona de este código postal.", "many": "{n} sitios de limpieza del estado están abiertos en la zona de este código postal."},
         f"{falta} Un sitio abierto no quiere decir que haya personas expuestas ahora, y el número no dice nada de quién lo causó. {pida}", src[1])),
        m.fact("cleanup_closed", "nearby", P_SITES, part("Closed"),
        ({"one": "1 state cleanup site is closed in this ZIP code area.", "many": "{n} state cleanup sites are closed in this ZIP code area."},
         f"Closed doesn't always mean that nothing is left in the ground. Some sites have limits on digging or wells, but the state's map says \"Unknown\" about that for every site. {lack} Ask before you buy, dig or drill. {ask}", src[0]),
        ({"one": "1 sitio de limpieza del estado está cerrado en la zona de este código postal.", "many": "{n} sitios de limpieza del estado están cerrados en la zona de este código postal."},
         f"Cerrado no siempre quiere decir que no quede nada en el suelo. Algunos sitios tienen límites para excavar o perforar pozos, pero el mapa del estado dice \"Unknown\" (no se sabe) sobre eso en todos los sitios. {falta} Pregunte antes de comprar, excavar o perforar. {pida}", src[1]))]


DRILLED = {"Dry & Abandoned", "NCG - Domestic", "Oil", "Shut-in Gas", "Oil And Gas", "Gas", "Test", "UIC", "Salt Water Disp", "Disposal"}
# 3,188 old wells have no permit number, so each row counts as one well.
NOT_COUNTED = {"Abandoned Loc", "Well Location", "Water", "Min Core Test", "Monitor"}      # places picked for a well, and wells for something else


def wells():
    rows = TN.raw_json("wells.json")
    kind = lambda r: str(r["PURPOSE_OF_WELL"] or "").strip()
    known("oil and gas, purpose", {kind(r) for r in rows}, DRILLED | NOT_COUNTED | {""})
    src = (BY + "the oil and gas well map of " + A + ". " + READ, POR + "el mapa de pozos de petróleo y gas " + A_ES + ". " + LEIDO)
    return [m.fact("oil_gas_wells", "nearby", P_WELLS, per_zip("oil and gas wells", [r | {"n": i} for i, r in enumerate(rows) if kind(r) in DRILLED], "n"),
        ({"one": "The state's map has 1 oil, gas or test well in this ZIP code area.", "many": "The state's map has {n} oil, gas or test wells in this ZIP code area."},
         "Many are old, and more than half in the state are marked dry and abandoned. The map doesn't say which ones were sealed. If you find an old pipe or an open hole on your land, keep children and flames away and call the state's oil and gas program: 865-594-6035.", src[0]),
        ({"one": "El mapa del estado tiene 1 pozo de petróleo, de gas o de prueba en la zona de este código postal.", "many": "El mapa del estado tiene {n} pozos de petróleo, de gas o de prueba en la zona de este código postal."},
         "Muchos son viejos, y más de la mitad de los del estado están marcados como secos y abandonados. El mapa no dice cuáles se sellaron. Si encuentra un tubo viejo o un hoyo abierto en su terreno, mantenga lejos a los niños y el fuego, y llame al programa estatal de petróleo y gas: 865-594-6035.", src[1]))]


# ---------- dams
RATINGS = {"Satisfactory", "Fair", "Poor", "Unsatisfactory", "Not Rated", "Not Available", "None", ""}
WEAK = {"Poor", "Unsatisfactory"}


def placed(name, rows, miles=0.5):
    """Points for local-sites.json, each with the ZIP code area it is in."""
    ok = m.usable(TN)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(TN, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    return sorted(({"lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use), key=lambda x: (x["lat"], x["lon"]))


def dams():
    rows = TN.raw_json("dams.json")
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
    day = TN.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    a, b, c, d = m.parts(waters, cleanup, wells, dams)
    w = "Tennessee Department of Environment and Conservation, "
    facts = m.write(TN, [*a, *b, *c], d, [src(w + "2024 water quality assessment, streams", STREAMS), src(w + "water quality assessment, lakes and wide rivers", LAKES), src(w + "remediation sites", SITES),
        src(w + "oil and gas wells", WELLS), src("U.S. Army Corps of Engineers, National Inventory of Dams", DAMS)],
        f"Read on {day}. A point in no ZIP code area is counted for the closest one within half a mile. A stretch of water counts where at least 400 meters of it, 10 acres of a lake, or a tenth of a small one lies in the area. No water, cleanup, well or dam is named.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts)


# ---------- check: other code
def check():
    import shapely, collections as C
    bad, f = m.plain_checks(TN, forbidden=("NAME", "OTHER_NAMES", "City", "OWNER", "PRIMARY_NAME", "OPERATOR_NAME", "WELL_NAME_AND_NO", "WATER_NAME", "ASSESSMENT_UNIT_NAME"))
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    bad = m.only_our_phones(TN, bad, ["615-532-0900", "865-594-6035"])        # the state's Remediation branch, and its oil and gas program
    r = m.rings(TN)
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
            if x[key] in seen or isinstance(x["lat"], str) or not x["lat"] or not 34 < x["lat"] < 37.7 or not -91.3 < x["lon"] < -80.6:
                continue
            seen.add(x[key])
            p = shapely.Point(x["lon"], x["lat"])
            k = [i for i in tree.query(p) if tree.geometries[i].covers(p)]
            i = k[0] if k else tree.nearest(p)
            if k or tree.geometries[i].distance(p) < .5 / 60:
                out[codes[i]] += 1
        return out
    near = lambda n: 1 if n < 20 else .05 * n
    st = TN.raw_json("sites.json")
    for key, word in (("cleanup_open", "Open"), ("cleanup_closed", "Closed")):
        compare(key, spots([x for x in st if x["STATUS"] == word], "FACILITY_ID"), near)
    drilled = ("Dry", "NCG", "Oil", "Shut", "Gas", "Test", "UIC", "Salt", "Disposal")
    compare("oil_gas_wells", spots([x | {"n": i} for i, x in enumerate(TN.raw_json("wells.json")) if str(x["PURPOSE_OF_WELL"]).startswith(drilled)], "n"), near)
    # waters: the same shares, measured in degrees with east and west squeezed
    k = math.cos(math.radians(35.8))
    sq = lambda g: shapely.transform(g, lambda xy: xy * [k, 1])
    flat = [sq(poly[c]) for c in codes]
    zt = shapely.STRtree(flat)
    deg = 111_195.0

    def again(rows, line):
        units, got = C.defaultdict(list), C.defaultdict(set)
        for x in rows:
            if x["g"]:
                units[x["SOURCE_FEATUREID"]].append(sq(shapely.make_valid(shapely.from_wkt(x["g"]))))
        for u, gs in units.items():
            g = shapely.union_all(gs)
            size = (lambda s: s.length * deg) if line else (lambda s: s.area * deg * deg)
            for i in zt.query(g, predicate="intersects"):
                part = size(shapely.intersection(g, flat[i]))
                if part >= (400 if line else 40469) or part >= .1 * size(g):
                    got[codes[i]].add(u)
        return got
    a = again([x for x in TN.raw_json("streams.json") if "Not Supp" in x["ATTAINMENT"]], True)
    b = again([x for x in TN.raw_json("lakes.json") if "Not Supp" in x["ATTAINMENT_DESC"]], False)
    compare("waters_failing", C.Counter({c: len(a.get(c, set()) | b.get(c, set())) for c in {*a, *b}}), lambda n: 1 if n < 40 else 2)

    sites = {g["key"]: g["sites"] for g in json.loads((TN.out / "local-sites.json").read_text())["groups"]}
    if set(sites) != {"dams_high", "dams_poor"} or any("name" in x for v in sites.values() for x in v):
        bad.append(f"local-sites.json: other groups than expected, or a name: {sorted(sites)}")
    at = lambda k: {(x["lat"], x["lon"]) for x in sites[k]}
    if not at("dams_poor") < at("dams_high"):
        bad.append("a dam rated poor isn't among the ones where a break could kill")
    wrong = [x for v in sites.values() for x in v for c in x.get("zips", []) if poly[c].distance(shapely.Point(x["lon"], x["lat"])) > .01]
    print(f"dams: {len(sites['dams_high'])}, {len(sites['dams_poor'])} of them rated poor or unsatisfactory, {len(wrong)} not where they say")
    if wrong:
        bad.append(f"dams: {wrong[:3]}")
    # places a person knows: Memphis and Chattanooga have cleanup sites and failing creeks; Scott and Fentress counties have oil and gas wells, Memphis has none to speak of
    for z, key, yes in (("38109", "cleanup_open", True), ("38109", "waters_failing", True), ("37402", "cleanup_closed", True), ("37841", "oil_gas_wells", True), ("38556", "oil_gas_wells", True), ("38103", "oil_gas_wells", False)):
        if (z in f[key]["zips"]) != yes:
            bad.append(f"{z} {'is missing from' if yes else 'should not be in'} {key}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


def app(dest):
    m.to_app(TN, dest)
    p = Path(dest) / "TN/lands.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    if not d["rows"]:  # check-data asks an empty file to say why
        d["meta"]["none"] = "In the Census Bureau's file, no reservation or tribal trust land covers 1% or more of a ZIP code area in Tennessee. Smaller pieces are left out."
        p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": app}[sys.argv[1]](*sys.argv[2:])
