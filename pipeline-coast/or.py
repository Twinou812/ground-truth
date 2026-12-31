"""Oregon's own records. Run after the shared build has made site-data/OR/site/.

  .venv/bin/python -I pipeline-coast/or.py fetch    # ten downloads into data/raw/OR-local/<date>/
  .venv/bin/python -I pipeline-coast/or.py places pipeline-us/places/OR.csv    # water systems the shared build couldn't place; build Oregon again after it
  .venv/bin/python -I pipeline-coast/or.py build    # writes site-data/OR/local/local-facts.json (or into the folder in GT_OUT)
  .venv/bin/python -I pipeline-coast/or.py check    # counts everything again another way

What it says, all in local-facts.json, one number for a ZIP code area:
- boil_*: one line for each water system with a notice on the state's list of boil and do-not-drink notices, campgrounds and the like included.
- radon_*: the state's radon rating of the ZIP code and how many homes or buildings it rests on. radon_kit: ZIP codes on the state's list for a free kit.
- nitrate_area: the Lower Umatilla Basin, where many home wells have too much nitrate.
- dry_wells: reports of wells that ran dry or low. Fewer than 3 in a ZIP code area are left out, so nobody can be picked out.
- landslides, old_mines, air_permits, tsunami.

Privacy: the dry well layer also has columns for names, phones, e-mails and streets, the notices layer has staff names and phones, the mine layer has
owners. None of those fields is ever asked for. The radon service has a second table that looks like single homes' results. It is never opened.
"""
import datetime as dt, json, re, shutil, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import more as m  # noqa: E402

OR = m.State("OR", 2991)      # Oregon Lambert, in meters. 2992 is the same map in feet: with it, half a mile was 0.15 mile (until December 26, 2026)
OHA = "https://services.arcgis.com/uUvqNMGPm7axC2dD/arcgis/rest/services"
DOGAMI = "https://gis.dogami.oregon.gov/arcgis/rest/services/Public"
PWS = OHA + "/pws_active/FeatureServer/0"
NOTICES = OHA + "/advisories/FeatureServer/0"
RADON = OHA + "/Indoor_Radon_Risk_WFL1/FeatureServer/1"
BASIN = OHA + "/Groundwater_Management_Areas/FeatureServer/0"
FACTORIES = OHA + "/CAO_Facility_Map_Data_August_2026/FeatureServer/0"
DRY = "https://gis.wrd.state.or.us/server/rest/services/field_collect/Dry_well_complaints_public_v2c/MapServer/0"
MINES = DOGAMI + "/MILO/MapServer/1"
SLIDES = DOGAMI + "/SLIDO_Inventory/MapServer/1"
WAVES = DOGAMI + "/OTGC1/MapServer/12"
KITS = "https://www.oregon.gov/oha/PH/HEALTHYENVIRONMENTS/HEALTHYNEIGHBORHOODS/RADONGAS/Documents/freetestkitzips.pdf"

NOTICE_PAGE = "https://yourwater.oregon.gov/advisories.php"
RADON_PAGE = "https://www.oregon.gov/oha/PH/HEALTHYENVIRONMENTS/HEALTHYNEIGHBORHOODS/RADONGAS/Pages/zipcode.aspx"
BASIN_PAGE = "https://www.oregon.gov/oha/PH/HEALTHYENVIRONMENTS/DRINKINGWATER/SOURCEWATER/DOMESTICWELLSAFETY/Pages/LUBGWMA-Frequently-Asked-Questions.aspx"
CAO_PAGE = "https://www.oregon.gov/deq/aq/cao/pages/facilities.aspx"
DRY_PAGE = "https://www.oregon.gov/owrd/drywell"
WAVE_PAGE = "https://nvs.nanoos.org/TsunamiEvac"
SLIDE_PAGE = "https://gis.dogami.oregon.gov/maps/hazvu/"
FEW = 3
WELL_HELP = "541-952-9254"      # the state's Lower Umatilla well help line, on its own page. The only phone number these files may hold
PERMIT_MONTH = ("August 2026", "agosto de 2026")
# How many rows each layer had on December 26, 2026. A download far from it stops the run.
SEEN = {"systems.json": 3315, "radon.json": None, "dry-wells.json": 1532, "mines.json": 2218, "slides.json": 15390, "factories.json": 422}


def fetch():
    today = dt.date.today().isoformat()
    a = lambda rows: [r["attributes"] for r in rows]
    def sized(name, rows):
        n = SEEN[name]
        if n and not 0.85 * n <= len(rows) <= 1.25 * n:
            sys.exit(f"{name}: {len(rows):,} rows now, {n:,} on December 26, 2026. Look before going on")
        return rows
    def waves():
        rows = m.shapes(WAVES, ["Tsunami_Region"], "OBJECTID", page=200, coarse=0.0002)
        words = {str(r["Tsunami_Region"] or "").strip() for r, _ in rows}
        if odd := {w for w in words if w and not re.match(r"(Distant Tsunami|Local Tsunami|Outside|OPTIONAL)", w)}:
            sys.exit(f"tsunami zones with a name nobody has read the meaning of: {sorted(odd)}")
        return m.as_wkt([(r, s) for r, s in rows if re.match(r"(Distant|Local) Tsunami", str(r["Tsunami_Region"] or "").strip())])
    def dry():     # the only fields ever asked for. The place is a home's, so it is kept to about 100 meters, only here, only to find the ZIP code area
        rows = m.layer(DRY, ["date_dry_or_slow", "problem_type", "record_status", "well_status"], "OBJECTID", geometry=3)
        return [{**r["attributes"], "lat": (r.get("geometry") or {}).get("y"), "lon": (r.get("geometry") or {}).get("x")} for r in rows]
    m.fetch(OR, {
        "systems.json": lambda: sized("systems.json", a(m.layer(PWS, ["PWS", "PWSName", "CountyServed", "SystemType", "PopulationServed", "pwslat", "pwslong", "dataonline"], "ObjectId"))),
        "notices.json": lambda: {"checked": today, "rows": a(m.layer(NOTICES, ["PWS_Number", "Advisory_Type", "Advisory_Reason", "Begin_Date", "Area_Affected"], "ObjectId"))},
        "radon.json": lambda: a(m.layer(RADON, ["ZIP_CODE", "Join_Count", "USER_MaxOfTestResult", "USER_AvgOfTestResult", "USER_MaxOfGTE4", "PercGTE4", "Overall_risk_cat"], "OBJECTID")),
        "kits.pdf": lambda: m.get(KITS),
        "basin.json": lambda: m.as_wkt(m.shapes(BASIN, ["NAME"], "OBJECTID", coarse=0)),
        "dry-wells.json": lambda: sized("dry-wells.json", dry()),
        "mines.json": lambda: sized("mines.json", a(m.layer(MINES, ["Type", "CommoditiesProduced", "YearProductionStarted", "Latitude", "Longitude"], "OBJECTID", "Type='metal' AND CommoditiesProduced IS NOT NULL"))),
        "slides.json": lambda: sized("slides.json", [{**r["attributes"], "lat": (r.get("geometry") or {}).get("y"), "lon": (r.get("geometry") or {}).get("x")} for r in m.layer(SLIDES, ["UNIQUE_ID", "YEAR"], "OBJECTID", geometry=4)]),
        "factories.json": lambda: sized("factories.json", a(m.layer(FACTORIES, ["CAO_Permit_Status", "Lat", "Long"], "ObjectId"))),
        "tsunami.json": waves,
    })


# ---------- water systems
def state_points():
    """{EPA's number: (state's row)}: the state puts a point in the middle of each system's service area."""
    ok, out = m.usable(OR), {}
    for r in OR.raw_json("systems.json"):
        k = str(r["PWS"]).strip()
        if not re.fullmatch(r"\d{5}", k):
            sys.exit(f"a system number that isn't five digits: {k!r}")
        if ok(r["pwslat"], r["pwslong"]):
            out["OR41" + k] = r
    return out


def unplaced():
    import csv
    p = OR.site.parent / "unplaced.csv"
    return {r["pwsid"]: r for r in csv.DictReader(p.open(encoding="utf-8", newline=""))} if p.exists() else {}


def rule_test(pts, z):
    """The rule on the systems that have a map: is the ZIP code area with the state's point one the map reaches? Gives the share that is right."""
    to = {}
    for r in OR.load("zcta-water.json")["rows"]:
        for s in r["systems"]:
            if s["match"] != "community":
                to.setdefault(s["pwsid"], {})[r["zcta"]] = s.get("share")
    people = {r["pwsid"]: r["population"] or 0 for r in OR.load("water-systems.json")["rows"]}
    ks = sorted(k for k in to if k in pts and k in z)
    good = [k for k in ks if z[k] in to[k]]
    off = sorted((k for k in ks if z[k] not in to[k]), key=lambda k: -people.get(k, 0))
    print(f"the rule tried on the {len(ks)} systems with a map: right for {len(good)} ({len(good) / max(1, len(ks)):.1%}). Wrong, biggest first:")
    for k in off[:25]:
        print(f"  {k} {pts[k]['PWSName']}, {people.get(k, 0):,} people: the point is in {z[k]}, the map in {sorted(to[k])[:8]}")
    return len(good) / max(1, len(ks))


def places(table):
    """Gives the systems the shared build couldn't place the ZIP code area their state point is in, when that area is in the county EPA's record names."""
    pts, near = state_points(), m.towns_near(OR)
    z = m.zip_of(OR, [(k, float(r["pwslat"]), float(r["pwslong"])) for k, r in pts.items()], 0.25)
    county = {r["zcta"]: r["county_name"] for r in OR.load("zcta.json")["rows"]}
    if rule_test(pts, z) < 0.85:
        sys.exit("the state's points agree with EPA's map too seldom to place anything by them. Nothing written")
    bare = lambda s: re.sub(r" county$", "", str(s or "").strip().lower())
    new, rest, across = [], [], []
    day = OR.day().name
    for k, r in sorted(unplaced().items(), key=lambda x: -int(float(x[1]["people"] or 0))):
        people = int(float(r["people"] or 0))
        if people == 0:
            rest.append((k, r["name"], "serves nobody directly"))
        elif k not in pts or k not in z:
            rest.append((k, r["name"], "no state point" if k not in pts else "its point is in no ZIP code area"))
        else:
            says, is_in = bare(pts[k]["CountyServed"]), bare(county[z[k]])
            if is_in not in (bare(r["county_served"]), says):
                across.append((k, r["name"], people, z[k], county[z[k]], r["county_served"]))
            town = near(float(pts[k]["pwslat"]), float(pts[k]["pwslong"]))
            new.append([k, "zip", "", town, z[k], town, town, f"the state's own point for the middle of its service area is in ZIP area {z[k]} (Oregon Health Authority, active public water systems, {day})"])
    m.add_places(table, new)
    print(f"placed: {len(new)}, {sum(int(float(unplaced()[r[0]]['people'] or 0)) for r in new):,} people. In a ZIP code area filed under another county, which is fine near a county line: {len(across)}")
    for r in across:
        print("  ", *r)
    print(f"not placed: {len(rest)}")
    for r in rest:
        print("  ", *r)


REASONS = [("byproduct", "chemicals left by the chlorine", "químicos que deja el cloro"), ("voc", "fuel or solvent chemicals (VOCs)", "químicos de combustibles o solventes (VOCs)"), ("soc", "farm or factory chemicals (SOCs)", "químicos agrícolas o industriales (SOCs)"), ("ioc", "metals or minerals (IOCs)", "metales o minerales (IOCs)"), ("pfas", "PFAS", "PFAS"), ("radionuclide", "radioactive metals", "metales radiactivos"),
           ("copper", "lead or copper", "plomo o cobre"), ("arsenic", "arsenic", "arsénico"), ("nitrate", "nitrate", "nitrato"), ("lead", "lead", "plomo"), ("manganese", "manganese", "manganeso"), ("cyano", "algae toxins", "toxinas de algas"), ("algae", "algae toxins", "toxinas de algas"), ("microcystin", "algae toxins", "toxinas de algas"), ("cylindro", "algae toxins", "toxinas de algas"),
           *((w, "chemicals left by the chlorine", "químicos que deja el cloro") for w in ("trihalo", "tthm", "haloacetic", "haa5", "chloroform")), *((w, "radioactive metals", "metales radiactivos") for w in ("uranium", "radium", "gross alpha")),
           ("unconfirmed", "possible E. coli bacteria, not confirmed", "posibles bacterias E. coli, sin confirmar"),
           ("e. coli", "E. coli bacteria", "bacterias E. coli"), ("e.coli", "E. coli bacteria", "bacterias E. coli"), ("coliform", "bacteria", "bacterias"), ("filtration", "a problem with the filter plant", "un problema en la planta de filtrado"),
           ("turbidity", "cloudy water", "agua turbia"), ("pressure", "a loss of pressure", "una pérdida de presión"), ("main break", "a broken main", "una tubería principal rota"), ("chlorin", "a problem with the chlorine", "un problema con el cloro"), ("disinfect", "a problem with the disinfection", "un problema con la desinfección")]
STRONGER = {"arsenic", "nitrate", "lead", "lead or copper", "manganese", "algae toxins", "metals or minerals (IOCs)", "radioactive metals", "PFAS"}
VAPOR = {"fuel or solvent chemicals (VOCs)", "farm or factory chemicals (SOCs)", "chemicals left by the chlorine"}      # boiling can put these in the air


COUNTIES = "BAKER|BENTON|CLACKAMAS|CLATSOP|COLUMBIA|COOS|CROOK|CURRY|DESCHUTES|DOUGLAS|GILLIAM|GRANT|HARNEY|HOOD RIVER|JACKSON|JEFFERSON|JOSEPHINE|KLAMATH|LAKE|LANE|LINCOLN|LINN|MALHEUR|MARION|MORROW|MULTNOMAH|POLK|SHERMAN|TILLAMOOK|UMATILLA|UNION|WALLOWA|WASCO|WASHINGTON|WHEELER|YAMHILL"
SHORT = [(r"WTR", "WATER"), (r"ASSOC|ASSN", "ASSOCIATION"), (r"DIST", "DISTRICT"), (r"IMP", "IMPROVEMENT"), (r"PKS", "PARKS"), (r"CO(?= PARK)", "COUNTY"), (r"CO(?= INC)", "COMPANY"), (r"CO$", "COMPANY"), (r"SO(?= )", "SOUTH"), (r"MHP", "MOBILE HOME PARK"), (r"RV PK", "RV PARK"), (r"CG", "CAMPGROUND")]


def full_name(name):
    """A name from the state's list, which is in capitals and cut short: TIDEWATER GRANGE DIST IMP CO is Tidewater Grange District Improvement Company."""
    name = " ".join(str(name).split())
    if not re.search("[a-z]", name):
        name = re.sub(rf"^((?:.* )?(?:{COUNTIES})) CO$", r"\1 COUNTY", name)
        for a, b in SHORT:
            name = re.sub(rf"\b(?:{a})\b" if "$" not in a else rf"\b{a}", b, name)
    return re.sub(r"\b(Usfs|Blm|Odot)\b", lambda x: x[0].upper(), m.calm(name))


def notices():
    j = OR.raw_json("notices.json")
    for r in j["rows"]:
        r["Advisory_Type"] = str(r["Advisory_Type"]).strip()
    checked = dt.date.fromisoformat(j["checked"])
    pts, (to, name) = state_points(), m.served(OR)
    types = {str(r["Advisory_Type"]).strip() for r in j["rows"]}
    if odd := types - {"Boil Water", "Do Not Drink Water", "Do Not Drink", "Do Not Use Water", "Do Not Use", "No Contact With Water"}:
        sys.exit(f"a kind of notice nobody has read the meaning of: {sorted(odd)}")
    rows, unknown = {}, {}
    for r in j["rows"]:
        rows.setdefault("OR41" + str(r["PWS_Number"]).strip().zfill(5), []).append(r)
    facts, by_point = [], {}
    for k, rs in sorted(rows.items()):
        r = min(rs, key=lambda r: (str(r["Advisory_Type"]).startswith("Boil"), not re.search("Use|Contact", str(r["Advisory_Type"])), r["Begin_Date"] or 0))      # the stricter one, then the oldest
        z, reach = to.get(k), 0
        community = k in name
        if not z:
            p = pts.get(k)
            z, reach = m.zips_at(OR, {(float(p["pwslat"]), float(p["pwslong"]))}) if p else (set(), 0)
            by_point[k] = f"{p and p['PWSName']}: {sorted(z)}, within {reach} miles"
        if not z:
            print(f"NO PLACE: {k} has a notice and no ZIP code area within 40 miles. check() will fail on it: find out where it is.")
            continue
        own = m.calm(name[k]) if community else full_name(pts[k]["PWSName"]) if str(pts[k]["PWSName"] or "").strip() else f"system {k[2:]}"
        own_es = own.replace("system", "el sistema") if own == f"system {k[2:]}" else own
        # What the state says it is, for one that isn't among EPA's community systems. Two of its kinds serve homes: very small ones (4 to 14 connections, or 10
        # to 24 people at a business or public place), and a community system EPA's file doesn't have yet.
        kind_of = None if community else str(pts[k]["SystemType"] or "").strip()      # a blank: the line gives the name and says no more of what it is
        if kind_of not in (None, "", "Oregon Very Small", "Community", "Transient Non-community", "Non-transient Non-community"):
            sys.exit(f"a kind of water system nobody has read the meaning of: {kind_of!r}")
        homes = kind_of in ("Oregon Very Small", "Community", "")
        why = next(((e, s) for w, e, s in REASONS if re.search(r"\b" + re.escape(w), str(r["Advisory_Reason"] or "").lower())), None)
        if not why:
            unknown[k] = r["Advisory_Reason"]
        boil = str(r["Advisory_Type"]).startswith("Boil")
        if boil and not why:
            print(f"LOOK: {k} is listed as a boil notice, and we have no words for its reason: {r['Advisory_Reason']!r}. The line says to boil. Is that right for this reason?")
        use = bool(re.search("Use|Contact", str(r["Advisory_Type"])))
        d = dt.datetime.fromtimestamp(r["Begin_Date"] / 1000, dt.timezone.utc).date() if r["Begin_Date"] is not None else None
        kind = ("a boil water notice", "un aviso de hervir el agua") if boil else ("a notice not to use the water", "un aviso de no usar el agua") if use else ("a notice not to drink the water", "un aviso de no tomar el agua")
        who = (own, own_es) if community or kind_of in ("Community", "") else (f"{own}, a very small water system", f"{own_es}, un sistema de agua muy pequeño") if homes else (f"{own}, which has a water system of its own", f"{own_es}, que tiene su propio sistema de agua")
        because = (f" The reason listed: {why[0]}.", f" La razón que da la lista: {why[1]}.") if why else ("", "")
        since = (f", in place since {m.day_en(d)}", f", vigente desde el {m.day_es(d)}") if d else ("", "")
        if boil and why and why[0] in VAPOR:
            print(f"LOOK: {k} is listed as a boil notice, and its reason is {why[0]}. The line says not to boil")
            do = (f"The reason listed is {why[0]}, so don't boil it: boiling can put the chemicals in the air you breathe. Use bottled water, and ask your water system what to do.", f"La razón que da la lista es {why[1]}, así que no la hierva: al hervirla pueden pasar los químicos al aire que respira. Use agua embotellada y pregunte a su sistema de agua qué hacer.")
            because = ("", "")
        elif boil and why and why[0] in STRONGER:      # boiling can't be the right step for these, whatever the list's heading
            print(f"LOOK: {k} is listed as a boil notice, and its reason is {why[0]}. The line says bottled water, not boiling")
            do = (f"The reason listed is {why[0]}, and boiling doesn't take that out. Use bottled water, and ask your water system what to do.", f"La razón que da la lista es {why[1]}, y hervir el agua no lo quita. Use agua embotellada y pregunte a su sistema de agua qué hacer.")
            because = ("", "")
        elif boil:
            do = ("Until you know more, bring it to a full rolling boil for 1 minute, 3 minutes above 5,000 feet, or use bottled water. Do this for drinking, cooking, baby formula, ice and brushing teeth.", "Mientras no sepa más, hiérvala a borbotones por 1 minuto, 3 minutos si vive a más de 5,000 pies de altura, o use agua embotellada. Haga esto para tomar, cocinar, preparar fórmula para bebés, hacer hielo y lavarse los dientes.")
        elif use:
            do = ("Don't use it for anything: not to drink, cook, wash, bathe or give to pets. Don't boil it. Use bottled water until your water system says you can use the tap.", "No la use para nada: ni para tomar, cocinar, lavar, bañarse o dar a las mascotas. No la hierva. Use agua embotellada hasta que su sistema de agua diga que puede usar la llave.")
        elif why and why[0] in VAPOR:
            do = ("Don't drink it or cook with it, and don't boil it: boiling can put the chemicals in the air you breathe. Use bottled water. If you wash, keep it short, with cool or lukewarm water and a window open.", "No la tome ni cocine con ella, y no la hierva: al hervirla pueden pasar los químicos al aire que respira. Use agua embotellada. Si se baña, que sea rápido, con agua fría o tibia y una ventana abierta.")
        elif why and why[0] in STRONGER:
            do = (f"Don't drink it or cook with it, and don't boil it: boiling makes {why[0]} stronger. Use bottled water.", f"No la tome ni cocine con ella, y no la hierva: al hervirla queda más {why[1]} en el agua. Use agua embotellada." if why[1] != "toxinas de algas" else "No la tome ni cocine con ella, y no la hierva: hervirla no quita las toxinas y puede concentrarlas. Use agua embotellada.")
        else:
            do = ("Don't drink it or cook with it, even boiled, until your water system says you can. Use bottled water.", "No la tome ni cocine con ella, ni siquiera hervida, hasta que su sistema de agua diga que se puede. Use agua embotellada.")
        partial = str(r.get("Area_Affected") or "").strip().lower().startswith("partial")
        about = ("The list says it covers only part of the system. Call to ask if your home is in it. ", "La lista dice que es solo para una parte del sistema. Llame para saber si su casa está incluida. ") if (community or homes) and partial else ("", "") if community else ("This is only for people who get their water from that system. ", "Esto es solo para quienes reciben el agua de ese sistema. ") if homes else ("This is only about the water at that place. ", "Esto es solo sobre el agua de ese lugar. ")
        facts.append(m.fact(f"boil_{k}", "water", NOTICE_PAGE, {c: 1 for c in z},
            (f"On {m.day_en(checked)}, the state's list showed {kind[0]} for {who[0]}{since[0]}.",
             f"{about[0]}{do[0]}{because[0]} It may have ended since. The state's list has today's. If your system isn't named here, that doesn't mean its water is safe.",
             "Oregon Health Authority, Drinking Water Services."),
            (f"El {m.day_es(checked)}, la lista del estado mostraba {kind[1]} para {who[1]}{since[1]}.",
             f"{about[1]}{do[1]}{because[1]} Puede que ya haya terminado. La lista del estado tiene los de hoy. Si su sistema no aparece aquí, eso no quiere decir que su agua sea segura.",
             "Autoridad de Salud de Oregón (OHA), Servicios de Agua Potable.")))
    print(f"notices: {len(j['rows'])} rows, {len(facts)} systems. Placed by the state's points: {by_point}")
    print(f"reasons with no words of ours, so the line gives none: {unknown}")
    return facts


# ---------- radon
def kit_list():
    """The ZIP codes on the state's free kit list, from the PDF when this machine can read it, else the list read on December 26, 2026 (a copy from November)."""
    saved = set((Path(__file__).resolve().parent / "or-free-radon-kits.txt").read_text().split("\n", 1)[1].split())
    pdf = OR.day() / "kits.pdf"
    if shutil.which("pdftotext"):
        text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, timeout=120).stdout
        now = set(re.findall(r"\b97\d{3}\b", text))
        if 100 <= len(now) <= 420:
            print(f"free kit list: {len(now)} ZIP codes in the PDF. Not in our saved list: {sorted(now - saved)}. Gone from it: {sorted(saved - now)}")
            return now, True
        print(f"free kit list: the PDF gave {len(now)} ZIP codes, which can't be right, so the saved list is used")
    else:
        print("free kit list: pdftotext isn't on this machine, so the saved list is used")
    return saved, False


def radon():
    """The state puts asterisks around a rating that rests on few tests: "Risk Level with asterisks (i.e *Low*) indicates there are only 5-19 locations with a
    radon test result" (Indoor Radon Test Results Summary, Oregon Radon Awareness Program, 2023), and its guide to the levels calls such a rating provisional."""
    zips = {r["zcta"] for r in OR.load("zcta.json")["rows"]}
    levels = {"Low": ("low", "Low", "Bajo"), "Moderate": ("moderate", "Moderate", "Moderado"), "High": ("high", "High", "Alto")}
    by, odd, gone, unlike = {}, {}, [], []
    for r in OR.raw_json("radon.json"):
        z, w, n = str(r["ZIP_CODE"]).strip()[:5], str(r["Overall_risk_cat"] or "").strip(), int(r["Join_Count"] or 0)
        none = w.startswith("Not Assigned") or w == ""
        if w == "" and n >= 5:      # the state gives no rating under 5 tested places. A blank with more isn't that
            print(f"LOOK: radon in {z} has {n} tested places and a blank for the rating. No line on radon there")
            continue
        star = re.fullmatch(r"\*(\w+)\*", w)
        w = star[1] if star else w
        if not none and w not in levels:
            odd[w] = odd.get(w, 0) + 1
            continue
        if z not in zips:
            gone.append(z)
            continue
        key = "radon_none" if none else f"radon_{levels[w][0]}" + ("_few" if star else "")
        if z in by:
            sys.exit(f"radon: {z} is listed twice")
        by[z] = (key, n)
        if not none and bool(star) != (5 <= n <= 19):
            unlike.append(f"{z} {r['Overall_risk_cat']} from {n}")
    if odd:
        sys.exit(f"radon levels nobody has read the meaning of: {odd}")
    marked = sum(k.endswith("_few") for k, _ in by.values())
    print(f"radon: {marked} ratings with asterisks, which the state gives to 5 to 19 tested places. Ratings that don't fit that: {len(unlike)} {unlike}")
    if len(unlike) > 0.05 * len(by):
        sys.exit("radon: the asterisks don't go with 5 to 19 tested places, so they may mean something else now")
    print(f"radon: {len(by)} ZIP codes, {len(gone)} not a ZIP code area here: {sorted(gone)[:12]}")
    src = ("Oregon Health Authority, radon risk levels by ZIP code, 2024.", "Autoridad de Salud de Oregón (OHA), niveles de riesgo de radón por código postal, 2024.")
    base = ("People chose to test and share their results, so this isn't a survey of all homes.",
            "La gente decidió hacer la prueba y compartir el resultado, así que no es un estudio de todas las casas.")
    after = {"low": ("A home can still be high in a place rated Low. Only a test of your own home can tell you.", "Una casa puede tener mucho radón aunque el lugar tenga nivel Bajo. Solo una prueba en su propia casa se lo dice."),
             "moderate": ("Homes next door to each other can differ a lot. Only a test of your own home can tell you.", "Dos casas vecinas pueden ser muy distintas. Solo una prueba en su propia casa se lo dice."),
             "high": ("Test your home, even if a neighbor's was fine. Only a test of your own home can tell you.", "Haga la prueba en su casa, aunque la de su vecino haya salido bien. Solo una prueba en su propia casa se lo dice.")}
    facts = []
    for w, (k, en, es) in levels.items():
        note = tuple(f"{a} {b}" for a, b in zip(base, after[k]))
        for few in ("", "_few"):
            mark = (" The state puts asterisks on this rating because it has few test results here.", " El estado pone asteriscos en esta calificación porque tiene pocos resultados aquí.") if few else ("", "")
            only = ("only ", "solo ") if few else ("", "")
            tail = (", so the rating could change", ", así que la calificación podría cambiar") if few else ("", "")
            facts.append(m.fact(f"radon_{k}{few}", "home", RADON_PAGE, {z: n for z, (q, n) in by.items() if q == f"radon_{k}{few}"},
                ({"one": f"The state rates radon in this ZIP code as {en}, from 1 tested home or building{tail[0]}.", "many": f"The state rates radon in this ZIP code as {en}, from {only[0]}{{n}} tested homes or buildings{tail[0]}."}, note[0] + mark[0], src[0]),
                ({"one": f"El estado califica el radón en este código postal como {es}, con 1 casa o edificio analizado{tail[1]}.", "many": f"El estado califica el radón en este código postal como {es}, con {only[1]}{{n}} casas o edificios analizados{tail[1]}."}, note[1] + mark[1], src[1])))
    facts.append(m.fact("radon_none", "home", RADON_PAGE, {z: n for z, (q, n) in by.items() if q == "radon_none"},
        ({"zero": "The state has no radon test results for this ZIP code, so it gives no rating.", "one": "The state gives no radon rating for this ZIP code: it has results from only 1 home or building.", "many": "The state gives no radon rating for this ZIP code: it has results from only {n} homes or buildings."},
         "No rating doesn't mean no radon. Only a test of your own home can tell you.", src[0]),
        ({"zero": "El estado no tiene resultados de pruebas de radón para este código postal, así que no da una calificación.", "one": "El estado no da una calificación de radón para este código postal: solo tiene el resultado de 1 casa o edificio.", "many": "El estado no da una calificación de radón para este código postal: solo tiene resultados de {n} casas o edificios."},
         "Que no haya calificación no quiere decir que no haya radón. Solo una prueba en su propia casa se lo dice.", src[1])))
    kits, fresh = kit_list()
    when = OR.day().name if fresh else "2026-11"
    d = dt.date.fromisoformat(when) if fresh else None
    facts.append(m.fact("radon_kit", "home", RADON_PAGE, {z: 1 for z in sorted(kits & zips)},
        ("This ZIP code is on the state's list for a free radon test kit.",
         f"One kit for each home, for the home you live in. Ask at radon.program (at) oha.oregon.gov. The state makes the list new each December. We read {'it on ' + m.day_en(d) if d else 'the list of November 2026'}.",
         "Oregon Health Authority, Oregon Radon Awareness Program."),
        ("Este código postal está en la lista del estado para recibir una prueba de radón gratis.",
         f"Una prueba por casa, para la casa donde vive. Pídala en radon.program (arroba) oha.oregon.gov. El estado renueva la lista cada diciembre. Leímos {'la lista el ' + m.day_es(d) if d else 'la de noviembre de 2026'}.",
         "Autoridad de Salud de Oregón (OHA), programa de radón.")))
    print(f"free kits: {len(kits & zips)} ZIP code areas; on the list but no area here: {sorted(kits - zips)}")
    return facts


# ---------- land
def basin():
    rows = OR.raw_json("basin.json")
    names = {r["NAME"] for r in rows}
    if names != {"Lower Umatilla Groundwater Management Area"}:
        sys.exit(f"the nitrate area layer holds something else now: {names}")
    s = m.share(OR, m.frame(OR, rows))
    z = {c: v for c, v in s.items() if v >= 0.005}
    print(f"Lower Umatilla: share of each ZIP code area inside: { {c: round(v, 3) for c, v in sorted(z.items())} }; under half a percent and left out: {sorted(set(s) - set(z))}")
    en = "{part} of this ZIP code area is in the Lower Umatilla Basin, where many home wells have too much nitrate."
    es = "{part} de la zona de este código postal está en la cuenca Lower Umatilla, donde muchos pozos de casas tienen demasiado nitrato."
    note = (f"If you use a well inside the basin, the state tests it for nitrate for free, and brings free water if it's over the limit. Call {WELL_HELP}. Don't boil the water: that makes nitrate stronger. City water there is tested by law.",
            f"Si usa un pozo dentro de la cuenca, el estado le analiza el nitrato gratis, y le lleva agua gratis si pasa del límite. Llame al {WELL_HELP}. No hierva el agua: así el nitrato se concentra más. El agua de la ciudad ahí se analiza por ley.")
    src = ("Oregon Health Authority and Oregon DEQ, groundwater management areas.", "Autoridad de Salud de Oregón (OHA) y DEQ de Oregón, áreas de manejo del agua subterránea.")
    out = []
    for key, test, part in (("nitrate_area", lambda v: v >= 0.9, ("All or nearly all", "Toda o casi toda la parte")), ("nitrate_area_part", lambda v: v < 0.9, ("Part", "Una parte"))):
        e = en.replace("{part}", part[0])
        s_ = es.replace("{part}", part[1]) if key != "nitrate_area" else "Toda o casi toda la zona de este código postal está en la cuenca Lower Umatilla, donde muchos pozos de casas tienen demasiado nitrato."
        out.append(m.fact(key, "well", BASIN_PAGE, {c: 1 for c, v in z.items() if test(v)}, (e, note[0], src[0]), (s_, note[1], src[1])))
    return out


def tsunami():
    """The zone for a quake far away also holds the water itself, and the Columbia's and the Willamette's water with the tide in it: to Bonneville Dam and Oregon
    City. Nobody has to leave Portland: a study at Oregon State University found the rise there almost too small to measure. The zone for a quake close by lies on the land
    past that water, all along the coast and up the river to about Clatskanie, so a ZIP code area counts when that one reaches it."""
    g = m.frame(OR, OR.raw_json("tsunami.json"), ("Tsunami_Region",))
    near = g.Tsunami_Region.str.strip().str.startswith("Local")
    s, every = m.share(OR, g[near]), m.share(OR, g)
    z = {c: 1 for c, v in s.items() if v > 0.0002}
    print(f"tsunami: {len(z)} ZIP code areas reach into the zone on land, most {sorted(((round(every[c], 2), c) for c in z), reverse=True)[:6]}")
    print(f"  only the water of the other zone is in these, so no line: { {c: round(v, 3) for c, v in sorted(every.items()) if c not in z and v > 0.0002} }")
    if not 20 <= len(z) <= 60:
        sys.exit("that many can't be right for Oregon's coast")
    return [m.fact("tsunami", "climate", WAVE_PAGE, z,
        ("Part of this ZIP code area is in a tsunami evacuation zone.", "If you feel a strong or long earthquake at the coast, drop, cover your head and hold on. When the shaking stops, walk inland and up to high ground right away, and stay there until officials say you can go back. Don't wait for a siren or a message. Look up your address on the state's evacuation map and practice the walk.", "Oregon Department of Geology and Mineral Industries (DOGAMI)."),
        ("Una parte de la zona de este código postal está en una zona de evacuación por tsunami.", "Si siente un terremoto fuerte o largo en la costa, agáchese, cúbrase la cabeza y agárrese. Cuando deje de temblar, camine de inmediato tierra adentro y a un lugar alto, y quédese ahí hasta que las autoridades digan que puede volver. No espere una sirena ni un mensaje. Busque su dirección en el mapa de evacuación del estado y practique el camino.", "Departamento de Geología e Industrias Minerales de Oregón (DOGAMI)."))]


def counted(name, rows, lat, lon):
    """{zip: how many of the rows}, and how many had no usable place or no ZIP code area."""
    ok = m.usable(OR)
    pts = [(i, float(r[lat]), float(r[lon])) for i, r in enumerate(rows) if ok(r[lat], r[lon])]
    z = {c: len(v) for c, v in m.by_zip(OR, pts).items()}
    print(f"{name}: {len(rows):,} rows, {len(rows) - len(pts)} with no usable place, {len(pts) - sum(z.values())} in no ZIP code area, most in {sorted(z.items(), key=lambda x: -x[1])[:5]}")
    return z


def slides():
    rows = OR.raw_json("slides.json")
    years = sorted(int(y[0]) for r in rows if (y := re.search(r"\b(1[89]\d\d|20\d\d)\b", str(r["YEAR"]))))
    print(f"landslides: years from {years[:3]} to {years[-3:]}, and {len(rows) - len(years):,} with none. {len(rows) - len({r['UNIQUE_ID'] for r in rows})} rows repeat a number")
    if not years or years[-1] > dt.date.today().year or len(years) < 0.2 * len(rows):
        sys.exit("landslides: the years can't be right")
    a, b, none, all_ = years[0], years[-1], f"{len(rows) - len(years):,}", f"{len(rows):,}"       # the layer's own page still says 1928 to 2018, but the list goes on, and over half of it has no year
    z = counted("landslides", OR.raw_json("slides.json"), "lat", "lon")
    return [m.fact("landslides", "climate", SLIDE_PAGE, z,
        ({"one": "The state's list has 1 landslide on record in this ZIP code area.", "many": "The state's list has {n} landslides on record in this ZIP code area."},
         f"Statewide, {none} of the {all_} on the list have no year, and the others date from {a} to {b}. Many were small, or along roads. A place with none on the list may never have been looked at closely. The state's free hazard map shows slide areas around one address.", "Worked out by Ground Truth from DOGAMI's statewide landslide list."),
        ({"one": "La lista del estado tiene 1 derrumbe registrado en la zona de este código postal.", "many": "La lista del estado tiene {n} derrumbes registrados en la zona de este código postal."},
         f"En todo el estado, {none} de los {all_} de la lista no tienen año, y los demás son de {a} a {b}. Muchos fueron pequeños, o junto a caminos. Puede que un lugar sin ninguno en la lista nunca se haya revisado de cerca. El mapa gratuito de peligros del estado muestra las zonas de derrumbes alrededor de una dirección.", "Calculado por Ground Truth con la lista estatal de derrumbes de DOGAMI."))]


def mines():
    rows = [r for r in OR.raw_json("mines.json") if str(r["CommoditiesProduced"] or "").strip()]
    print(f"old metal mines: {len(OR.raw_json('mines.json')) - len(rows)} have a blank where the metal should be, and aren't counted")
    if len(rows) < 0.95 * len(OR.raw_json("mines.json")):
        sys.exit("old metal mines: over 5 in 100 are blank. Look at why first")
    z = counted("old metal mines", rows, "Latitude", "Longitude")
    return [m.fact("old_mines", "nearby", "https://www.oregon.gov/dogami/milo/Pages/index.aspx", z,
        ({"one": "The state's geologists list 1 place in this ZIP code area where metal was mined.", "many": "The state's geologists list {n} places in this ZIP code area where metal was mined."},
         "The list doesn't say which ones are open, dangerous or leaking. Stay out of old mines. If you have a well close to one, ask a lab to test for arsenic and other metals.", "Worked out by Ground Truth from DOGAMI's mineral list (MILO). Only metal sites with something produced are counted."),
        ({"one": "Los geólogos del estado tienen en su lista 1 lugar en la zona de este código postal donde se sacó metal.", "many": "Los geólogos del estado tienen en su lista {n} lugares en la zona de este código postal donde se sacó metal."},
         "La lista no dice cuáles están abiertos, son peligrosos o tienen fugas. No entre en minas viejas. Si tiene un pozo cerca de una, pida a un laboratorio que busque arsénico y otros metales.", "Calculado por Ground Truth con la lista de minerales de DOGAMI (MILO). Solo se cuentan los sitios de metal que produjeron algo."))]


def permits():
    rows = OR.raw_json("factories.json")
    done = m.words("air permits, the review step", [r["CAO_Permit_Status"] for r in rows], {"Not Started", "In Progress", "Complete"}, 0.05).count("Complete")
    z = counted("factories with a state air permit", rows, "Lat", "Long")
    e = f"The state checks the health risk of their toxic air one by one, and had finished {done} of {len(rows)} statewide by {PERMIT_MONTH[0]}. Finished doesn't mean safe, and not started doesn't mean bad."
    s = f"El estado revisa una por una el riesgo para la salud de su aire tóxico, y había terminado {done} de {len(rows)} en todo el estado para {PERMIT_MONTH[1]}. Terminada no quiere decir segura, y sin empezar no quiere decir mala."
    return [m.fact("air_permits", "nearby", CAO_PAGE, z,
        ({"one": "1 factory or business in this ZIP code area has a state air permit.", "many": "{n} factories and businesses in this ZIP code area have a state air permit."}, e, "Oregon DEQ, Cleaner Air Oregon."),
        ({"one": "1 fábrica o negocio en la zona de este código postal tiene un permiso de aire del estado.", "many": "{n} fábricas y negocios en la zona de este código postal tienen un permiso de aire del estado."}, s, "DEQ de Oregón, programa Cleaner Air Oregon."))]


def dry():
    rows = OR.raw_json("dry-wells.json")
    words = {k: {} for k in ("record_status", "problem_type", "well_status")}
    for r in rows:
        for k in words:
            words[k][r[k]] = words[k].get(r[k], 0) + 1
    print("dry well reports, the state's own words:", words)
    m.words("dry wells, record status", [r["record_status"] for r in rows], {"active", "resolved", "duplicate", "not_tracking"}, 1)      # one with a blank is still a report
    m.words("dry wells, kind of problem", [r["problem_type"] for r in rows], {"dry", "producing_less"}, 1)
    z = counted("dry well reports", [r for r in rows if str(r["record_status"]).strip() != "duplicate"], "lat", "lon")
    shown = {c: n for c, n in z.items() if n >= FEW}
    years = sorted(dt.datetime.fromtimestamp(r["date_dry_or_slow"] / 1000, dt.timezone.utc).year for r in rows if r["date_dry_or_slow"])
    print(f"  shown for {len(shown)} ZIP code areas; {len(z) - len(shown)} have fewer than {FEW} and are left out. Years the wells failed: middle half {years[len(years) // 4]} to {years[3 * len(years) // 4]}")
    return [m.fact("dry_wells", "well", DRY_PAGE, shown,
        ({"one": "1 well in this ZIP code area has been reported to the state as dry or running low.", "many": "{n} wells in this ZIP code area have been reported to the state as dry or running low."},
         "Some are fixed by now. Only people who reported are counted, so there may be more. If your well fails, report it on the state's page.", "Worked out by Ground Truth from reports to the Oregon Water Resources Department."),
        ({"one": "1 pozo en la zona de este código postal se ha reportado al estado como seco o con poca agua.", "many": "{n} pozos en la zona de este código postal se han reportado al estado como secos o con poca agua."},
         "Algunos ya están arreglados. Solo se cuenta a quienes lo reportaron, así que puede haber más. Si su pozo falla, repórtelo en la página del estado.", "Calculado por Ground Truth con reportes al Departamento de Recursos Hídricos de Oregón."))]


def build():
    day = OR.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    facts = [f for part in m.parts(notices, radon, basin, tsunami, slides, mines, permits, dry) for f in part]
    facts = m.write(OR, facts, [], [src("Oregon Health Authority, water advisories", NOTICES), src("Oregon Health Authority, active public water systems", PWS), src("Oregon Health Authority, radon risk levels by ZIP code", RADON), src("Oregon Health Authority, free radon kit ZIP codes", KITS),
        src("Oregon DEQ and OHA, groundwater management areas", BASIN), src("Oregon DEQ, Cleaner Air Oregon facilities", FACTORIES), src("Oregon Water Resources Department, dry well reports", DRY), src("DOGAMI, mineral information layer (MILO)", MINES), src("DOGAMI, statewide landslide information (SLIDO)", SLIDES), src("DOGAMI, tsunami evacuation zones", WAVES)],
        f"Notices are what the state's list showed on {day}. Counts are of points inside each ZIP code area, or within half a mile of it. Dry well reports: areas with fewer than {FEW} are left out.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts)


# ---------- check: other code
def check():
    bad, f = m.plain_checks(OR, forbidden=("first_name", "last_name"))
    bad = m.only_our_phones(OR, bad, {WELL_HELP})
    zs = {z["zcta"]: z for z in OR.load("zcta.json")["rows"]}
    ok = m.usable(OR)
    for key, name, lat, lon, keep in (("landslides", "slides.json", "lat", "lon", None), ("old_mines", "mines.json", "Latitude", "Longitude", lambda x: str(x["CommoditiesProduced"] or "").strip()), ("air_permits", "factories.json", "Lat", "Long", None),
                                      ("dry_wells", "dry-wells.json", "lat", "lon", lambda x: str(x["record_status"]).strip() != "duplicate")):
        rows = [x for x in OR.raw_json(name) if keep is None or keep(x)]
        bad += m.differ(key, f[key]["zips"], m.recount(OR, [(x[lat], x[lon]) for x in rows if ok(x[lat], x[lon])]), (lambda n: n >= FEW) if key == "dry_wells" else (lambda n: n > 0))
    want = {"OR41" + str(x["PWS_Number"]).strip().zfill(5) for x in OR.raw_json("notices.json")["rows"]}
    got = {k[5:] for k in f if k.startswith("boil_")}
    if got != want:
        bad.append(f"notices: only in one: {sorted(got ^ want)}")
    server = m.ask(NOTICES, where="1=1", returnCountOnly="true")["count"]
    print(f"notices: {len(want)} systems saved, the state's list has {server} rows now")
    rad = {str(x["ZIP_CODE"]).strip()[:5]: x for x in OR.raw_json("radon.json")}
    for k, x in f.items():
        if k.startswith("radon_") and k != "radon_kit":
            for z, n in x["zips"].items():
                said = str(rad[z]["Overall_risk_cat"] or "Not Assigned").split("/")[0].strip()
                w = said.replace("*", "")
                if int(rad[z]["Join_Count"] or 0) != n or (w.lower() if w in ("Low", "Moderate", "High") else "none") != k.split("_")[1] or ("*" in said) != k.endswith("_few"):
                    bad.append(f"{k} {z}: {n} in the file, {rad[z]}")
    said = {z for k, x in f.items() if k.startswith("radon_") and k != "radon_kit" for z in x["zips"]}
    rad = {z: x for z, x in rad.items() if str(x["Overall_risk_cat"] or "").strip() or int(x["Join_Count"] or 0) < 5}
    if said != set(rad) & set(zs):
        bad.append(f"radon: only in one, the file or the state's list: {sorted(said ^ (set(rad) & set(zs)))[:12]}")
    if set(f["radon_kit"]["zips"]) != kit_list()[0] & set(zs):
        bad.append("free kits: the file and the state's list differ")
    (to, name), pts = m.served(OR), state_points()
    for k in sorted(got):       # a notice stands where the system is: where it serves, or else where the state's point is
        have = set(f[f"boil_{k}"]["zips"])
        at = to[k] if to.get(k) else {z for z, (sure, _) in m.recount(OR, [(float(pts[k]["pwslat"]), float(pts[k]["pwslong"]))]).items() if sure} if k in pts else set()
        if (have != set(at)) if to.get(k) else not set(at) <= have:
            bad.append(f"boil_{k}: in {sorted(have)}, and we expect {sorted(at)}")
    both = [z for z in zs if sum(z in x["zips"] for k, x in f.items() if k.startswith("radon_") and k != "radon_kit") > 1]
    if both:
        bad.append(f"two radon ratings for one ZIP code: {both[:5]}")
    for z, k, yes in (("97838", "nitrate_area", True), ("97818", "nitrate_area", True), ("97844", "nitrate_area", True), ("97201", "nitrate_area", False), ("97138", "tsunami", True), ("97110", "tsunami", True), *((z, "tsunami", True) for z in ("97103", "97146", "97136", "97135", "97367", "97365", "97394", "97498", "97439", "97467", "97420", "97411", "97444", "97415")), ("97701", "tsunami", False), ("97217", "tsunami", False), ("97231", "tsunami", False), ("97230", "tsunami", False)):   # Hermiston, Boardman, Irrigon; Seaside, Cannon Beach, then Astoria to Brookings, Bend, Portland
        there = any(z in f[q]["zips"] for q in f if q.startswith(k))
        if z in zs and there != yes:
            bad.append(f"{k} {'is missing' if yes else 'should not be'} in {z}")
    if low := {z: n for z, n in f["dry_wells"]["zips"].items() if n < FEW}:
        bad.append(f"dry wells shown for fewer than {FEW}: {low}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "places": places, "app": lambda dest: m.to_app(OR, dest)}[sys.argv[1]](*sys.argv[2:])
