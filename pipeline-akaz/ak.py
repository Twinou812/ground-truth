"""Alaska's own records. Run after the shared build has made site-data/AK/site/.

  .venv/bin/python -I pipeline-akaz/ak.py fetch    # six downloads into data/raw/AK-local/<date>/
  .venv/bin/python -I pipeline-akaz/ak.py build    # writes site-data/AK/local/local-facts.json (or into the folder in GT_OUT)
  .venv/bin/python -I pipeline-akaz/ak.py check    # counts everything again another way
  .venv/bin/python -I pipeline-akaz/ak.py places pipeline-us/places/AK.csv    # adds systems the shared build couldn't place; build that again after it
  .venv/bin/python -I pipeline-akaz/ak.py app release/public/data    # puts the shared files and these into the app's AK folder

What it says, all in local-facts.json:
- boil_*: one line for each water system with an open boil water or do-not-drink notice on the state's list, lodges and docks included.
- cleanup: how many open contaminated sites the state lists in each ZIP code area. Never a name or an address.
- pfas_*: the places on the state's PFAS list in or within 3 miles of each ZIP code area. No private home is on it.
- threat_*: how a 2019 statewide study grouped each community for flooding, erosion and thawing ground.
- unserved_*: villages the state listed in July 2017 as mostly without piped or hauled water.
- pm25_*: the closest air monitor with a full year. EPA's national estimate has no Alaska numbers.
"""
import datetime as dt, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tools as t  # noqa: E402

AK = t.State("AK", 3338)
D = "https://dec.alaska.gov/arcgis/rest/services"
BWN = D + "/EH/BWN_DND/MapServer/0"
SOURCES = D + "/EH/SDWIS_Facilities/MapServer/0"
SITES = D + "/SPAR/Contaminated_Sites/MapServer/1"
PFAS = D + "/SPAR/PFAS_Sites/MapServer/2"
UNSERVED = D + "/Water/AWS_Unserved_Communities/MapServer/0"
THREAT = "https://maps.commerce.alaska.gov/server/rest/services/Climate_Related/Statewide_Threat_Assessment_by_Community/MapServer/1"
BWN_MAP = "https://www.arcgis.com/home/item.html?id=d663c04ec7014657ba45e31d180e5902"
SITES_PAGE = "https://dec.alaska.gov/spar/csp/faq/"
PFAS_PAGE = "https://dec.alaska.gov/spar/csp/pfas/sample-results/"
THREAT_PDF = "https://www.denali.gov/wp-content/uploads/2019/11/Statewide-Threat-Assessment-Final-Report-20-November-2019.pdf"
UNSERVED_PDF = "https://dec.alaska.gov/media/8116/vsw-july-2017-unserved-villages-by-region.pdf"
# On the map layer but not on the July 2017 list, so the 2017 line would be wrong for them.
NOT_ON_2017_LIST = {"akiachak", "eek", "kwigillingok", "northway village"}
# Newtok has moved to Mertarvik, and a storm wrecked Kipnuk in October 2025. An old list says nothing true about them.
MOVED = {"newtok", "kipnuk"}
AIR_MILES = 15
PFAS_MILES = 3

# How a place on the PFAS list is named in the report. The first pattern that fits counts. The state's own entries are project names
# ("Eielson AFB (OU-2) ST10 E-2"), many for one base, so they are told as one place.
PLACES = [
    (r"Eielson.*Birch Lake", "Eielson Air Force Base's Birch Lake site", "el sitio de Birch Lake de la base aérea Eielson"),
    (r"^Eielson", "Eielson Air Force Base", "la base aérea Eielson"),
    (r"^JBER", "Joint Base Elmendorf-Richardson", "la base Elmendorf-Richardson"),
    (r"^Fort Wainwright", "Fort Wainwright", "la base Fort Wainwright"),
    (r"^Fort Greely", "Fort Greely", "la base Fort Greely"),
    (r"^King Salmon AS", "King Salmon Air Station", "la estación aérea King Salmon"),
    (r"^Eareckson", "Eareckson Air Station", "la estación aérea Eareckson"),
    (r"^Clear SFS", "Clear Space Force Station", "la estación Clear de la Fuerza Espacial"),
    (r"^Galena AFS", "the old Air Force station and airport in Galena", "la antigua estación de la Fuerza Aérea y el aeropuerto de Galena"),
    (r"^Fort Yukon LRRS", "the Fort Yukon radar site", "el sitio de radar de Fort Yukon"),
    (r"^Indian Mt\.? LRRS", "the Indian Mountain radar site", "el sitio de radar de Indian Mountain"),
    (r"^Sparrevohn LRRS", "the Sparrevohn radar site", "el sitio de radar de Sparrevohn"),
    (r"^Tatalina LRRS", "the Tatalina radar site", "el sitio de radar de Tatalina"),
    (r"^Point Barrow POW", "the old Point Barrow radar site", "el antiguo sitio de radar de Point Barrow"),
    (r"^NARL", "the old Naval Arctic Research Laboratory in Utqiaġvik", "el antiguo laboratorio naval NARL en Utqiaġvik"),
    (r"^Kulis ANG", "the old Kulis Air National Guard base in Anchorage", "la antigua base Kulis de la Guardia Nacional Aérea en Anchorage"),
    (r"^ARNG (Nome|Bethel)", "the Army National Guard hangar area in {1}", "la zona del hangar de la Guardia Nacional en {1}"),
    (r"^(?:AIA |ADOT&PF AIA |Alaska Airlines Facility Maintenance AIA)", "the Anchorage airport", "el aeropuerto de Anchorage"),
    (r"^FIA", "the Fairbanks airport", "el aeropuerto de Fairbanks"),
    (r"^(?:ADOT&PF )?Barrow Airport", "the Utqiaġvik airport", "el aeropuerto de Utqiaġvik"),
    (r"^CBJ Juneau Airport", "the Juneau airport", "el aeropuerto de Juneau"),
    (r"^CBJ Hagevig", "the fire training center in Juneau", "el centro de entrenamiento de bomberos de Juneau"),
    (r"^(?:ADOT&PF )?([A-Z][A-Za-z. ]+?) Airport\b", "the {1} airport", "el aeropuerto de {1}"),
    (r"^Alyeska PS 0?(\d+)", "trans-Alaska pipeline pump station {1}", "la estación de bombeo {1} del oleoducto trans-Alaska"),
    (r"^Alyeska Nordale", "a pipeline storage yard near North Pole", "un patio de almacenamiento del oleoducto cerca de North Pole"),
    (r"^City of Fairbanks Regional Fire", "the fire training center in Fairbanks", "el centro de entrenamiento de bomberos de Fairbanks"),
    (r"^City of North Pole Fire", "the North Pole fire station", "la estación de bomberos de North Pole"),
    (r"^UA Kenai Fire Training|^UAF MAPTS", "a fire training site near {city}", "un sitio de entrenamiento de bomberos cerca de {city}"),
    (r"^USCG", "a Coast Guard site near {city}", "un sitio de la Guardia Costera cerca de {city}"),
    (r"Refinery", "the refinery in {city}", "la refinería de {city}"),
    (r"Fire (?:Train|Station)|\bPFAS\b.*Fire|Station \d+ PFAS", "a fire station or fire training site in {city}", "una estación o un sitio de entrenamiento de bomberos en {city}"),
]
OTHER = ("a business or public site in {city}", "un negocio o sitio público en {city}")
CITY = {"Barrow": "Utqiaġvik"}
# Places with a notice that aren't a town's water system, as the state lists them, in words a person would use.
PLACE = {"AK2110855": ("the Haines ferry terminal", "la terminal del ferry de Haines"), "AK2272000": ("the Alaska Airlines building in Bethel", "el edificio de Alaska Airlines en Bethel"),
         "AK2299036": ("a business called King for a Day", "un negocio llamado King for a Day")}


def unplaced():
    """The systems the shared build has no ZIP code for: {number: row}"""
    import csv
    p = AK.site.parent / "unplaced.csv"
    return {r["pwsid"]: r for r in csv.DictReader(p.open(encoding="utf-8", newline=""))} if p.exists() else {}


def well_points():
    """Where the state puts the wells of the systems nobody has placed yet. Only those are kept, only to find a ZIP code area, and never written out."""
    want = unplaced()
    rows = [r["attributes"] for r in t.layer(SOURCES, ["PWSID", "LATITUDE_MEASURE", "LONGITUDE_MEASURE"], "TINWSF_IS_NUMBER")]
    return [{"pwsid": r["PWSID"].strip(), "Latitude": r["LATITUDE_MEASURE"], "Longitude": r["LONGITUDE_MEASURE"]} for r in rows if r["PWSID"].strip() in want]


BY_HAND = {"AK2298002": ("zip", "", "Valdez", "99686", "Valdez", "Valdez", "EPA's record says Valdez, in Valdez-Cordova Census Area, which was split in two in 2019. Valdez is ZIP area 99686 (Census)")}


def places(table):
    """Adds the systems whose wells all stand in one ZIP code area, in the county EPA's record names, to the shared build's places table."""
    county = {z["zcta"]: z["county_name"] for z in AK.load("zcta.json")["rows"]}
    first = lambda s: re.split(r" (?:Municipality|City and Borough|Borough|Census Area|County)", s.strip())[0].lower()
    pts = {}
    for r in AK.raw_json("well-points.json"):
        if ok(r):
            pts.setdefault(r["pwsid"], set()).add((r["Latitude"], r["Longitude"]))
    new, not_yet = [], []
    for k, r in sorted(unplaced().items()):
        if k in BY_HAND:
            new.append([k, *BY_HAND[k]])
            continue
        z = set(t.zip_of(AK, [(i, *p) for i, p in enumerate(sorted(pts.get(k, ())))], 1).values())
        name = " ".join(r["name"].split())
        if len(z) == 1 and first(county[min(z)]) == first(r["county_served"]):
            town = t.nice_name(r["city_served"])
            new.append([k, "zip", "", town, min(z), town, town, f"the state's own points for its wells are in ZIP area {min(z)} (Alaska DEC, public water system sources, {AK.day().name})"])
        else:
            not_yet.append((k, name, f"{len(pts.get(k, ()))} points", sorted(z), [county[x] for x in sorted(z)], r["county_served"]))
    t.add_places(table, new)
    print(f"not placed: {len(not_yet)}")
    for r in not_yet:
        print("  ", *r)


def fetch():
    today = dt.date.today().isoformat()
    t.fetch(AK, {
        # No staff names, phones, addresses or well locations: those fields are never asked for.
        # The places here are wells and intakes: only used to find a ZIP code area, never written out.
        "notices-all.json": lambda: {"checked": today, "rows": [{**r["attributes"], "lat": g.get("y"), "lon": g.get("x")} for r in notices() for g in [r.get("geometry") or {}]]},
        "well-points.json": well_points,
        "sites.json": lambda: [r["attributes"] for r in t.layer(SITES, ["Hazard_ID", "Latitude", "Longitude"], "OBJECTID", "Status='Active'")],
        # The state's server refuses a query with NOT LIKE in it, so homes are dropped here, before anything is saved.
        "pfas.json": lambda: [a for r in t.layer(PFAS, ["Hazard_ID", "Site_Name", "City", "Latitude", "Longitude"], "OBJECTID", "Status='Active'") if "residence" not in (a := r["attributes"])["Site_Name"].lower()],
        "threat.json": lambda: [{**r["attributes"], "lat": r["geometry"]["y"], "lon": r["geometry"]["x"]} for r in plain(THREAT, "CommunityName,Flood_Group,Erosion_Group,Permafrost_Group,DataYear")],
        "unserved.json": lambda: [{**r["attributes"], "lat": r["geometry"]["y"], "lon": r["geometry"]["x"]} for r in plain(UNSERVED, "NAME")],
        "monitors.json": lambda: t.aqs("02"),
    })


def plain(url, fields):
    """A short list in one answer, checked against the server's count."""
    want = t.ask(url, returnCountOnly="true")["count"]
    j = t.ask(url, outFields=fields, returnGeometry="true", outSR=4326)
    if len(j["features"]) != want or j.get("exceededTransferLimit"):
        sys.exit(f"{url}: the server counts {want} and sent {len(j['features'])}")
    return j["features"]


def notices():
    want = t.ask(BWN, returnCountOnly="true")["count"]
    j = t.ask(BWN, outFields="PWSID,TINWSYS_NAME,D_PWS_FED_TYPE_CD,TYPE_CODE_CV,BWN_Issue_Date,CLOSED_DATE", returnGeometry="true", outSR=4326)
    if len(j["features"]) != want or not want:
        sys.exit(f"notices: the server counts {want} and sent {len(j['features'])}")
    return j["features"]


# A system's name where the app's rule for capitals isn't enough.
SAID = {"AK2110342": ("the water system of the City and Borough of Juneau", "el sistema de agua de la ciudad de Juneau"),
        "AK2210794": ("the Forest Park Trailer Court in Chugiak", "el parque de casas móviles Forest Park en Chugiak"),
        "AK2247953": ("the Kachemak Selo no. 3 water system", "el sistema de agua n.º 3 de Kachemak Selo"),
        "AK2260278": ("the water system in Nikolski", "el sistema de agua de Nikolski"),
        "AK2260595": ("Adak Utilities", "la empresa de agua Adak Utilities"),
        "AK2263006": ("the water system in Kokhanok", "el sistema de agua de Kokhanok"),
        "AK2271874": ("the water system of the Native Village of Sleetmute", "el sistema de agua del pueblo indígena de Sleetmute"),
        "AK2340141": ("Diomede Joint Utilities", "Diomede Joint Utilities"),
        "AK2120193": ("Craig Public Works", "Craig Public Works"),
        **{k: (f"the water system in {n}", f"el sistema de agua de {n}") for k, n in {"AK2120224": "Hydaburg", "AK2121123": "Port Protection", "AK2240464": "Nanwalek", "AK2260260": "Nondalton"}.items()}}


def said(k, name):
    """A town's water system as (English, Spanish), to stand inside a sentence."""
    if k in SAID:
        return SAID[k]
    if m := re.match(r"(.+?)(?: Community| City)? Water System$", name):
        return f"the {name}", f"el sistema de agua de {m[1]}"
    if m := re.match(r"(.+) Washeteria$", name):
        return f"the {name}", f"la washeteria de {m[1]}"
    if re.search("(Water Supply|Facility)$", name):
        return f"the {name}", f"el sistema de agua {name}"
    if name.endswith("Public Water"):
        return name, name
    return f"the {name} water system", f"el sistema de agua de {name}"


def dated(d):
    """January 1 is what the list shows when nobody typed the day, so only the year is told: (English, Spanish)."""
    return (f"dated {d.year} on the list", f"con fecha de {d.year} en la lista") if (d.month, d.day) == (1, 1) else (f"issued {t.day_en(d)}", f"emitido el {t.day_es(d)}")


def open_notices():
    """{system: {kind: [dates]}}, which of them are places like lodges and docks, {system: (state's name, points)}, and when the list was read"""
    j = AK.raw_json("notices-all.json")
    out, other, closed, at = {}, set(), 0, {}
    for r in j["rows"]:
        k, kind = r["PWSID"].strip(), r["TYPE_CODE_CV"].strip()
        if r["CLOSED_DATE"]:
            closed += 1
            continue
        if kind not in ("SBWN", "DNDU"):
            sys.exit(f"a kind of notice nobody has read the meaning of: {kind}")
        if r["D_PWS_FED_TYPE_CD"].strip() != "C":
            other.add(k)
        at.setdefault(k, (r["TINWSYS_NAME"].strip(), set()))
        if r["lat"] and r["lon"]:
            at[k][1].add((r["lat"], r["lon"]))
        d = dt.datetime.fromtimestamp(r["BWN_Issue_Date"] / 1000, dt.timezone.utc).date() if r["BWN_Issue_Date"] is not None else None
        out.setdefault(k, {}).setdefault(kind, set()).add(d)
    print(f"notices: {len(j['rows'])} rows, {closed} closed, {len(out) - len(other)} community systems, {len(other)} places with a water system of their own")
    return out, other, at, dt.date.fromisoformat(j["checked"])


def boil():
    on, other, at, checked = open_notices()
    to, name = t.served(AK)
    facts, by_point = [], {}
    for k in sorted(on):
        if to.get(k) and k in name:
            continue
        # A notice must not vanish because the shared build has no ZIP code for the system: its own wells say where it is.
        z, reach = t.zips_at(AK, at[k][1])
        if not z:
            print(f"NO PLACE: {k} {at[k][0]} has an open notice and no ZIP code area within 40 miles. check() will fail on it: find out where it is.")
            del on[k]
            continue
        to[k] = z
        listed = name.get(k) or t.nice_name(at[k][0])
        name[k] = listed
        by_point[k] = f"{listed}: {sorted(z)}, within {reach} miles"
    print(f"placed by the state's own points: {by_point}")
    print(f"names in the report: {[PLACE.get(k, (name[k],))[0] if k in other else said(k, name[k])[0] for k in sorted(on)]}")
    for k, kinds in sorted(on.items()):
        kind = "DNDU" if "DNDU" in kinds else "SBWN"
        ds = sorted(d for d in kinds[kind] if d)
        do_en, do_es = (("Don't drink this water, even if you boil it, until your water system says you can.", "No tome esta agua, aunque la hierva, hasta que su sistema de agua diga que se puede.") if kind == "DNDU" else
                        ("Until you know more, boil it hard for at least 2 minutes before you drink it.", "Mientras no sepa más, hiérvala a borbotones al menos 2 minutos antes de tomarla."))
        en_kind = "an open notice not to drink or use the water" if kind == "DNDU" else "an open boil water notice"
        es_kind = "un aviso vigente de no tomar o no usar el agua" if kind == "DNDU" else "un aviso vigente de hervir el agua"
        own_en, own_es = PLACE.get(k, (name[k], name[k]))
        en_who, es_who = (f"{own_en}, which has a water system of its own", f"{own_es}, que tiene su propio sistema de agua") if k in other else said(k, name[k])
        about_en, about_es = ("This is only about the water at that place. ", "Esto es solo sobre el agua de ese lugar. ") if k in other else ("", "")
        en_when = "" if not ds else f", {dated(ds[0])[0]}" if len(ds) == 1 else f". The oldest {'is from ' + str(ds[0].year) if (ds[0].month, ds[0].day) == (1, 1) else 'was issued ' + t.day_en(ds[0])}, and the newest {t.day_en(ds[-1])}"
        es_when = "" if not ds else f", {dated(ds[0])[1]}" if len(ds) == 1 else f". El más antiguo es de{' ' + str(ds[0].year) if (ds[0].month, ds[0].day) == (1, 1) else 'l ' + t.day_es(ds[0])}, y el más reciente, del {t.day_es(ds[-1])}"
        if len(ds) > 1:
            en_kind, es_kind = en_kind.replace("an open notice", "open notices").replace("an open boil water notice", "open boil water notices"), es_kind.replace("un aviso vigente", "avisos vigentes")
        facts.append(t.fact(f"boil_{k}", "water", BWN_MAP, {z: 1 for z in to[k]},
            (f"On {t.day_en(checked)}, the state's list showed {en_kind} for {en_who}{en_when}.",
             about_en + do_en + " A notice may cover only part of the system, and may have ended since. Ask your water system, or look at the state's map. If your system isn't named here, that doesn't mean its water is safe.",
             "Alaska Department of Environmental Conservation, Drinking Water Program."),
            (f"El {t.day_es(checked)}, la lista del estado mostraba {es_kind} para {es_who}{es_when}.",
             about_es + do_es + " Un aviso puede cubrir solo una parte del sistema, y puede que ya haya terminado. Pregunte a su sistema de agua, o vea el mapa del estado. Si su sistema no aparece aquí, eso no quiere decir que su agua sea segura.",
             "Departamento de Conservación Ambiental de Alaska (DEC), Programa de Agua Potable.")))
    print(f"boil notices: {len(facts)} systems in the report, all that are on the state's list")
    return facts


def ok(r):
    a, o = r["Latitude"], r["Longitude"]
    return a and o and 51 < a < 71.6 and (-180 <= o < -129.5 or 172 < o <= 180)


def cleanup():
    rows = t.once(AK.raw_json("sites.json"), "Hazard_ID")
    pts = [(str(r["Hazard_ID"]), r["Latitude"], r["Longitude"]) for r in rows if ok(r)]
    z = t.zip_of(AK, pts, 1)
    n = {r["zcta"]: 0 for r in AK.load("zcta.json")["rows"]}
    for c in z.values():
        if c in n:
            n[c] += 1
    print(f"contaminated sites: {len(rows)} open, {len(rows) - len(pts)} with no usable place, {len(z)} in or within a mile of a ZIP code area, most in {sorted(n.items(), key=lambda x: -x[1])[:5]}")
    return [t.fact("cleanup", "nearby", SITES_PAGE, n,
        ({"zero": "The state's list has no open contaminated site in this ZIP code area. It shows only places the state knows about.", "one": "The state's list has 1 open contaminated site in this ZIP code area.", "many": "The state's list has {n} open contaminated sites in this ZIP code area."},
         "Open means the state has found pollution above the level where it acts, and the cleanup isn't finished. One tank farm or base can be many sites. The list doesn't say if any of it reaches your water. You can look up each one on the state's website.",
         "Counted by Ground Truth from the Alaska Department of Environmental Conservation's contaminated sites list."),
        ({"zero": "La lista del estado no tiene ningún sitio contaminado abierto en la zona de este código postal. Solo muestra los lugares que el estado conoce.", "one": "La lista del estado tiene 1 sitio contaminado abierto en la zona de este código postal.", "many": "La lista del estado tiene {n} sitios contaminados abiertos en la zona de este código postal."},
         "Abierto quiere decir que el estado encontró contaminación por encima del nivel en que actúa, y que la limpieza no ha terminado. Un solo depósito de tanques o una base puede ser muchos sitios. La lista no dice si algo de eso llega a su agua. Puede buscar cada uno en el sitio web del estado.",
         "Contado por Ground Truth con la lista de sitios contaminados del Departamento de Conservación Ambiental de Alaska (DEC)."))]


def place_name(name, city):
    city = CITY.get(city.strip(), city.strip()) or "Alaska"
    for pat, en, es in PLACES:
        if m := re.search(pat, name.strip()):
            one = m.group(1).strip() if m.groups() and m.group(1) else ""
            return en.replace("{1}", one).replace("{city}", city), es.replace("{1}", one).replace("{city}", city), True
    return OTHER[0].replace("{city}", city), OTHER[1].replace("{city}", city), False


def pfas():
    rows = [r for r in t.once(AK.raw_json("pfas.json"), "Hazard_ID") if "residence" not in r["Site_Name"].lower()]
    if len(rows) > 300:
        sys.exit(f"{len(rows)} open PFAS sites. It was 174 on Dec 25, 2026. The home parcels in Moose Creek may have come through: look before going on.")
    names = {}
    for r in rows:
        en, es, known = place_name(r["Site_Name"], r["City"] or "")
        names[str(r["Hazard_ID"])] = (en, es)
        if not known:
            print(f"  told as '{en}': {r['Site_Name']}")
    pts = [(str(r["Hazard_ID"]), r["Latitude"], r["Longitude"]) for r in rows if ok(r)]
    by = {}
    for i, zs in t.zips_near(AK, t.points(pts), PFAS_MILES).items():
        for z in zs:
            by.setdefault(z, set()).add(names[i])
    same = {}
    for z, ns in by.items():
        same.setdefault(tuple(sorted(ns)), []).append(z)
    print(f"PFAS: {len(rows)} open sites told as {len(set(names.values()))} places, {len(rows) - len(pts)} with no usable place, near {len(by)} ZIP code areas")
    note = ("PFAS are long-lasting chemicals, here mostly from firefighting foam. This doesn't say they are in your water. If you have your own well near one of these places, ask the state's Drinking Water Program if you should test it.",
            "Los PFAS son químicos que duran mucho, aquí casi siempre de la espuma para apagar incendios. Esto no dice que estén en su agua. Si tiene su propio pozo cerca de uno de estos lugares, pregunte al Programa de Agua Potable del estado si debe analizarlo.")
    return [t.fact(f"pfas_{min(zs)}", "nearby", PFAS_PAGE, {z: len(ns) for z in zs},
        (f"The state's list of open PFAS sites shows, in this ZIP code area or within {PFAS_MILES} miles of it: {t.and_en(e for e, _ in ns)}.", note[0],
         "Alaska Department of Environmental Conservation, list of PFAS sites."),
        (f"La lista del estado de sitios abiertos con PFAS muestra, en la zona de este código postal o a {PFAS_MILES} millas o menos: {t.and_es(s for _, s in ns)}.", note[1],
         "Departamento de Conservación Ambiental de Alaska (DEC), lista de sitios con PFAS.")) for ns, zs in sorted(same.items(), key=lambda x: min(x[1]))]


def slug(s):
    return re.sub(r"[^a-z]+", "_", s.lower()).strip("_")


GROUP = {1: ("the highest of three danger groups", "el más alto de tres grupos de peligro"), 2: ("the middle group", "el grupo del medio"), 3: ("the lowest group", "el grupo más bajo")}
RISK = {"Flood_Group": ("flooding", "inundaciones"), "Erosion_Group": ("erosion", "erosión"), "Permafrost_Group": ("thawing ground", "deshielo del suelo")}


def threat():
    rows = AK.raw_json("threat.json")
    tally = {k: {g: sum(r[k] == g for r in rows) for g in (1, 2, 3, None)} for k in RISK}
    print(f"threats: {len(rows)} communities. In each group: {tally}")
    if any(r[k] not in (1, 2, 3, None) for r in rows for k in RISK):
        sys.exit("a threat group that isn't 1, 2 or 3")
    if tally["Erosion_Group"][1] != 29:
        sys.exit("the report has 29 communities in the top group for erosion, and the layer doesn't: the numbers may have been turned round")
    z = t.zip_of(AK, [(r["CommunityName"], r["lat"], r["lon"]) for r in rows], 5)
    facts, lost = [], []
    for r in sorted(rows, key=lambda r: r["CommunityName"]):
        name = {"Utqiagvik": "Utqiaġvik"}.get(r["CommunityName"], r["CommunityName"])
        if r["CommunityName"] not in z:
            lost.append(name)
            continue
        parts = [(g, [RISK[k] for k in RISK if r[k] == g]) for g in (1, 2, 3)]
        parts = [(g, ks) for g, ks in parts if ks]
        if not parts:
            continue
        en = t.and_en(f"{GROUP[g][0]} for {t.and_en(e for e, _ in ks)}" for g, ks in parts)
        said = [f"en {GROUP[g][1]} por {t.and_es(s for _, s in ks)}" for g, ks in parts]
        es = ", ".join(said[:-1]) + ", y " * (len(said) > 1) + said[-1]
        if parts[0][0] != 1:  # the first one named says how many groups there are
            en = en.replace("the middle group", "the middle of three danger groups", 1) if parts[0][0] == 2 else en.replace("the lowest group", "the lowest of three danger groups", 1)
            es = es.replace("el grupo del medio", "el grupo del medio de tres grupos de peligro", 1) if parts[0][0] == 2 else es.replace("el grupo más bajo", "el más bajo de tres grupos de peligro", 1)
        facts.append(t.fact(f"threat_{slug(r['CommunityName'])}", "climate", THREAT_PDF, {z[r["CommunityName"]]: 1},
            (f"A 2019 study of Alaska communities put {name} in {en}.",
             ("The village has since moved to Mertarvik. " if name == "Newtok" else "") + "It compares communities with each other, from records and not from visits. It doesn't rate your house, and storms since 2019 aren't in it. The lowest group doesn't mean no danger.",
             "Denali Commission, University of Alaska Fairbanks and U.S. Army Corps of Engineers, Statewide Threat Assessment."),
            (f"Un estudio de 2019 sobre las comunidades de Alaska puso a {name} {es}.",
             ("El pueblo se mudó después a Mertarvik. " if name == "Newtok" else "") + "Compara unas comunidades con otras, con registros y sin visitas. No califica su casa, y no incluye las tormentas posteriores a 2019. El grupo más bajo no quiere decir que no haya peligro.",
             "Denali Commission, Universidad de Alaska Fairbanks y Cuerpo de Ingenieros del Ejército de EE. UU., Statewide Threat Assessment.")))
    print(f"threats: {len(facts)} communities in the report, no ZIP code area within 5 miles: {lost}")
    return facts


def unserved():
    rows = [r for r in AK.raw_json("unserved.json") if r["NAME"].strip().lower() not in NOT_ON_2017_LIST | MOVED]
    # The two state layers don't agree on every village: Atmautluak is 6 miles off here. The community layer's points are the ones on the map.
    better = {r["CommunityName"]: (r["lat"], r["lon"]) for r in AK.raw_json("threat.json")}
    moved = {n: round(d, 1) for r in rows if (n := r["NAME"].strip()) in better and (d := t.miles(r["lat"], r["lon"], *better[n])) > 1}
    z = t.zip_of(AK, [(r["NAME"].strip(), *better.get(r["NAME"].strip(), (r["lat"], r["lon"]))) for r in rows], 5)
    print(f"villages whose two points are over a mile apart, in miles, and the ZIP code area used: { {n: (d, z.get(n)) for n, d in moved.items()} }")
    print(f"mostly without service in July 2017: {len(rows)} villages, no ZIP code area within 5 miles: {[r['NAME'] for r in rows if r['NAME'].strip() not in z]}")
    return [t.fact(f"unserved_{slug(n)}", "water", UNSERVED_PDF, {c: 1},
        (f"In July 2017 the state listed {n} as a village where 45% or more of homes had no piped water, no well and septic of their own, and no covered haul service (water brought by truck or trailer).",
         "That may have changed since. Ask the village office or washeteria where to get treated water today. The card on hauled water has steps for keeping it clean.",
         "Alaska Department of Environmental Conservation, Village Safe Water Program."),
        (f"En julio de 2017 el estado incluyó a {n} entre los pueblos donde el 45% o más de las casas no tenía agua por tubería, ni pozo y fosa séptica propios, ni servicio de acarreo en tanque cerrado (agua traída en camión o remolque).",
         "Puede que eso haya cambiado. Pregunte en la oficina del pueblo o en la lavandería comunitaria (washeteria) dónde conseguir hoy agua tratada. La ficha sobre el agua acarreada tiene pasos para mantenerla limpia.",
         "Departamento de Conservación Ambiental de Alaska (DEC), programa Village Safe Water.")) for n, c in sorted(z.items())]


def air():
    rows, zs = AK.raw_json("monitors.json"), AK.load("zcta.json")["rows"]
    y = t.AQS_YEAR
    mean = {z: round(v, 1) for z, v in t.nearest(zs, t.monitors(rows, "pm25_mean"), AIR_MILES).items()}
    days = {z: round(v) for z, v in t.nearest(zs, t.monitors(rows, "pm25_days"), AIR_MILES).items()}
    print(f"air: {len(mean)} ZIP code areas have a yearly average in reach, {len(days)} a count of bad days, of {len(zs)}")
    en_s, es_s = "EPA Air Quality System, yearly file for each monitor.", "Air Quality System de la EPA, archivo anual de cada monitor."
    out = []
    if mean:
        l, s = f"The closest air monitor within {AIR_MILES} miles averaged {{n}} µg/m³ of fine particles (PM2.5) in {y}. The federal yearly standard is 9.", f"El monitor de aire más cercano, a {AIR_MILES} millas o menos, tuvo en {y} un promedio de {{n}} µg/m³ de partículas finas (PM2.5). La norma federal anual es 9."
        out.append(t.fact("pm25_mean", "air", t.AQS_PAGE, mean, (l, "That is one spot, not your street. Hills and wood smoke can make the air very different a mile away.", en_s), (s, "Es un solo punto, no su calle. Las colinas y el humo de leña pueden hacer que el aire sea muy distinto a una milla.", es_s)))
    if days:
        out.append(t.fact("pm25_days", "air", t.AQS_PAGE, days,
            ({"zero": f"No day in {y} was above 35 µg/m³ of fine particles at the closest monitor. That is the federal level for one day.", "one": f"1 day in {y} was above 35 µg/m³ of fine particles at the closest monitor. That is the federal level for one day.", "many": f"{{n}} days in {y} were above 35 µg/m³ of fine particles at the closest monitor. That is the federal level for one day."}, "This count includes wildfire smoke days.", en_s),
            ({"zero": f"En {y}, ningún día pasó de 35 µg/m³ de partículas finas en el monitor más cercano. Ese es el nivel federal para un día.", "one": f"En {y}, 1 día pasó de 35 µg/m³ de partículas finas en el monitor más cercano. Ese es el nivel federal para un día.", "many": f"En {y}, {{n}} días pasaron de 35 µg/m³ de partículas finas en el monitor más cercano. Ese es el nivel federal para un día."}, "Esta cuenta incluye los días con humo de incendios forestales.", es_s)))
    return out


def build():
    pulled = AK.day().name
    facts = sum(t.parts(boil, unserved, cleanup, pfas, threat, air), [])
    src = [("Alaska DEC, open boil water and do-not-drink notices", BWN), ("Alaska DEC, contaminated sites", SITES), ("Alaska DEC, PFAS sites", PFAS), ("Alaska DCRA, Statewide Threat Assessment by community", THREAT), ("Alaska DEC, unserved communities (2017)", UNSERVED), (f"EPA AQS, yearly values by monitor, {t.AQS_YEAR}", t.AQS_PAGE)]
    AK.save("local-facts.json", {"meta": {"sources": [{"name": n, "url": u, "pulled": pulled} for n, u in src], "built": dt.date.today().isoformat(),
        "notes": f"Notices are what the state's list showed on {pulled}; a system with several dates shows the first and the last, and one the shared data has no ZIP code for is placed by the state's points.  Contaminated sites: status Active only, counted in the ZIP area they fall in or the closest one within a mile. PFAS: status Active, homes left out. Threat groups: 1 high, 2 medium, 3 low. Air: the closest monitor with a full year within {AIR_MILES} miles of the middle of the ZIP area."}, "facts": facts})
    print(f"{len(facts)} lines, in {len({z for f in facts for z in f['zips']})} ZIP code areas")


def check():
    bad, f = t.plain_checks(AK)
    r, zs = t.rings(AK), {x["zcta"]: x for x in AK.load("zcta.json")["rows"]}
    # Contaminated sites, one by one, with a ray-casting test of our own.
    sites, n, far = {(s["Hazard_ID"], s["Latitude"], s["Longitude"]): s for s in AK.raw_json("sites.json")}.values(), dict.fromkeys(zs, 0), 0
    if len(sites) != len({s["Hazard_ID"] for s in sites}):
        bad.append("one contaminated site has two places")
    for s in sites:
        if not ok(s):
            continue
        y, x = s["Latitude"], s["Longitude"]
        d = {c: 0.0 for c in r if t.inside(r[c], y, x)} or {c: m for c in r if abs(t.miles(y, x, zs[c]["lat"], zs[c]["lon"])) < 400 and (m := t.edge_miles(r[c], y, x)) <= 1.02}
        if not d:
            far += 1
            continue
        c = min(d, key=lambda c: (d[c], c))
        if c in n:
            n[c] += 1
    have = f["cleanup"]["zips"]
    off = {c: (have.get(c), n[c]) for c in n if abs(have.get(c, 0) - n[c]) > max(1, 0.02 * n[c])}
    if off or abs(sum(have.values()) - sum(n.values())) > 5:
        bad.append(f"contaminated sites, file against counted again: {off}, {sum(have.values())} and {sum(n.values())}")
    print(f"contaminated sites counted again: {sum(n.values())}, the file has {sum(have.values())}; {far} are over a mile from any ZIP code area")
    # Notices, straight from the rows.
    want = {x["PWSID"].strip() for x in AK.raw_json("notices-all.json")["rows"] if not x["CLOSED_DATE"]}
    water = {s["pwsid"]: set() for z in AK.load("zcta-water.json")["rows"] for s in z["systems"]}
    for z in AK.load("zcta-water.json")["rows"]:
        for s in z["systems"]:
            water[s["pwsid"]].add(z["zcta"])
    got = {k[5:]: set(v["zips"]) for k, v in f.items() if k.startswith("boil_")}
    if set(got) != want or any(got[k] != water[k] for k in want if k in water):
        bad.append(f"boil notices: {len(got)} in the file, {len(want)} on the state's list, only in one: {sorted(set(got) ^ want)}")
    # Where Census maps say these stand (read by hand Dec 25, 2026).
    for k, z in {"boil_AK2130017": "99820", "boil_AK2260278": "99638", "boil_AK2340141": "99762", "unserved_atmautluak": "99559", "unserved_alatna": "99720", "unserved_shageluk": "99665", "unserved_diomede": "99762"}.items():
        if k in f and z in zs and z not in f[k]["zips"]:
            bad.append(f"{k} is told in {list(f[k]['zips'])} and belongs in {z}")
    # PFAS places: every site near a ZIP that names it, and no home.
    near = {c for k, v in f.items() if k.startswith("pfas_") for c in v["zips"]}
    again = {c for s in AK.raw_json("pfas.json") if ok(s) and "Residence" not in s["Site_Name"] for c in r if abs(s["Latitude"] - zs[c]["lat"]) < 6 and t.edge_miles(r[c], s["Latitude"], s["Longitude"]) <= t_miles}
    if len(near ^ again) > 2:
        bad.append(f"PFAS: only in one count: {sorted(near ^ again)}")
    # Threats: the communities the report names in the top group must read that way.
    for k, w in {"threat_shishmaref": "highest of three danger groups for flooding and erosion", "threat_shaktoolik": "highest of three danger groups for flooding and erosion", "threat_golovin": "highest of three danger groups for flooding and erosion", "threat_point_lay": "highest of three danger groups for thawing ground"}.items():
        if k in f and w not in f[k]["en"]["one"]:
            bad.append(f"{k} reads: {f[k]['en']['one']}")
    for k in ("cleanup", *[k for k in f if k.startswith(("boil_", "threat_", "unserved_", "pfas_"))][::25], "pm25_mean", "pm25_days"):
        if k in f:
            print(f"  {k}: {f[k]['en']['many']} | {f[k]['es']['many']} | {dict(list(f[k]['zips'].items())[:4])}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


t_miles = PFAS_MILES
if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "places": places, "app": lambda dest: t.to_app(AK, dest)}[sys.argv[1]](*sys.argv[2:])
