// Turns a ZIP code or a map pin into the facts for a report. Runs only in the
// visitor's browser: the ZIP and the pin never leave their device.
import { fishHere, type FishHere } from "./fish";
import { featureContains } from "./inside";
import { newestQuarterEnd } from "./violations";
import { needsLook } from "./actions";
import { advisedSystems, namedIn, systemNotices, type SystemNotice } from "./headlines";
import { numberCounty, tribalOverseer } from "./states";
import { sellsOn } from "./wholesalers";
import type { Feature, FeatureCollection, Geometry } from "geojson";
import type { LandShapes, OilGasPoints } from "./data";
import type {
  DataCenter,
  Fire,
  LandKind,
  LocalFact,
  LocalSiteGroup,
  StateBundle,
  StateNote,
  Superfund,
  TriFacility,
  UraniumMine,
  WaterSystem,
  WellCell,
  WellStat,
  Zcta,
  ZctaHazards,
} from "./types";

export const MILES_NEARBY = 3; // factories and Superfund sites

/** EPA's lead action level: 15 ppb, dropping to 10 ppb on Nov 1, 2027
 * (2024 Lead and Copper Rule Improvements). */
export function leadActionLevel(today = new Date()) {
  return today >= new Date(2027, 10, 1) ? 10 : 15;
}
export const MILES_DATA_CENTERS = 10;
/** Oil and gas wells and burned areas around a map pin. */
export const MILES_CLOSE = 1;
export const KM_WELL_CELL = 12;
/** Below this many homes, a ZIP's housing-age shares are too noisy to show. */
export const MIN_HOUSING_UNITS = 50; // well-data grid cells are about 10 km across

export interface Place {
  kind: "zip" | "pin";
  zip?: string;
  /** The ZIP code that was typed, where the report is for another one: the area its town is in (box.ts). elsewhere: the typed one has an area too, but not where the town is. */
  asked?: { zip: string; town: string; elsewhere: boolean };
  lat: number;
  lon: number;
}

export interface Report {
  /** "TX", "LA" and so on. */
  state: string;
  /** The state's own links and lists of what it has; null when they didn't load. */
  local: import("./types").StateLocal | null;
  place: Place;
  zcta: Zcta | null;
  /** How the ZIP was found: typed, the area the pin is inside, or only the
   * nearest center (used only when ZIP outlines couldn't load). */
  zctaHow: "zip" | "inside" | "nearest" | null;
  /** For a pin outside every ZIP area: the closest ZIP, named in a note only.
   * Its ZIP-wide data (housing, heat, air) is NOT used for the pin. */
  outsideZipNear: string | null;
  /** For a pin: true when the service-area map loaded and the spot is in none. */
  outsideWaterAreas: boolean;
  /** How many water systems were left off the list (4 are shown, plus any matched by community and any town's own). */
  waterMore: number;
  /** The systems left off the list, by name. */
  waterOthers: NamedSystem[];
  /** This county's systems that nothing ties to a ZIP code, so no ZIP's list can have them. */
  unplaced: NamedSystem[];
  /** Systems that nothing ties even to a county: every report in the state names them. */
  nowhere: NamedSystem[];
  /** The last day of the newest quarter this state's violation records cover (YYYY-MM-DD). */
  newestQuarter: string | null;
  /** The closest old uranium mill site within 10 miles, or in the ZIP code area, whose cleanup is one reason wells are tested. */
  nearestMill: { name: string; miles: number } | null;
  /** Layers that didn't load, so their sections say so instead of "none". */
  missing: string[];
  /** Set when this was drawn from the copy saved on the device. */
  saved: { built: string | null } | null;
  /** Per listed system: what it told the state about limiting water use, and its PFAS tests. */
  limits: Record<string, import("./types").WaterLimit>;
  /** Studies that sampled within their stated distance of this place. */
  studies: import("./types").Study[];
  /** The state's yearly A–F grade for each listed system, where the state gives one. */
  grades: Record<string, import("./types").WaterGrade>;
  pfas: Record<string, import("./types").PfasResult>;
  /** Flood insurance claims for this ZIP area (ZIP lookups and pins inside a ZIP area only). */
  floodClaims: import("./types").FloodClaims | null;
  /** Newest build date across the data files (YYYY-MM-DD), shown so people can judge how fresh it is. */
  dataBuilt: string | null;
  /** Where each data layer came from (sources, dates), for the source lines. */
  meta: Record<string, import("./types").Meta>;
  countyName: string | null;
  water: { system: WaterSystem; how: "pin" | "overlap" | "zip_listed" | "county" | "community"; share?: number; atSpot?: boolean; places?: string[]; places_es?: string[]; people?: number; inside?: number; rank?: number; open?: boolean }[];
  /** What the water list covers: the spot itself, the ZIP, the ZIP when the
   * spot is outside every mapped service area, or the county when the ZIP
   * has none on record. Null when the list is empty. */
  waterScope: "spot" | "zip" | "zip_near" | "county" | "community" | null;
  /** Nearest grid cell with real well tests, within KM_WELL_CELL. */
  well: WellCell | null;
  /** USGS arsenic model for the nearest cell that has it (may be a cell with no tests). */
  arsenicModelP: number | null;
  /** Nearest first. For a ZIP code: in its area, or within 3 miles of its middle. For a pin: within 3 miles of it. */
  tri: (TriFacility & { miles: number })[];
  /** True when a list has a site that is neither in this ZIP code area nor near its middle, but near its edge on land with no ZIP code area. */
  nearOutside: boolean;
  superfund: (Superfund & { miles: number })[];
  dataCenters: (DataCenter & { miles: number })[];
  /** Data centers tied to Anthropic in this county, or by a town whose middle is within 10 miles, and which of the two matched. */
  namedDataCenters: (import("./types").NamedDataCenter & { how: { county: string } | { town: string } })[];
  /** This county, when the data center card names a site or plan there. */
  dataCenterCard: string | null;
  /** The day we looked for those, and the day our copy of the volunteer map was made. */
  dataCentersChecked: string | null;
  dataCentersMap: string | null;
  hazards: ZctaHazards | null;
  mines: (UraniumMine & { miles: number })[];
  /** The state has a list of old uranium mines, so the report can speak of them even where none is near. */
  hasMines: boolean;
  /** Active oil and gas wells: in the ZIP area, or within a mile of a pin. Null when not known. */
  oilGas: { wells: number; around: "zip" | "pin"; /** Only the part of the ZIP area outside this county, which has no records. */ outside?: string } | null;
  /** Fires of 300 acres or more since 2021 that burned in the ZIP area, or at or within a mile of the pin. */
  fires: Omit<Fire, "rings">[];
  /** Tribal land the pin is on, or that is in the ZIP area, and what kind of area the Census Bureau calls it. */
  lands: { name: string; kind: LandKind }[];
  /** Whether `lands` speaks of the spot itself or of the ZIP area around it. */
  landsOf: "pin" | "zip";
  /** What the state's own report says about this place, by section. */
  notes: StateNote[];
  /** Places on the state's own maps that are close by. */
  sites: (Omit<LocalSiteGroup, "sites"> & { near: { name?: string | null; miles: number; /** How many of that name are at that distance. */ n: number; fish?: { en: string; es: string } }[]; more: number })[];
  /** Fish the state says nobody should eat, from the waters here. */
  fish: FishHere[];
  /** Numbers from the state's own records for this ZIP code area. */
  /** What the state's own list has open on a water system (a boil water notice, a limit it is over), by its number. */
  notices: Record<string, SystemNotice>;
  /** The systems the state's own notes give advice on, by number. */
  advice: ReturnType<typeof advisedSystems>;
  facts: (Omit<LocalFact, "zips" | "part"> & { n: number; partOnly?: boolean })[];
  /** The Navajo Nation chapter the pin is in. */
  chapter: string | null;
}

/** A system the report only names, with its violations so they can be read there too. */
export type NamedSystem = Pick<WaterSystem, "pwsid" | "name" | "violations_5y" | "older" | "envirofacts" | "differs" | "state" | "over" | "state_reports">;

/** The Census Bureau has areas two or more nations share, named for all of them ("Miami Tribe of Oklahoma and Peoria Tribe
 * of Indians of Oklahoma"). Beside each nation's own area, that says every name twice. Here every nation is named once: an
 * area goes, the longest name first, when all of its nations are named by the areas that stay. */
export function withoutRepeats<T extends { name: string }>(lands: T[]): T[] {
  const nations = (l: T) => l.name.split(/, | and /);
  let stay = lands;
  for (const l of [...lands].sort((a, b) => b.name.length - a.name.length)) {
    const rest = stay.filter((o) => o !== l);
    const named = new Set(rest.flatMap(nations));
    if (nations(l).every((x) => named.has(x))) stay = rest;
  }
  return stay;
}

export function milesBetween(aLat: number, aLon: number, bLat: number, bLon: number) {
  const R = 3958.8;
  const toRad = (d: number) => (d * Math.PI) / 180;
  const dLat = toRad(bLat - aLat);
  const dLon = toRad(bLon - aLon);
  const h =
    Math.sin(dLat / 2) ** 2 + Math.cos(toRad(aLat)) * Math.cos(toRad(bLat)) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

export function isZip(text: string) {
  return /^\d{5}$/.test(text.trim());
}

export function findZcta(bundle: StateBundle, zip: string) {
  return bundle.zctas.find((z) => z.zcta === zip) ?? null;
}

export function nearestZcta(bundle: StateBundle, lat: number, lon: number) {
  let best: Zcta | null = null;
  let bestD = Infinity;
  for (const z of bundle.zctas) {
    const d = milesBetween(lat, lon, z.lat, z.lon);
    if (d < bestD) {
      bestD = d;
      best = z;
    }
  }
  return best;
}

/** Rows within so many miles of a spot, nearest first, and any whose id is in `also` however far they are. */
function within<T extends { lat: number; lon: number; id?: string | null }>(rows: T[], lat: number, lon: number, miles: number, also?: Set<string>) {
  return rows
    .map((r) => ({ ...r, miles: milesBetween(lat, lon, r.lat, r.lon) }))
    .filter((r) => r.miles <= miles || (!!r.id && !!also?.has(r.id)))
    .sort((a, b) => a.miles - b.miles);
}

const countyKey = (name: string | null | undefined) => (name ?? "").toLowerCase().replace(/\s+county$/, "").trim();

/** With no system matched, the county's own are listed, but only those this near: from the place to the middle of the closest ZIP code area the
 * system is in. Some counties are bigger than whole states, and nobody drinks from a system 100 miles away. A state can set less (county_miles). */
export const COUNTY_MILES = 40;

/** The ZIP codes whose main county is this one, in number order. */
export function zipsInCounty(bundle: Pick<StateBundle, "zctas">, county: string): string[] {
  const key = countyKey(county);
  if (!key) return [];
  return bundle.zctas
    .filter((z) => countyKey(z.county_name) === key)
    .map((z) => z.zcta)
    .sort();
}

export function countyAt(
  counties: FeatureCollection<Geometry, { fips: string; name: string }>,
  lat: number,
  lon: number,
) {
  const hit = counties.features.find((f) => featureContains(f as Feature, lon, lat));
  return hit ? hit.properties.name : null;
}

/** "CITY OF X", "TOWN OF X", "X, VILLAGE OF": a town's own system, which people know by name. */
const isTown = (name: string) => /\b(city|town|village) of\b/i.test(name);

/** The systems to show: every one with something to look at, and otherwise the first 4 from the maps, and with them the ones matched by community, 8 in all (a community
 * match always gets at least 4 places, because no map gives it a share of the ZIP code), and every city's, town's or
 * village's own: a town covers little land, so in a big ZIP area it would fall behind rural systems.
 * The order stays the same. */
function toShow(water: Report["water"], look: (s: WaterSystem) => boolean) {
  const room = 8 - Math.min(4, water.filter((w) => w.how !== "community").length);
  let mapped = 0;
  let community = 0;
  const fits = (w: Report["water"][number]) => (w.how === "community" ? ++community <= room || isTown(w.system.name) : ++mapped <= 4 || (w.how !== "county" && isTown(w.system.name)));
  return water.filter((w) => fits(w) || look(w.system));
}

const byName = (list: WaterSystem[]): NamedSystem[] => list.map(({ pwsid, name, violations_5y, older, envirofacts, differs, state, over, state_reports }) => ({ pwsid, name, violations_5y, ...(older ? { older } : {}), ...(envirofacts ? { envirofacts } : {}), ...(differs ? { differs } : {}), ...(state ? { state } : {}), ...(over?.length ? { over } : {}), ...(state_reports ? { state_reports } : {}) })).sort((a, b) => a.name.localeCompare(b.name));

/** Systems that serve people and are in no ZIP area's list, where they could be: this county's, by their number (Texas and
 * Louisiana) or by the county in EPA's record, or on Navajo Nation land when EPA gives none. `nowhere` has the ones no record
 * ties to any county. */
function noZip(b: StateBundle, zcta: Zcta | null): { unplaced: NamedSystem[]; nowhere: NamedSystem[] } {
  if (!zcta) return { unplaced: [], nowhere: [] };
  const navajo = !!b.lands?.find((l) => l.zcta === zcta.zcta)?.lands.some((l) => l.name === "Navajo Nation");
  // One tied by hand to a single ZIP area is still named for the rest of its county, when its number gives the county. In its own area it's on the list.
  const placed = new Set(b.zctaWater.flatMap((r) => r.systems.filter((s) => !(s.match === "zip_listed" && s.places && numberCounty(s.pwsid)) || r.zcta === zcta.zcta).map((s) => s.pwsid)));
  const unplaced: WaterSystem[] = [];
  const nowhere: WaterSystem[] = [];
  for (const w of b.water) {
    if (w.population <= 0 || placed.has(w.pwsid)) continue;
    const byNumber = numberCounty(w.pwsid);
    const isNN = w.pwsid.startsWith("NN");
    if (byNumber ? byNumber === String(zcta.county_fips) : w.counties_served?.length ? w.counties_served.some((c) => countyKey(c) === countyKey(zcta.county_name)) : isNN && navajo) unplaced.push(w);
    // A Navajo system with no county is named near Navajo land; when that layer didn't load, better on every report than on none.
    else if (!byNumber && !w.counties_served?.length && (!isNN || b.missing.includes("lands"))) nowhere.push(w);
  }
  return { unplaced: byName(unplaced), nowhere: byName(nowhere) };
}

/** Miles from a spot to the nearest edge of an outline, on a flat map (fine over a few miles). */
function milesToRing(lat: number, lon: number, ring: [number, number][]) {
  const kx = 69.172 * Math.cos((lat * Math.PI) / 180);
  const ky = 69.0;
  let best = Infinity;
  for (let i = 1; i < ring.length; i++) {
    const ax = (ring[i - 1][0] - lon) * kx, ay = (ring[i - 1][1] - lat) * ky;
    const bx = (ring[i][0] - lon) * kx, by = (ring[i][1] - lat) * ky;
    const dx = bx - ax, dy = by - ay;
    const len = dx * dx + dy * dy;
    const u = len ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / len)) : 0;
    best = Math.min(best, Math.hypot(ax + u * dx, ay + u * dy));
  }
  return best;
}

/** True when the spot is inside a fire's outline or within `miles` of it. */
export function nearFire(f: Fire, lat: number, lon: number, miles: number) {
  return f.rings.some(
    (r) => featureContains({ type: "Feature", properties: {}, geometry: { type: "Polygon", coordinates: [r] } }, lon, lat) || milesToRing(lat, lon, r) <= miles,
  );
}

/** Wells within `miles` of a spot. Points are degrees x 10,000, sorted by latitude. */
export function countWells(p: OilGasPoints, lat: number, lon: number, miles: number) {
  const lo = (lat - miles / 69) * 1e4 - 5;
  const hi = (lat + miles / 69) * 1e4 + 5;
  let a = 0;
  let b = p.lat.length;
  while (a < b) {
    const m = (a + b) >> 1;
    if (p.lat[m] < lo) a = m + 1;
    else b = m;
  }
  let n = 0;
  for (let i = a; i < p.lat.length && p.lat[i] <= hi; i++) if (milesBetween(lat, lon, p.lat[i] / 1e4, p.lon[i] / 1e4) <= miles) n++;
  return n;
}

export function buildReport(
  bundle: StateBundle,
  place: Place,
  opts: {
    boundaries?: FeatureCollection<Geometry, { pwsid: string }> | null;
    countyName?: string | null;
    zctaShapes?: FeatureCollection<Geometry, { zcta: string }> | null;
    landShapes?: LandShapes | null;
    oilGasPoints?: OilGasPoints | null;
  } = {},
): Report {
  let zcta: Zcta | null = null;
  let zctaHow: Report["zctaHow"] = null;
  let outsideZipNear: string | null = null;
  if (place.kind === "zip" && place.zip) {
    zcta = findZcta(bundle, place.zip);
    zctaHow = zcta ? "zip" : null;
  } else {
    const hit = opts.zctaShapes?.features.find((f) => featureContains(f as Feature, place.lon, place.lat));
    if (hit) zcta = findZcta(bundle, hit.properties.zcta);
    if (zcta) zctaHow = "inside";
    else if (opts.zctaShapes) {
      // Some rural land is in no ZIP area. Borrowing a far-off ZIP's numbers
      // would mislead, so the pin gets only its own data, plus a note.
      outsideZipNear = nearestZcta(bundle, place.lat, place.lon)?.zcta ?? null;
    } else {
      // Outlines couldn't load: use the nearest ZIP center, and the report says so.
      zcta = nearestZcta(bundle, place.lat, place.lon);
      zctaHow = zcta ? "nearest" : null;
    }
  }
  // Tribal land: where the pin is, or what the ZIP area holds.
  const on = <P,>(fc?: FeatureCollection<Geometry, P> | null) => fc?.features.find((f) => featureContains(f as Feature, place.lon, place.lat))?.properties ?? null;
  const zipLands = zcta ? (bundle.lands?.find((l) => l.zcta === zcta.zcta)?.lands ?? []) : [];
  const pinLand = place.kind === "pin" ? on(opts.landShapes?.land)?.name ?? null : null;
  const pinChapter = place.kind === "pin" ? on(opts.landShapes?.chapter) : null;
  const byId = new Map(bundle.water.map((w) => [w.pwsid, w]));
  const newestQuarter = newestQuarterEnd(bundle.water);
  const limitOf = new Set((bundle.limits ?? []).map((l) => l.pwsid));
  const pfasOf = new Map((bundle.pfas ?? []).map((p) => [p.pwsid, p]));
  const notices = systemNotices(bundle.facts ?? []);
  const advice = advisedSystems(bundle.local?.notes ?? []);
  const look = (s: WaterSystem) => limitOf.has(s.pwsid) || needsLook(s, newestQuarter, null, pfasOf.get(s.pwsid), notices[s.pwsid], advice[s.pwsid]);

  const water: Report["water"] = [];
  const pinWithAreas = place.kind === "pin" && !!opts.boundaries;
  // Inside at least one service area, even one we have no record for.
  let inAnyArea = false;
  const atSpot: WaterSystem[] = [];
  if (pinWithAreas && opts.boundaries) {
    for (const f of opts.boundaries.features) {
      if (featureContains(f as Feature, place.lon, place.lat)) {
        inAnyArea = true;
        const sys = byId.get(f.properties?.pwsid);
        if (sys && !atSpot.includes(sys)) atSpot.push(sys);
      }
    }
  }
  // Otherwise list the systems that overlap the ZIP: for ZIP lookups, for pins
  // when the area map couldn't load or the area has no record, and also for a
  // pin outside every mapped area (service-area maps are rough at the edges,
  // so "no water system here" would often be wrong; the report says the exact
  // spot didn't match and names the ZIP's systems instead).
  // A map pick and a ZIP lookup in the same ZIP list the same systems: the
  // ZIP's systems, with the one whose mapped area covers the spot first.
  const slivers: WaterSystem[] = [];
  // Systems from across the state line that serve part of this ZIP area.
  const across: Report["water"] = (bundle.neighbors?.zctaWater.find((r) => r.zcta === zcta?.zcta)?.systems ?? []).flatMap((s) => {
    const system = bundle.neighbors?.water.find((w) => w.pwsid === s.pwsid);
    return system ? [{ system, how: "overlap" as const, share: s.share }] : [];
  });
  // One that covers less than a tenth doesn't stand in for a ZIP's own list: with nothing else there, the county's systems are shown too.
  const edge = across.every((w) => (w.share ?? 0) < 0.1);
  if (zcta) {
    const row = bundle.zctaWater.find((r) => r.zcta === zcta.zcta);
    for (const s of row?.systems ?? []) {
      const sys = byId.get(s.pwsid);
      if (!sys) continue;
      if (s.match === "community") water.push({ system: sys, how: "community", places: s.places, places_es: s.places_es });
      else water.push({ system: sys, how: s.match === "zip_listed" ? "zip_listed" : "overlap", share: s.share, ...(s.places ? { places: s.places, places_es: s.places_es } : {}), ...(s.people ? { people: s.people } : {}), ...(s.inside !== undefined ? { inside: s.inside } : {}), ...(s.rank !== undefined ? { rank: s.rank } : {}), ...(s.open ? { open: true } : {}) });
    }
    if (water.length || !edge) water.push(...across);
    // A town covers little of a ZIP area's land and can hold many of its people. So its own system goes by the share of the people who live in the town, where that says more.
    // Where most of the area's people live in the town, it goes first: a rural system's district can cover all the farmland around the town, and few of the homes.
    // Where the people inside each mapped area were counted, that count decides alone: land says little about homes.
    // Where one mapped area lies inside another, each person counts once for that order, for the smaller area (rank).
    const part = (w: Report["water"][number]) => w.rank ?? w.inside ?? ((w.people ?? 0) >= 0.5 ? 1 + w.people! : Math.max(w.share ?? 0, w.people ?? 0));
    water.sort((a, b) => part(b) - part(a) || (b.people ?? 0) - (a.people ?? 0));
    // Systems EPA's map leaves out are matched by community. Where most of the ZIP area is Navajo Nation land,
    // or the pin is on it, they go first: the ones for the pin's own chapter, then the ones serving most people.
    const mostly = place.kind === "pin" && opts.landShapes ? pinLand === "Navajo Nation" : (zipLands.find((l) => l.name === "Navajo Nation")?.share ?? 0) >= 0.5;
    if (water.some((w) => w.how === "community")) {
      const own = new Set((row?.systems ?? []).filter((s) => pinChapter && s.chapters?.includes(pinChapter.cid)).map((s) => s.pwsid));
      const rank = (w: Report["water"][number]) => (w.how !== "community" ? 1 : own.has(w.system.pwsid) ? -1 : mostly ? 0 : 2);
      water.sort((a, b) => rank(a) - rank(b) || part(b) - part(a) || (a.how === "community" ? (b.system.population ?? 0) - (a.system.population ?? 0) : 0));
    }
    // A city's own system matched by its name goes first when no mapped system covers a tenth of the ZIP area
    // and none on the map carries the city's name.
    if (!mostly && Math.max(0, ...water.map((w) => (sellsOn(w.system) ? 0 : part(w)))) < 0.1) {
      const named = (w: Report["water"][number]) => (w.places?.[0] ?? "").toUpperCase();
      const own = (w: Report["water"][number]) =>
        w.how === "community" && !tribalOverseer(w.system.pwsid) && w.system.name.toUpperCase().includes(named(w)) && !water.some((o) => o.how !== "community" && o.system.name.toUpperCase().includes(named(w))) ? 0 : 1;
      water.sort((a, b) => own(a) - own(b));
    }
    // One that mostly sells its water to other systems, or serves nobody itself by EPA's count, comes after the ones that serve homes here, however much land the map gives it. (A map
    // pick that only its area holds still starts with it.)
    water.sort((a, b) => Number(sellsOn(a.system)) - Number(sellsOn(b.system)));
    // Slivers (under 1% of the ZIP, by land and by the people who live in a town) aren't shown in full when a bigger system is there, except a town's own and any with something to look at; they are named under the list.
    if (water.some((w) => !sellsOn(w.system) && part(w) >= 0.01)) {
      for (let i = water.length - 1; i >= 0; i--) if (water[i].how === "overlap" && part(water[i]) < 0.01 && !atSpot.includes(water[i].system) && !isTown(water[i].system.name) && !look(water[i].system)) slivers.push(...water.splice(i, 1).map((w) => w.system));
    }
  }
  atSpot.sort((a, b) => Number(sellsOn(a)) - Number(sellsOn(b)));
  // The systems covering the spot go first, marked; one the ZIP list missed is added.
  for (const sys of atSpot.slice().reverse()) {
    const i = water.findIndex((w) => w.system.pwsid === sys.pwsid);
    const item = i >= 0 ? water.splice(i, 1)[0] : { system: sys, how: "pin" as const };
    water.unshift({ ...item, atSpot: true });
  }
  // Still none: the systems that serve the county, the ones covering the most of it first.
  const county = opts.countyName ?? zcta?.county_name ?? null;
  let countyList = false;
  if (water.length === 0 && county) {
    const key = county.toLowerCase().replace(/\s+county$/, "");
    const inCounty = new Map(bundle.zctas.filter((z) => (z.county_name ?? "").toLowerCase().replace(/\s+county$/, "") === key).map((z) => [z.zcta, milesBetween(place.lat, place.lon, z.lat, z.lon)]));
    const reach = bundle.local?.county_miles ?? COUNTY_MILES;
    // A big system next door can overlap the edge of one ZIP here, so keep a
    // system only if the records say it serves this county, or (when they
    // don't list counties) if it covers a real part of one of its ZIPs.
    const norm = (c: unknown) => String(typeof c === "object" && c ? (c as { name?: string }).name ?? "" : c ?? "").toLowerCase().replace(/\s+county$/, "").trim();
    const best = new Map<string, number>();
    // How much of the county each system covers: its shares added up over the county's ZIPs.
    const covers = new Map<string, number>();
    const miles = new Map<string, number>();
    for (const r of bundle.zctaWater) {
      if (!inCounty.has(r.zcta)) continue;
      for (const s of r.systems) {
        // It was tied by hand to that ZIP area alone: it says nothing of the rest of the county.
        if (s.match === "zip_listed" && s.places) continue;
        const share = s.match === "zip_listed" || s.match === "community" ? 1 : s.share ?? 0;
        best.set(s.pwsid, Math.max(best.get(s.pwsid) ?? 0, share));
        miles.set(s.pwsid, Math.min(miles.get(s.pwsid) ?? Infinity, inCounty.get(r.zcta)!));
        // Matched by community, so nothing is known of how much land it covers: it never leads the county list.
        covers.set(s.pwsid, (covers.get(s.pwsid) ?? 0) + (s.match === "community" ? 0 : share));
      }
    }
    for (const [pwsid, share] of best) {
      const sys = byId.get(pwsid);
      if (!sys || miles.get(pwsid)! > reach || bundle.local?.own_place_only?.includes(pwsid)) continue;
      const listed = sys.counties ?? sys.counties_served;
      const serves = Array.isArray(listed) && listed.length ? listed.some((c) => norm(c) === key) : share >= 0.1;
      if (serves) water.push({ system: sys, how: "county" });
    }
    // A big system next door that reaches into one ZIP here doesn't lead the list.
    water.sort(
      (a, b) =>
        (covers.get(b.system.pwsid) ?? 0) - (covers.get(a.system.pwsid) ?? 0) ||
        (b.system.population ?? 0) - (a.system.population ?? 0),
    );
    countyList = water.length > 0;
  }
  if (edge && across.length && !water.some((w) => w.system.state) && !slivers.some((s) => s.state)) water.unshift(...across);
  // Here too, one that serves few homes itself, or none, comes after the ones that do.
  if (countyList) water.sort((a, b) => Number(sellsOn(a.system)) - Number(sellsOn(b.system)));
  // Only when the spot is truly in no service area: a spot inside an area whose
  // system we have no record for isn't "likely on a well".
  // The map holds this state's service areas only, so near a neighbor's system it can't say that the spot is in none.
  const outsideWaterAreas = pinWithAreas && !inAnyArea && !across.length;
  const waterScope: Report["waterScope"] =
    water.length === 0 ? null : countyList ? "county" : water[0].atSpot ? "spot" : bundle.local?.community_intro !== false && water.some((w) => w.how === "community") ? "community" : outsideWaterAreas ? "zip_near" : "zip";

  // Real tests beat a model: use the nearest cell that has well tests, and
  // take the arsenic model from the nearest cell that has it.
  let well: WellCell | null = null;
  let wellD = Infinity;
  let model: number | null = null;
  let modelD = Infinity;
  for (const c of bundle.wells) {
    const km = milesBetween(place.lat, place.lon, c.lat, c.lon) * 1.609;
    const tested = !!(c.arsenic || c.fluoride || c.nitrate || c.sulfate || c.uranium);
    if (tested && km < wellD) {
      wellD = km;
      well = c;
    }
    if (c.arsenic_model_p != null && km < modelD) {
      modelD = km;
      model = c.arsenic_model_p;
    }
  }
  if (wellD > KM_WELL_CELL) well = null;
  if (modelD > KM_WELL_CELL) model = null;

  const shown = toShow(water, look);
  const others = byName([...water.filter((w) => !shown.includes(w)).map((w) => w.system), ...slivers]);
  // A ZIP code's distances start at its middle, so what stands inside a big one, far from there, comes from its own list.
  // What stands on land that is in no ZIP code area comes with the areas near it, or no ZIP code would show it.
  const nearZip = new Set(place.kind === "zip" && zcta ? (bundle.local?.near_zip?.[zcta.zcta] ?? []) : []);
  const inZip = new Set(place.kind === "zip" && zcta ? [...(bundle.local?.in_zip?.[zcta.zcta] ?? []), ...nearZip] : []);
  const mines = within(bundle.mines ?? [], place.lat, place.lon, MILES_NEARBY, inZip)
    // Mills first: each is one large site, and a long list of mines would push it out of view.
    .sort((a, b) => Number(b.kind === "mill") - Number(a.kind === "mill") || a.miles - b.miles);
  const zipFires = new Set(zcta ? (bundle.fires?.byZip.find((r) => r.zcta === zcta.zcta)?.fires ?? []) : []);
  const fires = (bundle.fires?.fires ?? [])
    .filter((f) => (place.kind === "pin" ? nearFire(f, place.lat, place.lon, MILES_CLOSE) : zipFires.has(f.id)))
    .map(({ id, name, year, acres }) => ({ id, name, year, acres }))
    .sort((a, b) => b.year - a.year || b.acres - a.acres);
  // The county there that the state has no well records for. A ZIP code area goes by its land: one named for the next county, where most
  // of its people live, can still reach into this one, and a count that didn't say so would read as complete.
  const named = opts.countyName ?? zcta?.county_name;
  const noRecords = (place.kind === "zip" && zcta && bundle.oilGasPart?.[zcta.zcta]) || (bundle.oilGasUnknown?.some((c) => countyKey(c) === countyKey(named)) ? (named ?? "") : "");
  const oilGas: Report["oilGas"] =
    !bundle.oilGas ||
    bundle.missing.includes("oilgas") ||
    // A ZIP code area that lies on both sides of that county's line still gets the count for its other side, when the file has one.
    (noRecords && !(place.kind === "zip" && bundle.oilGas.some((r) => r.zcta === zcta?.zcta && r.wells > 0)))
      ? null
      : place.kind === "pin"
        ? opts.oilGasPoints
          ? { wells: countWells(opts.oilGasPoints, place.lat, place.lon, MILES_CLOSE), around: "pin" }
          : null
        : { wells: bundle.oilGas?.find((r) => r.zcta === zcta?.zcta)?.wells ?? 0, around: "zip", ...(noRecords ? { outside: noRecords } : {}) };

  // The state's own notes, places and numbers for this spot.
  const kindOf = (name: string): LandKind => bundle.lands?.flatMap((l) => l.lands).find((l) => l.name === name)?.kind ?? "land";
  const zip = zcta?.zcta ?? "";
  const here = countyKey(opts.countyName ?? zcta?.county_name);
  const noPlace = bundle.missing?.includes("water") ? { unplaced: [], nowhere: [] } : noZip(bundle, zcta);
  // A note on one water system goes with that system, in whichever list it stands.
  const listed = new Set([...water.map((w) => w.system.pwsid), ...[...others, ...noPlace.unplaced, ...noPlace.nowhere].map((x) => x.pwsid)]);
  const notes = (bundle.local?.notes ?? []).filter((n) => n.systems
    ? n.systems.some((p) => listed.has(p))
    // A box stands wherever a system it names is listed: that system's record sends the reader to it.
    : namedIn(n).some((p) => listed.has(p)) || (!n.next_door && !n.not_counties?.some((c) => countyKey(c) === here) &&
      ((!n.zips?.length && !n.counties?.length) || !!n.zips?.includes(zip) || !!n.counties?.some((c) => countyKey(c) === here))),
  );
  const sites = (bundle.sites ?? []).flatMap(({ sites: all, ...g }) => {
    const near = all
      .map((x) => ({ name: x.name, ...(x.fish ? { fish: x.fish } : {}), miles: Math.max(0, milesBetween(place.lat, place.lon, x.lat, x.lon) - (x.r ?? 0)), inZip: place.kind === "zip" && !!x.zips?.includes(zip) }))
      .filter((x) => x.inZip || x.miles <= g.miles)
      .sort((a, b) => a.miles - b.miles)
      .map(({ inZip: _, ...x }) => x);
    // Two with one name at one distance would read as a line printed twice, so they're one line that says how many.
    const lines: Report["sites"][number]["near"] = [];
    for (const x of near) {
      const same = lines.find((l) => (l.name ?? "") === (x.name ?? "") && l.miles.toFixed(1) === x.miles.toFixed(1));
      if (same) same.n++;
      else lines.push({ ...x, n: 1 });
    }
    const first = lines.slice(0, 6);
    return near.length ? [{ ...g, near: first, more: near.length - first.reduce((a, l) => a + l.n, 0) }] : [];
  });
  const facts = (bundle.facts ?? []).flatMap(({ zips, part, ...f }) => (zip && typeof zips[zip] === "number" ? [{ ...f, n: zips[zip], ...(part?.includes(zip) ? { partOnly: true } : {}) }] : []));

  return {
    state: bundle.state ?? "",
    local: bundle.local ?? null,
    notes,
    sites,
    fish: fishHere(notes, bundle.sites, zip, (lat, lon) => milesBetween(place.lat, place.lon, lat, lon)),
    notices,
    advice,
    facts,
    mines,
    hasMines: (bundle.mines ?? []).length > 0,
    oilGas,
    fires,
    lands: place.kind === "pin" && opts.landShapes ? (pinLand ? [{ name: pinLand, kind: kindOf(pinLand) }] : []) : withoutRepeats(zipLands.filter((l) => l.share >= 0.02).map((l) => ({ name: l.name, kind: l.kind ?? "land" }))),
    landsOf: place.kind === "pin" && opts.landShapes ? "pin" : "zip",
    chapter: pinChapter?.name ?? null,
    place,
    zcta,
    zctaHow,
    outsideZipNear,
    outsideWaterAreas,
    waterScope,
    countyName: opts.countyName ?? zcta?.county_name ?? null,
    water: shown,
    waterMore: others.length,
    waterOthers: others,
    nearestMill: within((bundle.mines ?? []).filter((m) => m.kind === "mill" && m.name), place.lat, place.lon, MILES_DATA_CENTERS, inZip).map((m) => ({ name: m.name!, miles: m.miles }))[0] ?? null,
    ...noPlace,
    newestQuarter,
    missing: bundle.missing ?? [],
    saved: bundle.saved ?? null,
    limits: Object.fromEntries(
      shown
        .map((w) => {
          // The newest report for that system.
          const l = (bundle.limits ?? []).filter((x) => x.pwsid === w.system.pwsid).sort((a, b) => b.reported.localeCompare(a.reported))[0];
          return [w.system.pwsid, l] as const;
        })
        .filter(([, l]) => !!l),
    ) as Record<string, import("./types").WaterLimit>,
    pfas: Object.fromEntries(
      shown
        .map((w) => [w.system.pwsid, (bundle.pfas ?? []).find((x) => x.pwsid === w.system.pwsid)] as const)
        .filter(([, p]) => !!p),
    ) as Record<string, import("./types").PfasResult>,
    grades: Object.fromEntries(
      shown
        .map((w) => {
          // The newest grade for that system.
          const g = (bundle.grades ?? []).filter((x) => x.pwsid === w.system.pwsid).sort((a, b) => b.year - a.year)[0];
          return [w.system.pwsid, g] as const;
        })
        .filter(([, g]) => !!g),
    ) as Record<string, import("./types").WaterGrade>,
    floodClaims: zcta ? ((bundle.flood ?? []).find((f) => f.zcta === zcta.zcta) ?? null) : null,
    meta: bundle.meta ?? {},
    dataBuilt:
      Object.values(bundle.meta ?? {})
        .map((m) => m?.built ?? m?.date_built ?? null)
        .filter((x): x is string => typeof x === "string" && /^\d{4}-\d{2}-\d{2}/.test(x))
        .sort()
        .pop() ?? null,
    well,
    arsenicModelP: model,
    tri: within(bundle.tri, place.lat, place.lon, MILES_NEARBY, inZip),
    studies: (bundle.studies ?? []).filter(
      (s) =>
        s.places.some((p) => Number.isFinite(p.lat) && Number.isFinite(p.lon) && milesBetween(place.lat, place.lon, p.lat, p.lon) <= (p.radius_miles ?? 0)) ||
        (!!zcta && Array.isArray(s.also_zips) && s.also_zips.includes(zcta.zcta)),
    ),
    superfund: within(bundle.superfund, place.lat, place.lon, MILES_NEARBY, inZip),
    nearOutside: [...bundle.tri, ...bundle.superfund, ...(bundle.mines ?? [])].some((x) => !!x.id && nearZip.has(x.id) && milesBetween(place.lat, place.lon, x.lat, x.lon) > MILES_NEARBY),
    dataCenters: within(bundle.dataCenters, place.lat, place.lon, MILES_DATA_CENTERS),
    namedDataCenters: (bundle.local?.named_dc?.sites ?? []).flatMap((s): Report["namedDataCenters"] => {
      const county = opts.countyName ?? zcta?.county_name ?? "";
      if (here && s.near.counties.some((c) => c.slice(0, 2) === bundle.state && countyKey(c.slice(3)) === countyKey(county))) return [{ ...s, how: { county } }];
      const town = s.near.towns.find((x) => milesBetween(place.lat, place.lon, x[2], x[3]) <= MILES_DATA_CENTERS);
      return town ? [{ ...s, how: { town: town[1] } }] : [];
    }),
    dataCenterCard: here && bundle.local?.dc_counties?.some((c) => countyKey(c) === here) ? (opts.countyName ?? zcta?.county_name ?? null) : null,
    dataCentersChecked: bundle.local?.named_dc?.checked ?? null,
    dataCentersMap: (bundle.meta?.facilities?.sources ?? []).find((x) => /openstreetmap/i.test(JSON.stringify(x)))?.pulled ?? null,
    hazards: zcta ? (bundle.hazards.find((h) => h.zcta === zcta.zcta) ?? null) : null,
  };
}

/** The line above a list with systems that EPA's map leaves out. It says how those were matched, so it speaks of tribal land only when
 * all of them were matched by it; with a town's system among them it says both ways. */
export function communityIntro(water: Pick<Report["water"][number], "how" | "system">[]) {
  const ids = water.filter((w) => w.how === "community").map((w) => w.system.pwsid);
  if (ids.some((id) => id.startsWith("NN"))) return "water_intro_community";
  const tribal = ids.filter((id) => tribalOverseer(id)).length;
  return tribal === 0 ? "water_intro_community_town" : tribal === ids.length ? "water_intro_community_land" : "water_intro_community_mixed";
}

/**
 * How many of the wells tested for something were over a level. The files hold the share, rounded to a hundredth, so the count
 * is exact below 100 wells. From there on it's the share, but for 0, which means none below 200 wells (null: the file doesn't say).
 */
export function wellsOver(x: WellStat, level: string): number | { share: number | null } {
  const share = x.share_over?.[level];
  if (typeof share !== "number") return { share: null };
  return x.wells < 100 || (share === 0 && x.wells < 200) ? Math.round(share * x.wells) : { share };
}
