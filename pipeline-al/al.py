"""Alabama's own layers. Run after the shared build has made site-data/AL/site/.

  .venv/bin/python -B -I pipeline-al/al.py fetch    # downloads into data/raw/AL-local/<date>/
  .venv/bin/python -B -I pipeline-al/al.py build    # writes into local-out/AL (or the folder in GT_OUT); reads site-data/AL/site (or GT_SITE)
  .venv/bin/python -B -I pipeline-al/al.py check    # counts everything again another way, and asks the state's server

What it makes:
- oil-gas.json, oil-gas-points.json: wells the State Oil and Gas Board lists as Producing, Active, Temporarily Abandoned or Shut In.
- local-facts.json, a number for a ZIP code area: how many of those take gas out of coal seams, how many wells have a status the state's map doesn't explain, orphan wells (USGS).
- local-sites.json: dams rated high hazard in the National Inventory of Dams (the U.S. Department of Transportation's open copy). No names.

It uses the download, the outlines and the ZIP code finder of pipeline-local/local.py. No library beyond Python's own.
Privacy: these layers also hold well names (often a landowner's), operators, comments, and dam owners' and designers' names. Every field asked for is named here, and none of those is.
A status or a kind of well that isn't listed here stops the build.
"""
import collections, datetime as dt, json, math, os, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline-local"))
import local as L  # noqa: E402

WELLS = "https://gis.ogb.state.al.us/arcgis/rest/services/OGB/OGBOnlineMap/MapServer/0"
DAMS = "https://services.arcgis.com/xOi1kZaI0eWDREZv/ArcGIS/rest/services/NTAD_Dams/FeatureServer/0"
ORPHANS = "https://services.arcgis.com/v01gqwM5QqNysAAi/ArcGIS/rest/services/US_Documented_Unplugged_Orphaned_Oil_and_Gas_Well_Dataset/FeatureServer/0"
P_WELLS, P_ORPHANS, P_DAMS = "https://www.ogb.state.al.us/", "https://doi.org/10.5066/P13FHBYG", "https://nid.sec.usace.army.mil/"
# rows on December 28, 2026
L.LAYERS["AL"] = {
    "wells": dict(url=WELLS, fields="API,StatusDesc,TypeDesc", page=1000, seen=16242),
    "orphans": dict(url=ORPHANS, fields="*id", where="state='Alabama'", page=1000, seen=31),
    "dams": dict(url=DAMS, fields="*id", where="state='Alabama' AND publicHazardId='4'", page=1000, seen=228),
}
L.BOX["AL"] = (30.1, 35.1, -88.6, -84.8)
STATUS = {"Producing": "open", "Active": "open", "Temporarily Abandoned": "open", "Shut In": "open",
          "Plugged and Abandoned": None, "Dry and Abandoned": None, "Permitted Well": None, "Undesignated": None,
          # The map has no key to these, and none was found (December 28, 2026). They're told apart, not counted as open or as plugged:
          "Converted": "unclear", "Plugged Back": "unclear", "Released Jurisdiction": "unclear", "Regulatory Change": "unclear", "Abandoned": "unclear"}
COAL = "Coal Bed Methane"
TYPES = {COAL: 1, "Gas": 1, "Oil": 1, "Gas Condensate": 1, "Gas Injection": 1, "Gas Storage": 1, "Shale Gas": 1, "Water Disposal": 1, "Water Injection": 1, "Undesignated": 1,
         "Water Source": 0, "Water Well (Domestic)": 0}      # not oil or gas wells: left out


def hole(a, g, i):
    """One hole is one API number at one place. The last four digits only say which bore or which work on it."""
    n = "".join(c for c in str(a.get("API") or "") if c.isdigit())[:10]
    return (n if len(n) == 10 else f"row {i}", round(g[1], 3), round(g[0], 3))


def wells():
    rows = L.load("AL", "wells")
    word = lambda r, k: str(r["a"].get(k) or "").strip()
    tally, kinds = collections.Counter(word(r, "StatusDesc") for r in rows), collections.Counter(word(r, "TypeDesc") for r in rows)
    print("well statuses in the file:", dict(tally.most_common()))
    print("kinds of wells in the file:", dict(kinds.most_common()))
    if odd := (set(tally) - set(STATUS)) | (set(kinds) - set(TYPES)):
        sys.exit(f"words nobody has read the meaning of: {sorted(odd)}. Look them up before counting them or leaving them out.")
    by, noplace, repeats = {}, 0, 0
    for i, r in enumerate(rows):
        s, g = STATUS[word(r, "StatusDesc")], r["g"]
        if not s or not TYPES[word(r, "TypeDesc")]:
            continue
        if not g or not L.ok("AL", g[1], g[0]):
            noplace += 1
            continue
        k = hole(r["a"], g, i)
        repeats += k in by
        lat, lon, was, coal = by.get(k, (g[1], g[0], s, False))
        by[k] = (lat, lon, "open" if "open" in (was, s) else s, coal or (s == "open" and word(r, "TypeDesc") == COAL))
    print(f"no usable place: {noplace}; rows that repeat a hole: {repeats}")
    return by


def places(name):
    rows = L.load("AL", name)
    pts = sorted({(round(r["g"][1], 4), round(r["g"][0], 4)) for r in rows if r["g"] and L.ok("AL", r["g"][1], r["g"][0])})
    print(f"{name}: {len(rows)} rows, {len(pts)} different places")
    return rows, pts


def build(site, out):
    find, pulled, built = L.Finder(L.outlines(site)), L.raw_dir("AL").name, dt.date.today().isoformat()
    src = lambda n, u: {"name": n, "url": u, "pulled": pulled}
    out.mkdir(parents=True, exist_ok=True)

    def save(name, obj):
        (out / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
        print(f"  {name}: {(out / name).stat().st_size:,} bytes")
    by = wells()
    n = {k: collections.Counter() for k in ("open", "coal", "unclear")}
    lost = 0
    for lat, lon, kind, coal in by.values():
        z = find(lat, lon)
        if not z:
            lost += kind == "open"
            continue
        n[kind][z] += 1
        n["coal"][z] += kind == "open" and coal
    n = {k: {z: c for z, c in sorted(v.items()) if c} for k, v in n.items()}
    note = ("Oil, gas and related wells that the State Oil and Gas Board's map lists as producing, active, temporarily abandoned or shut in. Plugged wells, dry holes, permits and water wells are left out. "
            f"Wells marked converted, plugged back, released jurisdiction, regulatory change or abandoned are counted apart, because the map doesn't say what those words mean. {lost:,} wells are in no ZIP code area, so they only count around a spot on the map.")
    S = src("State Oil and Gas Board of Alabama, online well map", WELLS)
    meta = lambda s, notes: {"sources": s, "built": built, "notes": notes}
    save("oil-gas.json", {"meta": meta([S], note), "rows": [{"zcta": z, "wells": c} for z, c in n["open"].items()]})
    o = sorted((round(a * 1e4), round(b * 1e4)) for a, b, k, _ in by.values() if k == "open")
    save("oil-gas-points.json", {"meta": meta([S], note + " Degrees x 10,000, sorted by latitude."), "lat": [a for a, _ in o], "lon": [b for _, b in o]})
    old_rows, old = places("orphans")
    orphans = collections.Counter(z for z in (find(a, b) for a, b in old) if z)
    dam_rows, dams = places("dams")
    who = ("Worked out by Ground Truth from the State Oil and Gas Board of Alabama's well map.", "Calculado por Ground Truth con el mapa de pozos de la State Oil and Gas Board de Alabama.")
    facts = [
        L.fact("coalbed_wells", P_WELLS,
            ("1 well in this ZIP code area takes gas out of coal seams. It's part of the well count here.",
             "{n} wells in this ZIP code area take gas out of coal seams. They're part of the well count here.",
             "This gas is methane. It has no smell of its own, and it can burn. If water from a home well sputters, bubbles or looks milky, it may hold methane: keep flames and sparks away from the well, and ask a well driller. Hissing, or a gas alarm? Get everyone out, then call 911.",
             who[0]),
            ("1 pozo en la zona de este código postal saca gas de capas de carbón. Es parte del conteo de pozos de aquí.",
             "{n} pozos en la zona de este código postal sacan gas de capas de carbón. Son parte del conteo de pozos de aquí.",
             "Este gas es metano. No tiene olor propio y puede arder. Si el agua de un pozo de casa sale a chorros cortados, burbujea o se ve lechosa, puede tener metano: no acerque llamas ni chispas al pozo y pregunte a un perforador de pozos. ¿Oye un silbido o suena una alarma de gas? Saque a todos y luego llame al 911.",
             who[1]), n["coal"]),
        L.fact("wells_unclear", P_WELLS,
            ("1 well here has a status that the state's map doesn't explain, so we didn't count it.",
             "{n} wells here have a status that the state's map doesn't explain, so we didn't count them.",
             "The words are converted, plugged back, released jurisdiction, regulatory change and abandoned. We can't tell you if these wells are sealed. Stay off old well sites.",
             who[0]),
            ("1 pozo de aquí está marcado con una palabra que el mapa oficial no explica, así que no lo contamos.",
             "{n} pozos de aquí están marcados con una palabra que el mapa oficial no explica, así que no los contamos.",
             "Las palabras del mapa son converted, plugged back, released jurisdiction, regulatory change y abandoned. No podemos decirle si estos pozos están sellados. No se acerque a los sitios de pozos viejos.",
             who[1]), n["unclear"]),
        L.fact("orphan_wells", P_ORPHANS,
            ("1 orphan well is on record in this ZIP code area: an old oil or gas well with no known owner left to plug it.",
             "{n} orphan wells are on record in this ZIP code area: old oil and gas wells with no known owner left to plug them.",
             "Stay off old well sites and keep flames away. Very old wells may be on no list. If one leaks or smells, stay back and call 911.",
             "Worked out by Ground Truth from the U.S. Geological Survey's list of documented orphan wells."),
            ("Hay registro de 1 pozo huérfano en la zona de este código postal: un pozo viejo de petróleo o gas que ya no tiene un dueño conocido que lo selle.",
             "Hay registro de {n} pozos huérfanos en la zona de este código postal: pozos viejos de petróleo y gas que ya no tienen un dueño conocido que los selle.",
             "No se acerque a los sitios de pozos viejos y no prenda fuego cerca. Puede que los pozos muy viejos no estén en ninguna lista. Si uno tiene fugas o huele, aléjese y llame al 911.",
             "Calculado por Ground Truth con la lista del Servicio Geológico de EE. UU. de pozos huérfanos documentados."), dict(orphans)),
    ]
    facts = [f for f in facts if f["zips"]]
    group = {"key": "dams_high", "section": "safe", "miles": 3, "card": "flooding-and-mold", "url": P_DAMS,
        "en": {"title": "High hazard dams, where a break would probably cost lives, within {mi} miles:", "title_zip": "High hazard dams, where a break would probably cost lives, in this ZIP code area or within {mi} miles of its middle:", "item": "{miles} miles away",
               "note": "That rating is about the people below a dam, not about its condition. It doesn't mean the dam is about to break. Close by doesn't mean you're below it. In Alabama, the owner of a private dam can choose whether to have it inspected, and most dams have no rating of their condition on the national list. We leave out names, because small dams often carry a family's name. Ask your county emergency manager if your home is in a dam's flood path, and sign up for alerts.",
               "source": "National Inventory of Dams, from the U.S. Department of Transportation's open copy."},
        "es": {"title": "Presas de alto riesgo (high hazard), donde una rotura probablemente costaría vidas, a {mi} millas o menos:", "title_zip": "Presas de alto riesgo (high hazard), donde una rotura probablemente costaría vidas, en la zona de este código postal o a {mi} millas o menos de su centro:", "item": "a {miles} millas",
               "note": "Esa calificación habla de la gente que vive abajo de la presa, no de cómo está la presa. No quiere decir que esté por romperse. Estar cerca no quiere decir que usted esté abajo de ella. En Alabama, el dueño de una presa privada puede decidir si la manda inspeccionar, y la mayoría de las presas no tienen una calificación de su condición en la lista nacional. No ponemos nombres, porque las presas pequeñas muchas veces llevan el apellido de una familia. Pregunte al encargado de emergencias de su condado si su casa está en la zona que se inundaría si la presa se rompe, e inscríbase para recibir alertas.",
               "source": "Inventario Nacional de Presas, de la copia abierta del Departamento de Transporte de EE. UU."},
        "sites": [{"lat": a, "lon": b, "zips": [z for z in [find(a, b)] if z]} for a, b in dams]}
    save("local-facts.json", {"meta": meta([S, src("USGS documented orphaned oil and gas wells", P_ORPHANS)], "Counts per ZIP code area, worked out by Ground Truth."), "facts": facts})
    save("local-sites.json", {"meta": meta([src("National Inventory of Dams, U.S. Department of Transportation copy", DAMS)], f"{len(dam_rows)} dams rated high hazard, on {len(dams)} different spots, and {sum(not r['g'] for r in dam_rows)} with no place, left out here. No name or owner is asked for or shown."), "groups": [group]})
    print(f"{len(o):,} wells not marked plugged, {lost:,} of them in no ZIP code area; {sum(n['unclear'].values()):,} unclear ones in a ZIP code area")
    for f in facts:
        print(f"  {f['key']}: {sum(f['zips'].values()):,} in {len(f['zips']):,} ZIP code areas, most {sorted(f['zips'].items(), key=lambda x: -x[1])[:5]}")
    print(f"  dams_high: {len(dams)} places; wells: {len(n['open'])} ZIP code areas, most {sorted(n['open'].items(), key=lambda x: -x[1])[:5]}")


# ---------- check: other code, and the state's own server
def check(site, out):
    bad = []
    read = lambda f: json.loads((out / f).read_text(encoding="utf-8"))
    words = lambda k: ",".join(f"'{w}'" for w, v in STATUS.items() if v == k)
    no = ",".join(f"'{w}'" for w, v in TYPES.items() if not v)
    raw = json.loads((L.raw_dir("AL") / "wells.json").read_text())["rows"]
    final = collections.defaultdict(list)
    for kind in ("open", "unclear"):
        server = L.ask(WELLS, where=f"StatusDesc IN ({words(kind)}) AND TypeDesc NOT IN ({no})", returnCountOnly="true")["count"]
        mine = [(i, r) for i, r in enumerate(raw) if STATUS.get((r["a"]["StatusDesc"] or "").strip()) == kind and TYPES.get((r["a"]["TypeDesc"] or "").strip())]
        print(f"wells, {kind}: the server counts {server:,}, the download has {len(mine):,}")
        if abs(server - len(mine)) > max(20, .02 * len(mine)):
            bad.append(f"{kind}: the server and the download don't agree")
        for i, r in mine:
            if r["g"] and L.ok("AL", r["g"][1], r["g"][0]):
                final[hole(r["a"], r["g"], i)].append((kind, r["g"][0], r["g"][1], (r["a"]["TypeDesc"] or "").strip()))
    z = L.outlines(site)
    inside = lambda code, x, y: any(L.turns(q[0], x, y) and not any(L.turns(h, x, y) for h in q[1:]) for q in z[code])
    p, og = read("oil-gas-points.json"), {r["zcta"]: r["wells"] for r in read("oil-gas.json")["rows"]}
    is_open = lambda v: any(x[0] == "open" for x in v)
    if len(p["lat"]) != sum(map(is_open, final.values())) or p["lat"] != sorted(p["lat"]) or len(p["lon"]) != len(p["lat"]):
        bad.append(f"points: {len(p['lat'])} in the file, {sum(map(is_open, final.values()))} counted again")
    facts = {f["key"]: f for f in read("local-facts.json")["facts"]}
    zips = {k: facts.get(k, {}).get("zips", {}) for k in ("coalbed_wells", "wells_unclear", "orphan_wells")}
    if any(c > og.get(q, 0) for q, c in zips["coalbed_wells"].items()):
        bad.append("more coal seam wells than wells in a ZIP code area")
    old = {(r["g"][0], r["g"][1]) for r in L.load("AL", "orphans") if r["g"]}
    order = sorted(og, key=og.get)
    test = sorted(set(order[:: max(1, len(og) // 25)] + order[-5:] + sorted(zips["orphan_wells"])[:5] + random.Random(5).sample(sorted(z), min(15, len(z)))))
    for code in test:
        a = sum(1 for v in final.values() if is_open(v) and inside(code, *v[0][1:3]))
        c = sum(1 for v in final.values() if any(x[0] == "open" and x[3] == COAL for x in v) and inside(code, *v[0][1:3]))
        u = sum(1 for v in final.values() if not is_open(v) and inside(code, *v[0][1:3]))
        w = sum(1 for x, y in old if inside(code, x, y))
        said = [og.get(code, 0)] + [zips[k].get(code, 0) for k in zips]
        if any(abs(x - y) > 1 for x, y in zip(said, (a, c, u, w))):
            bad.append(f"{code}: the files say {said}, counted {[a, c, u, w]}")
    print("ZIP code areas counted again:", ", ".join(f"{c} {og.get(c, 0)}" for c in test))
    g = read("local-sites.json")["groups"][0]
    want = {(round(r["g"][1], 4), round(r["g"][0], 4)) for r in L.load("AL", "dams") if r["g"] and L.ok("AL", r["g"][1], r["g"][0])}
    if {(s["lat"], s["lon"]) for s in g["sites"]} != want or any(set(s) != {"lat", "lon", "zips"} for s in g["sites"]):
        bad.append("dams: other places than in the download, or a field that shouldn't be there")
    for s in random.Random(7).sample(g["sites"], min(25, len(g["sites"]))):
        if [q for q in z if math.hypot(z[q][0][0][0][0] - s["lon"], z[q][0][0][0][1] - s["lat"]) < 1.5 and inside(q, s["lon"], s["lat"])] != s["zips"]:
            bad.append(f"a dam at {s['lat']}, {s['lon']} is in another ZIP code area than the file says")
    for f in facts.values():
        if set(f["en"]) != set(f["es"]) or not f["zips"] or min(f["zips"].values()) < 1 or set(f["zips"]) - set(z):
            bad.append(f"{f['key']}: words missing in one language, an empty count, or a ZIP code that isn't here")
    print("\n".join(["FAIL"] + bad) if bad else "PASS")
    return not bad


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("fetch", "build", "check"):
        sys.exit(__doc__)
    site = Path(os.environ.get("GT_SITE") or L.HERE / "site-data" / "AL" / "site")
    out = Path(os.environ.get("GT_OUT") or L.HERE / "local-out" / "AL")
    L.fetch("AL") if sys.argv[1] == "fetch" else build(site, out) if sys.argv[1] == "build" else sys.exit(0 if check(site, out) else 1)
