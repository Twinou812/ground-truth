"""South Dakota's own records. Run after the shared build has made site-data/SD/site/.

  .venv/bin/python -I pipeline-sd/sd.py fetch    # downloads into data/raw/SD-local/<date>/
  .venv/bin/python -I pipeline-sd/sd.py build    # writes site-data/SD/local/ (or into the folder in GT_OUT)
  .venv/bin/python -I pipeline-sd/sd.py check    # counts everything again another way
  .venv/bin/python -I pipeline-sd/sd.py app release/public/data    # puts the shared files and these into the app

What it makes:
- oil-gas.json, oil-gas-points.json: oil and gas wells on record that aren't listed as plugged.
- local-facts.json, one number for a ZIP code area: reports of home wells drilled, lakes and stream sections in trouble (all, and for E. coli), spill cases that are closed,
  places with underground tanks in use, gravel and rock pits not yet restored, how much of it has gypsum rock near the top.
- local-sites.json: spill cases still open, dams where a break could kill someone, lakes with a mercury warning for fish, lakes where algae toxin was high in 2026.

It needs ky_tools.py and akaz_tools.py beside it (Kentucky's, unchanged), and geopandas, which is in the server's .venv. Nothing from another state's folder.

Privacy: the well list holds owners' names and home addresses, the spill list holds the person held responsible and the street, the tank list owners and the oil list
farm families' names. Every field asked for is named here, and none of those is. No dam, spill, well or pit gets a name; lakes do. Never ask these servers for outFields=*.
"""
import collections, datetime as dt, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ky_tools as m  # noqa: E402

SD = m.State("SD", 32614)      # UTM zone 14 North, meters. In the far west it is 0.2 percent off, which is 5 feet in half a mile
DANR = "https://sdgis.sd.gov/danr/rest/services/BIT_Systems"
HOST = "https://sdgis.sd.gov/host/rest/services/Hosted"
AGO = "https://services1.arcgis.com/PwrabBhZHUggYYSp/arcgis/rest/services"
USD = "https://gis.usd.edu/arcgis/rest/services/SDGS_Interactive_Data_Map/MapServer"
WELLS, ROCK = USD + "/9", USD + "/22"
HOMES = DANR + "/NR68_WellLogs_Public/MapServer/0"
SPILLS = DANR + "/NR42_SpillReports_Public/MapServer/0"
TANKS = DANR + "/NR40_TankFacilities_Public/MapServer/0"
DAMS = HOST + "/Safety_of_Dams_Inventory_/FeatureServer/0"
PITS = HOST + "/NR32_Publish_2026_view/FeatureServer/3"
FISH = HOST + "/MercuryAdvisoryNew_View/FeatureServer/0"
STREAMS, LAKES, CAUSES = (f"{AGO}/Integrated_Report_Data_2026/FeatureServer/{i}" for i in (0, 1, 9))
ALGAE = AGO + "/2026_Shoreline_Microcystin_Samples_View/FeatureServer/0"
# pages for people
P_WELLS = "https://danr.sd.gov/Environment/MineralsMining/OilGas/Data.aspx"
P_HOMES = "https://doh.sd.gov/laboratory/environmental-testing/test-a-private-well"
P_SPILLS = "https://danr.sd.gov/Agriculture/Inspection/Spills/default.aspx"
P_DAMS = "https://danr.sd.gov/OfficeOfWater/WaterRights/Dams/DamSafety.aspx"
P_WATERS = "https://danr.sd.gov/OfficeOfWater/SurfaceWaterQuality/waterqualitystandards/integratedreports.aspx"
P_FISH = "https://doh.sd.gov/topics/food-lodging-safety/food-safety/fish-consumption-advisories"
P_ALGAE = "https://danr.sd.gov/Conservation/WatershedProtection/HAB.aspx"
P_PITS = "https://danr.sd.gov/Press/DataAndMapping.aspx"
P_ROCK = "https://www.sdgs.usd.edu/other/datamap_app.aspx"
P_TANKS = "https://danr.sd.gov/Agriculture/Inspection/StorageTanks/FAQ.aspx"
# The only phone numbers these files may hold, each an office's own line on a state page read on December 28, 2026
SPILL_LINE, SPILL_NIGHT, ALGAE_LINE, LAB_LINE = "605-773-3296", "605-773-3231", "605-773-3623", "605-773-3368"

FEW = 5
# How many rows each had on December 28, 2026, by the servers' own counts. A download far from it stops the run.
SEEN = {"wells.json": 2137, "homes.json": 38070, "spills.json": 490, "closed.json": 15335, "tanks.json": 917, "dams.json": 93, "pits.json": 1755, "fish.json": 32,
        "streams.json": 124, "lakes.json": 144, "algae.json": 21, "rock.json": 65}
SMALL = {"algae.json": .5, "fish.json": .4, "dams.json": .3, "rock.json": .4}      # short lists may move more than a fifth
PLUGGED, NO_WELL = {"Plugged and Abandoned"}, {"Never drilled", "Not Spudded"}
WATER_NOW = {"Converted-Fresh Water Supply"}
THERE = {"Producing", "Shut In", "Injecting", "Temporarily Abandoned", "Converted-Domestic Gas", "Converted-Water Supply-Injection", "Abandoned-Not Regulated"}
OPEN, SHUT = "status IN ('O','M','I','I2')", "status IN ('C','NFA')"
NOT_SPILLS = ("Clandestine Drug Lab", "Clean Site", "Certified Ready")      # a drug lab points at a home; the others are not about a release
# Every kind of case the state's list held on December 28, 2026, open and closed, read against the state's own key:
# https://danr.sd.gov/Agriculture/Inspection/Spills/docs/Tanks_and_Spills_Map_Spill_download_columns_defined.pdf
# Combined: "a site with multiple defining characteristics". Unknown: "see case file for available information". Both are cases like the rest, mostly gasoline tanks, oil and farm chemicals.
# Hazardous Waste isn't in the key: its three cases, all closed, were solvents in drums, chemicals from a laboratory and lead. They count like the rest.
SPILL_TYPES = {"ATP", "Brownfields", "CERCLIS", "Clean Site", "Combined", "Combined(See Case File)", "Federal", "Hazardous Waste", "Lust Trust", "Oil Field", "Other", "Other(See Case File)", "PFAS", "Source Water", "Surface Water",
               "Aquifer", "Non-Aquifer", "Former Landfill", "Unknown(See Case File)", "Withdrawn ATP", "Certified Ready"}
BAD = "'Impaired with approved TMDL','Impaired without approved TMDL'"
# The state's table of tests gives one E. coli result to stretch 03 of the Grand River's South Fork. Its map has no 03: both call it "SD Hwy 79 to Shadehill Reservoir", and on the map that is 02
SAME_WATER = {"SD-GR-R-GRAND_S_FORK_03": "SD-GR-R-GRAND_S_FORK_02"}
TOXIN = 8      # micrograms per liter of microcystin: the level at which a lake gets a warning
# Lake Louise got a warning on March 19, 2026, after the state's map was made: the map still calls it acceptable. Its place is the map's own.
FISH_TOO = {"Lake Louise": (44.62339, -99.134, "Hand")}
# Three lakes are called Twin Lakes, so a lake stands with its county. The samples have none: these five are from the state's own page on algae
ALGAE_COUNTY = {"Twin Lakes": "Spink", "Wall Lake": "Minnehaha", "Lake Poinsett": "Hamlin", "Clear Lake": "Hamlin", "Lake Albert": "Kingsbury"}


def sized(name, rows):
    n, room = SEEN[name], SMALL.get(name, .2)
    if not (1 - room) * n <= len(rows) <= (1 + room) * n + 3:
        sys.exit(f"{name}: {len(rows):,} rows now, {n:,} on December 28, 2026. Look before going on")
    return rows


def lines(url, fields, where, page=500):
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


def no_numbers(rows, field):
    """The state's case number for each thing, changed to 1, 2, 3 in the order they came: the number leads to a file with people's names."""
    seen = {}
    for r in rows:
        r["thing"] = seen.setdefault(r.pop(field), len(seen) + 1)
    return rows


def point(url, fields, where, places=5, page=1000):
    return m.rows_of(url, fields, where, page=page, geometry=places)


def fetch():
    J = m.as_wkt
    m.fetch(SD, {
        "wells.json": lambda: sized("wells.json", point(WELLS, ["API_Number", "Well_AdminStatus", "EXPORT_DATE"], "1=1")),
        "well-words.json": lambda: words(WELLS, "Well_AdminStatus"),
        "homes.json": lambda: sized("homes.json", point(HOMES, ["WELL_TYPE"], "WELL_TYPE LIKE 'DOM%'", 3, 2000)),      # a home's place: kept to about 100 meters
        "spills.json": lambda: sized("spills.json", no_numbers(point(SPILLS, ["id", "site_type", "status"], OPEN), "id")),
        "closed.json": lambda: sized("closed.json", no_numbers(point(SPILLS, ["id", "site_type", "status"], SHUT, 5, 2000), "id")),
        "spill-words.json": lambda: words(SPILLS, "status"),
        "tanks.json": lambda: sized("tanks.json", no_numbers(point(TANKS, ["FACILITY_ID", "Display"], "Display='UT'"), "FACILITY_ID")),
        "dams.json": lambda: sized("dams.json", point(DAMS, ["nationalid", "downstream", "down_hazar"], "downstream='H'")),
        "pits.json": lambda: J(sized("pits.json", m.rows_of(PITS, ["siteno", "condition"], "condition='X'", page=500, coarse=0.0001))),
        "fish.json": lambda: sized("fish.json", point(FISH, ["lakename", "county", "merclevel", "testyear"], "merclevel<>'Acceptable'")),
        "fish-words.json": lambda: words(FISH, "merclevel"),
        "streams.json": lambda: J(sized("streams.json", lines(STREAMS, ["sourceid", "category", "last_assessed_cycle"], f"category IN ({BAD})"))),
        "lakes.json": lambda: J(sized("lakes.json", m.rows_of(LAKES, ["auid", "CATEGORY", "last_assessed_cycle"], f"CATEGORY IN ({BAD})", page=200, coarse=0.0002))),
        "water-words.json": lambda: words(STREAMS, "category") + words(LAKES, "CATEGORY"),
        "causes.json": lambda: m.rows_of(CAUSES, ["AUID", "Parameter", "PARAMETER_ATTAINMENT"], "Parameter='ESCHERICHIA COLI'"),
        "algae.json": lambda: sized("algae.json", point(ALGAE, ["Waterbody", *(f"Microcystin_{i}" for i in range(1, 6))], "1=1")),
        "rock.json": lambda: J(sized("rock.json", m.rows_of(ROCK, ["NAME"], "NAME='TrPs'", page=50, coarse=0.0003))),
    })


def words(url, field):
    """Every word a layer uses in one field, so a new one is seen."""
    _, names = m.about(url)
    f = names[field.lower()]
    return sorted({str(r["attributes"][f]).strip() for r in m.ask(url, where="1=1", outFields=f, returnDistinctValues="true", returnGeometry="false")["features"]})


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


def each(name, rows, *number):
    """One row for each thing. Two rows are the same thing only when the state's number and the place are both the same."""
    one = {}
    for i, r in enumerate(rows):
        n = tuple(r[k] for k in number)
        one.setdefault((f"row {i}" if any(x in (None, "") for x in n) else n, r["lat"], r["lon"]), r)
    apart = len(one) - len({k[0] for k in one})
    print(f"{name}: {len(rows):,} rows, {len(one):,} different ones" + (f", {apart} of them share a number with one at another place" if apart else ""))
    return list(one.values())


def counted(name, pts):
    """{zip: how many of these points}. pts: [(lat, lon)]"""
    ok = m.usable(SD)
    use = [(i, float(a), float(b)) for i, (a, b) in enumerate(pts) if ok(a, b)]
    z = {c: len(v) for c, v in m.by_zip(SD, use).items()}
    print(f"{name}: {len(pts):,}, {len(pts) - len(use)} with no usable place, {len(use) - sum(z.values())} in no ZIP code area, most in {sorted(z.items(), key=lambda x: -x[1])[:5]}")
    return z


def placed(name, rows, miles=0.5):
    """Points for local-sites.json, each with the ZIP code area it is in."""
    ok = m.usable(SD)
    use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if ok(r["lat"], r["lon"])]
    at = m.zip_of(SD, use, miles)
    print(f"{name}: {len(rows)}, {len(rows) - len(use)} with no usable place, {len(use) - len(at)} in no ZIP code area")
    out = [{**({"name": rows[i]["name"]} if "name" in rows[i] else {}), "lat": round(a, 4), "lon": round(b, 4), **({"zips": [at[str(i)]]} if str(i) in at else {})} for i, a, b in use]
    return sorted(out, key=lambda x: (x["lat"], x["lon"]))


BY = "Worked out by Ground Truth from "
POR = "Calculado por Ground Truth con "
AG = "the South Dakota Department of Agriculture and Natural Resources"
AG_ES = "del Departamento de Agricultura y Recursos Naturales de Dakota del Sur"


# ---------- old wells
def spots(rows):
    """Different places. Records within about 10 meters count once."""
    ok = m.usable(SD)
    return sorted({(round(float(r["lat"]), 4), round(float(r["lon"]), 4)) for r in rows if ok(r["lat"], r["lon"])})


def wells():
    known("oil and gas wells, status", SD.raw_json("well-words.json"), PLUGGED | NO_WELL | WATER_NOW | THERE)
    rows = SD.raw_json("wells.json")
    w = lambda r: str(r["Well_AdminStatus"]).strip()
    print("oil and gas records:", dict(collections.Counter(map(w, rows))))
    use = spots([r for r in rows if w(r) in THERE])
    n = counted("oil and gas wells not listed as plugged", use)
    lost = len(use) - sum(n.values())
    newest = max((r["EXPORT_DATE"] or 0 for r in rows), default=0)
    print("the survey's own date for this list:", dt.datetime.fromtimestamp(newest / 1000, dt.timezone.utc).date() if newest else "none")
    src = [{"name": "South Dakota Geological Survey, oil and gas well list", "url": WELLS, "pulled": SD.day().name}]
    note = ("Wells on the state survey's list that it calls producing, shut in, injecting, temporarily abandoned, abandoned and not regulated, or turned into gas or supply wells. Plugged wells, permits never drilled and "
            f"oil wells turned into water wells are left out. Records within about 30 feet of each other count once. {lost:,} are in no ZIP code area.")
    extra = {"oil-gas.json": {"rows": [{"zcta": z, "wells": c} for z, c in sorted(n.items())]}, "oil-gas-points.json": {"lat": [round(a * 1e4) for a, _ in use], "lon": [round(b * 1e4) for _, b in use]}}
    return [], extra, src, note


# ---------- home wells
def homes():
    rows = SD.raw_json("homes.json")
    known("home wells, type", {str(r["WELL_TYPE"]).strip() for r in rows}, {"DOM"})
    z = {c: n for c, n in counted("home well reports", [(r["lat"], r["lon"]) for r in rows]).items() if n >= FEW}
    print(f"home wells: {len(z)} ZIP code areas with {FEW} or more")
    line = "The state has about {n} reports of home wells drilled in this ZIP code area."
    linea = "El estado tiene cerca de {n} informes de pozos perforados para casas en la zona de este código postal."
    return [m.fact("home_wells", "well", P_HOMES, z,
        (line, f"Older wells may never have been reported, and some of these may be out of use. State rules call for one test when a home well is new, and that test doesn't have to look for arsenic or uranium. After that, testing is up to you. The state's health lab, {LAB_LINE}, sends bottles.", BY + AG + "' list of well reports."),
        (linea, f"Puede que los pozos más viejos nunca se hayan informado, y que algunos de estos ya no se usen. Las reglas del estado piden un solo análisis cuando el pozo de una casa es nuevo, y ese análisis no tiene que buscar arsénico ni uranio. Después, analizar el agua le toca a usted. El laboratorio de salud del estado, {LAB_LINE}, manda los frascos.", POR + "la lista de informes de pozos " + AG_ES + "."))]


# ---------- spills and tanks
def spill_rows(name):
    rows = SD.raw_json(name)
    known("spill cases, type", {str(r["site_type"] or "").strip() for r in rows}, SPILL_TYPES | {"Clandestine Drug Lab", ""})
    kept = [r for r in rows if str(r["site_type"] or "").strip() not in NOT_SPILLS]
    print(f"{name}: {len(rows)} rows, {len(rows) - len(kept)} left out: drug labs, since they point at a home, and sites that are on the list without a release")
    return kept


def spills():
    known("spill cases, status", {w for w in SD.raw_json("spill-words.json")}, {"O", "C", "M", "I", "I2", "NFA", "T", "W", "None", ""})
    pts = placed("spill cases not closed", each("spill cases not closed", spill_rows("spills.json"), "thing"))
    return [{"key": "spills_open", "section": "nearby", "miles": 1, "url": P_SPILLS,
        "en": {"title": "Spills and leaks on the state's list that aren't closed, within {mi} mile:", "title_zip": "Spills and leaks on the state's list that aren't closed, in this ZIP code area or within {mi} mile of its middle:", "item": "{miles} miles away",
               "note": f"Some are being looked into or cleaned up now, some are only watched, and on some the work stopped and the ground may still be polluted. The list doesn't say if a leak reached anyone's well. If you use a well close to one, ask the state what spilled and where it went: {SPILL_LINE}, on weekdays.",
               "source": "South Dakota Department of Agriculture and Natural Resources, spill list."},
        "es": {"title": "Derrames y fugas de la lista del estado que no están cerrados, a {mi} milla o menos:", "title_zip": "Derrames y fugas de la lista del estado que no están cerrados, en la zona de este código postal o a {mi} milla o menos de su centro:", "item": "a {miles} millas",
               "note": f"Algunos se están investigando o limpiando ahora, otros solo se vigilan, y en otros el trabajo paró y puede que la tierra siga contaminada. La lista no dice si una fuga llegó al pozo de alguien. Si usa un pozo cerca de uno, pregunte al estado qué se derramó y hasta dónde llegó: {SPILL_LINE}, entre semana.",
               "source": "Departamento de Agricultura y Recursos Naturales de Dakota del Sur, lista de derrames."},
        "sites": pts}]


def closed():
    z = counted("spill cases closed", [(r["lat"], r["lon"]) for r in each("spill cases closed", spill_rows("closed.json"), "thing")])
    return [m.fact("spills_closed", "nearby", P_SPILLS, z,
        ({"one": "The state has closed 1 case on its list of spills, leaks and old tanks in this ZIP code area.", "many": "The state has closed {n} cases on its list of spills, leaks and old tanks in this ZIP code area."},
         "Closed means that the state's cleanup rules were met, or that the state stopped work because it saw no more danger. Pollution can still be in the ground. Not every case was a leak.", BY + AG + "' spill list."),
        ({"one": "El estado ha cerrado 1 caso de su lista de derrames, fugas y tanques viejos en la zona de este código postal.", "many": "El estado ha cerrado {n} casos de su lista de derrames, fugas y tanques viejos en la zona de este código postal."},
         "Cerrado quiere decir que se cumplieron las reglas de limpieza del estado, o que el estado dejó de trabajar en el caso porque ya no vio peligro. Todavía puede haber contaminación en la tierra. No todos los casos fueron fugas.", POR + "la lista de derrames " + AG_ES + "."))]


def tanks():
    rows = SD.raw_json("tanks.json")
    known("tanks, class", {str(r["Display"]).strip() for r in rows}, {"UT"})
    z = counted("places with underground tanks in use", [(r["lat"], r["lon"]) for r in each("places with underground tanks", rows, "thing")])
    return [m.fact("tanks_underground", "nearby", P_TANKS, z,
        ({"one": "1 place in this ZIP code area has underground storage tanks in use, like the ones under a gas station.", "many": "{n} places in this ZIP code area have underground storage tanks in use, like the ones under a gas station."},
         f"This isn't a list of leaks. If your well water smells like gasoline or fuel, stop using it, even for washing, and call the state at {SPILL_LINE}. At night, on weekends or if no one answers, call {SPILL_NIGHT}. If you smell fuel inside your home, go outside and call 911, because the fumes can catch fire. On tribal land, tell your tribe's environment office too.", BY + AG + "' list of storage tanks."),
        ({"one": "En 1 lugar de la zona de este código postal hay tanques subterráneos en uso, como los que hay debajo de una gasolinera.", "many": "En {n} lugares de la zona de este código postal hay tanques subterráneos en uso, como los que hay debajo de una gasolinera."},
         f"Esta no es una lista de fugas. Si el agua de su pozo huele a gasolina o a combustible, deje de usarla, hasta para lavar, y llame al estado al {SPILL_LINE}. De noche, en fin de semana o si nadie contesta, llame al {SPILL_NIGHT}. Si huele a combustible dentro de su casa, salga y llame al 911, porque los vapores se pueden incendiar. En tierra tribal, avise también a la oficina ambiental de su tribu.", POR + "la lista de tanques " + AG_ES + "."))]


# ---------- dams
def dam_rows():
    rows = SD.raw_json("dams.json")
    known("dams, hazard", {str(r["down_hazar"]).strip() for r in rows}, {"H0", "H1"})
    return each("dams, high hazard, not marked as breached", [r for r in rows if str(r["down_hazar"]).strip() == "H0"], "nationalid")


def dams():
    pts = placed("dams shown", dam_rows())
    return [{"key": "dams_high", "section": "safe", "miles": 5, "url": P_DAMS,
        "en": {"title": "Dams where a break could kill someone, within {mi} miles:", "title_zip": "Dams where a break could kill someone, in this ZIP code area or within {mi} miles of its middle:", "item": "{miles} miles away",
               "note": "That's about who lives below the dam. It doesn't mean that the dam is weak: the state's public list doesn't say what shape a dam is in. Being close doesn't mean you're below it, either. Ask your county emergency manager if your home is in a dam's flood path, and sign up for alerts. If you're told to leave, go to high ground right away. We leave out names, because some dams carry a family's name.",
               "source": "South Dakota Department of Agriculture and Natural Resources, list of dams."},
        "es": {"title": "Presas donde una rotura podría matar a alguien, a {mi} millas o menos:", "title_zip": "Presas donde una rotura podría matar a alguien, en la zona de este código postal o a {mi} millas o menos de su centro:", "item": "a {miles} millas",
               "note": "Eso depende de quién vive río abajo de la presa. No quiere decir que la presa sea débil: la lista pública del estado no dice en qué condición está cada una. Estar cerca tampoco quiere decir que usted viva río abajo. Pregunte a la oficina de emergencias de su condado si su casa está en el camino del agua, e inscríbase para recibir alertas. Si le dicen que salga, vaya de inmediato a un lugar alto. No ponemos nombres, porque algunas presas llevan el apellido de una familia.",
               "source": "Departamento de Agricultura y Recursos Naturales de Dakota del Sur, lista de presas."},
        "sites": pts}]


# ---------- lakes and streams
def germ_ids():
    rows = SD.raw_json("causes.json")
    known("causes, result", {str(r["PARAMETER_ATTAINMENT"]).strip() for r in rows}, {"Meeting criteria", "Not meeting criteria", "Not enough information", "None", ""})
    return {str(r["AUID"]).strip() for r in rows if str(r["PARAMETER_ATTAINMENT"]).strip() == "Not meeting criteria"}


def waters():
    import geopandas as gpd
    known("lakes and streams, class", SD.raw_json("water-words.json"), {"All Uses Met", "Some Uses Met/ Insufficient Data for other Uses", "Insufficient data", "Impaired with approved TMDL", "Impaired without approved TMDL", "None", ""})
    st, lk = SD.raw_json("streams.json"), SD.raw_json("lakes.json")
    print("streams, last checked:", dict(collections.Counter(str(r["last_assessed_cycle"]) for r in st)), "lakes:", dict(collections.Counter(str(r["last_assessed_cycle"]) for r in lk)))
    germs = germ_ids()
    ids = {str(r["sourceid"]).strip() for r in st} | {str(r["auid"]).strip() for r in lk}
    germs = {SAME_WATER.get(g, g) if g not in ids else g for g in germs}
    found = germs & ids
    print(f"E. coli over the limit: {len(germs)} in the state's table, {len(found)} of them among the lakes and streams in trouble; not found: {sorted(germs - ids)[:12]}")
    if len(found) < 0.85 * len(germs):
        sys.exit("lakes and streams: the numbers in the state's two tables no longer fit together")

    def touch(only=None):
        out = collections.Counter()
        z = m.zones(SD)[["zcta", "geometry"]]
        for rows, key, kind in ((st, "sourceid", "LineString"), (lk, "auid", "Polygon")):
            g = m.frame(SD, [r for r in rows if only is None or str(r[key]).strip() in only], kind=kind)
            g["whole"] = g.geometry.length if kind == "LineString" else g.geometry.area
            j = gpd.overlay(g[["id", "whole", "geometry"]], z, keep_geom_type=True)
            j["part"] = j.geometry.length if kind == "LineString" else j.geometry.area
            j = j.groupby(["id", "zcta"]).agg(part=("part", "sum"), whole=("whole", "first")).reset_index()
            # at least 200 meters of a stream; at least 10 acres of a lake, or a tenth of a small one
            out.update(collections.Counter(str(q) for q in j[(j.part >= 200) if kind == "LineString" else (j.part >= 40469) | (j.part >= .1 * j.whole)].zcta))
        return dict(out)
    both, bad = touch(), touch(found)
    print(f"lakes and streams in trouble: {len(st)} stream sections and {len(lk)} lakes in {len(both)} ZIP code areas; with E. coli in {len(bad)}")
    who = (BY + AG + "' 2026 report on lakes and streams.", POR + "el informe de 2026 sobre lagos y arroyos " + AG_ES + ".")
    return [m.fact("waters_impaired", "nearby", P_WATERS, both,
                ({"one": "1 lake or stretch of river or creek in this ZIP code area falls short of the state's goals.", "many": "{n} lakes and stretches of river or creek in this ZIP code area fall short of the state's goals."},
                 "Each one fails for at least one use, like fish life, swimming or eating the fish. This isn't about your tap. The state last checked some of the lakes years ago, and a lake, river or creek that isn't counted may never have been checked.", who[0]),
                ({"one": "1 lago o tramo de río o arroyo en la zona de este código postal no cumple las metas del estado.", "many": "{n} lagos y tramos de ríos o arroyos en la zona de este código postal no cumplen las metas del estado."},
                 "Cada uno falla en al menos un uso, como la vida de los peces, nadar o comer el pescado. No se trata del agua de su llave. El estado revisó algunos lagos por última vez hace años, y puede que un lago, río o arroyo que no está en la cuenta nunca se haya revisado.", who[1])),
            m.fact("waters_germs", "nearby", P_WATERS, bad,
                ({"one": "The state found too much E. coli in 1 lake or stretch of river or creek in this ZIP code area.", "many": "The state found too much E. coli in {n} lakes and stretches of river or creek in this ZIP code area."},
                 "E. coli comes from the waste of people or animals. Keep lake, river and creek water out of your mouth and out of cuts, above all after rain, and wash your hands after you touch it.", who[0]),
                ({"one": "El estado encontró demasiada E. coli en 1 lago o tramo de río o arroyo de la zona de este código postal.", "many": "El estado encontró demasiada E. coli en {n} lagos y tramos de ríos o arroyos de la zona de este código postal."},
                 "La E. coli viene de los desechos de personas o animales. No deje que el agua de lagos, ríos y arroyos le entre a la boca ni a heridas, sobre todo después de la lluvia, y lávese las manos después de tocarla.", who[1]))]


def with_county(name, county):
    name, county = " ".join(str(name).split()), " ".join(str(county or "").split())
    return f"{name} ({county})" if county and county != "None" else name


def fish():
    rows = SD.raw_json("fish.json")
    known("fish, mercury", SD.raw_json("fish-words.json"), {"Acceptable", "Elevated"})
    print("mercury warnings:", len(rows), "years of the tests:", sorted({str(r["testyear"]) for r in rows}))
    have = {str(r["lakename"]).strip() for r in rows}
    if miss := {"Enemy Swim Lake", "Lynn Lake", "Goose Lake", "Lake Alice"} - have:
        sys.exit(f"fish: lakes with a warning of February 2026 are gone from the state's map: {sorted(miss)}")
    rows = [{"name": with_county(r["lakename"], r["county"]), "lat": r["lat"], "lon": r["lon"]} for r in rows] + [{"name": with_county(n, c), "lat": a, "lon": b} for n, (a, b, c) in FISH_TOO.items() if n not in have]
    return [{"key": "fish_mercury", "section": "nearby", "miles": 15, "url": P_FISH,
        "en": {"title": "Lakes where the state warns about mercury in some fish, within {mi} miles:", "title_zip": "Lakes where the state warns about mercury in some fish, in this ZIP code area or within {mi} miles of its middle:", "item": "{name}, {miles} miles away",
               "note": "The state says to limit some kinds and sizes, mostly big walleye, pike and bass. At Bitter Lake, and at Twin Lakes in Minnehaha County, it's walleye of any size. It matters most for young children and for anyone who is pregnant, may become pregnant or is breastfeeding. Look up the lake on the state's page before you eat the fish. Cooking doesn't take mercury out. A lake that isn't here may never have been tested.",
               "source": "South Dakota Department of Health and Department of Agriculture and Natural Resources, fish advisories."},
        "es": {"title": "Lagos donde el estado advierte del mercurio en algunos peces, a {mi} millas o menos:", "title_zip": "Lagos donde el estado advierte del mercurio en algunos peces, en la zona de este código postal o a {mi} millas o menos de su centro:", "item": "{name}, a {miles} millas",
               "note": "El estado dice que se limiten algunas especies y tamaños, sobre todo walleye, lucio (pike) y lobina (bass) grandes. En Bitter Lake, y en Twin Lakes del condado de Minnehaha, es walleye de cualquier tamaño. Importa más para niños pequeños y para quien está embarazada, puede quedar embarazada o da pecho. Busque el lago en la página del estado antes de comer el pescado. Cocinarlo no quita el mercurio. Puede que un lago que no está aquí nunca se haya analizado.",
               "source": "Departamento de Salud y Departamento de Agricultura y Recursos Naturales de Dakota del Sur, advertencias sobre el pescado."},
        "sites": placed("lakes with a mercury warning", rows)}]


def toxin(r):
    """The highest of a shore spot's samples. The first is a number in the state's table, the others are text."""
    out = []
    for i in range(1, 6):
        v = r[f"Microcystin_{i}"]
        if v in (None, "") or not str(v).strip():
            continue
        if not re.fullmatch(r"<? ?\d+(\.\d+)?", str(v).strip()):
            sys.exit(f"algae: a result nobody can read: {v!r}")
        out.append(float(str(v).strip(" <")))
    return max(out, default=0)


def algae():
    best = {}
    for r in SD.raw_json("algae.json"):
        n, v = " ".join(str(r["Waterbody"]).split()), toxin(r)
        if v >= TOXIN and v > best.get(n, (0,))[0]:
            best[n] = (v, {"name": with_county(n, ALGAE_COUNTY.get(n)), "lat": r["lat"], "lon": r["lon"]})
    print("algae toxin, highest in 2026:", {n: v for n, (v, _) in best.items()})
    if not {"Twin Lakes", "Wall Lake", "Clear Lake", "Lake Poinsett", "Lake Albert"} <= set(best):
        sys.exit("algae: the state's page named Twin Lakes, Wall Lake, Clear Lake, Lake Poinsett and Lake Albert in 2026, and the samples don't show all five")
    return [{"key": "algae_2026", "section": "nearby", "miles": 15, "card": "algae-toxins", "url": P_ALGAE,
        "en": {"title": "Lakes where a shore sample in 2026 had a high level of algae toxin, within {mi} miles:", "title_zip": "Lakes where a shore sample in 2026 had a high level of algae toxin, in this ZIP code area or within {mi} miles of its middle:", "item": "{name}, {miles} miles away",
               "note": f"High means {TOXIN} micrograms per liter or more. That was one summer: it doesn't say how the lake is today, and most lakes weren't sampled. If the water looks like green paint or pea soup, stay out, and keep children, dogs and farm animals out. You can't tell by looking if it's toxic. If anyone touched it, rinse with clean tap water right away. To report a bloom, call the state at {ALGAE_LINE}.",
               "source": "South Dakota Department of Agriculture and Natural Resources, 2026 shoreline samples."},
        "es": {"title": "Lagos donde una muestra de la orilla tuvo un nivel alto de toxina de algas en 2026, a {mi} millas o menos:", "title_zip": "Lagos donde una muestra de la orilla tuvo un nivel alto de toxina de algas en 2026, en la zona de este código postal o a {mi} millas o menos de su centro:", "item": "{name}, a {miles} millas",
               "note": f"Alto quiere decir {TOXIN} microgramos por litro o más. Eso fue en un solo verano: no dice cómo está el lago hoy, y en la mayoría de los lagos no se tomaron muestras. Si el agua parece pintura verde o sopa de chícharos, no entre, y no deje entrar a niños, perros ni animales de granja. A simple vista no se puede saber si es tóxica. Si alguien la tocó, enjuáguese de inmediato con agua limpia de la llave. Para reportar algas, llame al estado al {ALGAE_LINE}.",
               "source": "Departamento de Agricultura y Recursos Naturales de Dakota del Sur, muestras de la orilla de 2026."},
        "sites": placed("lakes with high algae toxin", [r for _, r in best.values()])}]


# ---------- the ground
def pits():
    """Different pits by the state's own site number, each counted where at least an acre of it lies, or half of a small one."""
    import geopandas as gpd
    rows = SD.raw_json("pits.json")
    known("pits, condition", {str(r["condition"]).strip() for r in rows}, {"X"})
    blank = [r for r in rows if not str(r["siteno"] or "").strip()]
    for i, r in enumerate(blank):
        r["siteno"] = f"none {i}"
    g = m.frame(SD, rows, ("siteno",)).dissolve("siteno").reset_index()
    g["whole"] = g.geometry.area
    j = gpd.overlay(g[["siteno", "whole", "geometry"]], m.zones(SD)[["zcta", "geometry"]], keep_geom_type=True)
    j["part"] = j.geometry.area
    j = j.groupby(["siteno", "zcta"]).agg(part=("part", "sum"), whole=("whole", "first")).reset_index()
    z = {str(k): int(v) for k, v in j[(j.part >= 4047) | (j.part >= .5 * j.whole)].groupby("zcta").size().items()}
    print(f"pits not restored: {len(rows)} shapes, {len(blank)} with no number, {len(g)} different numbers, in {len(z)} ZIP code areas, most in {sorted(z.items(), key=lambda x: -x[1])[:5]}")
    return [m.fact("pits", "nearby", P_PITS, z,
        ({"one": "1 gravel, sand or rock pit in this ZIP code area has land that hasn't been restored yet.", "many": "{n} gravel, sand or rock pits in this ZIP code area have land that hasn't been restored yet."},
         "Some are working and some sit idle. A working pit can mean dust and trucks. Keep children away from the edges and from water in a pit. Gold and other large mines aren't in this count.", BY + AG + "' 2026 map of pits."),
        ({"one": "En la zona de este código postal, 1 cantera de grava, arena o roca tiene terreno que todavía no se ha restaurado.", "many": "En la zona de este código postal, {n} canteras de grava, arena o roca tienen terreno que todavía no se ha restaurado."},
         "Algunas están en uso y otras están paradas. Una cantera en uso puede traer polvo y camiones. No deje que los niños se acerquen a los bordes ni al agua de una cantera. Las minas de oro y otras minas grandes no están en esta cuenta.", POR + "el mapa de canteras de 2026 " + AG_ES + "."))]


def rock():
    s = m.share(SD, m.frame(SD, SD.raw_json("rock.json")))
    z = {c: min(100, round(v * 100)) for c, v in s.items() if v >= .0095}
    print(f"gypsum rock near the top: {len(z)} ZIP code areas with 1 percent or more: {sorted(z.items(), key=lambda x: -x[1])}")
    return [m.fact("gypsum_rock", "nearby", P_ROCK, z,
        ("In about {n} percent of this ZIP code area, the top rock is the red Spearfish Formation, which can hold gypsum.",
         "Water can dissolve gypsum and leave holes. In 2020 the ground opened under a neighborhood in Black Hawk, over an old gypsum mine. This map is drawn for the whole state, so it can't tell you what is under one house. Before you buy here, ask in writing about old mines and sinking ground. The state's seller form asks about mine shafts, but not about sinking ground.", BY + "the South Dakota Geological Survey's rock map."),
        ("En cerca del {n} por ciento de la zona de este código postal, la roca más cercana a la superficie es la formación roja Spearfish, que puede tener yeso.",
         "El agua puede disolver el yeso y dejar huecos. En 2020 la tierra se abrió debajo de un vecindario de Black Hawk, sobre una mina vieja de yeso. Este mapa se hizo para todo el estado, así que no le puede decir qué hay debajo de una casa. Antes de comprar aquí, pregunte por escrito por minas viejas y hundimientos. El formulario del estado para vendedores pregunta por pozos de minas, pero no por hundimientos.", POR + "el mapa de rocas del Servicio Geológico de Dakota del Sur."))]


def build():
    day = SD.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    (wf, extra, wsrc, wnote), *rest = m.parts(wells, homes, waters, closed, tanks, pits, rock, spills, fish, algae, dams)
    facts, groups = [*wf, *(f for part in rest[:6] for f in part)], [g for part in rest[6:] for g in part]
    today = dt.date.today().isoformat()
    for name, body in extra.items():
        SD.save(name, {"meta": {"sources": wsrc, "built": today, "notes": wnote + (" Degrees x 10,000, sorted by latitude." if "points" in name else "")}, **body})
    a = "South Dakota DANR, "
    facts = m.write(SD, facts, groups, [*wsrc, src(a + "well completion reports", HOMES), src(a + "spill list", SPILLS), src(a + "storage tanks", TANKS), src(a + "dams", DAMS), src(a + "construction aggregate pits, 2026", PITS),
        src(a + "2026 Integrated Report", P_WATERS), src(a + "shoreline microcystin samples, 2026", ALGAE), src("South Dakota mercury advisories in fish", FISH), src("South Dakota Geological Survey, state geologic map", ROCK)],
        f"From the state's map servers, read on {day}. Points are counted in the ZIP code area they are in. A point in none is counted for the closest one within half a mile. Lakes, streams and pits are counted in every area that holds enough of them. Percents are of its land and water. Home wells: under {FEW} are left out.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    m.tell(facts)
    for g in groups:
        for l in ("en", "es"):
            print(f"  {g['key']}: {g[l]['title_zip']} | {g[l]['item']} | {g[l]['note']} [{g[l]['source']}]")


# ---------- check: other code
def rim(polys, y, x):
    """Miles from a point to the nearest edge of an outline, whichever side it is on."""
    import math
    kx, ky, best = 69.172 * math.cos(math.radians(y)), 69.0, 1e9
    for ring in (g for p in polys for g in p):
        for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
            ax, ay, bx, by = (x1 - x) * kx, (y1 - y) * ky, (x2 - x) * kx, (y2 - y) * ky
            l2 = (bx - ax) ** 2 + (by - ay) ** 2
            u = 0 if l2 == 0 else max(0, min(1, -(ax * (bx - ax) + ay * (by - ay)) / l2))
            best = min(best, math.hypot(ax + u * (bx - ax), ay + u * (by - ay)))
    return best


def check():
    import shapely
    bad, f = m.plain_checks(SD, forbidden=("OWNER", "resp_party", "street", "Operator"))
    bad = [b for b in bad if b != "oil-gas-points.json: fields that must not be there: ['.lat[a bare int]', '.lon[a bare int]']"]      # that file is two lists of numbers, on purpose
    bad = [b for b in bad if b != "local-sites.json: fields that must not be there: ['.groups[].sites[].zips[a bare str]']"]            # each place's ZIP codes, checked below
    bad = m.only_our_phones(SD, bad, {SPILL_LINE, SPILL_NIGHT, ALGAE_LINE, LAB_LINE})
    r, zs, ok = m.rings(SD), {z["zcta"]: z for z in SD.load("zcta.json")["rows"]}, m.usable(SD)
    P = lambda rows: [(float(x["lat"]), float(x["lon"])) for x in rows if ok(x["lat"], x["lon"])]
    N = lambda pts: [(a, b, i) for i, (a, b) in enumerate(pts)]
    out = lambda rows: [x for x in rows if x["site_type"] not in NOT_SPILLS]
    one = lambda rows: list({(x["thing"], x["lat"], x["lon"]): x for x in rows}.values())
    held = lambda pts, c: sum(abs(a - zs[c]["lat"]) < 1.2 and abs(b - zs[c]["lon"]) < 1.6 and m.inside(r[c], a, b) for a, b, _ in pts)

    def bounds(c, pts):
        """How many are surely in the area, and how many may be counted there: the build gives a point in no area to the closest one within half a mile."""
        box = [q for p in r[c] for q in p[0]]
        w, e, s, n_ = min(q[0] for q in box), max(q[0] for q in box), min(q[1] for q in box), max(q[1] for q in box)
        low = high = 0
        for a, b, _ in pts:
            if s - 0.0125 < a < n_ + 0.0125 and w - 0.0125 < b < e + 0.0125:
                d, within = rim(r[c], a, b), m.inside(r[c], a, b)
                low += within and d > 0.01
                high += within or d <= 0.51
        return low, high
    poly = {c: shapely.make_valid(shapely.MultiPolygon([(p[0], p[1:]) for p in ps if len(p[0]) > 3])) for c, ps in r.items()}
    raw = {n: SD.raw_json(n + ".json") for n in ("wells", "homes", "spills", "closed", "tanks", "dams", "fish", "algae")}
    og, pt = json.loads((SD.out / "oil-gas.json").read_text()), json.loads((SD.out / "oil-gas-points.json").read_text())
    sites = {g["key"]: g for g in json.loads((SD.out / "local-sites.json").read_text())["groups"]}
    alive = {(round(a, 4), round(b, 4)) for a, b in P([x for x in raw["wells"] if "Plugged" not in x["Well_AdminStatus"] and x["Well_AdminStatus"] not in ("Never drilled", "Not Spudded", "Converted-Fresh Water Supply")])}
    tied = collections.Counter(z for x in sites["spills_open"]["sites"] for z in x.get("zips", []))
    for key, have, pts in (("oil-gas.json", {x["zcta"]: x["wells"] for x in og["rows"]}, N(sorted(alive))), ("home_wells", f["home_wells"]["zips"], N(P(raw["homes"]))),
                           ("spills_closed", f["spills_closed"]["zips"], N(P(one(out(raw["closed"]))))), ("tanks_underground", f["tanks_underground"]["zips"], N(P(one(raw["tanks"])))), ("spills_open", dict(tied), N(P(one(out(raw["spills"])))))):
        # every area counted again with another map library's points; the ones that differ most, one by one with plain arithmetic
        xy = shapely.points([(b, a) for a, b, _ in pts])
        tree = shapely.STRtree(xy)
        n = {c: len(tree.query(g, predicate="contains")) for c, g in poly.items()}
        differ = sorted((c for c in set(have) | {c for c in n if n[c]} if have.get(c, 0) != n.get(c, 0) and not (key == "home_wells" and c not in have and n[c] < FEW)), key=lambda c: -abs(have.get(c, 0) - n.get(c, 0)))
        off, top = {}, sorted(have, key=have.get)[-6:]
        for c in differ[:25]:
            low, high = bounds(c, pts)
            if not low <= have.get(c, 0) <= high and not (key == "home_wells" and c not in have and low < FEW):
                off[c] = (have.get(c, 0), n[c], f"should be {low} to {high}")
        print(f"{key} counted again in all {len(n)} ZIP code areas, {len(differ)} differ, by at most {max((abs(have.get(c, 0) - n[c]) for c in differ), default=0)}; the most: { {c: (have[c], n[c]) for c in top} }, by hand in {top[-1]}: {held(pts, top[-1])}")
        if off:
            bad.append(f"{key}: the file and the second count differ: {off}")
    if len(pt["lat"]) != len(alive) or pt["lat"] != sorted(pt["lat"]):
        bad.append(f"oil-gas-points.json: {len(pt['lat'])} points, {len(alive)} counted again, or not sorted")

    def grid(code, tree):
        xs, ys = [q[0] for p in r[code] for q in p[0]], [q[1] for p in r[code] for q in p[0]]
        k, hit, all_ = 45, 0, 0
        for i in range(k):
            for j in range(k):
                x, y = min(xs) + (i + .5) * (max(xs) - min(xs)) / k, min(ys) + (j + .5) * (max(ys) - min(ys)) / k
                if m.inside(r[code], y, x):
                    all_ += 1
                    hit += len(tree.query(shapely.Point(x, y), predicate="intersects")) > 0
        return 100 * hit / max(1, all_)
    tree = shapely.STRtree([m.whole(s) for s in shapely.from_wkt([x["g"] for x in SD.raw_json("rock.json") if x["g"]])])
    have = f["gypsum_rock"]["zips"]
    top = sorted(have, key=have.get)
    n = {c: round(grid(c, tree), 1) for c in top[-3:] + top[:: max(1, len(top) // 9)]}
    print(f"gypsum_rock measured again with a grid: { {c: (have[c], n[c]) for c in n} }")
    if off := {c: (have[c], n[c]) for c in n if abs(have[c] - n[c]) > 6}:
        bad.append(f"gypsum_rock: the file and the grid differ: {off}")
    # and every area by cutting the shapes in degrees, where a share is nearly the same
    red = shapely.union_all(tree.geometries)
    n = {c: 100 * shapely.intersection(g, red).area / g.area for c, g in poly.items() if g.area and g.intersects(red)}
    if off := {c: (have.get(c, 0), round(v, 1)) for c, v in n.items() if abs(have.get(c, 0) - v) > 1.6}:
        bad.append(f"gypsum_rock: the file and the second measure differ: {off}")
    # the state's map draws the red rock past Sturgis. Its ZIP code area is so big that the rock may be under 1 percent of it: then the report rightly leaves the line out
    if "57785" in zs:
        print(f"red rock in Sturgis's ZIP code area (57785): {n.get('57785', 0):.2f} percent, shown as {have.get('57785', 'nothing, since it is under 1')}")
        if not n.get("57785"):
            bad.append("57785: the red rock runs past Sturgis, and here its ZIP code area has none")
    if any(not 1 <= v <= 100 for v in have.values()):
        bad.append("a share that isn't 1 to 100")
    # the server still counts as many
    for key, url, where, name in (("dams", DAMS, "downstream='H' AND down_hazar='H0'", None), ("open spills", SPILLS, OPEN, "spills"), ("streams", STREAMS, f"category IN ({BAD})", "streams"), ("lakes", LAKES, f"CATEGORY IN ({BAD})", "lakes"),
                                  ("pits", PITS, "condition='X'", "pits"), ("home wells", HOMES, "WELL_TYPE LIKE 'DOM%'", "homes")):
        server, ours = m.ask(url, where=where, returnCountOnly="true")["count"], len(SD.raw_json(name + ".json")) if name else len(sites["dams_high"]["sites"])
        print(f"{key}: {ours:,} here, the server counts {server:,} now")
        if abs(server - ours) > max(4, 0.03 * ours):
            bad.append(f"{key}: the server and the download don't agree")
    if over := {c for c, v in f["waters_germs"]["zips"].items() if v > f["waters_impaired"]["zips"].get(c, 0)}:
        bad.append(f"more waters with E. coli than waters in trouble in {sorted(over)[:5]}")
    if low := {z: n for z, n in f["home_wells"]["zips"].items() if n < FEW}:
        bad.append(f"home wells shown for fewer than {FEW}: {low}")
    if set(sites) != {"spills_open", "dams_high", "fish_mercury", "algae_2026"} or any("name" in x for k in ("spills_open", "dams_high") for x in sites[k]["sites"]) or not all(x.get("name") for k in ("fish_mercury", "algae_2026") for x in sites[k]["sites"]):
        bad.append("local-sites.json: four groups, names only for lakes")
    if odd := {z for g in sites.values() for x in g["sites"] for z in x.get("zips", [])} - set(zs):
        bad.append(f"local-sites.json: ZIP codes that aren't in zcta.json: {sorted(odd)[:5]}")
    if len(sites["fish_mercury"]["sites"]) != len(raw["fish"]) + ("Lake Louise" not in {str(x["lakename"]).strip() for x in raw["fish"]}) or len(sites["algae_2026"]["sites"]) != len({x["Waterbody"].strip() for x in raw["algae"] if any(float(str(x[f"Microcystin_{i}"]).strip(" <") or 0) >= 8 for i in range(1, 6) if x[f"Microcystin_{i}"] is not None)}):
        bad.append("lakes: another number than a second count")
    # places a person knows: Edgemont and Buffalo have oil, Sioux Falls and Aberdeen don't; Spearfish and Black Hawk are on the red rock, Sioux Falls isn't
    for z, there, yes in (("57735", {x["zcta"] for x in og["rows"]}, True), ("57720", {x["zcta"] for x in og["rows"]}, True), ("57104", {x["zcta"] for x in og["rows"]}, False), ("57401", {x["zcta"] for x in og["rows"]}, False),
                          ("57783", have, True), ("57104", have, False), ("57718", have, True)):
        if z in zs and (z in there) != yes:
            bad.append(f"{z} {'is missing from' if yes else 'should not be in'} {'the gypsum line' if there is have else 'the oil wells'}")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": lambda dest: m.to_app(SD, dest)}[sys.argv[1]](*sys.argv[2:])
