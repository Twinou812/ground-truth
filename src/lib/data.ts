// Loads one state's data files from this same website. The browser downloads the
// whole state at once, and every science card for the reader's language, so the
// files it asks for are the same whatever place in that state is looked up. The web
// host sees the visitor's internet address and which state, but not the place.
// Nothing here is kept on the device: saved.ts does that, only when someone asks.
import { addWords } from "./i18n";
import { NOT_SHOWN, tooSmall } from "./states";
import type {
  DataCenter,
  Meta,
  ScienceCard,
  StateBundle,
  Superfund,
  TriFacility,
  WaterSystem,
  WellCell,
  Zcta,
  ZctaHazards,
  ZctaWater,
  WaterLimit,
  PfasResult,
  FloodClaims,
  Town,
  WaterGrade,
  Study,
  UraniumMine,
  Fire,
  ZctaLands,
  StateLocal,
  LocalSiteGroup,
  LocalFact,
  OlderViolation,
  FilesDiffer,
} from "./types";
import { asOpen } from "./violations";
import type { FeatureCollection, Geometry } from "geojson";
import { feature as topoFeature } from "topojson-client";
import type { GeometryCollection, Topology } from "topojson-specification";

type Rows<T> = { meta?: Meta; rows: T[] };

/** Files that came from the copy a person saved (sw.js marks them), and the day each was put together. */
const savedFiles = new Map<string, string | null>();

async function getJson<T>(path: string): Promise<T> {
  // Ask the server whether the file changed (a tiny reply when it hasn't), so
  // people never keep seeing old data after an update.
  savedFiles.delete(path);
  const res = await fetch(path, { cache: "no-cache" });
  if (!res.ok) throw new Error(`Could not load ${path} (${res.status})`);
  const body = (await res.json()) as T;
  const built = (body as { meta?: Meta } | null)?.meta?.built;
  if (res.headers?.get("X-Saved-Copy")) savedFiles.set(path, typeof built === "string" ? built : null);
  return body;
}

/** Whether any of this state's data came from the saved copy, and the newest day that data was put together. */
function savedCopy(state: string): { built: string | null } | null {
  const days = [...savedFiles].filter(([p]) => p.startsWith(`/data/${state}/`)).map(([, d]) => d);
  return days.length ? { built: days.filter((d): d is string => !!d && /^\d{4}-\d{2}-\d{2}/.test(d)).sort().pop() ?? null } : null;
}

/** Fetch a file, or return a fallback when it is missing (so one missing layer
 * never breaks the whole report). */
async function getOptional<T>(path: string, fallback: T): Promise<T> {
  try {
    return await getJson<T>(path);
  } catch {
    return fallback;
  }
}

/** Like getOptional, but writes down which layer didn't load, so the report
 * says "this part didn't load" instead of a false "nothing found". */
async function getLayer<T>(path: string, name: string, missing: string[], fallback: T): Promise<T> {
  try {
    return await getJson<T>(path);
  } catch {
    missing.push(name);
    return fallback;
  }
}

/** Keeps a cached download only if it worked, so "try again" really tries again. */
function cacheUnlessFailed<K, V>(map: Map<K, Promise<V>>, key: K, make: () => Promise<V>, failed?: (v: V) => boolean) {
  if (!map.has(key)) {
    const p = make();
    map.set(key, p);
    p.then(
      (v) => {
        if (failed?.(v)) map.delete(key);
      },
      () => map.delete(key),
    );
  }
  return map.get(key)!;
}

const num = (x: unknown) => (typeof x === "number" && Number.isFinite(x) ? x : null);
const list = <T,>(x: unknown): T[] => (Array.isArray(x) ? (x as T[]) : []);
const hasPlace = (r: { lat?: unknown; lon?: unknown }) => num(r?.lat) !== null && num(r?.lon) !== null;

const bundles = new Map<string, Promise<StateBundle>>();

/** Kept while the page is open, but not when part of it didn't load or came from the saved copy: then the next lookup asks for
 * the newest again. */
export function loadState(state: string): Promise<StateBundle> {
  return cacheUnlessFailed(bundles, state.toUpperCase(), () => fetchState(state.toUpperCase()), (b) => b.missing.length > 0 || !!b.saved);
}

async function fetchState(state: string): Promise<StateBundle> {
  const base = `/data/${state}`;
  const empty = { rows: [] };
  const missing: string[] = [];
  const localWait = getLayer<StateLocal | null>(`/data/local/${state}.json`, "local", missing, null).then((l) => {
    if (!l) return null;
    const ok: StateLocal = { ...l, state, links: l.links ?? {}, notes: list(l.notes), layers: list(l.layers), cards: list(l.cards), extra_cards: list(l.extra_cards), studies: list(l.studies) };
    if (l.words?.en && l.words.es) addWords(state, l.words);
    return ok;
  });
  const [zcta, water, zctaWater, wells, facilities, hazards, limits, pfas, flood] = await Promise.all([
    getJson<Rows<Zcta>>(`${base}/zcta.json`),
    getLayer<Rows<WaterSystem>>(`${base}/water-systems.json`, "water", missing, empty),
    getLayer<Rows<ZctaWater>>(`${base}/zcta-water.json`, "water", missing, empty),
    getLayer<Rows<WellCell>>(`${base}/wells-grid.json`, "wells", missing, empty),
    getLayer<{ meta?: Meta; tri: TriFacility[]; superfund: Superfund[]; data_centers: DataCenter[]; uranium_mines?: UraniumMine[] }>(
      `${base}/facilities.json`,
      "facilities",
      missing,
      { tri: [], superfund: [], data_centers: [] },
    ),
    getLayer<Rows<ZctaHazards>>(`${base}/zcta-hazards.json`, "hazards", missing, empty),
    getLayer<Rows<WaterLimit>>(`${base}/water-limits.json`, "limits", missing, empty),
    getLayer<Rows<PfasResult>>(`${base}/pfas.json`, "pfas", missing, empty),
    getLayer<Rows<FloodClaims>>(`${base}/flood-claims.json`, "flood", missing, empty),
  ]);
  // What this state has of its own: wording, links, notes, studies, and which of the files below exist. Without it the
  // report still works, in the wording every state shares, and says a part didn't load.
  const local = await localWait;
  const has = (layer: string) => !!local?.layers.includes(layer);
  const layer = <T,>(name: string, file: string, fallback: T) => (has(name) ? getLayer<T>(`${base}/${file}`, name, missing, fallback) : Promise.resolve(undefined));
  const [grades, fires, oilGas, lands, sites, facts, neighbors] = await Promise.all([
    layer<Rows<WaterGrade>>("grades", "water-grades.json", empty),
    layer<{ meta?: Meta; fires: Fire[]; rows: { zcta: string; fires: number[] }[] }>("fires", "fires.json", { fires: [], rows: [] }),
    layer<Rows<{ zcta: string; wells: number }>>("oilgas", "oil-gas.json", empty),
    layer<Rows<ZctaLands>>("lands", "lands.json", empty),
    layer<{ meta?: Meta; groups?: LocalSiteGroup[] }>("sites", "local-sites.json", {}),
    layer<{ meta?: Meta; facts?: LocalFact[] }>("facts", "local-facts.json", {}),
    layer<{ systems?: WaterSystem[]; zctas?: ZctaWater[]; pfas?: PfasResult[] }>("neighbors", "neighbors.json", {}),
  ]);
  const meta: Record<string, Meta> = {
    zcta: zcta.meta ?? {},
    water: water.meta ?? {},
    zctaWater: zctaWater.meta ?? {},
    wells: wells.meta ?? {},
    facilities: facilities.meta ?? {},
    hazards: hazards.meta ?? {},
    limits: limits.meta ?? {},
    pfas: pfas.meta ?? {},
    flood: flood.meta ?? {},
    ...(grades?.meta ? { grades: grades.meta } : {}),
    ...(fires ? { fires: fires.meta ?? {} } : {}),
    ...(oilGas ? { oilGas: oilGas.meta ?? {} } : {}),
    ...(lands ? { lands: lands.meta ?? {} } : {}),
    ...(sites ? { sites: sites.meta ?? {} } : {}),
    ...(facts ? { facts: facts.meta ?? {} } : {}),
  };
  // Tidy the rows so one odd value can't break the page: ZIPs as text, numbers
  // that are really numbers, lists that are really lists, places with a location.
  const zctas = list<Zcta>(zcta.rows)
    .filter(hasPlace)
    .map((z) => ({ ...z, zcta: String(z.zcta).padStart(5, "0") }));
  const tidyOlder = (rows: unknown) => list<OlderViolation>(rows).filter((v) => typeof v?.contaminant === "string" && num(v.n) !== null)
    .map((v) => ({ ...v, from: typeof v.from === "string" ? v.from : null, to: typeof v.to === "string" ? v.to : null }));
  const tidyWater = (rows: unknown) => list<WaterSystem>(rows).map((w) => ({
    ...w,
    population: num(w.population) ?? 0,
    // Only digits and a leading + survive, so a phone can only ever dial.
    // Very small systems (500 people or fewer) often list an owner's own phone,
    // so theirs isn't shown: the report says so, and gives the state's drinking water office.
    phone: tooSmall(num(w.population) ?? 0) ? null : typeof w.phone === "string" && /^\+?[0-9]{10,15}$/.test(w.phone.replace(/[^0-9+]/g, "")) && !NOT_SHOWN.has(w.phone.replace(/[^0-9]/g, "")) ? w.phone.replace(/[^0-9+]/g, "") : null,
    name: typeof w.name === "string" && w.name ? w.name : String(w.pwsid),
    // The contaminant's name is read as text everywhere (lowercased, matched), so make sure it is.
    violations_5y: asOpen(list<WaterSystem["violations_5y"][number]>(w.violations_5y)
      .filter((v) => v && typeof v.begin === "string")
      .map((v) => (typeof v.contaminant === "string" ? v : { ...v, contaminant: String(v.contaminant ?? "—") })), list<FilesDiffer>(w.differs)),
    ...(w.older ? { older: { open: tidyOlder(w.older.open), past: tidyOlder(w.older.past) } } : {}),
  }));
  const waterRows = tidyWater(water.rows);
  const tidyZips = (rows: unknown) => list<ZctaWater>(rows).map((r) => ({ ...r, zcta: String(r.zcta).padStart(5, "0"), systems: list<ZctaWater["systems"][number]>(r.systems) }));
  const zw = tidyZips(zctaWater.rows);
  const wellRows = list<WellCell>(wells.rows)
    .filter(hasPlace)
    .map((c) => ({ ...c, aquifers: list<string>(c.aquifers) }));
  const tri = list<TriFacility>(facilities.tri)
    .filter(hasPlace)
    .map((f) => ({ ...f, total_onsite_lbs: num(f.total_onsite_lbs) ?? 0, top_chemicals: list<TriFacility["top_chemicals"][number]>(f.top_chemicals) }));
  const hz = list<ZctaHazards>(hazards.rows).map((h) => ({
    ...h,
    zcta: String(h.zcta).padStart(5, "0"),
    pm25: list<{ year: number; value: number }>(h.pm25).filter((p) => num(p?.value) !== null && num(p?.year) !== null),
    pm25_days_over_35: list<{ year: number; days: number }>(h.pm25_days_over_35).filter((p) => num(p?.days) !== null && num(p?.year) !== null),
  }));
  return {
    state,
    local: local ?? undefined,
    studies: list<Study>(local?.studies).filter(
      (s) => s?.state === state && typeof s.url === "string" && /^https:\/\//.test(s.url) && list<Study["places"][number]>(s.places).some(hasPlace) && !!s.en && !!s.es,
    ),
    grades: list<WaterGrade>(grades?.rows).filter((g) => typeof g?.pwsid === "string" && typeof g?.grade === "string" && /^[A-F]$/.test(g.grade)),
    mines: list<UraniumMine>(facilities.uranium_mines).filter(hasPlace),
    fires: fires && {
      fires: list<Fire>(fires.fires).filter((f) => typeof f?.name === "string" && num(f?.year) !== null).map((f) => ({ ...f, rings: list<[number, number][]>(f.rings) })),
      byZip: list<{ zcta: string; fires: number[] }>(fires.rows).map((r) => ({ zcta: String(r.zcta), fires: list<number>(r.fires) })),
    },
    oilGas: oilGas && list<{ zcta: string; wells: number }>(oilGas.rows).filter((r) => num(r?.wells) !== null).map((r) => ({ ...r, zcta: String(r.zcta) })),
    oilGasUnknown: list<string>((oilGas?.meta as { unknown_counties?: string[] } | undefined)?.unknown_counties),
    oilGasPart: (oilGas?.meta as { unknown_zips?: Record<string, string> } | undefined)?.unknown_zips ?? {},
    lands: lands && list<ZctaLands>(lands.rows).map((r) => ({ zcta: String(r.zcta), lands: list<ZctaLands["lands"][number]>(r.lands).filter((l) => typeof l?.name === "string") })),
    sites: list<LocalSiteGroup>(sites?.groups).map((g) => ({ ...g, sites: list<LocalSiteGroup["sites"][number]>(g.sites).filter(hasPlace) })),
    facts: list<LocalFact>(facts?.facts).filter((f) => !!f?.zips && !!f.en && !!f.es),
    zctas,
    water: waterRows,
    zctaWater: zw,
    wells: wellRows,
    tri,
    superfund: list<Superfund>(facilities.superfund).filter(hasPlace),
    dataCenters: list<DataCenter>(facilities.data_centers).filter(hasPlace),
    hazards: hz,
    limits: list<WaterLimit>(limits.rows).filter((l) => typeof l?.pwsid === "string" && typeof l?.reported === "string"),
    neighbors: neighbors && { water: tidyWater(neighbors.systems).filter((w) => typeof w.state === "string" && w.state !== state), zctaWater: tidyZips(neighbors.zctas) },
    pfas: [...list<PfasResult>(pfas.rows), ...list<PfasResult>(neighbors?.pfas)]
      .filter((r) => typeof r?.pwsid === "string")
      .map((r) => ({ ...r, samples: num(r.samples) ?? 0, pfoa_max_ppt: num(r.pfoa_max_ppt), pfos_max_ppt: num(r.pfos_max_ppt), any_found: r.any_found === true })),
    flood: list<FloodClaims>(flood.rows)
      .filter((r) => num(r?.claims) !== null)
      .map((r) => ({ ...r, zcta: String(r.zcta).padStart(5, "0") })),
    meta,
    missing: [...new Set(missing)],
    saved: savedCopy(state),
    sample: Object.values(meta).some((m) => m.sample),
  };
}

/** Reads a shapes file that may be TopoJSON (smaller) or plain GeoJSON. */
export function asFeatures<P>(raw: unknown, objectName: string): FeatureCollection<Geometry, P> | null {
  if (!raw || typeof raw !== "object") return null;
  const r = raw as { type?: string; objects?: Record<string, unknown> };
  if (r.type === "Topology" && r.objects?.[objectName]) {
    const fc = topoFeature(raw as Topology, r.objects[objectName] as GeometryCollection) as unknown as FeatureCollection<Geometry, P>;
    return fc && fc.type === "FeatureCollection" && Array.isArray(fc.features) ? fc : null;
  }
  if (r.type === "FeatureCollection" && Array.isArray((raw as FeatureCollection).features)) return raw as FeatureCollection<Geometry, P>;
  return null;
}

const boundaries = new Map<string, Promise<FeatureCollection<Geometry, { pwsid: string }> | null>>();

/** Water system service areas. Only needed when someone drops a pin.
 * water-boundaries.json (TopoJSON, object "water") or water-boundaries.geojson. */
export function loadWaterBoundaries(state: string) {
  const base = `/data/${state.toUpperCase()}`;
  return cacheUnlessFailed(
    boundaries,
    base,
    () =>
      getOptional<unknown>(`${base}/water-boundaries.json`, null).then(async (topo) => {
        const fromTopo = asFeatures<{ pwsid: string }>(topo, "water");
        if (fromTopo) return fromTopo;
        return asFeatures<{ pwsid: string }>(await getOptional<unknown>(`${base}/water-boundaries.geojson`, null), "water");
      }),
    (v) => v === null,
  );
}

const zctaShapes = new Map<string, Promise<FeatureCollection<Geometry, { zcta: string }> | null>>();

/** ZIP code area outlines, so a map pin lands in the ZIP that contains it.
 * Only loaded when someone drops a pin. TopoJSON (object "zcta") or GeoJSON. */
export function loadZctaShapes(state: string) {
  const path = `/data/${state.toUpperCase()}/zcta-shapes.json`;
  return cacheUnlessFailed(
    zctaShapes,
    path,
    () => getOptional<unknown>(path, null).then((raw) => asFeatures<{ zcta: string }>(raw, "zcta")),
    (v) => v === null,
  );
}

export type LandShapes = { land: FeatureCollection<Geometry, { name: string }> | null; chapter: FeatureCollection<Geometry, { cid: string; name: string }> | null };
const landShapes = new Map<string, Promise<LandShapes | null>>();

/** Tribal land outlines, and Navajo Nation chapters where there are any. Only loaded when someone drops a pin, and only for a
 * state that has the file. */
export function loadLandShapes(b: StateBundle): Promise<LandShapes | null> {
  if (!b.local?.layers.includes("land_shapes")) return Promise.resolve(null);
  const path = `/data/${b.local.state}/lands-shapes.json`;
  return cacheUnlessFailed(
    landShapes,
    path,
    () =>
      getOptional<{ land?: unknown; chapter?: unknown } | null>(path, null).then((raw) =>
        raw ? { land: asFeatures<{ name: string }>(raw.land, "land"), chapter: asFeatures<{ cid: string; name: string }>(raw.chapter, "chapter") } : null,
      ),
    (v) => v === null,
  );
}

export type OilGasPoints = { lat: number[]; lon: number[] };
const oilGasPoints = new Map<string, Promise<OilGasPoints | null>>();

/** Active oil and gas well spots, degrees x 10,000, sorted by latitude. Only loaded when someone drops a pin. */
export function loadOilGasPoints(b: StateBundle): Promise<OilGasPoints | null> {
  if (!b.local?.layers.includes("oilgas_points")) return Promise.resolve(null);
  const path = `/data/${b.local.state}/oil-gas-points.json`;
  return cacheUnlessFailed(
    oilGasPoints,
    path,
    () => getOptional<OilGasPoints | null>(path, null).then((p) => (p && Array.isArray(p.lat) && Array.isArray(p.lon) && p.lat.length === p.lon.length ? p : null)),
    (v) => v === null,
  );
}

const counties = new Map<string, Promise<FeatureCollection<Geometry, { fips: string; name: string }>>>();

const towns = new Map<string, Promise<Town[]>>();
/** Every town in the state, in one file, so picking one tells no one which. A
 * missing file just means no town list, not a broken page. */
export function loadTowns(state: string) {
  const path = `/data/${state.toUpperCase()}/towns.json`;
  return cacheUnlessFailed(towns, path, async () => {
    const f = await getJson<{ rows?: Town[] }>(path);
    return list<Town>(f.rows).filter(
      (r) => typeof r?.name === "string" && r.name.length > 0 && Number.isFinite(r.lat) && Number.isFinite(r.lon),
    );
  });
}

export function loadCounties(state: string) {
  const path = `/data/${state.toUpperCase()}/counties.json`;
  return cacheUnlessFailed(counties, path, () => getJson<FeatureCollection<Geometry, { fips: string; name: string }>>(path));
}

type CardSet = Map<string, { card: ScienceCard; english: boolean }>;
const cardSets = new Map<string, Promise<CardSet>>();

/** Every science card in one language, in one file (made at build time by scripts/bundle-cards.mjs): the same science in
 * every state, with this state's own steps and phone numbers. Spanish falls back to English card by card. */
export function loadAllCards(lang: "en" | "es", state: string) {
  const file = `all.${state}.${lang}.json`;
  return cacheUnlessFailed(cardSets, file, async () => {
    const rows = await getJson<{ cards: (ScienceCard & { english?: boolean })[] }>(`/data/cards/${file}`);
    const m: CardSet = new Map();
    for (const c of list<ScienceCard & { english?: boolean }>(rows.cards)) m.set(c.id, { card: c, english: !!c.english });
    return m;
  });
}

/** Loads a science card in the reader's language, falling back to English. */
export async function loadCard(id: string, lang: "en" | "es", state: string) {
  const set = await loadAllCards(lang, state).catch(() => null);
  const hit = set?.get(id);
  return hit ? { card: hit.card as ScienceCard | null, english: hit.english } : { card: null as ScienceCard | null, english: false };
}

type StateOutlines = FeatureCollection<Geometry, { name: string }>;
let usStates: Promise<StateOutlines | null> | null = null;

/** Every state's and territory's outline, only for "Use where I am" before a state is picked. */
export function loadUsStates() {
  usStates ??= getJson<unknown>("/data/us-states.json").then((raw) => asFeatures<{ name: string }>(raw, "states"));
  usStates.catch(() => (usStates = null));
  return usStates;
}
