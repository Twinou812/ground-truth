"""Kentucky's own records. Run after the shared build has made site-data/KY/site/.

  .venv/bin/python -I pipeline-ky/ky.py fetch    # downloads into data/raw/KY-local/<date>/
  .venv/bin/python -I pipeline-ky/ky.py build    # writes site-data/KY/local/ (or into the folder in GT_OUT)
  .venv/bin/python -I pipeline-ky/ky.py check    # counts everything again another way
  .venv/bin/python -I pipeline-ky/ky.py app release/public/data    # puts the shared files and these into the app

What it makes:
- oil-gas.json, oil-gas-points.json: oil and gas wells on record with no plugging date or plugging paper. That isn't the same as "not plugged".
- local-facts.json, one number for a ZIP code area: how much of it has old coal mines mapped, coal permits (surface, and underground), orphan wells, the state's
  cleanup sites (active, and managed), stream sections in trouble (all, and for germs), how much of it has groundwater that is easy to pollute, home wells on record.
- local-sites.json: dams the state rates Poor or Unsatisfactory where a break could kill someone.

It needs ky_tools.py and akaz_tools.py beside it, and geopandas, which is in the server's .venv. Nothing from another state's folder.

Privacy: the wells layers hold farm and owner names, the dam layer owners' names, e-mail and streets, and some dams, cleanup sites and wells are named after
people. Every field asked for is named here, none of those is, and no dam or site name is asked for or shown. Never ask these servers for outFields=*.
The Kentucky Geological Survey's own map server refuses robots. Nothing here asks it anything: its well list is read from the state cabinet's open copy.
"""
import collections, datetime as dt, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ky_tools as m  # noqa: E402

KY = m.State("KY", 3088)      # Kentucky Single Zone, meters. 3089 is the same map in feet: never use it here
EPP = "https://eppcgis.ky.gov/arcgis/rest/services"
WAT = "https://watermaps.ky.gov/arcgis/rest/services"
MINED = EPP + "/Mine_Mapping/Ky_Mined_Out_Areas_WGS84WM/MapServer/1"
PERMITS = EPP + "/SMIS/Ky_SMIS_WGS84WM/MapServer/0"
WELLS = EPP + "/Mine_Mapping/Ky_Oil_Gas_Wells_StorageFields_WGS84WM/MapServer/0"
DAMS = EPP + "/Dams/Ky_Dow_Regulated_Dams_WSG84WM/MapServer/0"
SITES = WAT + "/WebMapServices/Superfund_Sites/MapServer/0"
HOMES = WAT + "/WebMapServices/Ky_DOW_WaterWell_GCS/MapServer/0"
STREAMS = WAT + "/IR_AQL_Services/EPA_FINAL_STREAMS/MapServer/0"
EASY = "https://kygisserver.ky.gov/arcgis/rest/services/WGS84WM_Services/Ky_Groundwater_Sensitivity_Regions_WGS84WM/MapServer/0"
ORPHANS = "https://services.arcgis.com/v01gqwM5QqNysAAi/ArcGIS/rest/services/US_Documented_Unplugged_Orphaned_Oil_and_Gas_Well_Dataset/FeatureServer/0"
# pages for people
P_MINED = "https://eec.ky.gov/Natural-Resources/Mining/Abandoned-Mine-Lands/Pages/Regional_Offices.aspx"
P_PERMITS = "https://eec.ky.gov/Natural-Resources/Mining/Reclamation-Enforcement/Pages/Regional-Branch-Offices.aspx"
P_WELLS = "https://kygs.uky.edu/data/ogwells_info"
P_ORPHANS = "https://doi.org/10.5066/P13FHBYG"
P_DAMS = "https://eec.ky.gov/Environmental-Protection/Water/FloodDrought/Pages/DamSafety.aspx"
P_SITES = WAT + "/WebMapServices/Superfund_Sites/MapServer"
P_STREAMS = "https://eec.ky.gov/Environmental-Protection/Water/Monitor/Pages/IntegratedReportDownload.aspx"
P_EASY = "https://www.uky.edu/KGS/gis/sensitivity.htm"
P_HOMES = "https://eec.ky.gov/Environmental-Protection/Water/GW/Pages/GWOwnerAssist.aspx"
# The only phone numbers these files may hold, each an office's own line on the state's page. The last two: eec.ky.gov/Pages/Phone-Directory.aspx, read December 26, 2026
OLD_MINE_LINE, SPILL_LINE, MINE_OFFICE, WASTE_OFFICE, OIL_OFFICE = "877-495-9552", "800-928-2380", "502-782-6591", "502-564-6716", "502-573-0147"

FEW = 5
# How many rows each had in the last months of 2026. A download far from it stops the run.
SEEN = {"mined.json": 71920, "permits.json": 1604, "wells.json": 51840, "dams.json": 991, "sites.json": 615, "homes.json": 31468, "streams.json": 2145, "dams shown": 108, "easy.json": 329, "orphans.json": 15638}
IN_TROUBLE = {"4A", "4C", "5"}      # the state's own classes for a stream section that falls short for at least one use


def sized(name, rows):
    n = SEEN[name]
    if not 0.8 * n <= len(rows) <= 1.25 * n:
        sys.exit(f"{name}: {len(rows):,} rows now, {n:,} late in 2026. Look before going on")
    return rows


def lines(url, fields, where, page=1000):
    """Like ky_tools.shapes(), for a layer of lines whose number can come twice: the stream list sends 36 sections as two rows each, the same in every way. One
    section is one row here. If two rows of a section ever differ, both lines are kept and their words are put together."""
    import shapely
    oid, names = m.about(url)
    if gone := [f for f in fields if f.lower() not in names]:
        sys.exit(f"{url}: no field called {gone}")
    want, rows = m.ask(url, where=where, returnCountOnly="true")["count"], []
    while len(rows) < want:
        got = m.ask(url, where=where, outFields=",".join([oid, *fields]), orderByFields=oid, resultOffset=len(rows), resultRecordCount=page,
                    returnGeometry="true", outSR=4326, geometryPrecision=5, maxAllowableOffset=0.0002)["features"]
        if not got:
            break
        rows += got
    ids = [r["attributes"][oid] for r in rows]
    kinds = m.different(url, oid, where)
    if len(rows) != want or len(set(ids)) != kinds:
        sys.exit(f"{url}: the server counts {want} rows with {kinds} different numbers, sent {len(rows)} with {len(set(ids))}")
    one = {}
    for r in rows:
        paths = [[q[:2] for q in p] for p in (r.get("geometry") or {}).get("paths", []) if len(p) > 1]
        words, lines_ = one.setdefault(r["attributes"][oid], ({f: [] for f in fields}, []))
        for f in fields:
            if r["attributes"][f] not in words[f]:
                words[f].append(r["attributes"][f])
        lines_ += [p for p in paths if p not in lines_]
    odd = sum(any(len(v) > 1 for v in w.values()) for w, _ in one.values())
    print(f"  {url.split('/services/')[-1]}: {want:,} rows, {len(one):,} different sections, {odd} whose rows don't agree")
    return [({f: v[0] if len(v) == 1 else "; ".join(str(x) for x in v if x) for f, v in w.items()}, shapely.MultiLineString(ls) if ls else None) for w, ls in one.values()]


def no_numbers(rows, field):
    """The state's number for each thing, changed to 1, 2, 3 in the order they came. A home well's number leads to its owner's name in the state's own search."""
    seen = {}
    for r in rows:
        r["thing"] = seen.setdefault(r.pop(field), len(seen) + 1)
    return rows


def fetch():
    J = m.as_wkt
    m.fetch(KY, {
        "permits.json": lambda: J(sized("permits.json", m.rows_of(PERMITS, ["PermitNo", "FeatCLS", "Type_Flag", "ACT_INAC"], page=500, coarse=0.0002))),
        "wells.json": lambda: sized("wells.json", m.rows_of(WELLS, ["KGS_Recno", "PlotSymbol", "Plug_Afdvt"], "PlotSymbol IN ('OIL','GAS','O&G') AND Plug_Date IS NULL", page=2000, geometry=5)),
        "orphans.json": lambda: sized("orphans.json", m.rows_of(ORPHANS, ["primary_identifier", "type"], "state='Kentucky'", page=2000, geometry=5)),
        "dams.json": lambda: sized("dams.json", m.rows_of(DAMS, ["MASTER_AI_ID", "SUBJECT_ITEM_ID", "HAZARD_CLASS_DESC", "DAM_STATUS_DESC", "NID_CONDITION", "NID_CONDITION_DATE"], page=1000, geometry=5)),
        "sites.json": lambda: sized("sites.json", m.rows_by(SITES, ["MASTER_AI_ID", "SUBJECT_ITEM_ID"], ["SITE_STATUS_DESC"], "SITE_STATUS_DESC IN ('Active','Managed')", page=1000, geometry=5)),
        "site-words.json": lambda: words(SITES, "SITE_STATUS_DESC"),
        "homes.json": lambda: sized("homes.json", no_numbers(m.rows_by(HOMES, ["AKGWA", "MASTER_AI_ID", "SUBJECT_ITEM_ID"], ["STATUS"], "SPECIFICUSE = 'Domestic - single household'", page=2000, geometry=3), "AKGWA")),      # a home's place: kept to about 100 meters
        "streams.json": lambda: J(sized("streams.json", lines(STREAMS, ["AU_CAT", "IR_CYCLE", "PCR_CAUSE", "SCR_CAUSE"], "AU_CAT IN ('4A','4C','5')"))),
        "stream-words.json": lambda: words(STREAMS, "AU_CAT"),
        "easy.json": lambda: J(sized("easy.json", m.rows_of(EASY, ["SENSITIVIT"], page=200, coarse=0.0003))),
        "mined.json": lambda: J(sized("mined.json", m.rows_of(MINED, ["STATUS", "MINE_TYPE"], page=1000, coarse=0.0003))),
    })


def words(url, field):
    """Every word a layer uses in one field, so a new one is seen."""
    return sorted(str(r["attributes"][field]) for r in m.ask(url, where="1=1", outFields=field, returnDistinctValues="true", returnGeometry="false")["features"])


def known(what, have, want):
    if odd := set(have) - want:
        sys.exit(f"{what}: a word nobody has read the meaning of: {sorted(odd)}")


def each(name, rows, *number):
    """One row for each thing. Two rows are the same thing only when the state's number and the place are both the same: a dam comes once for each of its owners.
    The number alone won't do. SUBJECT_ITEM_ID only counts the items at one facility, so 1,000 dams have 15 different ones between them."""
    one = {}
    for i, r in enumerate(rows):
        n = tuple(r[k] for k in number)
        one.setdefault((f"row {i}" if any(x in (None, "") for x in n) else n, r["lat"], r["lon"]), r)
    apart = len(one) - len({k[0] for k in one})
    print(f"{name}: {len(rows):,} rows, {len(one):,} different ones" + (f", {apart} of them share a number with one at another place" if apart else ""))
    return list(one.values())


def counted(name, pts):
    """{zip: how many of these points}. pts: [(lat, lon)]"""
    ok = m.usable(KY)
    use = [(i, float(a), float(b)) for i, (a, b) in enumerate(pts) if ok(a, b)]
    z = {c: len(v) for c, v in m.by_zip(KY, use).items()}
    print(f"{name}: {len(pts):,}, {len(pts) - len(use)} with no usable place, {len(use) - sum(z.values())} in no ZIP code area, most in {sorted(z.items(), key=lambda x: -x[1])[:5]}")
    return z


def percent(name, rows):
    """{zip: whole percent of its area}, {zip: 1} for under 1 percent but at least about 2 acres in a thousand."""
    s = m.share(KY, m.frame(KY, rows))
    big, bit = {c: min(100, round(v * 100)) for c, v in s.items() if v >= 0.0095}, {c: 1 for c, v in s.items() if 0.001 <= v < 0.0095}
    print(f"{name}: {len(big)} ZIP code areas with 1 percent or more, {len(bit)} with less, most in {sorted(big.items(), key=lambda x: -x[1])[:6]}")
    return big, bit


# ---------- coal
def mined():
    rows = KY.raw_json("mined.json")
    print("old mine shapes by the state's own letters:", dict(collections.Counter(str(r["MINE_TYPE"]).strip() for r in rows)))
    known("old mines", {str(r["STATUS"] or "").strip() for r in rows}, {"Inactive", ""})
    big, bit = percent("old coal mines", rows)
    note = (f"The state drew this from old mine maps. Many old mines never had a map, so a blank spot isn't a sign that there's no mine. It can't tell you what is under one house. If the ground sinks or cracks, a mine opening shows up, or orange water comes out, stay back. If life or a home is in danger, call 911, then the state's old mine emergency line at 1-{OLD_MINE_LINE}. Ask your insurance agent about mine subsidence coverage.",
            f"El estado lo dibujó con mapas viejos de minas. Muchas minas viejas nunca tuvieron mapa, así que un lugar en blanco no quiere decir que no haya mina. No le puede decir qué hay debajo de una casa. Si la tierra se hunde o se agrieta, aparece una entrada de mina o sale agua anaranjada, no se acerque. Si hay peligro para una vida o una casa, llame al 911 y luego a la línea de emergencias de minas viejas del estado, 1-{OLD_MINE_LINE}. Pregunte a su agente de seguros por la cobertura de hundimiento por minas (mine subsidence).")
    who = ("Worked out by Ground Truth from the Kentucky Energy and Environment Cabinet's map of mined-out areas.", "Calculado por Ground Truth con el mapa de zonas minadas del Gabinete de Energía y Medio Ambiente de Kentucky.")
    say = lambda key, z, en, es: m.fact(key, "nearby", P_MINED, z, (en, note[0], who[0]), (es, note[1], who[1]))
    return [say("mined_out", big, "The state has old coal mines mapped in about {n} percent of this ZIP code area.", "El estado tiene en su mapa minas de carbón viejas en cerca del {n} por ciento de la zona de este código postal."),
            say("mined_out_bit", bit, "The state has old coal mines mapped in a small part of this ZIP code area, under 1 percent.", "El estado tiene en su mapa minas de carbón viejas en una parte pequeña de la zona de este código postal, menos del 1 por ciento.")]


def permits():
    """Different permits that cover at least 10 acres of a ZIP code area, or half of the permit's own land when it is small."""
    import geopandas as gpd
    rows = KY.raw_json("permits.json")
    print("coal permits, the state's own words:", dict(collections.Counter((r["FeatCLS"], r["Type_Flag"], r["ACT_INAC"]) for r in rows)))
    known("coal permits, kind", {str(r["FeatCLS"]).strip() for r in rows}, {"SF", "UG"})
    known("coal permits, active or not", {str(r["ACT_INAC"]).strip() for r in rows}, {"Active", "Inactive", "None", ""})
    known("coal permits, flag", {str(r["Type_Flag"]).strip() for r in rows}, {"ACT", "INACT", "RECNF", "TRNS", "None", ""})
    g, z = m.frame(KY, rows, ("PermitNo", "FeatCLS")), m.zones(KY)
    out = {}
    for kind in ("SF", "UG"):
        p = g[g.FeatCLS.str.strip() == kind].dissolve("PermitNo").reset_index()
        p["whole"] = p.geometry.area
        j = gpd.overlay(p[["PermitNo", "whole", "geometry"]], z[["zcta", "geometry"]], keep_geom_type=True)
        j["part"] = j.geometry.area
        j = j.groupby(["PermitNo", "zcta"]).agg(part=("part", "sum"), whole=("whole", "first")).reset_index()
        j = j[(j.part >= 40469) | (j.part >= 0.5 * j.whole)]
        out[kind] = {str(k): int(v) for k, v in j.groupby("zcta").size().items()}
        print(f"coal permits {kind}: {p.shape[0]} different numbers, in {len(out[kind])} ZIP code areas, most in {sorted(out[kind].items(), key=lambda x: -x[1])[:5]}")
    who = ("Worked out by Ground Truth from the Kentucky Energy and Environment Cabinet's map of coal permits.", "Calculado por Ground Truth con el mapa de permisos de carbón del Gabinete de Energía y Medio Ambiente de Kentucky.")
    return [m.fact("coal_surface", "nearby", P_PERMITS, out["SF"],
                ({"one": "1 open surface coal mine permit covers land in this ZIP code area.", "many": "{n} open surface coal mine permits cover land in this ZIP code area."},
                 f"Open means the state hasn't released the permit. The mine may not be digging now. If your home is within half a mile of the permit's edge, you can ask in writing for a survey of your home before blasting starts. That survey isn't a water test. Test your well now, so you can show what changed. For your county's mine office, ask at {MINE_OFFICE}.", who[0]),
                ({"one": "1 permiso abierto de mina de carbón de superficie cubre tierra en la zona de este código postal.", "many": "{n} permisos abiertos de minas de carbón de superficie cubren tierra en la zona de este código postal."},
                 f"Abierto quiere decir que el estado no ha dado por terminado el permiso. Puede que la mina no esté trabajando ahora. Si su casa está a media milla o menos del borde del permiso, puede pedir por escrito una revisión de su casa antes de que empiecen las explosiones. Esa revisión no es un análisis del agua. Mande analizar su pozo ahora, para poder mostrar qué cambió. Para saber cuál es la oficina de minas de su condado, llame al {MINE_OFFICE}.", who[1])),
            m.fact("coal_underground", "nearby", P_PERMITS, out["UG"],
                ({"one": "1 open underground coal mine permit covers land in this ZIP code area.", "many": "{n} open underground coal mine permits cover land in this ZIP code area."},
                 "Underground mining can drain or change a well. The law says a mine that harms an owner's water supply must replace it. A test from before the mining is your best proof.", who[0]),
                ({"one": "1 permiso abierto de mina de carbón subterránea cubre tierra en la zona de este código postal.", "many": "{n} permisos abiertos de minas de carbón subterráneas cubren tierra en la zona de este código postal."},
                 "La minería subterránea puede secar o cambiar un pozo. La ley dice que una mina que daña el agua de un dueño debe reemplazarla. Un análisis de antes de la minería es su mejor prueba.", who[1]))]


# ---------- old wells
def spots(rows):
    """Different places. One well can have several drilling records at one spot, so records within about 10 meters count once."""
    ok = m.usable(KY)
    return sorted({(round(float(r["lat"]), 4), round(float(r["lon"]), 4)) for r in rows if ok(r["lat"], r["lon"])})


def wells():
    rows = KY.raw_json("wells.json")
    paper = collections.Counter(str(r["Plug_Afdvt"] or "").strip() for r in rows)
    print("oil and gas records with no plugging date:", dict(collections.Counter(r["PlotSymbol"] for r in rows)), "plugging paper:", dict(paper))
    known("oil and gas wells, plugging paper", paper, {"PA", ""})
    use = spots([r for r in rows if str(r["Plug_Afdvt"] or "").strip() != "PA"])
    n = counted("oil and gas wells with no plugging on record", use)
    lost = len(use) - sum(n.values())
    src = [{"name": "Kentucky Geological Survey oil and gas well records, from the Kentucky Energy and Environment Cabinet's open copy", "url": WELLS, "pulled": KY.day().name}]
    note = ("Spots where the state survey has an oil, gas or combined well on record and no plugging date or plugging paper. Some produce, some are idle, and some were plugged with nobody sending in the paper. Dry holes, test holes, injection wells and permits "
            f"never drilled are left out. Records within about 30 feet of each other count once. {lost:,} are in no ZIP code area.")
    extra = {"oil-gas.json": {"rows": [{"zcta": z, "wells": c} for z, c in sorted(n.items())]}, "oil-gas-points.json": {"lat": [round(a * 1e4) for a, _ in use], "lon": [round(b * 1e4) for _, b in use]}}
    return [], extra, src, note


def orphans():
    z = counted("orphan wells", [(r["lat"], r["lon"]) for r in each("orphan wells", KY.raw_json("orphans.json"), "primary_identifier")])
    return [m.fact("orphan_wells", "nearby", P_ORPHANS, z,
        ({"one": "About 1 orphan well is on record in this ZIP code area: an old oil or gas well with nobody left to plug it.", "many": "About {n} orphan wells are on record in this ZIP code area: old oil and gas wells with nobody left to plug them."},
         f"Their places come from old paper maps and can be off, so this can't say if one is on your land. Very old wells may be on no list. If you find one, stay back and keep flames away. If it leaks or smells, call 911. To report one, call the state's oil and gas office at {OIL_OFFICE}. For oil or brine in a creek, call 1-{SPILL_LINE}.", "Worked out by Ground Truth from the U.S. Geological Survey's list of documented orphan wells, 2026."),
        ({"one": "Hay registro de cerca de 1 pozo huérfano en la zona de este código postal: un pozo viejo de petróleo o gas que ya no tiene quien lo selle.", "many": "Hay registro de cerca de {n} pozos huérfanos en la zona de este código postal: pozos viejos de petróleo y gas que ya no tienen quien los selle."},
         f"Su ubicación viene de mapas viejos en papel y puede estar mal, así que esto no puede decir si hay uno en su terreno. Puede que los pozos muy viejos no estén en ninguna lista. Si encuentra uno, no se acerque y no prenda fuego cerca. Si tiene fugas o huele, llame al 911. Para reportar uno, llame a la oficina de petróleo y gas del estado al {OIL_OFFICE}. Si hay petróleo o salmuera en un arroyo, llame al 1-{SPILL_LINE}.", "Calculado por Ground Truth con la lista de pozos huérfanos documentados del Servicio Geológico de EE. UU. (USGS), 2026."))]


# ---------- cleanup sites
def cleanup():
    known("cleanup sites", {w for w in KY.raw_json("site-words.json")}, {"Active", "Managed", "Closed", "None", ""})
    ok, rows = m.usable(KY), KY.raw_json("sites.json")
    def places(w):
        """{zip: the facilities with an entry there}. One facility can have many entries: six at one plant, or fifteen along a pipeline across the state."""
        use = [(i, float(r["lat"]), float(r["lon"])) for i, r in enumerate(rows) if r["SITE_STATUS_DESC"] == w and ok(r["lat"], r["lon"])]
        z = m.by_zip(KY, use)
        print(f"cleanup sites, {w}: {sum(r['SITE_STATUS_DESC'] == w for r in rows)} entries, {len(use)} with a usable place, {len(use) - sum(map(len, z.values()))} in no ZIP code area")
        return {c: {rows[int(i)]["MASTER_AI_ID"] for i in v} for c, v in z.items()}
    active, managed = places("Active"), places("Managed")
    managed = {c: v - active.get(c, set()) for c, v in managed.items()}      # "more sites": one that also has an active entry there is already counted
    active, managed = ({c: len(v) for c, v in z.items() if v} for z in (active, managed))
    for w, z in (("Active", active), ("Managed", managed)):
        print(f"cleanup sites, {w}: {sum(z.values())} in {len(z)} ZIP code areas when a place counts once in each, most in {sorted(z.items(), key=lambda x: -x[1])[:5]}")
    who = ("Worked out by Ground Truth from the Kentucky Division of Waste Management's cleanup list.", "Calculado por Ground Truth con la lista de limpieza de la División de Manejo de Desechos de Kentucky.")
    return [m.fact("cleanup_active", "nearby", P_SITES, active,
                ({"one": "The state's own cleanup list has 1 active site in this ZIP code area.", "many": "The state's own cleanup list has {n} active sites in this ZIP code area."},
                 f"Active means the state still has work or questions there. The list doesn't say how bad a site is or what is in it. A place with several entries counts once here. It's separate from EPA's Superfund list, and a place can be on both. To ask about one, call the state's waste office at {WASTE_OFFICE}.", who[0]),
                ({"one": "La lista de limpieza del propio estado tiene 1 sitio activo en la zona de este código postal.", "many": "La lista de limpieza del propio estado tiene {n} sitios activos en la zona de este código postal."},
                 f"Activo quiere decir que el estado todavía tiene trabajo o preguntas ahí. La lista no dice qué tan grave es un sitio ni qué hay en él. Aquí, un lugar con varias entradas cuenta una sola vez. Es distinta de la lista Superfund de la EPA, y un lugar puede estar en las dos. Para preguntar por uno, llame a la oficina de desechos del estado al {WASTE_OFFICE}.", who[1])),
            m.fact("cleanup_managed", "nearby", P_SITES, {c: n for c, n in managed.items() if c in active},
                ({"one": "At 1 more site in this ZIP code area, some pollution was left in place, and the state says it is being managed.", "many": "At {n} more sites in this ZIP code area, some pollution was left in place, and the state says it is being managed."},
                 "That can mean a cap, a fence, or a rule against digging or using the groundwater. Before you buy, dig or drill nearby, ask what the rule is.", who[0]),
                ({"one": "En 1 sitio más de la zona de este código postal quedó algo de contaminación, y el estado dice que la está manejando.", "many": "En {n} sitios más de la zona de este código postal quedó algo de contaminación, y el estado dice que la está manejando."},
                 "Eso puede querer decir una capa que la cubre, una cerca, o una regla que prohíbe excavar o usar el agua subterránea. Antes de comprar, excavar o perforar cerca, pregunte cuál es la regla.", who[1])),
            # the same, where no active site's line stands before it
            m.fact("cleanup_managed_only", "nearby", P_SITES, {c: n for c, n in managed.items() if c not in active},
                ({"one": "The state's own cleanup list has 1 site in this ZIP code area where some pollution was left in place, and the state says it is being managed.", "many": "The state's own cleanup list has {n} sites in this ZIP code area where some pollution was left in place, and the state says it is being managed."},
                 f"That can mean a cap, a fence, or a rule against digging or using the groundwater. Before you buy, dig or drill nearby, ask what the rule is. It's separate from EPA's Superfund list, and a place can be on both. To ask about one, call the state's waste office at {WASTE_OFFICE}.", who[0]),
                ({"one": "La lista de limpieza del propio estado tiene 1 sitio en la zona de este código postal donde quedó algo de contaminación, y el estado dice que la está manejando.", "many": "La lista de limpieza del propio estado tiene {n} sitios en la zona de este código postal donde quedó algo de contaminación, y el estado dice que la está manejando."},
                 f"Eso puede querer decir una capa que la cubre, una cerca, o una regla que prohíbe excavar o usar el agua subterránea. Antes de comprar, excavar o perforar cerca, pregunte cuál es la regla. Es distinta de la lista Superfund de la EPA, y un lugar puede estar en las dos. Para preguntar por uno, llame a la oficina de desechos del estado al {WASTE_OFFICE}.", who[1]))]


# ---------- water
def streams():
    import geopandas as gpd
    known("streams, class", KY.raw_json("stream-words.json"), {"1", "2", "2B", "2C", "3", "4A", "4B", "4C", "5", "5R", "None", ""})
    rows = KY.raw_json("streams.json")
    years = collections.Counter(str(r["IR_CYCLE"]) for r in rows)
    print("streams: list year", dict(years), "class", dict(collections.Counter(r["AU_CAT"] for r in rows)))
    if set(years) != {"2026"}:
        sys.exit(f"streams: the list isn't 2026's any more ({dict(years)}). The words below say 2026: read the state's page and change them")
    causes = collections.Counter(c.strip() for r in rows for k in ("PCR_CAUSE", "SCR_CAUSE") for c in str(r[k] or "").split(";") if c.strip())
    print("streams: causes for swimming and wading:", dict(causes.most_common(20)))
    germ = lambda r: bool(re.search(r"(coli|Coliform|Pathogens)[^;]*-(4A|4C|5)", " ".join(str(r[k] or "") for k in ("PCR_CAUSE", "SCR_CAUSE"))))
    def touch(rs):      # stream sections with at least 200 meters in the ZIP code area
        g, z = m.frame(KY, rs, kind="LineString"), m.zones(KY)
        j = gpd.overlay(g[["id", "geometry"]], z[["zcta", "geometry"]], keep_geom_type=True)
        j["part"] = j.geometry.length
        j = j.groupby(["id", "zcta"]).part.sum().reset_index()
        return {str(k): int(v) for k, v in j[j.part >= 200].groupby("zcta").size().items()}
    both, bad = touch(rows), touch([r for r in rows if germ(r)])
    print(f"streams: {len(rows)} sections in {len(both)} ZIP code areas, {sum(map(germ, rows))} for germs in {len(bad)}")
    who = ("Worked out by Ground Truth from the Kentucky Division of Water's 2026 stream data. The state took comments on that list from May 6 to July 5, 2026, and it may still change.", "Calculado por Ground Truth con los datos de arroyos de 2026 de la División de Agua de Kentucky. El estado recibió comentarios sobre esa lista del 6 de mayo al 5 de julio de 2026, y todavía puede cambiar.")
    return [m.fact("streams_impaired", "nearby", P_STREAMS, both,
                ({"one": "1 stream or river section in this ZIP code area is on the state's list of waters in trouble.", "many": "{n} stream and river sections in this ZIP code area are on the state's list of waters in trouble."},
                 "It falls short for at least one use, like fish life, swimming or eating the fish. This isn't about your tap. A stream that isn't on the list may never have been checked.", who[0]),
                ({"one": "1 tramo de arroyo o río en la zona de este código postal está en la lista del estado de aguas con problemas.", "many": "{n} tramos de arroyos y ríos en la zona de este código postal están en la lista del estado de aguas con problemas."},
                 "Quiere decir que no cumple para al menos un uso, como la vida de los peces, nadar o comer el pescado. No se trata del agua de su llave. Puede que un arroyo que no está en la lista nunca se haya revisado.", who[1])),
            m.fact("streams_germs", "nearby", P_STREAMS, bad,
                ({"one": "The state lists 1 stream or river section in this ZIP code area for germs from sewage or animals.", "many": "The state lists {n} stream and river sections in this ZIP code area for germs from sewage or animals."},
                 "Keep creek water out of your mouth and out of cuts, above all after rain. Wash your hands after you touch it.", who[0]),
                ({"one": "El estado tiene en su lista 1 tramo de arroyo o río de la zona de este código postal por gérmenes de aguas negras o de animales.", "many": "El estado tiene en su lista {n} tramos de arroyos y ríos de la zona de este código postal por gérmenes de aguas negras o de animales."},
                 "No deje que el agua del arroyo le entre a la boca ni a heridas, sobre todo después de la lluvia. Lávese las manos después de tocarla.", who[1]))]


def easy():
    rows = KY.raw_json("easy.json")
    known("groundwater map", {str(r["SENSITIVIT"]).strip() for r in rows}, {"1", "2", "2.5", "3", "4", "5"})
    big, _ = percent("groundwater that is easy to pollute", [r for r in rows if str(r["SENSITIVIT"]).strip() in ("4", "5")])
    return [m.fact("groundwater_fast", "well", P_EASY, big,
        ("In about {n} percent of this ZIP code area, state scientists rate the groundwater as very easy to pollute.",
         "Across Kentucky, much of the land with this rating is cave and sinkhole country, where rain can carry germs and chemicals to a well or spring fast. Beside the Ohio River it's mostly sand and gravel. If you're on a well or spring, test it for germs every year, and again after heavy rain or a flood. Clear water isn't proof. The map is from 1994 and isn't made for one address.", "Worked out by Ground Truth from the Kentucky Division of Water's Groundwater Sensitivity Regions map, 1994."),
        ("En cerca del {n} por ciento de la zona de este código postal, los científicos del estado califican el agua subterránea como muy fácil de contaminar.",
         "En Kentucky, gran parte de la tierra con esta calificación es de cuevas y sumideros (hundimientos del terreno), donde la lluvia puede llevar gérmenes y químicos a un pozo o manantial muy rápido. Junto al río Ohio es sobre todo arena y grava. Si usa un pozo o un manantial, mande analizar el agua para ver si tiene gérmenes cada año, y otra vez después de una lluvia fuerte o una inundación. Que el agua se vea clara no es prueba. El mapa es de 1994 y no está hecho para una sola dirección.", "Calculado por Ground Truth con el mapa de sensibilidad del agua subterránea (Groundwater Sensitivity Regions) de la División de Agua de Kentucky, 1994."))]


def in_use(r):
    return str(r["STATUS"] or "").strip().lower() not in ("plugged", "lost / destroyed")


def homes():
    rows = KY.raw_json("homes.json")
    st = collections.Counter(str(r["STATUS"] or "").strip().lower() for r in rows)
    print("home wells, the state's own words:", dict(st))
    known("home wells", st, {"active", "plugged", "lost / destroyed", "inactive", "unsuitable for intended use", ""})
    z = counted("home wells on record", [(r["lat"], r["lon"]) for r in each("home wells", [r for r in rows if in_use(r)], "thing")])
    shown = {c: n for c, n in z.items() if n >= FEW}
    print(f"  shown for {len(shown)} ZIP code areas; {len(z) - len(shown)} have fewer than {FEW} and are left out")
    return [m.fact("home_wells", "well", P_HOMES, shown,
        ("The state has a record of {n} wells drilled for one home in this ZIP code area.", "Many older wells were never recorded, so there are likely more. No one checks this water but the owner. The state says to test every year.", "Worked out by Ground Truth from the Kentucky Division of Water's well records."),
        ("El estado tiene registro de {n} pozos perforados para una sola casa en la zona de este código postal.", "Muchos pozos viejos nunca se registraron, así que es probable que haya más. Nadie revisa esa agua más que el dueño. El estado dice que hay que analizarla cada año.", "Calculado por Ground Truth con los registros de pozos de la División de Agua de Kentucky."))]


# ---------- dams
def dams():
    rows = KY.raw_json("dams.json")
    w = lambda r, k: str(r[k] or "").strip().upper()
    hz, co = collections.Counter(w(r, "HAZARD_CLASS_DESC") for r in rows), collections.Counter((w(r, "HAZARD_CLASS_DESC"), w(r, "NID_CONDITION")) for r in rows)
    print("dams, the state's own words:", dict(hz), {k: v for k, v in co.items() if k[0] == "HIGH"})
    known("dams, hazard", hz, {"HIGH", "SIGNIFICANT", "MODERATE", "LOW", ""})
    known("dams, condition", {k[1] for k in co}, {"SATISFACTORY", "FAIR", "POOR", "UNSATISFACTORY", "NOT RATED", ""})
    known("dams, status", {w(r, "DAM_STATUS_DESC") for r in rows}, {"ACTIVE", ""})
    ok = m.usable(KY)
    bad = each("dams rated Poor or Unsatisfactory, high hazard", [r for r in rows if w(r, "HAZARD_CLASS_DESC") == "HIGH" and w(r, "NID_CONDITION") in ("POOR", "UNSATISFACTORY")], "MASTER_AI_ID", "SUBJECT_ITEM_ID")
    pts = sorted(({"lat": round(float(r["lat"]), 4), "lon": round(float(r["lon"]), 4)} for r in bad if ok(r["lat"], r["lon"])), key=lambda x: (x["lat"], x["lon"]))
    print(f"dams shown: {len(sized('dams shown', pts))}")
    return [{"key": "dams_poor", "section": "safe", "miles": 5, "url": P_DAMS,
        "en": {"title": "Dams the state rates Poor or Unsatisfactory, where a break could kill someone or badly damage homes, within {mi} miles:", "title_zip": "Dams the state rates Poor or Unsatisfactory, where a break could kill someone or badly damage homes, in this ZIP code area or within {mi} miles of its middle:", "item": "{miles} miles away",
               "note": "A bad rating means repairs or answers are needed. It doesn't mean the dam is about to break, and being close doesn't mean you're below it. We leave out names, because some dams carry a family's name. Ask your county emergency manager if your home is in a dam's flood path, and sign up for alerts. Coal slurry ponds and federal dams aren't on this list.",
               "source": "Kentucky Division of Water, list of regulated dams."},
        "es": {"title": "Presas que el estado califica como Poor (mala) o Unsatisfactory (no satisfactoria), donde una rotura podría matar a alguien o dañar mucho las casas, a {mi} millas o menos:", "title_zip": "Presas que el estado califica como Poor (mala) o Unsatisfactory (no satisfactoria), donde una rotura podría matar a alguien o dañar mucho las casas, en la zona de este código postal o a {mi} millas o menos de su centro:", "item": "a {miles} millas",
               "note": "Una mala calificación quiere decir que hacen falta arreglos o respuestas. No quiere decir que la presa esté a punto de romperse, y estar cerca no quiere decir que usted esté abajo de ella. No ponemos nombres, porque algunas presas llevan el apellido de una familia. Pregunte al encargado de emergencias de su condado si su casa está en el camino del agua, e inscríbase para los avisos. Los estanques de lodo de carbón y las presas federales no están en esta lista.",
               "source": "División de Agua de Kentucky, lista de presas reguladas."},
        "sites": pts}]


def build():
    day = KY.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    (wf, extra, wsrc, wnote), *rest, groups = m.parts(wells, mined, permits, orphans, cleanup, streams, easy, homes, dams)
    facts = [*wf, *(f for part in rest for f in part)]
    today = dt.date.today().isoformat()
    for name, body in extra.items():
        KY.save(name, {"meta": {"sources": wsrc, "built": today, "notes": wnote + (" Degrees x 10,000, sorted by latitude." if "points" in name else "")}, **body})
    facts = m.write(KY, facts, groups, [*wsrc, src("Kentucky Energy and Environment Cabinet, mined-out areas", MINED), src("Kentucky Energy and Environment Cabinet, coal permits", PERMITS), src("USGS documented orphaned oil and gas wells", P_ORPHANS),
        src("Kentucky Division of Waste Management, state cleanup sites", SITES), src("Kentucky Division of Water, 2026 stream data", STREAMS), src("Kentucky Division of Water, Groundwater Sensitivity Regions, 1994", EASY),
        src("Kentucky Division of Water, well records", HOMES), src("Kentucky Division of Water, regulated dams", DAMS)],
        f"From the state's map servers and the U.S. Geological Survey, read on {day}. Counts are of points inside each ZIP code area, or within half a mile of it. Percents are of its land and water. Home wells: under {FEW} are left out.")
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
    bad, f = m.plain_checks(KY, forbidden=("Org_Farm", "OWNER", "MASTER_AI_NAME", "COMPANY"))
    bad = [b for b in bad if b != "oil-gas-points.json: fields that must not be there: ['.lat[a bare int]', '.lon[a bare int]']"]      # that file is two lists of numbers, on purpose
    bad = m.only_our_phones(KY, bad, {OLD_MINE_LINE, SPILL_LINE, MINE_OFFICE, WASTE_OFFICE, OIL_OFFICE})
    r, zs, ok = m.rings(KY), {z["zcta"]: z for z in KY.load("zcta.json")["rows"]}, m.usable(KY)
    P = lambda rows: [(float(x["lat"]), float(x["lon"])) for x in rows if ok(x["lat"], x["lon"])]
    N = lambda pts: [(a, b, i) for i, (a, b) in enumerate(pts)]      # each point is its own thing
    def held(pts, c):
        return {who for a, b, who in pts if abs(a - zs[c]["lat"]) < 0.8 and abs(b - zs[c]["lon"]) < 1 and m.inside(r[c], a, b)}
    raw = {n: KY.raw_json(n + ".json") for n in ("wells", "orphans", "sites", "homes")}
    og, pt = json.loads((KY.out / "oil-gas.json").read_text()), json.loads((KY.out / "oil-gas-points.json").read_text())
    alive = {(round(a, 4), round(b, 4)) for a, b in P([x for x in raw["wells"] if (x["Plug_Afdvt"] or " ").strip() == ""])}
    F = lambda word: [(float(x["lat"]), float(x["lon"]), x["MASTER_AI_ID"]) for x in raw["sites"] if x["SITE_STATUS_DESC"] == word and ok(x["lat"], x["lon"])]
    own = [x for i, x in enumerate(raw["orphans"]) if not x["primary_identifier"]]
    numbered = {(x["primary_identifier"], x["lat"], x["lon"]): x for x in raw["orphans"] if x["primary_identifier"]}
    drilled = {(x["thing"], x["lat"], x["lon"]): x for x in raw["homes"] if "plug" not in str(x["STATUS"]).lower() and "lost" not in str(x["STATUS"]).lower()}
    # less: things already counted under another line, so not counted here
    for key, have, pts, less in (("oil-gas.json", {x["zcta"]: x["wells"] for x in og["rows"]}, N(sorted(alive)), []), ("orphan_wells", None, N(P([*own, *numbered.values()])), []),
                                 ("cleanup_active", None, F("Active"), []), ("cleanup_managed", None, F("Managed"), F("Active")), ("home_wells", None, N(P(drilled.values())), [])):
        have = have if have is not None else {**f[key]["zips"], **f.get(key + "_only", {"zips": {}})["zips"]}
        top = sorted(have, key=have.get)
        test = top[-6:] + top[:: max(1, len(top) // 12)]
        n = {c: len(held(pts, c) - held(less, c)) for c in test}
        # The build gives a point in no area to the closest one within half a mile. So the number must lie between the points well inside and the ones
        # inside or within half a mile. "Well": over 50 feet from the edge, because the build measures on a flat map and this doesn't.
        def bounds(c, pts):
            """The things surely in the area, and the ones that may be counted there."""
            box = [q for p in r[c] for q in p[0]]
            w, e, s, n_ = min(q[0] for q in box), max(q[0] for q in box), min(q[1] for q in box), max(q[1] for q in box)
            low, high = set(), set()
            for a, b, who in pts:
                if s - 0.0125 < a < n_ + 0.0125 and w - 0.0125 < b < e + 0.0125:      # 0.0125 degrees is over half a mile either way
                    d, within = rim(r[c], a, b), m.inside(r[c], a, b)
                    low |= {who} if within and d > 0.01 else set()
                    high |= {who} if within or d <= 0.51 else set()
            return low, high
        off = {}
        for c in test:
            if have[c] != n[c]:
                (sure, maybe), (sure_less, maybe_less) = bounds(c, pts), bounds(c, less)
                low, high = len(sure - maybe_less), len(maybe - sure_less)
                if not low <= have[c] <= high:
                    off[c] = (have[c], n[c], f"should be {low} to {high}")
        print(f"{key} counted again in {len(test)} ZIP code areas: { {c: (have[c], n[c]) for c in test[:6]} }")
        if off:
            bad.append(f"{key}: the file and the second count differ: {off}")
    if len(pt["lat"]) != len(alive) or pt["lat"] != sorted(pt["lat"]):
        bad.append(f"oil-gas-points.json: {len(pt['lat'])} points, {len(alive)} counted again, or not sorted")
    # shares, by a grid of points in each area instead of by cutting shapes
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
    for key, name, keep in (("mined_out", "mined.json", lambda x: True), ("groundwater_fast", "easy.json", lambda x: str(x["SENSITIVIT"]).strip() in ("4", "5"))):
        tree = shapely.STRtree([m.whole(s) for s in shapely.from_wkt([x["g"] for x in KY.raw_json(name) if x["g"] and keep(x)])])
        have = f[key]["zips"]
        top = sorted(have, key=have.get)
        test = top[-3:] + top[:: max(1, len(top) // 9)]
        n = {c: round(grid(c, tree), 1) for c in test}
        print(f"{key} measured again with a grid: { {c: (have[c], n[c]) for c in test} }")
        if off := {c: (have[c], n[c]) for c in test if abs(have[c] - n[c]) > 6}:
            bad.append(f"{key}: the file and the grid differ: {off}")
    # permits and streams: every number in the file is at least one, and the server still counts as many
    # dams: by hand from the download, and no fewer than the facilities the server itself counts
    worst = {(x["MASTER_AI_ID"], x["SUBJECT_ITEM_ID"], x["lat"], x["lon"]) for x in KY.raw_json("dams.json") if str(x["HAZARD_CLASS_DESC"]).upper() == "HIGH" and str(x["NID_CONDITION"]).upper() in ("POOR", "UNSATISFACTORY") and ok(x["lat"], x["lon"])}
    shown = sum(len(q["sites"]) for q in json.loads((KY.out / "local-sites.json").read_text())["groups"] if q["key"] == "dams_poor")
    server = m.different(DAMS, "MASTER_AI_ID", "HAZARD_CLASS_DESC='HIGH' AND NID_CONDITION IN ('Poor','Unsatisfactory')")
    print(f"dams: {shown} shown, {len(worst)} counted again, at {server} different facilities by the server's own count")
    if shown != len(worst) or shown < 0.95 * server:
        bad.append(f"dams: {shown} shown, {len(worst)} counted again, {server} facilities on the server")
    for key, url, where, name, number in (("coal permits", PERMITS, "1=1", "permits.json", None), ("streams", STREAMS, "AU_CAT IN ('4A','4C','5')", "streams.json", "CYC_AU_ID")):
        server, ours = m.different(url, number, where) if number else m.ask(url, where=where, returnCountOnly="true")["count"], len(KY.raw_json(name))
        print(f"{key}: {ours:,} saved, the server counts {server:,} now")
        if abs(server - ours) > max(20, 0.03 * ours):
            bad.append(f"{key}: the server and the download don't agree")
    if over := {c for c, v in f["streams_germs"]["zips"].items() if v > f["streams_impaired"]["zips"].get(c, 0)}:
        bad.append(f"more streams with germs than streams in trouble in {sorted(over)[:5]}")
    if both := set(f["mined_out"]["zips"]) & set(f.get("mined_out_bit", {"zips": {}})["zips"]):
        bad.append(f"two answers on old mines for {sorted(both)[:5]}")
    first, more, alone = (set(f.get(k, {"zips": {}})["zips"]) for k in ("cleanup_active", "cleanup_managed", "cleanup_managed_only"))
    if more - first or alone & first:
        bad.append(f"cleanup: 'more sites' with no line before it in {sorted(more - first)[:5]}, or two first lines in {sorted(alone & first)[:5]}")
    if any(not 1 <= v <= 100 for k in ("mined_out", "groundwater_fast") for v in f[k]["zips"].values()):
        bad.append("a share that isn't 1 to 100")
    if low := {z: n for z, n in f["home_wells"]["zips"].items() if n < FEW}:
        bad.append(f"home wells shown for fewer than {FEW}: {low}")
    for z, k, yes in (("41224", "mined_out", True), ("41501", "mined_out", True), ("42431", "mined_out", True), ("42101", "groundwater_fast", True), ("42127", "groundwater_fast", True),      # Inez, Pikeville, Madisonville; Bowling Green, Cave City
                      ("42001", "mined_out", False), ("40202", "mined_out", False), ("40507", "coal_surface", False), ("40202", "coal_surface", False), ("40202", "orphan_wells", False)):          # Paducah, Louisville, Lexington
        there = any(z in f[q]["zips"] for q in (k, k + "_bit") if q in f)
        if z in zs and there != yes:
            bad.append(f"{k} {'is missing' if yes else 'should not be'} in {z}")
    s = json.loads((KY.out / "local-sites.json").read_text())["groups"]
    if [g["key"] for g in s] != ["dams_poor"] or any("name" in x for g in s for x in g["sites"]):
        bad.append("local-sites.json: only dams, and none with a name")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "check": check, "app": lambda dest: m.to_app(KY, dest)}[sys.argv[1]](*sys.argv[2:])
