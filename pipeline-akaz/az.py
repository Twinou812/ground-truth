"""Arizona's own records. Run after the shared build has made site-data/AZ/site/.

  .venv/bin/python -I pipeline-akaz/az.py fetch    # ten downloads into data/raw/AZ-local/<date>/
  .venv/bin/python -I pipeline-akaz/az.py build    # writes local-facts.json, local-sites.json and uranium-mines.json into site-data/AZ/local/ (or into GT_OUT)
  .venv/bin/python -I pipeline-akaz/az.py check    # counts everything again another way
  .venv/bin/python -I pipeline-akaz/az.py places pipeline-us/places/AZ.csv    # adds systems the shared build couldn't place; build that again after it
  .venv/bin/python -I pipeline-akaz/az.py app release/public/data    # puts the shared files and these into the app's AZ folder, the mines into facilities.json

- over_*: every water system on the state's list of systems over a limit, schools and workplaces included.
- pfas_*, pfas_under: what the state's own PFAS tests found, which cover far more small systems than EPA's national round. A system is
  named when PFOA or PFOS passed 4 ppt or PFHxS passed 10 in any sample. The state's own flag marks the same systems; check() compares.
- uranium-mines.json: old uranium mines on EPA's Navajo map, for facilities.json.
- cleanup_*: the state's cleanup list and military sites, in or within a mile of each ZIP code area. EPA's own list is already in the report.
- water_area_*: which state groundwater management area a ZIP code area touches. A yes or a no only: the Arizona Department of Water
  Resources asks people not to pass its map files on, so no shape or row of it is ever written out.
- ozone_days, pm10_days: days over the federal daily level at the closest monitor.
- valley_fever_*: cases by county in 2024. heat_deaths, heat_county: Maricopa County's 2025 count. Both typed from the agencies' PDF reports.
- local-sites.json: lakes and rivers where the state says to limit or skip some fish.
"""
import datetime as dt, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tools as t  # noqa: E402

AZ = t.State("AZ", 26912)
ADEQ = "https://services.arcgis.com/SzoH1oFM2apCSkx3/ArcGIS/rest/services"
PFAS = ADEQ + "/PFAS_DATA_PUBLIC_view/FeatureServer/0"
OVER = ADEQ + "/Drinking_Water_AGOL/FeatureServer/0"
CLEANUP = ADEQ + "/Superfund/FeatureServer/1"
FISH = ADEQ + "/Fish_Advisory/FeatureServer/0"
AREAS = "https://services.arcgis.com/C34zQ7veRS0V1t04/arcgis/rest/services/AMA_INA_2024/FeatureServer/0"
MINES = "https://edg.epa.gov/data/PUBLIC/R9/SFD1602304_NavajoNationAUM.gdb.zip"
MINES_PAGE = "https://www.epa.gov/navajo-nation-uranium-cleanup/aum-cleanup"
OVER_PAGE = "https://azdeq.gov/drinking-water-public-notices"
PFAS_PAGE = "https://azdeq.gov/PFAS_DW"
CLEANUP_PAGE = "https://azdeq.gov/WQARF-Registry"
FISH_PAGE = "https://azdeq.gov/fca"
AREAS_PAGE = "https://www.azwater.gov/node/6138"
FEVER_PDF = "https://www.azdhs.gov/documents/preparedness/epidemiology-disease-control/valley-fever/reports/valley-fever-2024.pdf"
HEAT_PDF = "https://www.maricopa.gov/Archive.aspx?ADID=6510"
AIR_MILES, SITE_MILES, LIMIT, LIMIT_6, MINE_MILES = 15, 1, 4.0, 10.0, 10

# Arizona Department of Health Services, Valley Fever 2024 report: county, cases, cases per 100,000. They add up to its 14,763.
FEVER = {"Apache": (60, 90.1), "Cochise": (94, 73.3), "Coconino": (98, 65.4), "Gila": (71, 131.5), "Graham": (40, 99.7), "Greenlee": (6, None),
         "La Paz": (29, 169.3), "Maricopa": (10697, 226.3), "Mohave": (172, 75.4), "Navajo": (116, 104.6), "Pima": (1596, 146.9), "Pinal": (1477, 305.2),
         "Santa Cruz": (27, 53.4), "Yavapai": (203, 80.6), "Yuma": (77, 35.3)}
# Maricopa County Department of Public Health, 2025 report, "Heat-Related Deaths by Injury ZIP Code". ZIP codes under 5 aren't shown.
HEAT = {"85007": 26, "85009": 23, "85017": 13, "85008": 11, "85021": 11, "85034": 11, "85006": 10, "85016": 9, "85201": 9, "85040": 8, "85204": 8, "85019": 7, "85029": 7,
        "85041": 7, "85022": 6, "85023": 6, "85032": 6, "85282": 6, "85301": 6, "85015": 5, "85020": 5, "85033": 5, "85051": 5, "85205": 5, "85210": 5, "85281": 5, "85283": 5,
        "85308": 5, "85340": 5}

DEFAULT_NOTE = ("Don't count on boiling to fix this. Ask the system what to drink until it is fixed, and what it is doing about it.", "No cuente con hervirla para arreglar esto. Pregunte al sistema qué agua tomar hasta que se arregle, y qué está haciendo.")
GERMS_AND_MORE = ("Use only bottled water until the system says it is safe. Boiling kills germs, but it doesn't take out the rest.", "Use solo agua embotellada hasta que el sistema diga que es segura. Hervirla mata los gérmenes, pero no quita lo demás.")
FOUND = {  # the list's word: English, Spanish, and what to do now
    "ARSENIC": ("arsenic", "arsénico", None),
    "NITRATE": ("nitrate", "nitrato", ("Don't give this water to a baby or use it for formula, and don't drink it if you are pregnant. Boiling makes nitrate stronger. Ask the system what to use instead.",
                                        "No le dé esta agua a un bebé ni la use para la fórmula, y no la tome si está embarazada. Hervirla hace más fuerte el nitrato. Pregunte al sistema qué usar en su lugar.")),
    "E. COLI": ("E. coli bacteria", "bacterias E. coli", ("Until the system says it is safe, use bottled water, or boil it hard for 3 minutes first.", "Hasta que el sistema diga que es segura, use agua embotellada, o hiérvala antes a borbotones por 3 minutos.")),
    "TTHM": ("trihalomethanes (they form when water is disinfected)", "trihalometanos (se forman al desinfectar el agua)", None),
    "TOTAL HALOACETIC ACIDS (HAA5)": ("haloacetic acids (they form when water is disinfected)", "ácidos haloacéticos (se forman al desinfectar el agua)", None),
    "SELENIUM": ("selenium", "selenio", None),
    "FLUORIDE": ("fluoride", "flúor", None),
    "COMBINED URANIUM": ("uranium", "uranio", None),
    # The list says "Exceeds Rule Limit" for the lead and copper rule. It doesn't say which metal, or whether it is a test or a missing treatment.
    "LCR": ("lead or copper", "plomo o cobre", ("The list doesn't say which of the two, or how much. Use only cold water, through a filter certified to remove lead, for drinking, cooking and baby formula. Ask the system what it found.",
                                                 "La lista no dice cuál de los dos, ni cuánto. Use solo agua fría, con un filtro certificado para quitar plomo, para tomar, cocinar y preparar fórmula. Pregunte al sistema qué encontró.")),
}
AREA = {"PHOENIX AMA": "Phoenix", "PINAL AMA": "Pinal", "PRESCOTT AMA": "Prescott", "SANTA CRUZ AMA": "Santa Cruz", "TUCSON AMA": "Tucson", "DOUGLAS AMA": "Douglas", "WILLCOX AMA": "Willcox",
        "RANEGRAS PLAIN AMA": "Ranegras Plain", "HARQUAHALA INA": "Harquahala", "JOSEPH CITY INA": "Joseph City", "HUALAPAI VALLEY INA": "Hualapai Valley"}
SMALL = {"AND", "OF", "THE"}
KEEP = {"PCE", "WCP", "ECP", "IS", "GC"}
NAMES = {"CAMP NAVAJO/OB OD": "Camp Navajo", "OB OD AREA": "Camp Navajo", "161ST AIR NATIONAL GUARD SKY HARBOR AIRPORT": "161st Air National Guard, Sky Harbor Airport", "LUKE WATERDOG RECREATION ANNEX": "Luke Waterdog Recreation Annex",
         "PAYSON PCE": "Payson", "VULTURE MILL SITE": "Vulture Mill", "SHANNON ROAD/EL CAMINO DEL CERRO": "Shannon Road and El Camino del Cerro", "YUMA ARMY PROVING GROUND": "Yuma Proving Ground", "DAVIS MONTHAN AIR FORCE BASE": "Davis-Monthan Air Force Base"}


def fetch():
    t.fetch(AZ, {
        # No staff or well numbers: those fields are never asked for. Places are only used to find a ZIP code area, never written out.
        "pfas.json": lambda: [r["attributes"] for r in t.layer(PFAS, ["SDWISPWSNUMBER", "SAMPLEDATE_CHAR", "PFASCOMPOUNDACRONYM", "RESULTSCONVERTEDPPT", "DETECTION_CAT"], "ROW_ID", "PFASCOMPOUNDACRONYM IN ('PFOA','PFOS')", 2000)],
        "pfhxs.json": lambda: [r["attributes"] for r in t.layer(PFAS, ["SDWISPWSNUMBER", "SAMPLEDATE_CHAR", "PFASCOMPOUNDACRONYM", "RESULTSCONVERTEDPPT", "DETECTION_CAT"], "ROW_ID", "PFASCOMPOUNDACRONYM='PFHxS'", 2000)],
        "pfas-flags.json": lambda: [r["attributes"] for r in t.layer(PFAS, ["SDWISPWSNUMBER", "SDWISPWSNAME", "LATITUDEDD_WGS84", "LONGITUDEDD_WGS84"], "ROW_ID", "DETECTION_CAT='EXCEED'", 2000)],
        "over-all.json": lambda: {"checked": dt.date.today().isoformat(), "rows": [r["attributes"] for r in t.layer(OVER, ["PWS_Number", "PWS_Name", "Contaminen", "Source", "Latitude", "Longitude"], "FID")]},
        "cleanup.json": lambda: shapes(CLEANUP, "NAME,TYPE", "OBJECTID"),
        "fish.json": lambda: [r["attributes"] for r in t.layer(FISH, ["WB_NAME", "SPECIES", "TOXICANT", "COLOR", "CONSUMP_RE", "LAST_VISIT", "LAT", "LONG_"], "OBJECTID")],
        "areas.json": lambda: shapes(AREAS, "BASIN_NAME", "OBJECTID"),
        "monitors.json": lambda: t.aqs("04"),
        "navajo-mines.gdb.zip": lambda: t.get(MINES),
    })


def shapes(url, fields, oid):
    want = t.ask(url, returnCountOnly="true")["count"]
    j = t.ask(url, outFields=f"{oid},{fields}", outSR=4326, returnGeometry="true", geometryPrecision=5, f="geojson")
    if len(j["features"]) != want or len({f["properties"][oid] for f in j["features"]}) != want:
        sys.exit(f"{url}: the server counts {want} and sent {len(j['features'])}")
    return j


# Names no rule gets right, in words a person would use: (English, Spanish).
SAID = {"AZ0402355": ("Arizona Electric Power's Apache plant", "la planta Apache de Arizona Electric Power"),
        "AZ0403569": ("the Forest Service's Double Springs campground", "el campamento Double Springs del Servicio Forestal"),
        "AZ0404011": ("Freeport-McMoRan Miami (Barney)",) * 2,
        "AZ0404356": ("HAV Properties",) * 2,
        "AZ0404036": ("Tonto Basin Water (Roosevelt Lake Estates)",) * 2,
        "AZ0407079": ("Valley Utilities Water Company (Glendale)",) * 2,
        "AZ0407660": ("Shangri La Ranch",) * 2,
        "AZ0408035": ("Foothills Utilities (Kingman East)",) * 2,
        "AZ0408091": ("Gatlin Water Company",) * 2,
        "AZ0410007": ("Global Water's Lyn Lee system", "el sistema Lyn Lee de Global Water"),
        "AZ0410138": ("Marana Water's Airline and Lambert system", "el sistema Airline y Lambert de Marana Water"),
        "AZ0411185": ("the drivers' area at the Nissan Technical Center", "el área de conductores del Nissan Technical Center"),
        "AZ0412045": ("Crisantes Greenhouse",) * 2,
        "AZ0413029": ("Acme Water (Dells Water)",) * 2,
        "AZ0414442": ("El Prado Water Company (Cactus State)",) * 2,
        "AZ0420011": ("CalPortland's Rillito cement plant", "la planta de cemento Rillito de CalPortland")}
# Short forms on the state's lists. CS is Cactus State Utility Operating Company, which bought these small systems from 2022 on.
SPELL = [(r"^CS (.+)$", r"\1 (Cactus State)"), (r"^(.+?) - (.+)$", r"\1 (\2)"), (r",? (Inc|LLC)$", ""), (r"\bRV MHP\b", "RV and Mobile Home Park"), (r"\bMHP\b", "Mobile Home Park"),
         (r"\bMHC\b", "Mobile Home Community"), (r"\bDWID\b", "Domestic Water Improvement District (DWID)"), (r"\bWID\b", "Water Improvement District (WID)"),
         (r"\bCoop\b", "Co-op"), (r"\bAssoc\b", "Association"), (r" (Inc|LLC)(?= \()", "")]


def said(k, name):
    """A system's name as (English, Spanish), to stand inside a sentence."""
    if k in SAID:
        return SAID[k]
    for a, b in SPELL:
        name = re.sub(a, b, name)
    en = "the " + name if re.match("(City|Town|Village) of ", name) else name
    if (m := re.match(r"(City|Town) of ([^()]+)$", name)) and "Water" not in name:
        return en, {"City": "la ciudad de ", "Town": "el pueblo de "}[m[1]] + m[2]
    return en, name


def place(rows, to, name):
    """For systems the shared build has no ZIP code for: the ZIP code area their own point is in, or the closest one.
    rows: [(number, name on the state's list, lat, lon)]. Adds to `to`; gives {system: (English name, Spanish name)} for the ones that
    aren't a town's water system, and the ones with no place."""
    pts, on_list = {}, {}
    for k, n, a, o in rows:
        if to.get(k) and k in name:
            continue
        on_list[k] = " ".join((n or k).split())
        if a and o and 31 < a < 37.1 and -115 < o < -109:
            pts.setdefault(k, set()).add((a, o))
    own, far = {}, {}
    for k in on_list:
        z, far[k] = t.zips_at(AZ, pts.get(k, ()))
        if z:
            to[k] = to.get(k) or z
        if k not in name:
            own[k] = said(k, t.nice_name(on_list[k]))
    lost = sorted(k for k in on_list if not to.get(k))
    print("  placed by the state's own points: " + "; ".join(f"{k} {own.get(k, (name.get(k),))[0]} {sorted(to[k])} within {far[k]} miles" for k in sorted(on_list) if to.get(k)) + f". No place: {lost}")
    if lost:
        print(f"NO PLACE: {[(k, on_list[k]) for k in lost]} have a finding and no ZIP code area within 40 miles. check() will fail on them: find out where they are.")
    return own


SYSTEM = re.compile("Water (System|Company|Association)|Co-op")


def who(k, name, own):
    if k in own and SYSTEM.search(own[k][0]):  # a tiny water company or co-op isn't a place with water of its own
        return f"{own[k][0]}, a small water system,", f"{own[k][1]}, un sistema de agua pequeño,"
    if k in own:
        return f"{own[k][0]}, which has a water system of its own,", f"{own[k][1]}, que tiene su propio sistema de agua,"
    return said(k, name[k])


THERE = ("This is only about the water at that place. ", "Esto es solo sobre el agua de ese lugar. ")
THAT = ("This is only about that system's water. ", "Esto es solo sobre el agua de ese sistema. ")


def about(k, own):
    return (THAT if SYSTEM.search(own[k][0]) else THERE) if k in own else ("", "")


MADE = ("TOTAL HALOACETIC ACIDS (HAA5)", "TTHM")


def limits(cs, l):
    """What a system is over, in English (0) or Spanish (1). Lead and copper have an action level, which isn't a legal limit like the others."""
    said = [FOUND[c][l] for c in cs if c != "LCR"]
    if set(MADE) <= set(cs):  # one explanation for both, not the same one twice
        said = [FOUND[c][l] for c in cs if c not in ("LCR", *MADE)] + [("haloacetic acids and trihalomethanes (both form when water is disinfected)", "ácidos haloacéticos y trihalometanos (los dos se forman al desinfectar el agua)")[l]]
    out = [("the legal limit for ", "del límite legal de ")[l] + (t.and_en, t.and_es)[l](said)] if said else []
    if "LCR" in cs:
        out.append(("the limit for lead or copper", "del límite de plomo o cobre")[l])
    return (" and over ", " y ")[l].join(out)


def over():
    j = AZ.raw_json("over-all.json")
    rows, day = j["rows"], dt.date.fromisoformat(j["checked"])
    to, name = t.served(AZ)
    own = place([(r["PWS_Number"].strip(), r["PWS_Name"], r["Latitude"], r["Longitude"]) for r in rows], to, name)
    print(f"names on the list and in the report: {[(r['PWS_Name'].strip(), who(r['PWS_Number'].strip(), name, own)[0].split(', which has')[0].split(', a small')[0]) for r in rows if r['PWS_Number'].strip() in {*name, *own}]}")
    if odd := {r["Source"] for r in rows} - {"Exceeds Rule Limit"}:
        sys.exit(f"the over-a-limit list now has rows of another kind: {odd}")
    by, not_said = {}, set()
    for r in rows:
        k, c = r["PWS_Number"].strip(), r["Contaminen"].strip().upper()
        if c not in FOUND:
            not_said.add((k, c))
        elif to.get(k):
            by.setdefault(k, set()).add(c)
    out = []
    for k, cs in sorted(by.items()):
        cs = sorted(cs, key=lambda c: (FOUND[c][2] is None, c))
        # Several problems at once: advice for one must not read as if it covers the others.
        notes = [GERMS_AND_MORE if c == "E. COLI" and len(cs) > 1 else FOUND[c][2] for c in cs if FOUND[c][2]] + [DEFAULT_NOTE] * any(not FOUND[c][2] for c in cs)
        (en, es), (more_en, more_es) = who(k, name, own), about(k, own)
        out.append(t.fact(f"over_{k}", "water", OVER_PAGE, {z: 1 for z in to[k]},
            (f"On {t.day_en(day)}, the state listed {en} as over {limits(cs, 0)}.", more_en + " ".join(n[0] for n in notes), "Arizona Department of Environmental Quality (ADEQ), public notices for drinking water."),
            (f"El {t.day_es(day)}, el estado tenía a {es} en su lista de sistemas por encima {limits(cs, 1)}.".replace(" a el ", " al "), more_es + " ".join(n[1] for n in notes), "Departamento de Calidad Ambiental de Arizona (ADEQ), avisos públicos del agua potable.")))
    print(f"over a limit: {len(rows)} rows, {len(out)} systems in the report, {len(own)} of them places with a system of their own. A word nobody has explained, so NOT SHOWN: {sorted(not_said)}")
    return out


def ppt(s):
    """The number a lab found. A '<' means it found none at the level it can report."""
    s = (s or "").strip()
    return float(s) if re.fullmatch(r"\d*\.?\d+", s) else None


def pfas_by_system():
    out, blank = {}, 0
    for r in AZ.raw_json("pfas.json") + AZ.raw_json("pfhxs.json"):
        k, d = (r["SDWISPWSNUMBER"] or "").strip(), (r["SAMPLEDATE_CHAR"] or "").strip()
        if not k or not re.fullmatch(r"20\d\d-\d\d-\d\d", d) or not (r["RESULTSCONVERTEDPPT"] or "").strip():
            blank += 1
            continue
        s = out.setdefault(k, {"PFOA": 0.0, "PFOS": 0.0, "PFHxS": 0.0, "days": set()})
        s["days"].add(d)
        v = ppt(r["RESULTSCONVERTEDPPT"])
        if v and v > s[r["PFASCOMPOUNDACRONYM"]]:
            s[r["PFASCOMPOUNDACRONYM"]] = v
    return out, blank


def num(v):
    return f"{v:.1f}".removesuffix(".0")


def pfas():
    sys_, blank = pfas_by_system()
    to, name = t.served(AZ)
    two = {k for k, s in sys_.items() if max(s["PFOA"], s["PFOS"]) > LIMIT}
    over_ = two | {k for k, s in sys_.items() if s["PFHxS"] > LIMIT_6}
    # The state marks a sample EXCEED on one row only, whatever PFAS that row is about: so its mark is read from every row, not from PFOA's and PFOS's.
    flags = AZ.raw_json("pfas-flags.json")
    flagged = {(r["SDWISPWSNUMBER"] or "").strip() for r in flags} - {""}
    print(f"PFAS: {len(sys_)} systems, {blank} rows without a system, a date or a result. Over {LIMIT:g} ppt of PFOA or PFOS: {len(two)}. Only over {LIMIT_6:g} ppt of PFHxS: {sorted(over_ - two)}. The state marks {len(flagged)}; only here {sorted(over_ - flagged)}, only there {sorted(flagged - over_)}")
    if len(over_ ^ flagged) > 3 or not 70 <= len(over_) <= 120:
        sys.exit("80 systems were over 4 ppt and 9 more over 10 ppt of PFHxS on Dec 25, 2026, the same 89 the state marks. This is far from it: look at how the results are written before going on")
    own = place([((r["SDWISPWSNUMBER"] or "").strip(), r["SDWISPWSNAME"], r["LATITUDEDD_WGS84"], r["LONGITUDEDD_WGS84"]) for r in flags if (r["SDWISPWSNUMBER"] or "").strip() in over_], to, name)
    print(f"names of systems over a level: {[who(k, name, own)[0].split(', which has')[0].split(', a small')[0] for k in sorted(over_) if k in {*name, *own}]}")
    out, under = [], {}
    for k, s in sorted(sys_.items()):
        if k in over_ and not to.get(k):
            continue
        if k not in over_:
            for z in to.get(k, ()) if k in name else ():
                under[z] = under.get(z, 0) + 1
            continue
        a, b = dt.date.fromisoformat(min(s["days"])), dt.date.fromisoformat(max(s["days"]))
        got = [(c, s[c]) for c in ("PFOA", "PFOS") if s[c]] + [("PFHxS", s["PFHxS"])] * (s["PFHxS"] > LIMIT_6)
        lim_en, lim_es = [], []
        if k in two:
            lim_en.append("EPA's coming limit is 4 ppt for PFOA and 4 for PFOS, as a yearly average, so one high test isn't a violation.")
            lim_es.append("El futuro límite de la EPA es de 4 ppt para PFOA y 4 para PFOS, como promedio anual, así que una sola prueba alta no es una infracción.")
        if s["PFHxS"] > LIMIT_6:
            lim_en.append("EPA set a limit of 10 ppt for PFHxS in 2024, and in May 2026 proposed to drop it.")
            lim_es.append("La EPA puso un límite de 10 ppt para PFHxS en 2024, y en mayo de 2026 propuso quitarlo.")
        (en, es), (more_en, more_es) = who(k, name, own), about(k, own)
        when_en, when_es = (f"on {t.day_en(a)}", f"hechas el {t.day_es(a)}") if a == b else (f"from {t.day_en(a)} to {t.day_en(b)}", f"del {t.day_es(a)} al {t.day_es(b)}")
        out.append(t.fact(f"pfas_{k}", "water", PFAS_PAGE, {z: 1 for z in to[k]},
            (f"The state's PFAS tests of {en} {when_en} found up to {t.and_en(f'{num(v)} ppt of {c}' for c, v in got)}, where water enters the pipes.",
             more_en + " ".join(lim_en) + " The system may have added a filter or closed a well since. Ask what it does about PFAS now.", "Arizona Department of Environmental Quality (ADEQ), PFAS results."),
            (f"Las pruebas de PFAS del estado a {es.rstrip(',')}, {when_es}, encontraron hasta {t.and_es(f'{num(v)} ppt de {c}' for c, v in got)}, donde el agua entra a las tuberías.".replace(" a el ", " al "),
             more_es + " ".join(lim_es) + " Puede que el sistema ya haya puesto un filtro o cerrado un pozo. Pregunte qué hace ahora con los PFAS.", "Departamento de Calidad Ambiental de Arizona (ADEQ), resultados de PFAS.")))
    if under:
        out.append(t.fact("pfas_under", "water", PFAS_PAGE, under,
            ({"one": "The state also has PFAS tests for 1 water system here where no sample passed 4 ppt of PFOA or PFOS, EPA's coming limit, or 10 ppt of PFHxS.", "many": "The state also has PFAS tests for {n} water systems here where no sample passed 4 ppt of PFOA or PFOS, EPA's coming limit, or 10 ppt of PFHxS."},
             "Most systems in the state were tested on only two or three days, not every month. The state's map shows each one by name.", "Counted by Ground Truth from Arizona Department of Environmental Quality (ADEQ) PFAS results."),
            ({"one": "El estado también tiene pruebas de PFAS de 1 sistema de agua de aquí donde ninguna muestra pasó de 4 ppt de PFOA o PFOS, el futuro límite de la EPA, ni de 10 ppt de PFHxS.", "many": "El estado también tiene pruebas de PFAS de {n} sistemas de agua de aquí donde ninguna muestra pasó de 4 ppt de PFOA o PFOS, el futuro límite de la EPA, ni de 10 ppt de PFHxS."},
             "A la mayoría de los sistemas del estado los analizaron solo en dos o tres días, no cada mes. El mapa del estado muestra cada uno por nombre.", "Contado por Ground Truth con los resultados de PFAS del Departamento de Calidad Ambiental de Arizona (ADEQ).")))
        few = [len(s["days"]) for s in sys_.values()]
        share = sum(n in (2, 3) for n in few) / len(few)
        print(f"  tested on 1, 2, 3, 4 or more days: {[sum(n == d for n in few) for d in (1, 2, 3)]}, {sum(n > 3 for n in few)}. Two or three: {share:.0%}")
        if share < .6:
            sys.exit("'Most systems were tested on only two or three days' isn't true of this file: change that line first")
    print(f"PFAS: {len(out) - bool(under)} systems over a level in the report, {len(own)} of them places with a system of their own")
    return out


def nice(name):
    name = " ".join(name.split())
    if name in NAMES:
        return NAMES[name]
    w = [x if x in KEEP or x[0].isdigit() and not x[1:].lower().endswith(("st", "nd", "rd", "th")) else x.lower() if x in SMALL or x[0].isdigit() else x.capitalize() for x in name.split()]
    s = " ".join(w)
    for a, b in (("WCP ", "West Central Phoenix, "), ("ECP ", "East Central Phoenix, "), ("Park-euclid", "Park-Euclid"), ("Broadway-pantano", "Broadway-Pantano"), (" IS", " Indian School"), (" GC", " Grand Canal"), (" St ", " Street "), (" Ave ", " Avenue ")):
        s = s.replace(a, b)
    return re.sub(r" Ave$", " Avenue", re.sub(r" Rd$", " Road", s))


def frame(file, col):
    import geopandas as gpd
    g = gpd.GeoDataFrame.from_features(AZ.raw_json(file)["features"], crs=4326)
    g["geometry"] = g.geometry.make_valid()
    return g.assign(id=g[col].str.strip())


def cleanup():
    g = frame("cleanup.json", "NAME")
    kinds = g.TYPE.value_counts().to_dict()
    if set(kinds) - {"WQARF", "EPA NPL", "DOD"}:
        sys.exit(f"a kind of cleanup site nobody has read the meaning of: {kinds}")
    g = g[g.TYPE != "EPA NPL"]
    print(f"cleanup areas by kind: {kinds}. Names in the report: {sorted({nice(n) for n in g.id})}")
    by = {}
    for i, zs in t.zips_near(AZ, g[["id", "geometry"]], SITE_MILES).items():
        for z in zs:
            by.setdefault(z, set()).add(nice(i))
    same = {}
    for z, ns in by.items():
        same.setdefault(tuple(sorted(ns)), []).append(z)
    return [t.fact(f"cleanup_{min(zs)}", "nearby", CLEANUP_PAGE, {z: len(ns) for z in zs},
        (f"The state's cleanup map shows, in this ZIP code area or within a mile of it: {'; '.join(ns)}.",
         "This map has the state's own cleanup list and military land, apart from EPA's Superfund list. The map shows an area, not a test of your home. If you have a private well here, get it tested before you drink from it.", "Arizona Department of Environmental Quality (ADEQ)."),
        (f"El mapa de limpieza del estado muestra, en la zona de este código postal o a una milla o menos: {'; '.join(ns)}.",
         "Este mapa tiene la lista de limpieza del propio estado y terrenos militares, aparte de la lista Superfund de la EPA. El mapa muestra una zona, no una prueba de su casa. Si tiene un pozo privado aquí, mándelo analizar antes de tomar el agua.", "Departamento de Calidad Ambiental de Arizona (ADEQ).")) for ns, zs in sorted(same.items(), key=lambda x: min(x[1]))]


def in_areas():
    """{area: {zips}} for ZIP code areas with at least 2% of their land in it"""
    g = frame("areas.json", "BASIN_NAME").to_crs(AZ.epsg)
    if set(g.id) != set(AREA):
        sys.exit(f"the list of management areas changed: {set(g.id) ^ set(AREA)}")
    z = t.outlines(AZ).to_crs(AZ.epsg)
    return {AREA[a]: {c for c, s in zip(z.zcta, z.geometry) if s.intersection(shape).area >= 0.02 * s.area} for a, shape in zip(g.id, g.geometry)}


def water_areas():
    out = []
    for a, zs in sorted(in_areas().items()):
        ina = a in ("Harquahala", "Joseph City", "Hualapai Valley")
        en = f"All or part of this ZIP code area is in the state's {a} " + ("Irrigation Non-Expansion Area, where new farmland can't be watered from wells." if ina else "Active Management Area, where the state limits big groundwater pumping.")
        es = f"Toda o parte de la zona de este código postal está en el área {a} " + ("(Irrigation Non-Expansion Area), donde no se puede regar tierra agrícola nueva con pozos." if ina else "(Active Management Area), donde el estado limita el bombeo grande de agua subterránea.")
        if zs:
            out.append(t.fact(f"water_area_{re.sub('[^a-z]+', '_', a.lower())}", "well", AREAS_PAGE, {z: 1 for z in zs},
                (en, "Most home wells are small enough to be left out of those rules. The rules don't promise that a well won't drop, and nobody tests your water.", "Arizona Department of Water Resources (ADWR)."),
                (es, "La mayoría de los pozos de casas son tan pequeños que esas reglas no los cubren. Las reglas no prometen que un pozo no baje, y nadie analiza su agua.", "Departamento de Recursos Hídricos de Arizona (ADWR).")))
    print("management areas, ZIP code areas in each:", {f["key"][11:]: len(f["zips"]) for f in out})
    return out


def air():
    rows, zs, y = AZ.raw_json("monitors.json"), AZ.load("zcta.json")["rows"], t.AQS_YEAR
    out = []
    for key, en, es, note_en, note_es in (
        ("ozone_days", "the federal 8-hour level for ozone (0.070 parts per million)", "el nivel federal de 8 horas para el ozono (0.070 partes por millón)",
         "Ozone, or smog, builds up on hot, sunny afternoons and can make breathing hard. On those days, do hard outdoor work or play in the morning.", "El ozono, o smog, se forma en las tardes calurosas y soleadas y puede dificultar la respiración. Esos días, haga el trabajo pesado o el ejercicio afuera por la mañana."),
        ("pm10_days", "the federal one-day level for dust and other coarse particles (150 µg/m³ of PM10)", "el nivel federal de un día para el polvo y otras partículas gruesas (150 µg/m³ de PM10)",
         "This count includes dust storm days. Dust can change a lot from one mile to the next.", "Esta cuenta incluye los días con tormentas de polvo. El polvo puede cambiar mucho de una milla a otra.")):
        v = {z: round(x) for z, x in t.nearest(zs, t.monitors(rows, key), AIR_MILES).items()}
        print(f"  {key}: {len(v)} of {len(zs)} ZIP code areas have a monitor within {AIR_MILES} miles, the most days {max(v.values(), default=0)}")
        if v:
            out.append(t.fact(key, "air", t.AQS_PAGE, v,
                ({"zero": f"At the closest monitor, no day in {y} was over {en}.", "one": f"At the closest monitor, 1 day in {y} was over {en}.", "many": f"At the closest monitor, {{n}} days in {y} were over {en}."}, note_en, f"EPA Air Quality System, closest monitor within {AIR_MILES} miles."),
                ({"zero": f"En el monitor más cercano, ningún día de {y} superó {es}.", "one": f"En el monitor más cercano, 1 día de {y} superó {es}.", "many": f"En el monitor más cercano, {{n}} días de {y} superaron {es}."}, note_es, f"Air Quality System de la EPA, monitor más cercano a {AIR_MILES} millas o menos.")))
    return out


def fever_and_heat():
    zs = AZ.load("zcta.json")["rows"]
    if sum(c for c, _ in FEVER.values()) != 14763:
        sys.exit("the Valley fever table doesn't add up to the report's 14,763")
    if lost := {z["county_name"] for z in zs} - set(FEVER):
        sys.exit(f"counties the Valley fever table doesn't have: {lost}")
    out = []
    for county, (cases, rate) in FEVER.items():
        here = {z["zcta"]: cases for z in zs if z["county_name"] == county}
        if not here:
            continue
        en, es = (f"That is about {rate:.0f} for every 100,000 people. Statewide it was about 194. ", f"Son unos {rate:.0f} por cada 100,000 personas. En todo el estado fueron unos 194. ") if rate else ("", "")
        line_en, line_es = f"In 2024 the state counted {{n}} cases of Valley fever in {county} County.", f"En 2024 el estado contó {{n}} casos de fiebre del Valle en el condado de {county}."
        out.append(t.fact(f"valley_fever_{re.sub('[^a-z]+', '_', county.lower())}", "air", FEVER_PDF, here,
            (line_en, en + "You get it by breathing in dust from desert soil. A bad batch of test kits may have added some false cases early that year, and many people who have it are never tested.", "Arizona Department of Health Services, Valley Fever 2024 report."),
            (line_es, es + "Se contrae al respirar polvo del suelo del desierto. Un lote malo de pruebas pudo añadir algunos casos falsos a principios de ese año, y a muchas personas que la tienen nunca les hacen la prueba.", "Departamento de Servicios de Salud de Arizona (ADHS), informe de fiebre del Valle de 2024.")))
    have = {z["zcta"] for z in zs}
    heat = {z: n for z, n in HEAT.items() if z in have}
    s_en, s_es = "Maricopa County Department of Public Health, 2025 heat report.", "Departamento de Salud Pública del Condado de Maricopa, informe de calor de 2025."
    out.append(t.fact("heat_deaths", "climate", HEAT_PDF, heat,
        ("Maricopa County counted {n} heat-related deaths in 2025 of people hurt by the heat in this ZIP code.", "It is where they were, not where they lived. In all, the county counted 430 heat-related deaths that year. The county doesn't show ZIP codes with fewer than 5.", s_en),
        ("El condado de Maricopa contó {n} muertes en 2025 de personas afectadas por el calor en este código postal.", "Es donde estaban, no donde vivían. En total, el condado contó 430 muertes relacionadas con el calor ese año. El condado no muestra los códigos postales con menos de 5.", s_es)))
    rest = {z["zcta"]: 430 for z in zs if z["county_name"] == "Maricopa" and z["zcta"] not in heat}
    out.append(t.fact("heat_county", "climate", HEAT_PDF, rest,
        ("Maricopa County counted {n} heat-related deaths in 2025.", "Of those, 111 happened indoors, most of them where the air conditioner didn't work.", s_en),
        ("El condado de Maricopa contó {n} muertes relacionadas con el calor en 2025.", "De esas, 111 ocurrieron adentro, la mayoría donde el aire acondicionado no funcionaba.", s_es)))
    print(f"heat deaths: {len(heat)} of the report's {len(HEAT)} ZIP codes are in zcta.json; missing {sorted(set(HEAT) - have)}")
    return out


LAKES = {"Lake Mary (upper/lower)": "Upper and Lower Lake Mary", "Soldier Lake (inc. Annex)": "Soldier Lake and its annex", "Long Lake (lower)": "Lower Long Lake", "Lyman Lake (Reservoir)": "Lyman Lake", "Pena Blanca Lake": "Peña Blanca Lake"}


def fish():
    rows = AZ.raw_json("fish.json")
    free = [r for r in rows if "unlimited consumption" in (r["CONSUMP_RE"] or "").lower()]
    held = [r for r in rows if r not in free]
    colors = {}
    for r in rows:
        k = (r["COLOR"], "unlimited" if r in free else "limit")
        colors[k] = colors.get(k, 0) + 1
    by = {}
    for r in held:
        if r["LAT"] and r["LONG_"] and 31 < r["LAT"] < 37.1 and -115 < r["LONG_"] < -109:
            n = " ".join(r["WB_NAME"].split())
            x = by.setdefault(LAKES.get(n, n), {"at": set(), "none": False})
            x["at"].add((round(r["LAT"], 3), round(r["LONG_"], 3)))
            x["none"] |= "not consume" in " ".join(r["CONSUMP_RE"].split())
    if set(c for c, _ in colors) != {"Green", "Orange", "Red"} or ("Green", "limit") in colors or ("Red", "unlimited") in colors or ("Orange", "unlimited") in colors:
        sys.exit(f"the colors don't match the advice any more, read it again: {colors}")
    note_en = "Most of this is mercury, which can harm a growing baby or child most. You can't see or taste it. Other fish in the same water may be fine: the state's list says which, and how much. Some of the tests are more than 10 years old."
    note_es = "Casi siempre es por mercurio, que daña más a los bebés en formación y a los niños. No se ve ni se siente en el sabor. Puede que otros peces de la misma agua estén bien: la lista del estado dice cuáles y cuánto. Algunas pruebas tienen más de 10 años."
    out = []
    for key, none, en, es in (("fish_none", True, "Lakes, rivers and creeks within {mi} miles with a kind of fish the state says nobody should eat:", "Lagos, ríos y arroyos a {mi} millas o menos con algún tipo de pez que el estado dice que nadie debe comer:"),
                              ("fish_less", False, "Lakes, rivers and creeks within {mi} miles with a kind of fish the state says to eat less of:", "Lagos, ríos y arroyos a {mi} millas o menos con algún tipo de pez del que el estado dice que hay que comer menos:")):
        sites = [{"name": n, "lat": a, "lon": b} for n, x in sorted(by.items()) if x["none"] == none for a, b in sorted(x["at"])]
        print(f"  {key}: {sorted({x['name'] for x in sites})}")
        out.append({"key": key, "section": "nearby", "miles": 15, "url": FISH_PAGE,
            "en": {"title": en, "item": "{name}, {miles} miles away", "note": note_en, "source": "Arizona Department of Environmental Quality (ADEQ), fish consumption advisories."},
            "es": {"title": es, "item": "{name}, a {miles} millas", "note": note_es, "source": "Departamento de Calidad Ambiental de Arizona (ADEQ), avisos sobre el consumo de pescado."}, "sites": sites})
    return out


def mines():
    """Old uranium mines on EPA's Navajo map, in Arizona or within 10 miles of an Arizona ZIP code area, so a report near the line has them all."""
    import geopandas as gpd
    path = "/vsizip/" + str(AZ.day() / "navajo-mines.gdb.zip")
    g = gpd.read_file(path, layer="AUMSitePoint_NN_2017", engine="pyogrio")
    nation = gpd.read_file(path, layer="Tribe_NN_2015", engine="pyogrio").to_crs(AZ.epsg).geometry.make_valid().union_all()
    here = g[g.geometry.notna() & ~g.geometry.is_empty].to_crs(4326)
    here = here.assign(id=[str(i) for i in here.index])
    near = t.zips_near(AZ, here[["id", "geometry"]], MINE_MILES)
    on = here.to_crs(AZ.epsg).geometry.within(nation)
    rows = []
    for i, r in here.iterrows():
        if str(i) not in near:
            continue
        num = r["EPA_Mine_Site_identification_nu"]
        name = " ".join(str(r["Mine_Name"] or "").split())
        rows.append({"id": f"NAUM{int(float(num))}" if num == num and num is not None else f"NAUM-row{i}", "name": name or None, "kind": "mine", "land": "Navajo Nation" if on[i] else None,
                     "last_year": None, "lat": round(r.geometry.y, 4), "lon": round(r.geometry.x, 4)})
    print(f"uranium mines: {len(g)} on EPA's map, {len(g) - len(here)} with no place, {len(rows)} in or within {MINE_MILES} miles of an Arizona ZIP code area, {sum(r['land'] is None for r in rows)} of them outside the Navajo Nation's line, {sum(r['name'] is None for r in rows)} with no name")
    if len({r["id"] for r in rows}) != len(rows) or not 400 <= len(rows) <= 609:
        sys.exit("two mines with one number, or far from the 437 in Arizona on Dec 25, 2026")
    return sorted(rows, key=lambda r: r["id"])


PLACES = [  # the systems the shared build couldn't place, looked up one by one on Dec 25, 2026. For its places table.
    ('NN4903073', 'chapter', '2430160', 'Dennehotso', '', 'Cane Valley, in Dennehotso Chapter', 'Cane Valley, en el capítulo Dennehotso', "EPA's 2011 permit for its well gives 36.916, -109.869, inside Dennehotso Chapter (Census)"),
    ('AZ0401704', 'zip', '', 'Petrified Forest National Park', '86028', 'Petrified Forest National Park', 'Parque Nacional del Bosque Petrificado', "the park has a ZIP area of its own, 86028 (Census). EPA's map draws it in the wrong place"),
    ('AZ0403331', 'zip', '', 'Jacob Lake', '86022', 'Jacob Lake', 'Jacob Lake', "the state's own point for it is in no ZIP area; 86022 (Fredonia), the lodge's own address, is within 10 miles (Census)"),
    ('AZ0403385', 'zip', '', 'the STAR School, east of Flagstaff', '86004', 'the STAR School, east of Flagstaff', 'la escuela STAR, al este de Flagstaff', "the state's own point for it is in ZIP area 86004 (ADEQ PFAS results, Dec 25, 2026; Census)"),
    ('AZ0407538', 'zip', '', 'Buena Vista, in Surprise', '85396', 'Buena Vista, in Surprise', 'Buena Vista, en Surprise', "the state's own point for it is in ZIP area 85396 (ADEQ PFAS results, Dec 25, 2026; Census)"),
    ('AZ0407549', 'zip', '', 'Surprise', '85387', 'Surprise', 'Surprise', "the state's own point for it is in ZIP area 85387 (ADEQ PFAS results, Dec 25, 2026; Census)"),
    ('AZ0407630', 'zip', '', 'Apache Lake', '85264', 'Apache Lake', 'Apache Lake', "the state's own point for it is in ZIP area 85264 (ADEQ PFAS results, Dec 25, 2026; Census). Same place as in local-facts.json"),
    ('AZ0407773', 'zip', '', 'Trillium, in Buckeye', '85396', 'Trillium, in Buckeye', 'Trillium, en Buckeye', 'a planned community along Sun Valley Parkway in Buckeye, ZIP area 85396'),
    ('AZ0408071', 'zip', '', 'River City RV Park, Bullhead City', '86442', 'River City RV Park, Bullhead City', 'River City RV Park, Bullhead City', "the park's own address is in 86442"),
    ('AZ0408145', 'zip', '', 'Lake Juniper, near Kingman', '86409', 'Lake Juniper, near Kingman', 'Lake Juniper, cerca de Kingman', "the state's own point for it is in ZIP area 86409 (ADEQ PFAS results, Dec 25, 2026; Census)"),
    ('AZ0409343', 'zip', '', 'Heber', '85928', 'Heber', 'Heber', "the state's own point for it is in ZIP area 85928 (ADEQ PFAS results, Dec 25, 2026; Census)"),
    ('AZ0410250', 'zip', '', 'the Three Points area, west of Tucson', '85736', 'the Three Points area, west of Tucson', 'la zona de Three Points, al oeste de Tucson', "the state's own point for it is in ZIP area 85736 (ADEQ PFAS results, Dec 25, 2026; Census)"),
    ('AZ0410501', 'zip', '', 'Silverbell and Ina roads, Marana', '85743', 'Silverbell and Ina roads, Marana', 'las calles Silverbell e Ina, en Marana', "the town's 2023 water report puts it at Silverbell and Ina roads, in ZIP area 85743 (Census)"),
    ('AZ0410968', 'zip', '', 'Tucson', '85706', 'Tucson', 'Tucson', "the state's own point for it is in ZIP area 85706 (ADEQ PFAS results, Dec 25, 2026; Census)"),
    ('AZ0411114', 'zip', '', 'Coolidge', '85128', 'Coolidge', 'Coolidge', "the state's own point for it is in ZIP area 85128 (ADEQ PFAS results, Dec 25, 2026; Census)"),
    ('AZ0411460', 'zip', '', 'Marana', '85658', 'Marana', 'Marana', "the state's own point for it is in ZIP area 85658 (ADEQ PFAS results, Dec 25, 2026; Census)"),
    ('AZ0411560', 'zip', '', 'the county jail and courts in Florence', '85132', 'the county jail and courts in Florence', 'la cárcel y los tribunales del condado en Florence', "the county's own address for the complex is in 85132"),
    ('AZ0411575', 'zip', '', 'Maricopa', '85139', 'Maricopa', 'Maricopa', "the state's own point for it is in ZIP area 85139 (ADEQ PFAS results, Dec 25, 2026; Census)"),
    ('AZ0412012', 'zip', '', 'Elgin', '85611', 'Elgin', 'Elgin', "the state's own point for it is in ZIP area 85611 (ADEQ PFAS results, Dec 25, 2026; Census)"),
    ('AZ0413067', 'zip', '', 'Cordes Junction', '86333', 'Cordes Junction', 'Cordes Junction', "the motel's own address is in 86333"),
    ('AZ0413298', 'zip', '', 'Oak Creek, near Sedona', '86336', 'Oak Creek, near Sedona', 'Oak Creek, cerca de Sedona', "the state's own point for it is in ZIP area 86336 (ADEQ PFAS results, Dec 25, 2026; Census)"),
    ('AZ0414095', 'zip', '', 'Yuma', '85365', 'Yuma', 'Yuma', "the state's own point for it is in ZIP area 85365 (ADEQ PFAS results, Dec 25, 2026; Census)"),
    ('AZ0420109', 'zip', '', 'Town & Country Estates, Tucson', '85706', 'Town & Country Estates, Tucson', 'Town & Country Estates, Tucson', "the park's own address is in 85706"),
    ('AZ0420129', 'zip', '', 'Tucson', '85719', 'Tucson', 'Tucson', "the state's own point for it is in ZIP area 85719 (ADEQ PFAS results, Dec 25, 2026; Census)"),
]


def places(table):
    t.add_places(table, PLACES)


def build():
    pulled = AZ.day().name
    *facts, lakes, old_mines = t.parts(over, pfas, cleanup, water_areas, air, fever_and_heat, fish, mines)
    facts = sum(facts, [])
    meta = lambda src, notes: {"sources": [{"name": n, "url": u, "pulled": pulled} for n, u in src], "built": dt.date.today().isoformat(), "notes": notes}
    AZ.save("local-facts.json", {"meta": meta([("ADEQ active public notices", OVER), ("ADEQ PFAS results", PFAS), ("ADEQ cleanup areas", CLEANUP), ("ADWR management areas (yes or no only)", AREAS_PAGE), (f"EPA AQS, yearly values by monitor, {t.AQS_YEAR}", t.AQS_PAGE), ("ADHS Valley Fever 2024 report", FEVER_PDF), ("Maricopa County 2025 heat report", HEAT_PDF)],
        f"Over a limit: what the state's list showed on the day in each line; the list has no dates. PFAS: the highest PFOA and PFOS, and PFHxS when over 10 ppt, in any sample where water enters the pipes; results marked < count as not found. The state's results hold no tribal systems. Cleanup: kinds WQARF and DOD; EPA's own sites are in facilities.json. Management areas: at least 2% of the ZIP area. Air: closest monitor with a full year within {AIR_MILES} miles of the middle of the ZIP area, days EPA may later set aside included."), "facts": facts})
    AZ.save("local-sites.json", {"meta": meta([("ADEQ fish consumption advisories", FISH)], "Water bodies with at least one kind of fish the state says to limit or not eat. One point for each."), "groups": lakes})
    AZ.save("uranium-mines.json", {"source": {"name": "EPA Region 9, abandoned uranium mines on and near the Navajo Nation (2017 map)", "url": MINES_PAGE, "pulled": pulled}, "rows": old_mines})
    print(f"{len(facts)} lines, in {len({z for f in facts for z in f['zips']})} ZIP code areas")


def check():
    import json
    # A water system or a lake may have the word basin in its name. What must never show is the water department's own field and area names.
    bad, f = t.plain_checks(AZ, forbidden=("LATITUDE", "BASIN_NAME", *AREA))
    r, zs = t.rings(AZ), {x["zcta"]: x for x in AZ.load("zcta.json")["rows"]}
    water = {}
    for z in AZ.load("zcta-water.json")["rows"]:
        for s in z["systems"]:
            water.setdefault(s["pwsid"], set()).add(z["zcta"])
    known = {x["pwsid"] for x in AZ.load("water-systems.json")["rows"]} & set(water)
    want = {x["PWS_Number"].strip() for x in AZ.raw_json("over-all.json")["rows"]}
    got = {k[5:]: set(v["zips"]) for k, v in f.items() if k.startswith("over_")}
    if new := {x["Contaminen"].strip().upper() for x in AZ.raw_json("over-all.json")["rows"]} - set(FOUND):
        bad.append(f"over a limit: words nobody has explained, so left out: {new}. Read what they mean and add them to FOUND")
    if set(got) != want or any(got[k] != water[k] for k in want & known):
        bad.append(f"over a limit: {sorted(set(got) ^ want)} are in one count only")
    # PFAS, from the text of each result.
    high, tested, six, days = {}, set(), {}, {}
    for x in AZ.raw_json("pfhxs.json"):
        v = (x["RESULTSCONVERTEDPPT"] or "").strip()
        if "<" not in v and v.replace(".", "", 1).isdigit() and (x["SAMPLEDATE_CHAR"] or "").startswith("20"):
            six[x["SDWISPWSNUMBER"].strip()] = max(six.get(x["SDWISPWSNUMBER"].strip(), 0), float(v))
    six = {k: v for k, v in six.items() if v > 10}
    for x in AZ.raw_json("pfas.json"):
        v = (x["RESULTSCONVERTEDPPT"] or "").strip()
        k = (x["SDWISPWSNUMBER"] or "").strip()
        if k and v and (x["SAMPLEDATE_CHAR"] or "").startswith("20"):
            days.setdefault(k, set()).add(x["SAMPLEDATE_CHAR"])
            if k in known:
                tested.add(k)
            if "<" not in v and v.replace(".", "", 1).isdigit():
                high[k] = max(high.get(k, 0), float(v))
    hot = {k for k, v in high.items() if v > 4}
    for k, v in six.items():
        if f"{v:.1f}".removesuffix(".0") + " ppt of PFHxS" not in f.get("pfas_" + k, {"en": {"one": ""}})["en"]["one"]:
            bad.append(f"PFAS: {k} should say {v} of PFHxS")
    if sum(len(d) in (2, 3) for d in days.values()) < .6 * len(days):
        bad.append("PFAS: most systems weren't tested on two or three days")
    if {k[5:] for k in f if k.startswith("pfas_") and k != "pfas_under"} != hot | set(six):
        bad.append("PFAS: the systems over 4 ppt aren't the same when counted again")
    for k in hot:
        if f"{high[k]:.1f}".removesuffix(".0") + " ppt" not in f.get("pfas_" + k, {"en": {"one": ""}})["en"]["one"]:
            bad.append(f"PFAS: {k} should say {high[k]}")
    under = {}
    for k in tested - hot - set(six):
        for z in water[k]:
            under[z] = under.get(z, 0) + 1
    if f.get("pfas_under", {"zips": {}})["zips"] != under:
        bad.append("PFAS: the counts of systems under the limit differ")
    # Cleanup areas: is any corner of the area within a mile of the ZIP, or the ZIP's middle inside the area?
    near = {}
    for g in AZ.raw_json("cleanup.json")["features"]:
        if g["properties"]["TYPE"] == "EPA NPL":
            continue
        c = g["geometry"]["coordinates"]
        polys = [c] if g["geometry"]["type"] == "Polygon" else c
        for z in r:
            if abs(zs[z]["lat"] - polys[0][0][0][1]) > 2.5 or abs(zs[z]["lon"] - polys[0][0][0][0]) > 2.5:
                continue
            if any(t.edge_miles(r[z], y, x) <= 0.98 for p in polys for x, y, *_ in p[0][:: max(1, len(p[0]) // 60)]) or t.inside(polys, zs[z]["lat"], zs[z]["lon"]):
                near.setdefault(z, set()).add(nice(g["properties"]["NAME"]))
    said = {z: (n, v["en"]["one"]) for k, v in f.items() if k.startswith("cleanup_") for z, n in v["zips"].items()}
    miss = {z: ns for z, ns in near.items() if z not in said or any(x not in said[z][1] for x in ns)}
    if miss:
        bad.append(f"cleanup areas the file leaves out: {dict(list(miss.items())[:5])}")
    if len(said) > len(near) * 1.15 + 2:
        bad.append(f"cleanup areas: {len(said)} ZIP code areas in the file, {len(near)} counted again")
    # Management areas: the middle of the ZIP decides, so only a middle that is inside while the file says no is wrong.
    for g in AZ.raw_json("areas.json")["features"]:
        c = g["geometry"]["coordinates"]
        polys = [c] if g["geometry"]["type"] == "Polygon" else c
        key = "water_area_" + re.sub("[^a-z]+", "_", AREA[g["properties"]["BASIN_NAME"].strip()].lower())
        out = [z for z in r if t.inside(polys, zs[z]["lat"], zs[z]["lon"]) and z not in f.get(key, {"zips": {}})["zips"]]
        if out:
            bad.append(f"{key}: the middle of {out[:5]} is inside, and the file doesn't say so")
    p = "85003" if "85003" in zs else None
    if p and p not in f["water_area_phoenix"]["zips"]:
        bad.append("downtown Phoenix isn't in the Phoenix area")
    # Uranium mines: EPA writes each place twice, as a point and as two numbers. They must agree, and none may be missing.
    import pyogrio
    raw = pyogrio.read_dataframe("/vsizip/" + str(AZ.day() / "navajo-mines.gdb.zip"), layer="AUMSitePoint_NN_2017", read_geometry=False)
    mine = json.loads((AZ.out / "uranium-mines.json").read_text(encoding="utf-8"))["rows"]
    at = {}
    for a, o, n in zip(raw["Latitude"], raw["Longitude"], raw["EPA_Mine_Site_identification_nu"]):
        try:
            at[f"NAUM{int(float(n))}"] = (float(a), float(o))
        except (TypeError, ValueError):
            pass
    far = [m["id"] for m in mine if m["id"] in at and t.miles(m["lat"], m["lon"], *at[m["id"]]) > .5]
    inside = {i for i, (a, o) in at.items() if any(t.inside(r[z], a, o) for z in r if abs(a - zs[z]["lat"]) < 2 and abs(o - zs[z]["lon"]) < 2)}
    if far or inside - {m["id"] for m in mine}:
        bad.append(f"uranium mines: {far[:5]} are over half a mile from EPA's own numbers, {sorted(inside - {m['id'] for m in mine})[:5]} are missing")
    print(f"uranium mines: {len(mine)} in the file, {len(inside)} counted again inside an Arizona ZIP code area, such as {mine[:2]}")
    groups = {g["key"]: {x["name"] for x in g["sites"]} for g in json.loads((AZ.out / "local-sites.json").read_text(encoding="utf-8"))["groups"]}
    red = {LAKES.get(n, n) for x in AZ.raw_json("fish.json") if x["COLOR"] == "Red" for n in [" ".join(x["WB_NAME"].split())]}
    orange = {LAKES.get(n, n) for x in AZ.raw_json("fish.json") if x["COLOR"] == "Orange" for n in [" ".join(x["WB_NAME"].split())]} - red
    if groups != {"fish_none": red, "fish_less": orange} or len(red | orange) < 15:
        bad.append(f"fish: {groups} in the file, {red} and {orange} by color")
    for k in [*[k for k in f if k.startswith(("over_", "pfas_", "cleanup_", "valley_", "water_area_"))][::12], "pfas_under", "heat_deaths", "heat_county", "ozone_days", "pm10_days"]:
        if k in f:
            print(f"  {k}: {f[k]['en']['many']} | {f[k]['es']['many']} | {dict(list(f[k]['zips'].items())[:4])}")
    print(f"counted again: {len(got)} systems over a limit, {len(hot)} over 4 ppt of PFOA or PFOS, {len(set(six) - hot)} more over 10 of PFHxS, {len(tested - hot - set(six))} tested and under, {len(near)} ZIP code areas near a cleanup area")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "places": places, "app": lambda dest: t.to_app(AZ, dest, "uranium-mines.json")}[sys.argv[1]](*sys.argv[2:])
