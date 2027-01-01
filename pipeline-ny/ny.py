"""New York's own records. Run after the shared build has made site-data/NY/site/.

  .venv/bin/python -I pipeline-ny/ny.py fetch    # four downloads into data/raw/NY-local/<date>/
  .venv/bin/python -I pipeline-ny/ny.py places pipeline-us/places/NY.csv   # a ZIP code for water systems named after one village; then build New York again
  .venv/bin/python -I pipeline-ny/ny.py build    # writes site-data/NY/local/local-facts.json (or into the folder in GT_OUT)
  .venv/bin/python -I pipeline-ny/ny.py check    # counts everything again another way
  .venv/bin/python -I pipeline-ny/ny.py bases    # only reads: are the military bases in EPA's release data where they should be?
  .venv/bin/python -I pipeline-ny/ny.py app release/public/data      # the shared files and these, into the app
  .venv/bin/python -I pipeline-ny/ny.py names release/public/data    # after pipeline/older.py and rule500.py: New York's own limits get names that say what they are for

What it says, all in local-facts.json, one number for a ZIP code area:
- cleanup_threat, cleanup_active, cleanup_maybe: sites on the state's own cleanup list, by the state's class (2, A, P).
- wells_unknown: old oil, gas and salt wells whose condition the state lists as unknown.
- child_lead: of the children tested in the newest full year, how many in 100 had 5 or more. Not New York City: the state's file leaves it out.
- heat_rank: New York City's own heat ranking of ZIP codes, 1 to 5.

Privacy: the cleanup and well files also have columns for owners' names and home addresses, and a well is often named after a person. None of those
columns is ever asked for. The lead file hides small numbers. A line is written only for 30 or more children tested and 10 or more at 5 or higher,
so nothing the state hides can be worked out from it.
"""
import csv, datetime as dt, json, re, sys, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import more as m  # noqa: E402

NY = m.State("NY", 32116)     # New York Central, meters: good enough across the state for counting points in areas
SITES = "https://data.ny.gov/resource/c6ci-rzpg.json"
WELLS = "https://data.ny.gov/resource/szye-wmt3.json"
LEAD = "https://health.data.ny.gov/resource/d54z-enu8.json"
HEAT = "https://data.cityofnewyork.us/resource/4mhf-duep.json"
SITES_PAGE = "https://extapps.dec.ny.gov/cfmx/extapps/derexternal"
WELLS_PAGE = "https://data.ny.gov/d/szye-wmt3"
LEAD_PAGE = "https://health.data.ny.gov/d/d54z-enu8"
HEAT_PAGE = "https://a816-dohbesp.nyc.gov/IndicatorPublic/data-features/hvi/"
CLASSES = {"1", "01", "02", "03", "04", "05", "A", "P", "PR", "C", "N", ""}      # read on DEC's page on December 26, 2026
UNKNOWN = ("UL", "UM", "UN")
STATUSES = set("PA PB PM AC IN SI TA UL UM UN NR DC DD DG CO EX VP RE TR CA PI AR RW".split()) | {"Confidential", "CONFIDENTIAL", ""}
# How many there were on December 26, 2026. A download far from it stops the run.
SEEN = {"sites.json": 6100, "wells.json": 7978, "lead.json": 1727, "heat.json": 184}
KIDS, HIGH = 30, 10
CITY = ("100", "101", "102", "103", "104", "111", "112", "113", "114", "116")      # New York City: the state's lead file leaves it out
REACH = 0.5     # miles: a point outside every ZIP code area counts for the closest one this near
# EPA's list marks New York's own limits health-based. These names say what each limit is for.
NAMES = {"chloride": "Chloride (New York limit, set for taste)", "iron": "Iron (New York limit, set for color and stains)", "manganese": "Manganese (New York limit)", "sulfate": "Sulfate (New York limit)",
         "zinc": "Zinc (New York limit, set for taste)", "odor": "Odor (New York limit, set for smell)", "color": "Color (New York limit, set for looks)"}
PFAS = {"PFOA": "PFOA (a forever chemical)", "PFOS": "PFOS (a forever chemical)"}


# Water systems that EPA's map leaves out and that are named after one village or hamlet. The ZIP code is that place's own post office. places() keeps
# a row only when the Census point of a town with that name lies in that ZIP code area, so a wrong ZIP code here can't get through.
VILLAGES = [("NY3304331", "Skaneateles", "13152"), ("NY3401166", "Victor", "14564"), ("NY0301672", "Port Dickinson", "13901"), ("NY5230273", "Swan Lake", "12783"), ("NY5230189", "Bloomingburg", "12721"),
            ("NY5203321", "Callicoon", "12723"), ("NY5416960", "Dryden", "13053"), ("NY2800141", "Nelliston", "13410"), ("NY5001218", "Riverside", "14830"), ("NY1200263", "Grand Gorge", "12434"), ("NY0121203", "Feura Bush", "12067"),
            ("NY5203322", "Mountaindale", "12763"), ("NY5203349", "Youngsville", "12791"), ("NY5203347", "White Sulphur Springs", "12787"), ("NY3800146", "East Worcester", "12064"), ("NY4404396", "Piercefield", "12973")]
# The Seneca Nation's housing department gives this address for its Sullivan Hollow homes: North Authority Road, Killbuck, NY 14748 (its call for bids, March 2023).
SENECA = ["020000016", "zip", "", "Sullivan Hollow, on the Seneca Nation's Allegany territory", "14748", "Sullivan Hollow, on the Seneca Nation's Allegany territory",
          "Sullivan Hollow, en el territorio Allegany de la nación Seneca", "the nation's housing department gives this address (read Dec 27, 2026)"]


def rows_of(url, fields, where=None, group=False, page=5000):
    """Every row of an open data table, in pages, in a set order. Only the fields named are ever asked for."""
    q = {"$select": ",".join(fields), "$order": ",".join(fields)}
    if group:
        q["$group"] = ",".join(fields)
    if where:
        q["$where"] = where
    out = []
    while True:
        got = json.loads(m.get(url + "?" + urllib.parse.urlencode({**q, "$limit": page, "$offset": len(out)})))
        if not isinstance(got, list):
            sys.exit(f"{url}: the server said {str(got)[:200]}")
        out += got
        if len(got) < page:
            return out


def fetch():
    def sized(name, rows, n):
        want = SEEN[name]
        if not 0.85 * want <= n <= 1.25 * want:
            sys.exit(f"{name}: {n:,} now, {want:,} on December 26, 2026. Look before going on")
        return rows
    def sites():
        r = rows_of(SITES, ["program_number", "program_type", "siteclass", "latitude", "longitude"], group=True)
        return sized("sites.json", r, len({x["program_number"] for x in r}))
    def wells():
        r = rows_of(WELLS, ["api_well_number", "well_status", "surface_latitude", "surface_longitude"], where="well_status in('UL','UM','UN')")
        known = {x.get("well_status", "") for x in rows_of(WELLS, ["well_status"], group=True)}
        if odd := known - STATUSES:
            sys.exit(f"well status words nobody has read the meaning of: {sorted(odd)}")
        return sized("wells.json", r, len(r))
    def lead():
        years = sorted({x["year"] for x in rows_of(LEAD, ["year"], group=True)})
        r = rows_of(LEAD, ["zip", "county", "year", "tests", "less_than_5_mcg_dl"], where=f"year='{years[-1]}'")
        return sized("lead.json", r, len(r))
    def heat():
        r = json.loads(m.get(HEAT + "?$limit=1000"))
        return sized("heat.json", r, len(r))
    m.fetch(NY, {"sites.json": sites, "wells.json": wells, "lead.json": lead, "heat.json": heat})


def number(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


# ---------- water systems with no place
def places(table):
    areas = {r["zcta"] for r in NY.load("zcta.json")["rows"]}
    towns = [(i, r["name"], r["lat"], r["lon"]) for i, r in enumerate(NY.load("towns.json")["rows"])]
    names = {n for _, n, _ in VILLAGES}
    where = m.zip_of(NY, [(i, a, b) for i, n, a, b in towns if n in names], 0.5)
    found = {}
    for i, n, *_ in towns:
        if n in names:
            found.setdefault(n, set()).add(where.get(str(i)))
    known, out, left = {r["pwsid"]: r["name"] for r in NY.load("water-systems.json")["rows"]}, [], []
    # a link by the name of a community or a tribe's land, with no place in it, isn't a place yet
    tied = {}
    for r in NY.load("zcta-water.json")["rows"]:
        for x in r["systems"]:
            if x.get("match") != "community" or x.get("places"):
                tied.setdefault(x["pwsid"], set()).add(r["zcta"])
    for s, n, z in VILLAGES:
        why = ("not in the build" if s not in known else f"has a ZIP code already: {sorted(tied[s])}" if s in tied else f"its name no longer has {n}" if n.lower() not in known[s].lower() else
               f"{z} is no ZIP code area" if z not in areas else f"no town of that name in the Census list" if n not in found else f"the town is in {found[n]}, not {z}" if z not in found[n] else None)
        if why:
            left.append((s, n, why))
        else:
            out.append([s, "zip", "", n, z, n, n, f"the system is named after {n}, whose Census point is in ZIP area {z}"])
    if SENECA[4] in areas and SENECA[0] not in tied:
        out.append(SENECA)
    else:
        left.append((SENECA[0], "Sullivan Hollow", "14748 is no ZIP code area, or it has a place"))
    m.add_places(table, out)
    print("left out:", *(f"\n  {s} {n}: {w}" for s, n, w in left))


# ---------- the state's cleanup list
def sites():
    """One place for each site and class. The state's file has a row for each owner and chemical; a site with two classes counts by the worst."""
    rank = ["1", "01", "02", "03", "04", "05", "PR", "A", "P", "C", "N", ""]
    by = {}
    for r in NY.raw_json("sites.json"):
        k = str(r.get("siteclass") or "").strip().upper()
        if k not in CLASSES:
            sys.exit(f"a cleanup class nobody has read the meaning of: {k!r}")
        n = r["program_number"]
        if n not in by or rank.index(k) < rank.index(by[n][0]):
            by[n] = (k, r.get("latitude"), r.get("longitude"))
    return by


def counted(name, pts):
    ok = m.usable(NY)
    good = [(i, float(a), float(b)) for i, a, b in pts if ok(a, b)]
    z = {c: len(v) for c, v in m.by_zip(NY, good, REACH).items()}
    print(f"{name}: {len(pts):,}, {len(pts) - len(good)} with no usable place, {len(good) - sum(z.values())} in no ZIP code area, most in {sorted(z.items(), key=lambda x: -x[1])[:10]}")
    return z


def cleanup():
    by = sites()
    tally = {}
    for k, *_ in by.values():
        tally[k] = tally.get(k, 0) + 1
    print("cleanup sites by the state's class:", tally)
    if tally.get("1", 0) + tally.get("01", 0):
        sys.exit("the state now has a class 1 site (immediate danger). Look at it by hand before anything is written")
    z = {w: counted(f"cleanup sites, class {w}", [(n, a, b) for n, (k, a, b) in by.items() if k == w]) for w in ("02", "A", "P")}
    src = ("Worked out by Ground Truth from the state's cleanup list (DEC).", "Calculado por Ground Truth con la lista de limpieza del estado (DEC).")
    same = ("Some may also be on EPA's Superfund list above. You can search one address on the state's site.", "Algunos también pueden estar en la lista Superfund de la EPA de arriba. Puede buscar una dirección en el sitio del estado.")
    return [
        m.fact("cleanup_threat", "nearby", SITES_PAGE, z["02"],
            ({"one": "The state lists 1 cleanup site in this ZIP code area that it calls a significant threat and says needs action.", "many": "The state lists {n} cleanup sites in this ZIP code area that it calls a significant threat and says need action."},
             "That is the state's rating of the site. It doesn't say that anyone is being harmed today. " + same[0], src[0]),
            ({"one": "El estado tiene en su lista 1 sitio de limpieza en la zona de este código postal que considera una amenaza importante y que necesita medidas.", "many": "El estado tiene en su lista {n} sitios de limpieza en la zona de este código postal que considera una amenaza importante y que necesitan medidas."},
             "Esa es la calificación que el estado da al sitio. No dice que hoy le esté haciendo daño a alguien. " + same[1], src[1])),
        m.fact("cleanup_active", "nearby", SITES_PAGE, z["A"],
            ({"one": "Testing or cleanup is under way at 1 site here that the state lists as active.", "many": "Testing or cleanup is under way at {n} sites here that the state lists as active."}, "", src[0]),
            ({"one": "Hay estudios o trabajos de limpieza en 1 sitio de esta zona que el estado tiene como activo.", "many": "Hay estudios o trabajos de limpieza en {n} sitios de esta zona que el estado tiene como activos."}, "", src[1])),
        m.fact("cleanup_maybe", "nearby", SITES_PAGE, z["P"],
            ({"one": "The state is checking 1 place here for pollution. It hasn't been proven yet.", "many": "The state is checking {n} places here for pollution. It hasn't been proven yet."}, "", src[0]),
            ({"one": "El estado está revisando 1 lugar en esta zona para ver si está contaminado. Todavía no se ha comprobado.", "many": "El estado está revisando {n} lugares en esta zona para ver si están contaminados. Todavía no se ha comprobado."}, "", src[1])),
    ]


# ---------- old wells
def wells():
    """The first ten digits are the well; the last four are its side bores, which would count it twice."""
    by = {}
    for r in NY.raw_json("wells.json"):
        by.setdefault(str(r["api_well_number"])[:10], (r.get("surface_latitude"), r.get("surface_longitude")))
    z = counted("wells in unknown condition", [(n, a, b) for n, (a, b) in by.items()])
    return [m.fact("wells_unknown", "nearby", WELLS_PAGE, z,
        ({"one": "The state's oil and gas office lists 1 well in this ZIP code area and doesn't know its condition.", "many": "The state's oil and gas office lists {n} wells in this ZIP code area and doesn't know their condition."},
         "These aren't water wells for homes. Some were never found, only read about in old records. Being on the list doesn't mean a well leaks. If you find an open pipe or smell gas near one, stay away, keep flames away, and call 911 if you smell gas.", "Worked out by Ground Truth from the state's well list (DEC)."),
        ({"one": "La oficina de petróleo y gas del estado tiene en su lista 1 pozo en la zona de este código postal y no sabe en qué estado está.", "many": "La oficina de petróleo y gas del estado tiene en su lista {n} pozos en la zona de este código postal y no sabe en qué estado están."},
         "No son pozos de agua para casas. Algunos nunca se encontraron, solo aparecen en registros viejos. Estar en la lista no quiere decir que un pozo tenga fugas. Si encuentra un tubo abierto o huele a gas cerca de uno, aléjese, no acerque fuego y llame al 911 si huele a gas.", "Calculado por Ground Truth con la lista de pozos del estado (DEC)."))]


# ---------- children's lead tests
def lead():
    zips, t, year = {r["zcta"] for r in NY.load("zcta.json")["rows"]}, {}, set()
    hidden = set()
    for r in NY.raw_json("lead.json"):
        z, a, b = str(r["zip"]).strip()[:5], number(r.get("tests")), number(r.get("less_than_5_mcg_dl"))
        year.add(str(r["year"])[:4])
        if a is None or b is None:
            hidden.add(z)
            continue
        if b > a:
            sys.exit(f"lead {z}: more children under 5 ({b}) than tested ({a})")
        x = t.setdefault(z, [0, 0])
        x[0], x[1] = x[0] + a, x[1] + a - b
    if len(year) != 1:
        sys.exit(f"lead: more than one year in the file: {year}")
    y = year.pop()
    show = {z: max(1, round(100 * h / n)) for z, (n, h) in t.items() if z in zips and z not in hidden and not z.startswith(CITY) and n >= KIDS and h >= HIGH}
    print(f"children's lead, {y}: {len(show)} ZIP codes shown, {len(hidden)} with a number the state hides, {len(t) - len(show)} left out. Highest: {sorted(show.items(), key=lambda x: -x[1])[:10]}")
    return [m.fact("child_lead", "home", LEAD_PAGE, show,
        ({"one": f"About 1 in 100 children tested for lead in this ZIP code in {y} had 5 or more, the level where New York acts.", "many": f"About {{n}} in 100 children tested for lead in this ZIP code in {y} had 5 or more, the level where New York acts."},
         "It is measured in micrograms in each deciliter of blood. Only children who were tested count, and some finger-prick tests read too high. Ask your child's doctor for a test at age 1 and again at age 2.", "Worked out by Ground Truth from the State Health Department's blood lead file. Shown only where at least 30 children were tested and at least 10 had 5 or more."),
        ({"one": f"Cerca de 1 de cada 100 niños a los que se les hizo la prueba de plomo en este código postal en {y} tenía 5 o más, el nivel en que el estado de Nueva York actúa.", "many": f"Cerca de {{n}} de cada 100 niños a los que se les hizo la prueba de plomo en este código postal en {y} tenían 5 o más, el nivel en que el estado de Nueva York actúa."},
         "Se mide en microgramos por decilitro de sangre. Solo cuentan los niños que se hicieron la prueba, y algunas pruebas de pinchazo en el dedo dan un número demasiado alto. Pida al médico de su hijo la prueba al año de edad y otra vez a los 2 años.", "Calculado por Ground Truth con el archivo de plomo en la sangre del Departamento de Salud del estado. Solo se muestra donde se analizó al menos a 30 niños y al menos 10 tenían 5 o más."))]


# ---------- New York City's heat ranking
def heat():
    zips, z = {r["zcta"] for r in NY.load("zcta.json")["rows"]}, {}
    for r in NY.raw_json("heat.json"):
        if str(r["hvi"]) not in "12345":
            sys.exit(f"heat ranking: a value nobody has read the meaning of: {r}")
        if (c := str(r["zcta20"])) in zips:
            z[c] = int(r["hvi"])
    print(f"heat ranking: {len(z)} ZIP codes; by level: { {k: sum(v == k for v in z.values()) for k in range(1, 6)} }")
    line = lambda a, b: ({"one": a.replace("{n}", "1"), "many": a}, {"one": b.replace("{n}", "1"), "many": b})
    en, es = line("New York City ranks this ZIP code {n} out of 5 for danger from heat. 5 is the highest.", "La ciudad de Nueva York pone a este código postal en el nivel {n} de 5 por peligro de calor. El 5 es el más alto.")
    return [m.fact("heat_rank", "climate", HEAT_PAGE, z,
        (en, "It compares ZIP codes inside the city by surface heat, green space, air conditioning, income and race. It is not a temperature, and heat can kill in any ZIP code. For a cooling center, call 311.", "New York City Health Department, Heat Vulnerability Index."),
        (es, "Compara los códigos postales dentro de la ciudad por el calor de las superficies, las áreas verdes, el aire acondicionado, los ingresos y la raza. No es una temperatura, y el calor puede matar en cualquier código postal. Para un centro de enfriamiento, llame al 311.", "Departamento de Salud de la ciudad de Nueva York, índice de vulnerabilidad al calor."))]


def build():
    day = NY.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    facts = [f for part in m.parts(cleanup, wells, lead, heat) for f in part]
    facts = m.write(NY, facts, [], [src("New York DEC, environmental remediation sites", SITES), src("New York DEC, oil, gas and other regulated wells", WELLS), src("New York State Health Department, childhood blood lead by ZIP code", LEAD), src("New York City Health Department, heat vulnerability index", HEAT)],
        f"Counts are of points inside each ZIP code area, or within half a mile of it. Children's lead: only where {KIDS} or more were tested and {HIGH} or more had 5 or higher; New York City isn't in the state's file.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts)


# ---------- check: other code
def one_thing(ok):
    """Is each number that tells things apart really one thing? On December 27, 2026 the state's list had 6,100 site numbers, none with two classes and none
    with two places more than half a mile apart. Over 1 in 100 of either would mean the number stands for something else."""
    bad = []
    for what, table, key, a, o, cls in (("site numbers", "sites.json", lambda x: x["program_number"], "latitude", "longitude", "siteclass"),
                                        ("well numbers (first ten digits)", "wells.json", lambda x: str(x["api_well_number"])[:10], "surface_latitude", "surface_longitude", None)):
        by, kinds = {}, {}
        for x in NY.raw_json(table):
            by.setdefault(key(x), set())
            if ok(x.get(a), x.get(o)):
                by[key(x)].add((float(x[a]), float(x[o])))
            if cls:
                kinds.setdefault(key(x), set()).add(str(x.get(cls) or "").strip().upper())
        far = [k for k, pts in by.items() if any(m.miles(*p, *q) > 0.5 for p in pts for q in pts)]
        two = [k for k, c in kinds.items() if len(c) > 1]
        print(f"{what}: {len(by):,} different, {len(far)} with places more than half a mile apart {far[:10] or ''}" + (f", {len(two)} with two classes {two[:10] or ''}" if cls else ""))
        if max(len(far), len(two)) > len(by) / 100:
            bad.append(f"{what}: too many stand for more than one thing")
    return bad


def check():
    bad, f = m.plain_checks(NY, forbidden=("owner", "OWNER"))
    bad = m.only_our_phones(NY, bad, set())
    ok = m.usable(NY)
    worst = {}
    order = "02 03 04 05 PR A P C N".split()
    for x in NY.raw_json("sites.json"):
        k = str(x.get("siteclass") or "").strip().upper()
        p = order.index(k) if k in order else 99
        if x["program_number"] not in worst or p < worst[x["program_number"]][0]:
            worst[x["program_number"]] = (p, k, x.get("latitude"), x.get("longitude"))
    seen, w = set(), []
    for x in NY.raw_json("wells.json"):
        if (n := str(x["api_well_number"])[:10]) not in seen:
            seen.add(n); w.append((x.get("surface_latitude"), x.get("surface_longitude")))
    sets = {"cleanup_threat": [v[2:] for v in worst.values() if v[1] == "02"], "cleanup_active": [v[2:] for v in worst.values() if v[1] == "A"], "cleanup_maybe": [v[2:] for v in worst.values() if v[1] == "P"], "wells_unknown": w}
    for key, pts in sets.items():
        # every ZIP code area, worked out a second way without the map library
        bad += m.differ(key, f[key]["zips"] if key in f else {}, m.recount(NY, [(float(a), float(b)) for a, b in pts if ok(a, b)], REACH))
    bad += one_thing(ok)
    kids = {}
    for x in NY.raw_json("lead.json"):
        kids.setdefault(str(x["zip"]).strip()[:5], []).append((x.get("tests"), x.get("less_than_5_mcg_dl")))
    for z, n in (f["child_lead"]["zips"] if "child_lead" in f else {}).items():
        rows = kids[z]
        if any(a is None or b is None for a, b in rows):
            bad.append(f"child_lead {z}: shown though the state hides a number"); continue
        a, b = sum(float(q[0]) for q in rows), sum(float(q[1]) for q in rows)
        if a < KIDS or a - b < HIGH or abs(100 * (a - b) / a - n) > 1:
            bad.append(f"child_lead {z}: {n} in the file, {a - b:.0f} of {a:.0f} in the state's")
        if z.startswith(CITY):
            bad.append(f"child_lead {z}: the state's file isn't about the city")
    hv = {str(x["zcta20"]): int(x["hvi"]) for x in NY.raw_json("heat.json")}
    if wrong := {z: n for z, n in f["heat_rank"]["zips"].items() if hv.get(z) != n}:
        bad.append(f"heat ranking differs: {wrong}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


# ---------- military bases
# EPA has one point for all of a base, and in Arizona that was an office in town. Numbers from EPA's facility table, read December 27, 2026.
# The points are from general map knowledge, not from a survey: the main post, to the mile or two.
BASES = {"13602SRMYFHQ10T": ("Fort Drum", 44.05, -75.77, 8), "10996SMLTR646SW": ("West Point", 41.39, -73.97, 5), "10567SCMPSRTE62": ("Camp Smith", 41.31, -73.93, 4),
         "13211SRFRC61EML": ("Hancock Field, Syracuse", 43.11, -76.11, 3), "1430WSDDSF272KI": ("Niagara Falls Air Reserve Station", 43.11, -78.94, 3)}
PLACES = {"12189SDDSRBROAD", "12302SDFNSRTE5A", "13478SDFNS5449W", "13790SDDSF600MA"}      # an arsenal, two depots and a plant: the point is the place
# Not a base, though its name has "Navy" in it: a gas power plant with private owners, in Building 41 of the old Navy Yard in Brooklyn. Its place is the one
# two public lists of power plants give (gem.wiki and gridinfo.com, read December 27, 2026).
PLANTS = {"11205BRKLYBROOK": ("the Brooklyn Navy Yard power plant", 40.6994, -73.9764, 1)}
MILITARY = re.compile(r"\b(ARMY|AIR FORCE|USAF|ANG|AFB|DOD|MARINE CORPS|NAVY|NAVAL|COAST GUARD|NATIONAL GUARD|MILITARY|FIRING RANGE)\b")


def bases():
    look = []
    for f in sorted(NY.load("facilities.json")["tri"], key=lambda f: -f["total_onsite_lbs"]):
        known = BASES.get(f["id"]) or PLANTS.get(f["id"])
        if not known and not MILITARY.search(f["name"].upper()):
            continue
        line = f"{f['id']} | {f['name']} | {f['total_onsite_lbs']:,.0f} pounds in {f['year']} | {f['lat']}, {f['lon']} | "
        if known:
            off = m.miles(f["lat"], f["lon"], known[1], known[2])
            bad = off > known[3]
            print(line + f"{off:.1f} miles from {known[0]}" + (": LOOK" if bad else ""))
        else:
            bad = f["id"] not in PLACES and f["total_onsite_lbs"] > 0
            print(line + ("nobody has looked at this one: LOOK" if bad else "the point is the place, or no releases"))
        if bad:
            look.append(f["id"])
    there = {f["id"] for f in NY.load("facilities.json")["tri"]}
    print("bases that aren't in the file, so no report names them:", [f"{i} {b[0]}" for i, b in BASES.items() if i not in there] or "none")
    print("LOOK:", ", ".join(look) or "none")


# ---------- into the app
def app(dest):
    m.to_app(NY, dest)
    served(Path(dest) / "NY" / "zcta-water.json")


def served(p):
    """Ties a system to a ZIP code area that EPA's map of it doesn't reach (served_zips.csv says why). Only an area that no system is tied to: with one there, a person looks first."""
    areas, known = {r["zcta"] for r in NY.load("zcta.json")["rows"]}, {r["pwsid"]: r["name"] for r in NY.load("water-systems.json")["rows"]}
    j = json.loads(p.read_text(encoding="utf-8"))
    rows = {r["zcta"]: r for r in j["rows"]}
    with open(Path(__file__).resolve().parent / "served_zips.csv", encoding="utf-8", newline="") as f:
        for t in csv.DictReader(f):
            s, z = t["pwsid"], t["zip"]
            there = [x["pwsid"] for x in rows.get(z, {}).get("systems", [])]
            if there or z not in areas or s not in known:
                print(f"{z}: left as it is ({'it is no ZIP code area' if z not in areas else s + ' is not in the build' if s not in known else 'it has ' + ', '.join(there)})"); continue
            rows[z] = {"zcta": z, "systems": [{"pwsid": s, "share": None, "match": "zip_listed"}]}
            print(f"{z}: {known[s]} put in")
    j["rows"] = [rows[z] for z in sorted(rows)]
    p.write_text(json.dumps(j, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")


# ---------- names of New York's own limits
def names(dest):
    """Run after pipeline/older.py and pipeline/rule500.py. older.py looks violations up by EPA's names. A second run changes nothing. Only New York's folder is touched."""
    tally = {}
    def new(old):
        k = old.strip().lower()
        if k in NAMES:
            return NAMES[k]
        if "perfluoro" in k or "pfoa" in k or "pfos" in k:
            which = "PFOA" if "pfoa" in k or "octanoic" in k else "PFOS" if "pfos" in k or "octanesulf" in k or "octane sulf" in k else None
            return PFAS.get(which, old)
        return "1,4-Dioxane" if re.search(r"dioxane\b", k) else old
    def walk(x):
        if isinstance(x, dict):
            if isinstance(x.get("contaminant"), str) and (n := new(x["contaminant"])) != x["contaminant"]:
                tally[x["contaminant"], n] = tally.get((x["contaminant"], n), 0) + 1
                x["contaminant"] = n
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    for f in ("water-systems.json", "neighbors.json"):
        p = Path(dest) / "NY" / f
        if not p.exists():
            print(f"  {f}: not there"); continue
        text = p.read_text(encoding="utf-8")
        j = json.loads(text)
        if json.dumps(j, ensure_ascii=False, separators=(",", ":")) != text:
            sys.exit(f"{f} isn't written the way the pipeline writes it. Nothing was written")
        if f == "neighbors.json":      # systems of other states stay as they are
            for s in j.get("systems", []):
                if str(s.get("pwsid", "")).startswith("NY"):
                    walk(s)
        else:
            walk(j["rows"])
        p.write_text(json.dumps(j, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for (a, b), n in sorted(tally.items()):
        print(f"  {n} x {a} is now {b}")
    left = sorted({v["contaminant"] for s in json.loads((Path(dest) / "NY" / "water-systems.json").read_text(encoding="utf-8"))["rows"] for v in s["violations_5y"]})
    print("every name in New York's file now:", left)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "places": places, "bases": bases, "app": app, "names": names}[sys.argv[1]](*sys.argv[2:])
