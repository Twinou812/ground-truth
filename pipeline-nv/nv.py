"""Nevada's own records. Run after the shared build has made site-data/NV/site/.

  .venv/bin/python -I pipeline-nv/nv.py fetch     # saves every page and answer as it was sent, in data/raw/NV-local/<date>/as-sent/, then reads them all
  .venv/bin/python -I pipeline-nv/nv.py read      # reads the saved ones again, with no download: after a mend in this script
  .venv/bin/python -I pipeline-nv/nv.py look <an empty folder> <studies.json>   # all the steps below tried on the real data, written only in that folder
  .venv/bin/python -I pipeline-nv/nv.py places pipeline-us/places/NV.csv    # water systems the shared build couldn't place; build Nevada again after it
  .venv/bin/python -I pipeline-nv/nv.py build     # writes site-data/NV/local/local-facts.json (or into the folder in GT_OUT)
  .venv/bin/python -I pipeline-nv/nv.py check     # counts everything again another way

No fault hides the next one. Nevada's lines come in parts (PARTS), and one bad page or layer costs only its own part. Every fault is listed with its address:
  OUT: the part can't be told, so none of its lines are written. SHORT: the part is written, but something is missing in it. LOOK: nothing is missing, a person should know.
With an OUT or a SHORT, check ends with NOT WHOLE instead of PASS, and `app` refuses: such a file never reaches the app.

What it says, all in local-facts.json:
- over_*: one line for each water system over a limit on the state's own quarterly list (nv-state-list.csv, typed from the state's PDF and read twice).
- fault_*: systems on the same list with a serious fault that wasn't repaired in time. That isn't a bad water test, and the line says so.
- pfas_*, pfas_under: the state's PFAS table, highest single sample.
- radon_share, radon_few: the university's table of home radon tests by ZIP code, 17 county pages. radon_range_*, radon_counts_*: a ZIP code whose
  numbers there don't agree with each other. The line gives them all and picks none.
- basin_*: which groundwater basin the people of a ZIP code area live over, when the state watches pumping there.
- oil_wells, hot_wells, spills_open: counts from state layers. soil_zone: Clark County's zone for extra soil checks.
- ozone_days, pm10_days: days over the federal daily level at the closest EPA monitor.

Where a system is: Nevada shows its public wells only as hexagons about 3 miles across, on purpose. So a system can be in two or three ZIP code areas here, and
the report says so. Privacy: the spill layer has street addresses and free text, the PFAS table has addresses, the geothermal layer has homeowners' names in
WellName, the well log layer has owners. None of those fields is ever asked for, and the well logs aren't opened at all.
"""
import contextlib, csv, datetime as dt, hashlib, html, io, json, re, sys
from html.parser import HTMLParser
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))      # Nevada has its own more.py and akaz_tools.py, so a change to Oregon's and California's can't reach it
import akaz_tools as t, more as m  # noqa: E402

NV = m.State("NV", 26911)      # UTM zone 11 North, meters
WATER = "https://arcgis.water.nv.gov/arcgis/rest/services"
HEX = WATER + "/Hosted/PWS_Hexbin_SampleDetails/FeatureServer/0"
PFAS = WATER + "/Hosted/NDEP_PFAS_Sampling_Locations_and_Results_view/FeatureServer/4"
BASINS = WATER + "/NDWR/Basins_State_Engineer_Designation_Orders/MapServer/0"
SPILLS = WATER + "/NDEP/BCA_Corrective_Action_Release_Events/MapServer/0"
MINERALS = "https://services.arcgis.com/CXYUMoYknZtf5Qr3/arcgis/rest/services"
OIL = MINERALS + "/OGHistoricData/FeatureServer/1"
HOT = MINERALS + "/HistoricGeothermalData/FeatureServer/1"
SOIL = "https://maps.clarkcountynv.gov/arcgis/rest/services/GISMO/SoilsGuideline/MapServer/1"
RADON = "https://extension.unr.edu/radon/pub.aspx?PubID=6652"
RADON_AT = "https://extension.unr.edu/publication.aspx?PubID={}"
RADON_IDS = {"Carson City": 4817, "Churchill": 4819, "Douglas": 4820, "Clark": 4821, "Elko": 4822, "Esmeralda": 4823, "Eureka": 4824, "Humboldt": 4826, "Lander": 4827, "Lincoln": 4828, "Lyon": 4829,
             "Mineral": 4955, "Nye": 4956, "Pershing": 4957, "Storey": 4958, "Washoe": 4959, "White Pine": 4961}      # each page read on December 27, 2026, some from a web reader's stored copy
LIST_PDF = "https://ndep.nv.gov/uploads/water-drinking-pws-docs/2026_Q3_PWS_Non-Compliance_Summary.pdf"
LIST_EN, LIST_ES = "the third quarter of 2026", "el tercer trimestre de 2026"
WATER_PAGE = "https://ndep.nv.gov/water/drinking-water"
PFAS_PAGE = "https://ndep.nv.gov/water/pfas-in-nevada/"
SPILL_PAGE = "https://ndep.nv.gov/environmental-cleanup/site-cleanup-program/site-cleanup-database"
BASIN_PAGE = "https://water.nv.gov/"
MINERAL_PAGE = "https://minerals.nv.gov/"
SINK_PAGE = "https://nbmg.unr.edu/Geohazards/Subsidence.html"
OFFICE = "775-687-9521"      # the state drinking water office's own line. The only phone number these files may hold
LIMIT, AIR_MILES, FEW = 4.0, 15, 10
REACH = 0.5      # miles from the closest ZIP code area that a well or a spill may stand
PART = 0.15      # a hexagon counts for a ZIP code area that holds at least this much of it
SEEN = {"hexagons.json": 1139, "oil.json": 745, "hot.json": 906, "spills.json": 3961, "basins.json": 282}      # rows on December 26, 2026
COUNTIES = {"Carson City", "Churchill", "Clark", "Douglas", "Elko", "Esmeralda", "Eureka", "Humboldt", "Lander", "Lincoln", "Lyon", "Mineral", "Nye", "Pershing", "Storey", "Washoe", "White Pine"}
NDEP = ("Nevada Division of Environmental Protection (NDEP)", "División de Protección Ambiental de Nevada (NDEP)")


# ---------- faults, and what they cost
PARTS = {"limits": ("hexagons.json",), "pfas": ("pfas.json", "hexagons.json"), "radon": ("radon.json",), "basins": ("basins.json",), "drilled": ("oil.json", "hot.json"), "spills": ("spills.json",),
         "soil": ("soil.json",), "air": ("monitors.json",)}      # each part of the lines, and the files it is read from
FAULTS = []


def fault(level, part, what, at="", headings=None, rows=()):
    FAULTS.append({"level": level, "part": part, "what": str(what)[:1500], "at": at, "headings": headings, "rows": [[str(x)[:120] for x in r] for r in rows][:2]})


def tell_faults(title):
    print(f"{title}: {len(FAULTS)} faults" + (", " + ", ".join(f"{sum(f['level'] == l for f in FAULTS)} {l}" for l in ("OUT", "SHORT", "LOOK")) if FAULTS else ""))
    for i, f in enumerate(FAULTS, 1):
        print(f"  {i}. {f['level']} | {f['part']} | {f['at'] or 'no page'} | {f['what']}")
        if f["headings"] is not None:
            print(f"       headings: {f['headings']}")
        for r in f["rows"]:
            print(f"       row: {r}")


def tried(f, *a):
    """Runs a step. Gives (what it gives, None), or (None, why it stopped)."""
    try:
        return f(*a), None
    except SystemExit as e:
        return None, str(e.code)
    except Exception as e:  # noqa: BLE001
        import traceback
        where = traceback.extract_tb(e.__traceback__)[-1]
        return None, f"{type(e).__name__}: {e}" + ("" if isinstance(e, OSError) else f" (in {Path(where.filename).name}, line {where.lineno}: {where.line})")


def note_file(name):
    return NV.day() / name


def faults_so_far():
    p = note_file("faults.json")
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def not_whole():
    """What is OUT or SHORT, from the reading and from the last build. A step that never ended counts as OUT, all of it."""
    gaps = []
    for name, step in (("faults.json", "fetch"), ("build-faults.json", "build")):
        p = note_file(name)
        gaps += [f for f in json.loads(p.read_text(encoding="utf-8")) if f["level"] != "LOOK"] if p.exists() else [{"level": "OUT", "part": "everything", "what": f"{step} never came to its end", "at": ""}]
    return gaps


# ---------- fetch
class Tables(HTMLParser):
    """Every table of a page as rows of cell texts: [[row, ...], ...]. It also reads a table in a table, and cells and rows that nobody closed."""
    def __init__(self):
        super().__init__()
        self.done, self.open = [], []

    def _cell(self):
        q = self.open[-1]
        if q["cell"] is not None:
            x = q["cell"]
            for _ in range(2):      # a page can hold &amp;gt; for >
                x = html.unescape(x)
            q["row"].append(" ".join(x.replace("\xa0", " ").replace("\u200b", "").split()))
            q["cell"] = None

    def _row(self):
        self._cell()
        q = self.open[-1]
        if q["row"]:
            q["rows"].append(q["row"])
        q["row"] = None

    def _table(self):
        self._row()
        self.done.append(self.open.pop()["rows"])

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.open.append({"rows": [], "row": None, "cell": None})
        elif self.open and tag == "tr":
            self._row()
            self.open[-1]["row"] = []
        elif self.open and tag in ("td", "th"):
            self._cell()
            if self.open[-1]["row"] is None:
                self.open[-1]["row"] = []
            self.open[-1]["cell"] = ""
        elif self.open and tag == "br" and self.open[-1]["cell"] is not None:
            self.open[-1]["cell"] += " "

    def handle_endtag(self, tag):
        if not self.open:
            return
        if tag in ("td", "th"):
            self._cell()
        elif tag == "tr":
            self._row()
        elif tag == "table":
            self._table()

    def handle_data(self, d):
        if self.open and self.open[-1]["cell"] is not None:
            self.open[-1]["cell"] += d


def tables(raw):
    p = Tables()
    p.feed(raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else raw)
    p.close()
    while p.open:
        p._table()
    return p.done


def number(s):
    s = re.sub(r"[,%\s]", "", s or "")
    return 0.0 if s in ("-", "–", "—", "−", "‑", "") else float(s) if re.fullmatch(r"\d*\.?\d+", s) else None


def columns(r):
    """Where the numbers stand, by a row of headings, or None when it isn't one. What a heading is missing is None."""
    low = [re.sub(r"\s+", "", c.lower()) for c in r]
    one = lambda f: next((i for i, c in enumerate(low) if f(c)), None)
    at = {"n": one(lambda c: c.startswith("valid")), "high": one(lambda c: "greater" in c or "ormore" in c), "low": one(lambda c: c.startswith("less")), "pct": one(lambda c: c.startswith("%")),
          "ranges": [i for i, c in enumerate(low) if re.match(r">\d", c)], "zip": one(lambda c: "zip" in c) or 0}
    if at["n"] is None or at["high"] is None:
        return None
    if len(at["ranges"]) != 6 or low[at["ranges"][0]] != ">0<4":
        at["ranges"] = None
    return at


def zip_rows(page_tables, at_page):
    """{zip: [[tests, low, high, printed percent, low by the ranges, high by the ranges]]} from a county's page, whatever else stands on it.
    The university's pages hold everything twice, once for the screen and once for print, so the same row again is the same row. A ZIP code with two
    rows that differ keeps both: nobody picks one. A row that can't be read is named, and the rows after it are read."""
    out, bare = {}, set()
    for rows in page_tables:
        at, head, got, odd = None, rows[0] if rows else [], 0, set()
        for r in rows:
            if new := columns(r):
                at, head = new, r
                if at["low"] is None or at["ranges"] is None:
                    odd.add(tuple(r))
                continue
            k = at["zip"] if at else 0
            z = re.fullmatch(r"(?:NV\s*)?(8\d{4})\D*", r[k]) if len(r) > k else None
            if not z:
                continue
            if not at:
                fault("SHORT", "radon", f"a table with a ZIP code ({z[1]}) and no headings we know. It isn't read", at_page, head, [r])
                break
            cell = lambda i: number(r[i]) if i is not None and i < len(r) else None
            n, lo, hi = cell(at["n"]), cell(at["low"]), cell(at["high"])
            parts = [cell(i) for i in at["ranges"]] if at["ranges"] else [None]
            if n is None or hi is None or hi > n or (at["low"] is not None and lo is None):
                fault("SHORT", "radon", f"the row of {z[1]} can't be read, so it isn't counted", at_page, head, [r])
                continue
            pct = cell(at["pct"]) if at["pct"] is not None and at["pct"] < len(r) and r[at["pct"]].strip() else None
            whole = None not in parts
            row = [int(n), None if lo is None else int(lo), int(hi), pct, int(parts[0]) if whole else None, int(sum(parts[1:])) if whole else None]
            got += 1
            if row not in out.setdefault(z[1], []):
                out[z[1]].append(row)
        bare |= odd if got else set()
        if at and not got:
            fault("LOOK", "radon", "a table with numbers and no ZIP code. No line uses it, so it is passed over", at_page, head, [r for r in rows if r is not head])
    for r in sorted(bare):
        fault("LOOK", "radon", "headings without the low tests or the six ranges. The rows are read, but can't be checked against themselves", at_page, list(r))
    return out


def county_of(raw):
    """The county in the page's own title. The table's first heading can't be used: Pershing's says Lander, Nye's says Lyon and Storey's says Eureka."""
    said = re.compile(rf"\b({'|'.join(sorted(COUNTIES))})(?:\s+County)?\s+Radon\s+Map")
    title = re.search(r"<title[^>]*>(.*?)</title>", raw, re.S | re.I)
    hit = (said.search(title[1]) if title else None) or said.search(raw)
    return hit[1] if hit else None


def radon_pages():
    """The statewide page and the 17 county pages. All are saved before the first is read. A page the statewide one links and nobody knows is only named."""
    sent = {}
    for i, u in [("all", RADON), *((c, RADON_AT.format(n)) for c, n in RADON_IDS.items())]:
        sent[i], why = tried(m.get, u)
        if why:
            fault("SHORT", "radon", f"{i}: the page didn't come. {why[:200]}", u)
    text = {i: b.decode("utf-8", errors="replace") for i, b in sent.items() if b}
    counties, pages, whole = {}, {}, text.get("all", "")
    for r in (r for q in tables(whole) for r in q):
        if len(r) > 2 and (c := re.sub(r"\s+County$", "", r[0]).strip()) in COUNTIES and (n := number(r[1])) and (h := number(r[2])) is not None:
            if counties.setdefault(c, [int(n), int(h)]) != [int(n), int(h)]:
                fault("LOOK", "radon", f"{c} has two totals on the statewide page: {counties[c]} and {[int(n), int(h)]}. The first is used, only to see if the county pages fit", RADON)
    if len(counties) != 17:
        fault("LOOK", "radon", f"the statewide page gives totals for {len(counties)} counties, not 17. They are only used to see if the county pages fit", RADON, None, [r for q in tables(whole) for r in q])
    for c, n in RADON_IDS.items():
        if c not in text:
            continue
        u, q = RADON_AT.format(n), tables(text[c])
        got, says = zip_rows(q, u), county_of(text[c])
        if says != c:
            fault("LOOK", "radon", f"we know this as {c}'s page, and its title says {says or 'no county'}", u)
        if got:
            pages[str(n)] = {"county": says or c, "zips": got}
        else:
            fault("SHORT", "radon", f"no row with a ZIP code on {c}'s page. It has {len(q)} tables", u, (q[0] or [None])[0] if q else [], q[0][1:3] if q else [])
    if gone := COUNTIES - {p["county"] for p in pages.values()}:
        fault("SHORT", "radon", f"no table by ZIP code for {sorted(gone)}", RADON)
    others = sorted(set(re.findall(r"publication\.aspx\?PubID=(\d+)", whole)) - {str(n) for n in RADON_IDS.values()} - {"6652"})
    print(f"  radon: {len(pages)} county pages {sorted(p['county'] for p in pages.values())}, {len({z for p in pages.values() for z in p['zips']})} ZIP codes; totals for {len(counties)} counties on the statewide page, which also links pages we don't read: {others}")
    return {"counties": counties, "pages": pages}


AT = {"hexagons.json": HEX, "pfas.json": PFAS, "basins.json": BASINS, "spills.json": SPILLS, "oil.json": OIL, "hot.json": HOT, "soil.json": SOIL, "radon.json": RADON, "monitors.json": m.AQS, "list.pdf": LIST_PDF}


def loaders():
    def sized(name, rows):
        n = SEEN[name]
        if not 0.85 * n <= len(rows) <= 1.25 * n:
            for part in [p for p, files in PARTS.items() if name in files]:
                fault("SHORT", part, f"{name}: {len(rows):,} rows now, {n:,} on December 26, 2026", AT[name], list(rows[0]) if rows else [], [r.values() for r in rows[:2]])
        return rows
    return {
        "hexagons.json": lambda: sized("hexagons.json", m.as_wkt(m.rows_of(HEX, ["number0", "systemname", "d_prin_cnty_svd_nm", "activity_status_cd_sys"], coarse=0))),
        "pfas.json": lambda: m.rows_of(PFAS, ["pwsid", "pwsname", "sample_date", "compound", "concentration", "unit"], where="pwsid IS NOT NULL AND compound IN ('PFOA','PFOS')"),
        "basins.json": lambda: sized("basins.json", m.as_wkt(m.rows_of(BASINS, ["BasinID", "BasinName", "SubAreaName", "DesignatedBasin"], page=50, coarse=0.0005))),
        "spills.json": lambda: sized("spills.json", m.rows_of(SPILLS, ["AltSiteID", "EventTypeCategory", "ClosureStatus", "ReportDate", "Lat_Decdeg", "Long_Decdeg"])),
        "oil.json": lambda: sized("oil.json", m.rows_of(OIL, ["Status", "Well_Type"], geometry=4)),
        "hot.json": lambda: sized("hot.json", m.rows_of(HOT, ["Status", "WellType"], geometry=4)),
        "soil.json": lambda: m.as_wkt(m.rows_of(SOIL, ["SoilType", "LastUpdate"], page=100, coarse=0.0001)),
        "radon.json": radon_pages,
        "monitors.json": lambda: m.aqs("32"),
        "list.pdf": lambda: m.get(LIST_PDF),
    }


def fetch(*how, ask=True):
    """Every answer goes to as-sent/ before anything reads it, with its address in index.csv. An answer that is there already isn't asked for again,
    unless it was an error. `fetch new` puts the saved ones aside and asks for everything."""
    done = NV.raw / dt.date.today().isoformat() if ask else NV.day()
    sent = done / "as-sent"
    if "new" in how and sent.exists():
        sent.rename(done / f"as-sent-before-{dt.datetime.now():%H%M%S}")
    sent.mkdir(parents=True, exist_ok=True)
    for name in ("faults.json", "build-faults.json"):
        (done / name).unlink(missing_ok=True)
    index, real, asked, last = sent / "index.csv", t.get, [0, 0], [None]
    have = {r["url"]: r["file"] for r in csv.DictReader(index.open(encoding="utf-8", newline=""))} if index.exists() else {}

    def get(url, tries=4):
        if url in have and (sent / have[url]).exists():
            asked[1] += 1
            last[0] = have[url]
            return (sent / have[url]).read_bytes()
        if not ask:
            raise FileNotFoundError(f"not saved, and read asks for nothing: {url[:200]}")
        b = real(url, tries)
        asked[0] += 1
        q = url.lower().split("?")[0]
        name = f"{len(have) + 1:03}-{hashlib.sha256(url.encode()).hexdigest()[:8]}" + (".pdf" if q.endswith(".pdf") else ".zip" if q.endswith(".zip") else ".html" if q.endswith(".aspx") else ".json")
        while (sent / name).exists():
            name = "again-" + name
        (sent / name).write_bytes(b)
        last[0] = name
        new, broken = not index.exists(), name.endswith(".json") and b'"error"' in b[:200]
        with index.open("a", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["file", "bytes", "sha256", "url"])
            w.writerow([name, len(b), hashlib.sha256(b).hexdigest(), ("AN ERROR, NOT USED AGAIN " if broken else "") + url])
        if not broken:
            have[url] = name
        return b
    FAULTS.clear()
    t.get = m.get = get
    try:
        for name, f in loaders().items():
            last[0] = None
            x, why = tried(f)
            if why:
                came = f"the last answer, {last[0]}, starts with: {(sent / last[0]).read_bytes()[:400]!r}" if last[0] else "nothing came"
                (done / name).unlink(missing_ok=True)
                for part in [p for p, files in PARTS.items() if name in files] or ["the state's list, as the PDF"]:
                    fault("OUT" if part in PARTS else "LOOK", part, f"{name}: {why} | {came}", AT[name])
                continue
            b = x if isinstance(x, bytes) else json.dumps(x, ensure_ascii=False).encode()
            (done / name).write_bytes(b)
            print(f"  {name}: {len(b):,} bytes" + (f", {len(x):,} rows" if isinstance(x, list) else ""))
    finally:
        t.get = m.get = real
    (done / "faults.json").write_text(json.dumps(FAULTS, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"in {done}. Answers saved now: {asked[0]}, read from the saved ones: {asked[1]}. All of them, as sent: {sent}")
    tell_faults("READING DONE")


# ---------- where a system is
def hexagons():
    """{system: {zip: the largest part of one of its hexagons that is in it}}, from the state's map of public wells."""
    import shapely
    rows = [r for r in NV.raw_json("hexagons.json") if r["g"] and re.fullmatch(r"NV\d{7}", str(r["number0"] or "").strip())]
    words = {}
    for r in rows:
        w = str(r["activity_status_cd_sys"] or "").strip()
        words[w] = words.get(w, 0) + 1
    print(f"hexagons: {len(rows)} wells of {len({r['number0'].strip() for r in rows})} systems. Activity, the state's word: {words}")
    g, z = m.frame(NV, rows, ("number0",)), m.zones(NV)
    tree, codes, out = shapely.STRtree(z.geometry.values), list(z.zcta), {}
    for k, a in zip(g["number0"], g.geometry):
        here = {}
        for i in tree.query(a, predicate="intersects"):
            part = shapely.intersection(a, z.geometry.values[i]).area / max(a.area, 1e-9)
            if part >= PART:
                here[codes[i]] = part
        s = out.setdefault(k.strip(), {})
        for c, p in here.items():
            s[c] = max(p, s.get(c, 0))
    return {k: v for k, v in out.items() if v}


def centers():
    """{system: (lat, lon)}: the middle of the first hexagon of its wells."""
    rows = [r for r in NV.raw_json("hexagons.json") if r["g"] and re.fullmatch(r"NV\d{7}", str(r["number0"] or "").strip())]
    g = m.frame(NV, rows, ("number0",))
    out = {}
    for k, p in zip(g["number0"], g.geometry.centroid.to_crs(4326)):
        out.setdefault(k.strip(), (p.y, p.x))
    return out


def unplaced():
    p = NV.site.parent / "unplaced.csv"
    return {r["pwsid"]: r for r in csv.DictReader(p.open(encoding="utf-8", newline=""))} if p.exists() else {}


def rule_test(hx):
    """The rule on small systems that have a map: does one of the hexagon's ZIP code areas belong to the map's? Gives the share that is right."""
    to = {}
    for r in NV.load("zcta-water.json")["rows"]:
        for s in r["systems"]:
            if s["match"] != "community":
                to.setdefault(s["pwsid"], set()).add(r["zcta"])
    people = {r["pwsid"]: r["population"] or 0 for r in NV.load("water-systems.json")["rows"]}
    ks = [k for k in sorted(to) if k in hx and 0 < people.get(k, 0) <= 2500]
    good = [k for k in ks if to[k] & set(hx[k])]
    size = sorted(len(hx[k]) for k in ks)
    print(f"the rule tried on {len(ks)} systems of up to 2,500 people that have a map: right for {len(good)} ({len(good) / max(1, len(ks)):.1%}). ZIP code areas for each: middle {size[len(size) // 2] if size else 0}, most {size[-1] if size else 0}. Wrong:")
    for k in [k for k in ks if k not in good][:25]:
        print(f"  {k}, {people[k]:,} people: the well is in {sorted(hx[k])}, the map in {sorted(to[k])[:8]}")
    return len(good) / max(1, len(ks))


# Read on the places' own pages on December 26, 2026. Not on the state's map of wells, because they buy their water or have another number.
BY_ADDRESS = {"NV0000699": ("89005", "the state veterans home in Boulder City", "la casa estatal de veteranos en Boulder City", "the home's own address, 100 Veterans Memorial Drive, Boulder City (veterans.nv.gov, December 26, 2026)"),
              "NV0000861": ("89419", "the state prison near Lovelock", "la prisión estatal cerca de Lovelock", "the prison's own address, 1200 Prison Road, Lovelock (doc.nv.gov, December 26, 2026)")}


def places(table_):
    """Gives the systems the shared build couldn't place the ZIP code areas their wells' hexagons lie in."""
    _, why = tried(place_them, table_)
    if why:
        sys.exit(f"PLACES LEFT OUT: {why}")


def place_them(table_):
    hx, near, mid = hexagons(), m.towns_near(NV), centers()
    if rule_test(hx) < 0.85:
        sys.exit("the state's hexagons agree with EPA's map too seldom to place anything by them. No row was added")
    zs = {r["zcta"]: r for r in NV.load("zcta.json")["rows"]}
    bare = lambda s: re.sub(r" county$", "", str(s or "").strip().lower())
    new, rest, day = [], [], NV.day().name
    for k, r in sorted(unplaced().items(), key=lambda x: -int(float(x[1]["people"] or 0))):
        if int(float(r["people"] or 0)) == 0:
            rest.append((k, r["name"], "serves nobody directly"))
        elif k in BY_ADDRESS and BY_ADDRESS[k][0] in zs:
            z, en, es, basis = BY_ADDRESS[k]
            new.append([k, "zip", "", en, z, en, es, basis])
        elif k not in hx:
            rest.append((k, r["name"], "no well on the state's map"))
        else:
            z = sorted(hx[k], key=lambda c: -hx[k][c])
            # a hexagon can reach over a county line; the system doesn't
            inside = [c for c in z if bare(zs[c]["county_name"]) == bare(r["county_served"])]
            if not inside:
                print(f"LOOK: {k} {r['name']}: EPA says {r['county_served']}, its well is in {[(c, zs[c]['county_name']) for c in z]}")
            z = inside or z
            town = near(*mid[k])
            new.append([k, "zip", "", town, " ".join(sorted(z)), f"the area around its well, near {town}", f"la zona de su pozo, cerca de {town}",
                        f"the state's map of public wells puts its well in a hexagon about 3 miles across that lies in ZIP area {' and '.join(sorted(z))} (NDEP, {day})"])
    m.add_places(table_, new)
    print(f"placed: {len(new)}, {sum(int(float(unplaced()[r[0]]['people'] or 0)) for r in new):,} people. Not placed: {len(rest)}")
    for r in rest:
        print("  ", *r)


# ---------- the state's quarterly list
DO = {      # what, limit, where the number stands, and what to do now, in both languages
    "nitrate": ("nitrate", "nitrato", "{v} mg/L in its highest test that quarter, and the limit is 10", "{v} mg/L en su análisis más alto de ese trimestre, y el límite es 10",
        "Use bottled water for drinking and cooking, and never give this water to a baby or use it for formula. Boiling makes nitrate stronger.", "Use agua embotellada para tomar y cocinar, y nunca le dé esta agua a un bebé ni la use para la fórmula. Hervirla concentra más el nitrato."),
    "arsenic": ("arsenic", "arsénico", "{v} ppb on average over a year, and the limit is 10", "{v} ppb en promedio en un año, y el límite es 10",
        "Use bottled water, or a filter certified for arsenic, for drinking, cooking and baby formula. Boiling makes arsenic stronger.", "Use agua embotellada, o un filtro certificado para arsénico, para tomar, cocinar y preparar fórmula. Hervirla concentra más el arsénico."),
    "uranium": ("uranium", "uranio", None, None,
        "Use bottled water, or water from a filter that a lab test shows is taking the uranium out, for drinking, cooking and baby formula. Boiling makes uranium stronger.", "Use agua embotellada, o agua de un filtro que un análisis de laboratorio muestre que quita el uranio, para tomar, cocinar y preparar fórmula. Hervirla concentra más el uranio."),
    "lead": ("lead", "plomo", "9 of 10 taps tested had {v} ppb or less, and the action level is 15", "9 de cada 10 llaves analizadas tenían {v} ppb o menos, y el nivel de acción es 15",
        "Your tap may have more or less. Use only cold water, through a filter certified to remove lead, for drinking, cooking and baby formula. Boiling doesn't take lead out. Ask for a test of your own tap.", "Su llave puede tener más o menos. Use solo agua fría, con un filtro certificado para quitar plomo, para tomar, cocinar y preparar fórmula. Hervirla no quita el plomo. Pida un análisis de su propia llave."),
    "copper": ("copper", "cobre", "9 of 10 taps tested had {v} mg/L or less, and the action level is 1.3", "9 de cada 10 llaves analizadas tenían {v} mg/L o menos, y el nivel de acción es 1.3",
        "Run the cold tap until the water feels colder, and use only cold water for drinking, cooking and baby formula. Boiling doesn't take copper out.", "Deje correr el agua fría hasta que se sienta más fría, y use solo agua fría para tomar, cocinar y preparar fórmula. Hervirla no quita el cobre."),
    "germs": ("the germ rules", "las normas de gérmenes", None, None,
        "The list doesn't say if the problem is over. Until the people who run the water say it is safe, use bottled water, or boil it hard for 3 minutes first.", "La lista no dice si el problema ya terminó. Hasta que quienes manejan el agua digan que es segura, use agua embotellada, o hiérvala antes a borbotones por 3 minutos."),
}
SEVERAL = {"NV0001045", "NV0004001"}      # the list has one system for more than one place: "they have", not "it has"
SYSTEM = re.compile("Water|Estates|Vista|Mobile|mobile|Silver Knolls")


def state_list():
    rows = list(csv.DictReader((Path(__file__).resolve().parent / "nv-state-list.csv").open(encoding="utf-8", newline="")))
    if odd := {r["what"] for r in rows} - {*DO, "fault"}:
        sys.exit(f"the state list has a kind nobody wrote words for: {odd}")
    return rows


def limits():
    hx, (to, name) = hexagons(), m.served(NV)
    facts, lost, wide = [], [], []
    for r in state_list():
        k = r["pwsid"]
        z = to.get(k) or set(hx.get(k, ()))
        if not z:
            lost.append((k, r["name"], r["what"]))
            continue
        if len(z) > 4:
            wide.append((k, sorted(z)))
        homes, many = k in name, k in SEVERAL
        who, quien = r["name"], r["name_es"] or r["name"]
        own = ("", "") if homes else ("This is only about the water at that place. ", "Esto es solo sobre el agua de ese lugar. ")
        roughly = ("", "") if k in to else (" The state shows its well only to within about 3 miles, so it may not be in your ZIP code.", " El estado muestra su pozo solo a unas 3 millas de precisión, así que puede no estar en su código postal.")
        ask = (f" Ask the people who run the water what they are doing about it. The state's drinking water office is at {OFFICE}.", f" Pregunte a quienes manejan el agua qué están haciendo. La oficina de agua potable del estado contesta en el {OFFICE}.")
        src = (f"{NDEP[0]}, list of systems out of compliance, third quarter of 2026.", f"{NDEP[1]}, lista de sistemas que no cumplen, tercer trimestre de 2026.")
        if r["what"] == "fault":
            facts.append(m.fact(f"fault_{k}", "water", LIST_PDF, {c: 1 for c in z},
                (f"The state's list for {LIST_EN} says {who} {'have' if many else 'has'} a serious fault in {'their' if many else 'its'} water system that wasn't repaired in time.", f"{own[0]}It can be a cracked well cap or a leaking tank, for example. It isn't a bad water test, but the state says a fault like this could affect health if nobody fixes it.{ask[0]}{roughly[0]}", src[0]),
                (f"La lista del estado para {LIST_ES} dice que {quien} {'tienen' if many else 'tiene'} una falla seria en su sistema de agua que no se reparó a tiempo.", f"{own[1]}Puede ser, por ejemplo, la tapa rota de un pozo o un tanque con fugas. No es un mal resultado del agua, pero el estado dice que una falla así podría afectar la salud si nadie la arregla.{ask[1]}{roughly[1]}", src[1])))
            continue
        en, es, num_en, num_es, do_en, do_es = DO[r["what"]]
        over = {"lead": ("over the action level for lead", "por encima del nivel de acción de plomo"), "copper": ("over the action level for copper", "por encima del nivel de acción de cobre"), "germs": ("out of line with the rules on germs like E. coli", "sin cumplir las normas sobre gérmenes como E. coli")}.get(r["what"], (f"over the legal limit for {en}", f"por encima del límite legal de {es}"))
        tail = ("", "")
        if r["value"] and num_en:
            tail = (": " + num_en.replace("{v}", r["value"]), ": " + num_es.replace("{v}", r["value"]))
        a_quien = ("a " + quien).replace("a el ", "al ", 1) if quien.startswith("el ") else "a " + quien
        facts.append(m.fact(f"over_{k}", "water", LIST_PDF, {c: 1 for c in z},
            (f"The state's list for {LIST_EN} has {who} {over[0]}{tail[0]}.", f"{own[0]}{do_en}{ask[0]}{roughly[0]}", src[0]),
            (f"La lista del estado para {LIST_ES} tiene {a_quien} {over[1]}{tail[1]}.", f"{own[1]}{do_es}{ask[1]}{roughly[1]}", src[1])))
    print(f"state list: {len(facts)} lines. NO PLACE, so not in any report: {lost}. In more than four ZIP code areas: {wide}")
    return facts


# ---------- PFAS
def pfas_by_system():
    out, odd, blank = {}, {}, 0
    for r in NV.raw_json("pfas.json"):
        k, c = str(r["pwsid"] or "").strip(), str(r["compound"] or "").strip()
        if not re.fullmatch(r"NV\d{7}|0932\d{5}", k) or r["sample_date"] is None:
            blank += 1
            continue
        if not (u := str(r["unit"] or "").strip().lower()):
            blank += 1
            continue
        if u not in ("ng/l", "ppt"):
            odd[u] = odd.get(u, 0) + 1
            continue
        d = dt.datetime.fromtimestamp(r["sample_date"] / 1000, dt.timezone.utc).date()
        s = out.setdefault(k, {"PFOA": (0.0, None), "PFOS": (0.0, None), "days": set(), "name": r["pwsname"]})
        s["days"].add(d)
        v = float(r["concentration"] or 0)
        if v > s[c][0]:
            s[c] = (v, d)
    if odd:
        sys.exit(f"PFAS in a unit nobody has looked at: {odd}")
    return out, blank


def pfas():
    by, blank = pfas_by_system()
    hx, (to, name) = hexagons(), m.served(NV)
    high = {k for k, s in by.items() if max(s["PFOA"][0], s["PFOS"][0]) >= LIMIT}
    print(f"PFAS: {len(by)} systems, {blank} rows without a system number, a date or a unit. At or over {LIMIT:g} ppt once: {sorted((k, by[k]['name'], by[k]['PFOA'][0], by[k]['PFOS'][0]) for k in high)}")
    if not 5 <= len(high) <= 30 or not 120 <= len(by) <= 260:
        sys.exit("7 of 164 systems were at 4 ppt or more on December 26, 2026. This is far from it: look at the table before going on")
    out, under, lost = [], {}, []
    n = lambda v: f"{v:.1f}".rstrip("0").rstrip(".") if v < 10 else f"{v:.0f}"
    for k, s in sorted(by.items()):
        z = to.get(k) or set(hx.get(k, ()))
        if k not in high:
            for c in z if k in name else ():
                under[c] = under.get(c, 0) + 1
            continue
        if not z:
            lost.append((k, s["name"]))
            continue
        who = m.calm(name.get(k) or str(s["name"]))
        got = [(c, *s[c]) for c in ("PFOS", "PFOA") if s[c][0] >= LIMIT]
        en = m.and_en(f"{n(v)} ppt of {c} ({m.MONTHS_EN[d.month - 1]} {d.year})" for c, v, d in got)
        es = m.and_es(f"{n(v)} ppt de {c} ({m.MONTHS_ES[d.month - 1]} de {d.year})" for c, v, d in got)
        own = ("", "") if k in name else ("This is only about the water at that place. ", "Esto es solo sobre el agua de ese lugar. ")
        one = ((f"one sample from {who}, at one well or one place where water enters the pipes", f"una muestra de {who}, en un pozo o en un punto donde el agua entra a las tuberías") if len(got) == 1 else
               (f"separate samples from {who}, each at one well or one place where water enters the pipes", f"muestras distintas de {who}, cada una en un pozo o en un punto donde el agua entra a las tuberías"))
        out.append(m.fact(f"pfas_{k}", "water", PFAS_PAGE, {c: 1 for c in z},
            (f"The state's PFAS table shows up to {en} in {one[0]}.", f"{own[0]}EPA's coming limit is 4 ppt for PFOA and 4 for PFOS, as a yearly average, so one high test isn't a violation. A big system mixes water from many wells. Ask if that well is still used, and what the yearly average is.", f"{NDEP[0]}, PFAS sampling results."),
            (f"La tabla de PFAS del estado muestra hasta {es} en {one[1]}.", f"{own[1]}El futuro límite de la EPA es de 4 ppt para PFOA y 4 para PFOS, como promedio anual, así que una sola prueba alta no es una infracción. Un sistema grande mezcla agua de muchos pozos. Pregunte si ese pozo todavía se usa, y cuál es el promedio anual.", f"{NDEP[1]}, resultados de PFAS.")))
    out.append(m.fact("pfas_under", "water", PFAS_PAGE, under,
        ({"one": "The state's table also has PFAS tests for 1 water system here where no sample reached 4 ppt of PFOA or PFOS, EPA's coming limit.", "many": "The state's table also has PFAS tests for {n} water systems here where no sample reached 4 ppt of PFOA or PFOS, EPA's coming limit."}, "Other PFAS weren't counted here.", f"Counted by Ground Truth from {NDEP[0]} PFAS sampling results."),
        ({"one": "La tabla del estado también tiene pruebas de PFAS de 1 sistema de agua de aquí donde ninguna muestra llegó a 4 ppt de PFOA o PFOS, el futuro límite de la EPA.", "many": "La tabla del estado también tiene pruebas de PFAS de {n} sistemas de agua de aquí donde ninguna muestra llegó a 4 ppt de PFOA o PFOS, el futuro límite de la EPA."}, "Aquí no se contaron otros PFAS.", f"Contado por Ground Truth con los resultados de PFAS de la {NDEP[1]}.")))
    print(f"PFAS: {len(out) - 1} systems named, no place for {lost}")
    return out


# ---------- radon
def radon_by_zip():
    """{zip: [row]}: every different row the pages have for a ZIP code. They are never added up: Storey County's page lists three ZIP codes of its
    neighbors again, and the row for 89403 there has the same average and the same highest test as Lyon County's, so those are the same homes."""
    out = {}
    for p in NV.raw_json("radon.json")["pages"].values():
        for z, rows in p["zips"].items():
            for r in rows:
                if r[0] and r not in out.setdefault(z, []):
                    out[z].append(r)
    return {z: v for z, v in out.items() if v}


def fits(r):
    """Does a row add up? Either by its own low and high tests, or by its six ranges, when those have the same number of high ones."""
    n, low, high, _, rlow, rhigh = r
    if low is None:
        return rlow is None or (abs(rlow + rhigh - n) <= 1 and abs(rhigh - high) <= 1)
    return abs(low + high - n) <= 1 or (rlow is not None and abs(rlow + rhigh - n) <= 1 and abs(rhigh - high) <= 1)


def shares(r):
    """Every share of high tests that a row can mean, in 100. One, when the row adds up."""
    n, low, high, pct, rlow, rhigh = r
    if fits(r):
        return [100 * high / n]
    return [100 * high / n] + ([100 * high / max(1, low + high)] if low is not None else []) + ([100 * rhigh / n, 100 * rhigh / max(1, rlow + rhigh)] if rlow is not None else []) + ([pct] if pct is not None else [])


def radon():
    j, by, zips = NV.raw_json("radon.json"), radon_by_zip(), {r["zcta"] for r in NV.load("zcta.json")["rows"]}
    tests = sum(max(r[0] for r in v) for v in by.values())
    print(f"radon: {len(j['pages'])} county pages, {len(by)} ZIP codes, {tests:,} tests. Not an area on the map: {sorted(set(by) - zips)}")
    for p in j["pages"].values():      # each county's page against the statewide one, which is a little older or newer
        here, there = sum(max(r[0] for r in v) for v in p["zips"].values()), j["counties"].get(p["county"], [0])[0]
        print(f"  {p['county']}: {here:,} tests on its page, {there:,} on the statewide one")
        if there and abs(here - there) > max(25, 0.6 * there):
            fault("LOOK", "radon", f"{p['county']}: {here:,} tests on its own page and {there:,} on the statewide one. More than half apart", RADON_AT.format(next((n for c, n in RADON_IDS.items() if c == p["county"]), "")))
    if not by:
        sys.exit("radon: no ZIP code with a test")
    src = ("University of Nevada, Reno Extension, radon tests by ZIP code, 1989 to 2026.", "Extensión de la Universidad de Nevada, Reno, pruebas de radón por código postal, 1989 a 2026.")
    note = ("High means 4 pCi/L or more, EPA's level for fixing a home. People chose to test, so this isn't a survey of all homes, and homes next door to each other can differ a lot. Only a test of your own home can tell you.",
            "Alto quiere decir 4 pCi/L o más, el nivel en el que la EPA recomienda arreglar la casa. La gente decidió hacer la prueba, así que no es un estudio de todas las casas, y dos casas vecinas pueden ser muy distintas. Solo una prueba en su propia casa se lo dice.")
    little = ("Few tests doesn't mean no radon. Only a test of your own home can tell you.", "Que haya pocas pruebas no quiere decir que no haya radón. Solo una prueba en su propia casa se lo dice.")
    share, few, own = {}, {}, []
    for z in sorted(set(by) & zips):
        rows, enough = by[z], [r for r in by[z] if r[0] >= FEW]
        if not enough:
            ns = sorted({r[0] for r in rows})
            if len(ns) == 1:
                few[z] = ns[0]
                continue
            print(f"  radon {z}: too few tests, and the pages have different counts: {ns}")
            own.append(m.fact(f"radon_counts_{z}", "home", RADON, {z: 1},
                (f"The university's pages give different counts for this ZIP code ({m.and_en(map(str, ns))} home radon tests), all too few to say how common high radon is here.", little[0], src[0]),
                (f"Las páginas de la universidad dan cuentas distintas para este código postal ({m.and_es(map(str, ns))} pruebas de radón de casas), todas muy pocas para saber qué tan común es el radón alto aquí.", little[1], src[1])))
            continue
        s = [0 if x == 0 else min(100, max(1, round(x))) for r in enough for x in shares(r)]
        lo, hi = min(s), max(s)
        if len(rows) > 1 or not all(map(fits, enough)):
            print(f"  radon {z}: the page's own numbers don't agree. Tests, low, high, percent, low and high by the ranges: {rows}. In the report: {lo}" + (f" to {hi}" if hi > lo else "") + " in 100")
        if lo == hi:
            share[z] = lo
            continue
        why_en, why_es = [], []
        if len(enough) > 1:
            why_en.append("The university's pages have different counts for this ZIP code (" + m.and_en(f"{r[2]:,} high out of {r[0]:,}" for r in enough) + ") and don't say why.")
            why_es.append("Las páginas de la universidad tienen cuentas distintas para este código postal (" + m.and_es(f"{r[2]:,} altas de {r[0]:,}" for r in enough) + ") y no dicen por qué.")
        for n, low, high, _, rlow, _ in (r for r in enough if not fits(r)):
            low = rlow if low is None else low
            why_en.append(f"The numbers on the university's page don't add up for this ZIP code: {n:,} tests, but {low:,} low and {high:,} high. So we can't give one number.")
            why_es.append(f"Los números de la página de la universidad no cuadran para este código postal: {n:,} pruebas, pero {low:,} bajas y {high:,} altas. Por eso no podemos dar un solo número.")
        en, es = (f"About {lo} or {hi} in 100", f"Más o menos {lo} o {hi} de cada 100") if hi == lo + 1 else (f"Between {lo} and {hi} in 100", f"Entre {lo} y {hi} de cada 100")
        own.append(m.fact(f"radon_range_{z}", "home", RADON, {z: 1},
            (f"{en} home radon tests from this ZIP code were high.", " ".join([*why_en, note[0]]), src[0]),
            (f"{es} pruebas de radón de casas de este código postal salieron altas.", " ".join([*why_es, note[1]]), src[1])))
    print(f"radon: {len(share)} ZIP codes with one share, {len(few)} with too few tests, {len(own)} whose numbers don't agree: {[x['key'] for x in own]}")
    return [m.fact("radon_share", "home", RADON, share,
                ({"zero": "No home radon test from this ZIP code was high.", "one": "About 1 in 100 home radon tests from this ZIP code was high.", "many": "About {n} in 100 home radon tests from this ZIP code were high."}, note[0], src[0]),
                ({"zero": "Ninguna de las pruebas de radón de casas de este código postal salió alta.", "one": "Más o menos 1 de cada 100 pruebas de radón de casas de este código postal salió alta.", "many": "Más o menos {n} de cada 100 pruebas de radón de casas de este código postal salieron altas."}, note[1], src[1])),
            m.fact("radon_few", "home", RADON, few,
                ({"one": "Only 1 home radon test from this ZIP code is on record, too few to say how common high radon is here.", "many": "Only {n} home radon tests from this ZIP code are on record, too few to say how common high radon is here."}, little[0], src[0]),
                ({"one": "Solo hay registro de 1 prueba de radón de casas de este código postal, muy poco para saber qué tan común es el radón alto aquí.", "many": "Solo hay registro de {n} pruebas de radón de casas de este código postal, muy pocas para saber qué tan común es el radón alto aquí."}, little[1], src[1])), *own]


# ---------- ground water
PAPER = {"212", "162", "153"}      # Las Vegas, Pahrump and Diamond Valley: over-appropriated on the State Engineer's slides of May 29, 2020


def basin_of():
    """{zip: (number, name)}: the watched basin under the point where the ZIP code area's people live."""
    import shapely
    rows = [{**r, "DesignatedBasin": str(r["DesignatedBasin"] or "No").strip().capitalize()} for r in NV.raw_json("basins.json") if r["g"]]      # a blank isn't a mark
    if odd := {r["DesignatedBasin"] for r in rows} - {"Yes", "No"}:
        sys.exit(f"basins: a word nobody has read the meaning of: {odd}")
    g = m.frame(NV, rows, ("BasinID", "BasinName", "SubAreaName", "DesignatedBasin"))
    pts = m.points([(z["zcta"], z["lat"], z["lon"]) for z in NV.load("zcta.json")["rows"]]).to_crs(NV.epsg)
    tree, out = shapely.STRtree(g.geometry.values), {}
    for z, p in zip(pts["id"], pts.geometry):
        hit = sorted(tree.query(p, predicate="intersects"))
        if hit and g["DesignatedBasin"].iloc[hit[0]] == "Yes":
            r = g.iloc[hit[0]]
            nm, sub = (x.title() if x.isupper() else x for x in (" ".join(str(r[c] or "").split()) for c in ("BasinName", "SubAreaName")))
            out[z] = (str(r["BasinID"]).strip(), nm + (f" ({sub})" if sub and sub != "None" else ""))
    return out


def basins():
    by, facts = {}, []
    for z, k in basin_of().items():
        by.setdefault(k, {})[z] = 1
    print(f"basins: {len(by)} watched basins with people of {sum(map(len, by.values()))} ZIP code areas over them")
    for (i, nm), z in sorted(by.items()):
        more = ("In 2020 the state's water engineer listed it among the basins where rights have been given out to more water than comes back each year. ", "En 2020, el ingeniero de aguas del estado la puso entre las cuencas donde se han dado derechos sobre más agua de la que vuelve cada año. ") if i in PAPER else ("", "")
        facts.append(m.fact(f"basin_{re.sub('[^0-9A-Za-z]', '', i)}", "well", BASIN_PAGE, z,
            (f"Most people here live over the {nm} groundwater basin, one the state watches more closely for pumping.", f"{more[0]}That is a legal mark. It doesn't say your well will run dry. If you have a well, measure how deep the water is once a year and write it down. We found no public count of home wells that went dry in Nevada.", "Nevada Division of Water Resources, designated basins."),
            (f"La mayoría de la gente aquí vive sobre la cuenca de agua subterránea {nm}, donde el estado vigila más de cerca cuánta agua se saca.", f"{more[1]}Eso es una marca legal. No dice que su pozo se va a secar. Si tiene un pozo, mida una vez al año a qué profundidad está el agua y anótelo. No encontramos una cuenta pública de pozos de casas que se hayan secado en Nevada.", "División de Recursos Hídricos de Nevada, cuencas designadas.")))
    return facts


# ---------- counts
def counted(name, rows, lat, lon):
    ok = m.usable(NV)
    pts = [(i, float(r[lat]), float(r[lon])) for i, r in enumerate(rows) if ok(r[lat], r[lon])]
    z = {c: len(v) for c, v in m.by_zip(NV, pts, REACH).items()}
    print(f"{name}: {len(rows):,}, {len(rows) - len(pts)} with no usable place, {len(pts) - sum(z.values())} in no ZIP code area, most in {sorted(z.items(), key=lambda x: -x[1])[:5]}")
    return z


OIL_WORDS, HOT_WORDS = {"Abandoned", "Drilling", "In Use", "Pending", "Plugged", "Shut-In", "Withdrawn"}, {"Abandoned", "Drilling", "In Use", "P&A", "Pending", "Shut-In"}


def wells():
    out = {}
    for name, words, kind in (("oil.json", OIL_WORDS, "Well_Type"), ("hot.json", HOT_WORDS, "WellType")):
        rows, seen = NV.raw_json(name), {}
        for r in rows:
            seen[(r["Status"], r[kind])] = seen.get((r["Status"], r[kind]), 0) + 1
        print(f"{name}: {seen}")
        if odd := {r["Status"] for r in rows} - words:
            sys.exit(f"{name}: a status nobody has read the meaning of: {odd}")
        out[name] = [r for r in rows if r["Status"] not in ("Pending", "Withdrawn") and r[kind] not in ("WW", "Dom")]      # never drilled, or a water well or a home's own hot well
    return out


def drilled():
    w = wells()
    src = ("Worked out by Ground Truth from Nevada Division of Minerals well lists.", "Calculado por Ground Truth con las listas de pozos de la División de Minerales de Nevada.")
    note = ("Most were test holes or are closed with cement. The list doesn't say if one leaks. If you see an old pipe or a hole on your land, keep children away and ask the Division of Minerals.",
            "La mayoría fueron perforaciones de prueba o están cerrados con cemento. La lista no dice si alguno tiene fugas. Si ve un tubo viejo o un hoyo en su terreno, mantenga lejos a los niños y pregunte a la División de Minerales.")
    closed = sum(r["Status"] in ("Plugged", "Abandoned") for r in w["oil.json"]) / max(1, len(w["oil.json"]))
    print(f"  oil and gas wells plugged or abandoned: {closed:.0%}")
    if closed < 0.6:
        sys.exit("'Most ... are closed' isn't true of this list any more: change that line first")
    return [m.fact("oil_wells", "nearby", MINERAL_PAGE, counted("oil and gas wells", w["oil.json"], "lat", "lon"),
                ({"one": "The state lists 1 oil or gas well drilled in this ZIP code area.", "many": "The state lists {n} oil or gas wells drilled in this ZIP code area."}, note[0], src[0]),
                ({"one": "El estado tiene en su lista 1 pozo de petróleo o gas perforado en la zona de este código postal.", "many": "El estado tiene en su lista {n} pozos de petróleo o gas perforados en la zona de este código postal."}, note[1], src[1])),
            m.fact("hot_wells", "nearby", MINERAL_PAGE, counted("geothermal wells", w["hot.json"], "lat", "lon"),
                ({"one": "The state lists 1 geothermal well here, drilled to find or use hot water deep in the ground.", "many": "The state lists {n} geothermal wells here, drilled to find or use hot water deep in the ground."}, "Many were only test holes. A home's own hot well isn't counted. Hot water from the ground can carry arsenic and other metals, so don't drink it.", src[0]),
                ({"one": "El estado tiene en su lista 1 pozo geotérmico aquí, perforado para buscar o usar agua caliente del subsuelo.", "many": "El estado tiene en su lista {n} pozos geotérmicos aquí, perforados para buscar o usar agua caliente del subsuelo."}, "Muchos fueron solo perforaciones de prueba. No se cuentan los pozos de agua caliente de una casa. El agua caliente del subsuelo puede traer arsénico y otros metales, así que no la tome.", src[1]))]


def open_sites():
    rows, seen = [{**r, "ClosureStatus": str(r["ClosureStatus"] or "").strip().upper()} for r in NV.raw_json("spills.json")], {}
    for r in rows:
        k = (r["ClosureStatus"], r["EventTypeCategory"])
        seen[k] = seen.get(k, 0) + 1
    print(f"spills and leaks, by the state's words: {seen}")
    if odd := {r["ClosureStatus"] for r in rows} - {"OPEN", "CLOSED"}:
        sys.exit(f"a status nobody has read the meaning of: {odd}")
    one = {}
    for i, r in enumerate(rows):
        if r["ClosureStatus"] == "OPEN":
            one.setdefault(str(r["AltSiteID"] or f"no number {i}").strip(), r)      # a place with three leaks counts once
    return list(one.values())


def spills():
    z = counted("places with an open leak or spill", open_sites(), "Lat_Decdeg", "Long_Decdeg")
    return [m.fact("spills_open", "nearby", SPILL_PAGE, z,
        ({"one": "The state has 1 place in this ZIP code area with a leak or spill cleanup still open.", "many": "The state has {n} places in this ZIP code area with a leak or spill cleanup still open."},
         "Many are fuel tanks at gas stations. Open means the state hasn't finished with it, not that people nearby are being harmed. If you use a well close to one, ask the state if it could reach your water. The state's page lets you look up each one.", f"Counted by Ground Truth from {NDEP[0]}, Bureau of Corrective Actions."),
        ({"one": "El estado tiene 1 lugar en la zona de este código postal con la limpieza de una fuga o derrame todavía abierta.", "many": "El estado tiene {n} lugares en la zona de este código postal con la limpieza de una fuga o derrame todavía abierta."},
         "Muchos son tanques de combustible de gasolineras. Abierta quiere decir que el estado no ha terminado, no que le esté haciendo daño a la gente cercana. Si usa un pozo cerca de uno, pregunte al estado si podría llegar a su agua. En la página del estado puede buscar cada uno.", f"Contado por Ground Truth con datos de la {NDEP[1]}, oficina de Acciones Correctivas."))]


def soil():
    rows = NV.raw_json("soil.json")
    print(f"Clark County soil zone: {len(rows)} areas, kinds {sorted({str(r['SoilType']) for r in rows})[:8]}, last changed {sorted({r['LastUpdate'] for r in rows if r['LastUpdate']})[-2:]}")
    s = m.share(NV, m.frame(NV, rows))
    z = {c: 1 for c, v in s.items() if v >= 0.05}
    print(f"  {len(z)} ZIP code areas with 5% or more in it, most {sorted(((round(v, 2), c) for c, v in s.items()), reverse=True)[:8]}")
    return [m.fact("soil_zone", "home", SINK_PAGE, z,
        ("Part of this ZIP code area is in Clark County's zone for extra soil checks, near faults or places where the ground has sunk.", "It is a rule for new buildings, not a sign that your home is sinking, and many sound homes are in it. New cracks in walls, floors or the yard that keep growing are a reason to call a licensed engineer. Before you buy, ask the seller about cracks and soil reports.", "Worked out by Ground Truth from Clark County's soils guideline map."),
        ("Una parte de la zona de este código postal está en el área del condado de Clark que exige más estudios del suelo, cerca de fallas o de lugares donde el terreno se ha hundido.", "Es una regla para construir, no una señal de que su casa se hunda, y ahí hay muchas casas en buen estado. Si ve grietas nuevas en paredes, pisos o el patio que siguen creciendo, llame a un ingeniero con licencia. Antes de comprar, pregunte al vendedor por grietas y estudios del suelo.", "Calculado por Ground Truth con el mapa de suelos del condado de Clark."))]


# ---------- air
def air():
    rows, zs, y, out = NV.raw_json("monitors.json"), NV.load("zcta.json")["rows"], m.AQS_YEAR, []
    for key, en, es, note_en, note_es in (
        ("ozone_days", "the federal 8-hour level for ozone (0.070 parts per million)", "el nivel federal de 8 horas para el ozono (0.070 partes por millón)",
         "Ozone, or smog, builds up on hot, sunny afternoons and can make breathing hard. On those days, do hard outdoor work or play in the morning.", "El ozono, o smog, se forma en las tardes calurosas y soleadas y puede dificultar la respiración. Esos días, haga afuera por la mañana el trabajo pesado y los juegos."),
        ("pm10_days", "the federal one-day level for dust and other coarse particles (150 µg/m³ of PM10)", "el nivel federal de un día para el polvo y otras partículas gruesas (150 µg/m³ de PM10)",
         "This count includes dust storm days. Dust can change a lot from one mile to the next.", "Esta cuenta incluye los días con tormentas de polvo. El polvo puede cambiar mucho de una milla a otra.")):
        v = {z: round(x) for z, x in m.nearest(zs, m.monitors(rows, key), AIR_MILES).items()}
        print(f"  {key}: {len(v)} of {len(zs)} ZIP code areas have a monitor within {AIR_MILES} miles, the most days {max(v.values(), default=0)}")
        if v:
            out.append(m.fact(key, "air", m.AQS_PAGE, v,
                ({"zero": f"At the closest monitor, no day in {y} was over {en}.", "one": f"At the closest monitor, 1 day in {y} was over {en}.", "many": f"At the closest monitor, {{n}} days in {y} were over {en}."}, note_en, f"EPA Air Quality System, closest monitor within {AIR_MILES} miles."),
                ({"zero": f"En el monitor más cercano, ningún día de {y} superó {es}.", "one": f"En el monitor más cercano, 1 día de {y} superó {es}.", "many": f"En el monitor más cercano, {{n}} días de {y} superaron {es}."}, note_es, f"Air Quality System de la EPA, monitor más cercano a {AIR_MILES} millas o menos.")))
    return out


def build():
    note_file("build-faults.json").unlink(missing_ok=True)
    day = NV.day().name
    src = lambda n, u: {"name": n, "url": u, "pulled": day}
    FAULTS.clear()
    gone = {f["part"] for f in faults_so_far() if f["level"] == "OUT"}
    facts = []
    for name in PARTS:
        if name in gone:
            print(f"{name.upper()} LEFT OUT: its download or its reading failed, see faults.json")
            continue
        got, why = tried(globals()[name])
        if why:
            print(f"{name.upper()} LEFT OUT: {why}")
            fault("OUT", name, why)
        elif not [f for f in got if f and f["zips"]]:
            fault("SHORT", name, "not one line for any ZIP code")
        facts += got or []
    facts = m.write(NV, facts, [], [src("NDEP, water systems out of compliance, third quarter of 2026", LIST_PDF), src("NDEP, public wells by hexagon", HEX), src("NDEP, PFAS sampling results", PFAS), src("University of Nevada, Reno Extension, radon tests by ZIP code", RADON),
        src("Nevada Division of Water Resources, designated basins", BASINS), src("Nevada Division of Minerals, oil and gas wells", OIL), src("Nevada Division of Minerals, geothermal wells", HOT), src("NDEP, Bureau of Corrective Actions, release events", SPILLS),
        src("Clark County, soils guideline", SOIL), src(f"EPA Air Quality System, yearly monitor file {m.AQS_YEAR}", m.AQS)],
        f"From lists read on {day}. Nevada shows public wells only as hexagons about 3 miles across, so a system can be listed in more than one ZIP code area. Counts are of points inside each ZIP code area, or within half a mile of it.")
    print(f"{len(facts)} lines, {len({z for f in facts for z in f['zips']})} ZIP code areas have at least one")
    basin = [f for f in facts if f["key"].startswith("basin_")]
    m.tell([f for f in facts if f not in basin] + basin[:2] + [f for f in basin if f["key"] == "basin_212"])
    note_file("build-faults.json").write_text(json.dumps(FAULTS, ensure_ascii=False, indent=1), encoding="utf-8")
    tell_faults("BUILD DONE")


# ---------- check: other code
def check_counts(f, zs):
    ok, bad = m.usable(NV), []
    oil = [x for x in NV.raw_json("oil.json") if x["Status"] in ("Abandoned", "Drilling", "In Use", "Plugged", "Shut-In") and x["Well_Type"] != "WW"] if "drilled" not in LEFT else []
    hot = [x for x in NV.raw_json("hot.json") if x["Status"] in ("Abandoned", "Drilling", "In Use", "P&A", "Shut-In") and x["WellType"] != "Dom"] if "drilled" not in LEFT else []
    spill = {}
    for i, x in enumerate(NV.raw_json("spills.json") if "spills" not in LEFT else []):
        if str(x["ClosureStatus"]).strip().upper() == "OPEN":
            spill.setdefault(str(x["AltSiteID"] or f"no number {i}").strip(), x)
    for part, key, rows, lat, lon in (("drilled", "oil_wells", oil, "lat", "lon"), ("drilled", "hot_wells", hot, "lat", "lon"), ("spills", "spills_open", list(spill.values()), "Lat_Decdeg", "Long_Decdeg")):
        if part in LEFT:
            continue
        # the build's own rule, inside or within half a mile of the closest area, by other code
        pts = [(float(x[lat]), float(x[lon])) for x in rows if ok(x[lat], x[lon])]
        bad += m.differ(key, f.get(key, {"zips": {}})["zips"], m.recount(NV, pts, REACH))
    return bad


def check_limits(f, zs):
    # the state's list: every row has a line, or was named as having no place
    rows, bad = list(csv.DictReader((Path(__file__).resolve().parent / "nv-state-list.csv").open(encoding="utf-8", newline=""))), []
    want = {("fault_" if x["what"] == "fault" else "over_") + x["pwsid"] for x in rows}
    got = {k for k in f if k.startswith(("fault_", "over_"))}
    print(f"state list: {len(rows)} rows, {len(got)} lines; no place for {sorted(want - got)}")
    if len(want - got) > 8:
        print("LOOK: more than eight without a place. Systems that buy their water aren't on the state's map of wells")
    if got - want or len(want - got) > 20 or len(rows) != 42:
        bad.append(f"the state's list and the lines differ: only in lines {sorted(got - want)}, no line for {sorted(want - got)}")
    for k in got:
        if len(f[k]["zips"]) > 12:
            bad.append(f"{k} is in {len(f[k]['zips'])} ZIP code areas")
    return bad


def check_pfas(f, zs):
    top, bad = {}, []      # by hand again
    for x in NV.raw_json("pfas.json"):
        if x["pwsid"] and x["sample_date"] is not None:
            top[x["pwsid"].strip()] = max(top.get(x["pwsid"].strip(), 0), float(x["concentration"] or 0))
    p = {k[5:] for k in f if k.startswith("pfas_") and k != "pfas_under"}
    if low := [k for k in p if top.get(k, 0) < 4]:
        bad.append(f"PFAS named without a sample at 4 ppt: {low}")
    print(f"PFAS: {sorted(k for k, v in top.items() if v >= 4)} at 4 ppt or more, {sorted(p)} in the report")
    return bad


def check_radon(f, zs):
    bad = []
    # radon, straight from the saved pages: every ZIP code has one line, and every count on the pages fits in it
    said, s = {}, {}
    for k, x in f.items():
        if k.startswith("radon_"):
            for z, v in x["zips"].items():
                said.setdefault(z, []).append((k, v, [int(q) for q in re.findall(r"\d+", x["en"]["one"].split(" in 100")[0])]))
    for page in NV.raw_json("radon.json")["pages"].values():
        for z, rows in page["zips"].items():
            s.setdefault(z, []).extend(r for r in rows if r[0])
    if (want := {z for z, v in s.items() if v and z in zs}) != set(said):
        bad.append(f"radon: tests but no line in {sorted(want - set(said))}, a line but no tests in {sorted(set(said) - want)}")
    for z, lines in said.items():
        if len(lines) > 1:
            bad.append(f"two radon lines for {z}: {[k for k, _, _ in lines]}")
        k, v, numbers = lines[0]
        big = [100 * r[2] / r[0] for r in s.get(z, []) if r[0] >= 10]
        if k in ("radon_few", f"radon_counts_{z}"):
            if big or (k == "radon_few" and {r[0] for r in s.get(z, [])} != {v}):
                bad.append(f"radon {z}: {k}, but the pages have {s.get(z)}")
            continue
        lo, hi = (v, v) if k == "radon_share" else (numbers[0], numbers[-1])
        if not big or min(big) < lo - 1 or max(big) > hi + 1 or (lo == 0) != (min(big, default=0) == 0) or not lo <= hi <= 100:
            bad.append(f"radon {z}: {lo} to {hi} in the file, the pages have {s.get(z)}")
    return bad


def check_basins(f, zs):
    bad = []
    for z, k, yes in (("89101", "basin_212", True), ("89048", "basin_162", True), ("89406", "basin_101", True), ("89101", "basin_162", False)):      # places everyone knows
        if z in zs and (z in f.get(k, {"zips": {}})["zips"]) != yes:
            bad.append(f"{k} {'is missing' if yes else 'should not be'} in {z}")
    if twice := [z for z in zs if sum(z in x["zips"] for k, x in f.items() if k.startswith("basin_")) > 1]:
        bad.append(f"two basins for one ZIP code: {twice[:5]}")
    return bad


def check_soil(f, zs):
    here, bad = f.get("soil_zone", {"zips": {}})["zips"], []
    if out := sorted(z for z in here if "clark" not in str(zs[z]["county_name"]).lower()):
        bad.append(f"the soil zone is outside Clark County: {out}")
    if not here:
        bad.append("the soil zone is in no ZIP code")
    if "89030" not in here:
        print("LOOK: the soil zone isn't in 89030, where Windsor Park has sunk")
    return bad


LEFT = set()


def check():
    """Ends with PASS, with NOT WHOLE (what is there is right, but a part is missing or short), or with FAIL. Every step runs, whatever the one before it found."""
    gaps = not_whole()
    LEFT.clear()
    LEFT.update(f["part"] for f in gaps if f["level"] == "OUT")
    got, why = tried(m.plain_checks, NV, ("OwnerCurrent", "FACILITYADDRESS", "sample_point_name", "WellName"))
    if why:
        sys.exit(f"FAIL\nthe file of lines can't be read: {why}")
    bad, f = got
    bad = m.only_our_phones(NV, bad, {OFFICE})
    zs = {z["zcta"]: z for z in NV.load("zcta.json")["rows"]}
    for part, step in ((None, check_counts), ("limits", check_limits), ("pfas", check_pfas), ("radon", check_radon), ("basins", check_basins), ("soil", check_soil)):
        if part in LEFT:
            print(f"{part}: left out, so not checked")
            continue
        more_bad, why = tried(step, f, zs)
        bad += more_bad or []
        if why:
            bad.append(f"{step.__name__} stopped: {why}")
    for g in gaps:
        print(f"{g['level']} | {g['part']} | {g['at'] or 'no page'} | {g['what'][:300]}")
    print("\n".join(["FAIL", *bad]) if bad else f"NOT WHOLE: {len(gaps)} faults, in {sorted({g['part'] for g in gaps})}. The rest is right" if gaps else "PASS")
    sys.exit(1 if bad else 3 if gaps else 0)


# ---------- all of it on the real data, in a folder of its own
def look(folder, studies=None):
    """Tries places, build and check, and the two looks, on what fetch saved. Writes only in the folder, stops at nothing, and names all it found at the end."""
    import subprocess
    here = Path(folder)
    here.mkdir(parents=True, exist_ok=True)
    table_, real = here / "NV.csv", NV.out
    table_.write_bytes((t.HERE / "pipeline-us" / "places" / "NV.csv").read_bytes())
    NV.out, found = here / "local", []
    try:
        for name, step, a in (("places", places, (table_,)), ("build", build, ()), ("check", check, ())):
            said = io.StringIO()
            with contextlib.redirect_stdout(said):
                _, why = tried(step, *a)
            text = said.getvalue()
            (here / f"{name}.txt").write_text(text + (f"\n{why}\n" if why else ""), encoding="utf-8")
            lines = [x.strip() for x in text.splitlines() if re.search(r"LOOK|LEFT OUT|NO PLACE|Wrong: [1-9]|OUT \||SHORT \|", x)]
            if name == "check":      # everything after FAIL is a fault
                lines += [x for x in text[text.rfind("FAIL"):].splitlines()] if "FAIL" in text else []
                lines.append("check says " + next((x for x in reversed(text.splitlines()) if x.startswith(("PASS", "NOT WHOLE", "FAIL"))), "nothing"))
            found.append((name, lines + ([why] if why and why not in ("0", "1", "3", "None") else [])))
    finally:
        NV.out = real
    site = NV.site
    for name, args in (("military", [site]), *([("study_reach", [studies, site / "zcta.json", site / "towns.json"])] if studies else [])):
        r = subprocess.run([sys.executable, "-I", str(HERE / f"{name}.py"), *map(str, args)], capture_output=True, text=True)
        (here / f"{name}.txt").write_text(r.stdout + r.stderr, encoding="utf-8")
        found.append((name, [x.strip() for x in r.stdout.splitlines() if re.search(r"LOOK(?!: none)|NO ZIP CODE SHOWS", x)] + ([f"it stopped: {(r.stderr.strip().splitlines() or ['no reason given'])[-1][:400]}"] if r.returncode else [])))
    print(f"ALL THAT WAS FOUND ON THE REAL DATA (each step's whole output is in {here}):")
    for f in faults_so_far():
        print(f"  reading | {f['level']} | {f['part']} | {f['at'] or 'no page'} | {f['what'][:300]}")
    for name, lines in found:
        for x in lines or ["nothing"]:
            print(f"  {name} | {x[:700]}")
    print("LOOK DONE. Nothing outside the folder was written, but for build-faults.json beside the downloads")


def app(dest):
    if gaps := not_whole():
        sys.exit(f"NOT WHOLE, so nothing goes into the app: {[(g['level'], g['part'], g['what'][:120]) for g in gaps]}")
    m.to_app(NV, dest)


if __name__ == "__main__":
    {"fetch": fetch, "read": lambda: fetch(ask=False), "look": look, "build": build, "check": check, "places": places, "app": app}[sys.argv[1]](*sys.argv[2:])
