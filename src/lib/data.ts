// Loads one state's data files from this same website. The browser downloads the
// whole state at once, and every science card for the reader's language, so the
// files it asks for are the same whatever place is looked up. The web host sees
// the visitor's internet address, as for any website, but not the place.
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
} from "./types";
import type { FeatureCollection, Geometry } from "geojson";
import { feature as topoFeature } from "topojson-client";
import type { GeometryCollection, Topology } from "topojson-specification";

type Rows<T> = { meta?: Meta; rows: T[] };

async function getJson<T>(path: string): Promise<T> {
  // Ask the server whether the file changed (a tiny reply when it hasn't), so
  // people never keep seeing old data after an update.
  const res = await fetch(path, { cache: "no-cache" });
  if (!res.ok) throw new Error(`Could not load ${path} (${res.status})`);
  return (await res.json()) as T;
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

export function loadState(state: string): Promise<StateBundle> {
  return cacheUnlessFailed(bundles, state.toUpperCase(), () => fetchState(state.toUpperCase()), (b) => b.missing.length > 0);
}

async function fetchState(state: string): Promise<StateBundle> {
  const base = `/data/${state}`;
  const empty = { rows: [] };
  const missing: string[] = [];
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
  // Studies for every state are in one small file; keep this state's.
  const studies = await getJson<{ rows?: Study[] }>(`/data/studies.json`).catch(() => ({ rows: [] as Study[] }));
  // Only Louisiana grades its water systems; a missing grades file just means no grades shown.
  const grades = state === "LA" ? await getJson<Rows<WaterGrade>>(`${base}/water-grades.json`).catch(() => empty as Rows<WaterGrade>) : (empty as Rows<WaterGrade>);
  // New Mexico's own layers. A missing one is named, so the report never shows a false "none".
  const nm = state === "NM";
  const [fires, oilGas, lands] = await Promise.all([
    nm ? getLayer<{ meta?: Meta; fires: Fire[]; rows: { zcta: string; fires: number[] }[] }>(`${base}/fires.json`, "fires", missing, { fires: [], rows: [] }) : { fires: [] as Fire[], rows: [] as { zcta: string; fires: number[] }[], meta: undefined },
    nm ? getLayer<Rows<{ zcta: string; wells: number }>>(`${base}/oil-gas.json`, "oilgas", missing, empty) : (empty as Rows<{ zcta: string; wells: number }>),
    nm ? getOptional<Rows<ZctaLands>>(`${base}/lands.json`, empty) : (empty as Rows<ZctaLands>),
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
    ...(nm ? { fires: fires.meta ?? {}, oilGas: oilGas.meta ?? {}, lands: lands.meta ?? {} } : {}),
  };
  // Tidy the rows so one odd value can't break the page: ZIPs as text, numbers
  // that are really numbers, lists that are really lists, places with a location.
  const zctas = list<Zcta>(zcta.rows)
    .filter(hasPlace)
    .map((z) => ({ ...z, zcta: String(z.zcta).padStart(5, "0") }));
  const waterRows = list<WaterSystem>(water.rows).map((w) => ({
    ...w,
    population: num(w.population) ?? 0,
    // Only digits and a leading + survive, so a phone can only ever dial.
    // Very small systems (500 people or fewer) often list an owner's own phone,
    // so theirs isn't shown: the water bill or the state has it.
    phone: (num(w.population) ?? 0) <= 500 ? null : typeof w.phone === "string" && /^\+?[0-9]{10,15}$/.test(w.phone.replace(/[^0-9+]/g, "")) ? w.phone.replace(/[^0-9+]/g, "") : null,
    name: typeof w.name === "string" && w.name ? w.name : String(w.pwsid),
    // The contaminant's name is read as text everywhere (lowercased, matched), so make sure it is.
    violations_5y: list<WaterSystem["violations_5y"][number]>(w.violations_5y)
      .filter((v) => v && typeof v.begin === "string")
      .map((v) => (typeof v.contaminant === "string" ? v : { ...v, contaminant: String(v.contaminant ?? "—") })),
  }));
  const zw = list<ZctaWater>(zctaWater.rows).map((r) => ({ ...r, zcta: String(r.zcta).padStart(5, "0"), systems: list<ZctaWater["systems"][number]>(r.systems) }));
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
    studies: list<Study>(studies.rows).filter(
      (s) => s?.state === state && typeof s.url === "string" && /^https:\/\//.test(s.url) && list<Study["places"][number]>(s.places).some(hasPlace) && !!s.en && !!s.es,
    ),
    grades: list<WaterGrade>(grades.rows).filter((g) => typeof g?.pwsid === "string" && typeof g?.grade === "string" && /^[A-F]$/.test(g.grade)),
    mines: list<UraniumMine>(facilities.uranium_mines).filter(hasPlace),
    fires: {
      fires: list<Fire>(fires.fires).filter((f) => typeof f?.name === "string" && num(f?.year) !== null).map((f) => ({ ...f, rings: list<[number, number][]>(f.rings) })),
      byZip: list<{ zcta: string; fires: number[] }>(fires.rows).map((r) => ({ zcta: String(r.zcta), fires: list<number>(r.fires) })),
    },
    oilGas: list<{ zcta: string; wells: number }>(oilGas.rows).filter((r) => num(r?.wells) !== null).map((r) => ({ ...r, zcta: String(r.zcta) })),
    lands: list<ZctaLands>(lands.rows).map((r) => ({ zcta: String(r.zcta), lands: list<ZctaLands["lands"][number]>(r.lands).filter((l) => typeof l?.name === "string") })),
    zctas,
    water: waterRows,
    zctaWater: zw,
    wells: wellRows,
    tri,
    superfund: list<Superfund>(facilities.superfund).filter(hasPlace),
    dataCenters: list<DataCenter>(facilities.data_centers).filter(hasPlace),
    hazards: hz,
    limits: list<WaterLimit>(limits.rows).filter((l) => typeof l?.pwsid === "string" && typeof l?.reported === "string"),
    pfas: list<PfasResult>(pfas.rows)
      .filter((r) => typeof r?.pwsid === "string")
      .map((r) => ({ ...r, samples: num(r.samples) ?? 0, pfoa_max_ppt: num(r.pfoa_max_ppt), pfos_max_ppt: num(r.pfos_max_ppt), any_found: r.any_found === true })),
    flood: list<FloodClaims>(flood.rows)
      .filter((r) => num(r?.claims) !== null)
      .map((r) => ({ ...r, zcta: String(r.zcta).padStart(5, "0") })),
    meta,
    missing: [...new Set(missing)],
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

/** Tribal land and Navajo Nation chapter outlines (New Mexico). Only loaded when someone drops a pin. */
export function loadLandShapes(state: string): Promise<LandShapes | null> {
  if (state.toUpperCase() !== "NM") return Promise.resolve(null);
  const path = `/data/NM/lands-shapes.json`;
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

/** Active oil and gas well spots (New Mexico), degrees x 10,000, sorted by latitude. Only loaded when someone drops a pin. */
export function loadOilGasPoints(state: string): Promise<OilGasPoints | null> {
  if (state.toUpperCase() !== "NM") return Promise.resolve(null);
  const path = `/data/NM/oil-gas-points.json`;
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

/** Every science card in one language, in one file (made at build time by
 * scripts/bundle-cards.mjs). Spanish falls back to English card by card. */
export function loadAllCards(lang: "en" | "es", state = "TX") {
  // Other states' cards are the same science with that state's own local steps and phone numbers.
  const file = state === "TX" ? `all.${lang}.json` : `all.${state}.${lang}.json`;
  return cacheUnlessFailed(cardSets, file, async () => {
    const rows = await getJson<{ cards: (ScienceCard & { english?: boolean })[] }>(`/data/cards/${file}`);
    const m: CardSet = new Map();
    for (const c of list<ScienceCard & { english?: boolean }>(rows.cards)) m.set(c.id, { card: c, english: !!c.english });
    return m;
  });
}

/** Loads a science card in the reader's language, falling back to English. */
export async function loadCard(id: string, lang: "en" | "es" = "en", state = "TX") {
  const set = await loadAllCards(lang, state).catch(() => null);
  const hit = set?.get(id);
  return hit ? { card: hit.card as ScienceCard | null, english: hit.english } : { card: null as ScienceCard | null, english: false };
}
