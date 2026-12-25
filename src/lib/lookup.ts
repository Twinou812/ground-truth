// Turns a ZIP code or a map pin into the facts for a report. Runs only in the
// visitor's browser: the ZIP and the pin never leave their device.
import { featureContains } from "./inside";
import { numberCounty, tribalOverseer } from "./states";
import type { Feature, FeatureCollection, Geometry } from "geojson";
import type {
  DataCenter,
  StateBundle,
  Superfund,
  TriFacility,
  WaterSystem,
  WellCell,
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
export const KM_WELL_CELL = 12;
/** Below this many homes, a ZIP's housing-age shares are too noisy to show. */
export const MIN_HOUSING_UNITS = 50; // well-data grid cells are about 10 km across

export interface Place {
  kind: "zip" | "pin";
  zip?: string;
  lat: number;
  lon: number;
}

export interface Report {
  /** "TX" or "LA". */
  state: string;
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
  waterOthers: { pwsid: string; name: string }[];
  /** Systems of this county that nothing ties to a ZIP code, so no ZIP's list can have them. */
  unplaced: { pwsid: string; name: string }[];
  /** Layers that didn't load, so their sections say so instead of "none". */
  missing: string[];
  /** Per listed system: what it told TCEQ about limiting water use, and its PFAS tests. */
  limits: Record<string, import("./types").WaterLimit>;
  /** Studies that sampled within their stated distance of this place. */
  studies: import("./types").Study[];
  /** Louisiana's yearly A–F grade for each listed system. */
  grades: Record<string, import("./types").WaterGrade>;
  pfas: Record<string, import("./types").PfasResult>;
  /** Flood insurance claims for this ZIP area (ZIP lookups and pins inside a ZIP area only). */
  floodClaims: import("./types").FloodClaims | null;
  /** Newest build date across the data files (YYYY-MM-DD), shown so people can judge how fresh it is. */
  dataBuilt: string | null;
  /** Where each data layer came from (sources, dates), for the source lines. */
  meta: Record<string, import("./types").Meta>;
  countyName: string | null;
  water: { system: WaterSystem; how: "pin" | "overlap" | "zip_listed" | "county" | "community"; share?: number; atSpot?: boolean; places?: string[]; places_es?: string[] }[];
  /** What the water list covers: the spot itself, the ZIP, the ZIP when the
   * spot is outside every mapped service area, or the county when the ZIP
   * has none on record. Null when the list is empty. */
  waterScope: "spot" | "zip" | "zip_near" | "county" | null;
  /** Nearest grid cell with real well tests, within KM_WELL_CELL. */
  well: WellCell | null;
  /** USGS arsenic model for the nearest cell that has it (may be a cell with no tests). */
  arsenicModelP: number | null;
  tri: (TriFacility & { miles: number })[];
  superfund: (Superfund & { miles: number })[];
  dataCenters: (DataCenter & { miles: number })[];
  hazards: ZctaHazards | null;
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

function within<T extends { lat: number; lon: number }>(rows: T[], lat: number, lon: number, miles: number) {
  return rows
    .map((r) => ({ ...r, miles: milesBetween(lat, lon, r.lat, r.lon) }))
    .filter((r) => r.miles <= miles)
    .sort((a, b) => a.miles - b.miles);
}

const countyKey = (name: string | null | undefined) => (name ?? "").toLowerCase().replace(/\s+county$/, "").trim();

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

/** The systems to show: the first 4, every one matched by community (no map gives it a share of the ZIP code), and every
 * city's, town's or village's own: a town covers little land, so in a big ZIP area it would fall behind rural systems.
 * The order stays the same. */
function toShow(water: Report["water"]) {
  let mapped = 0;
  return water.filter((w) => w.how === "community" || ++mapped <= 4 || (w.how !== "county" && isTown(w.system.name)));
}

const byName = (list: WaterSystem[]) => list.map(({ pwsid, name }) => ({ pwsid, name })).sort((a, b) => a.name.localeCompare(b.name));

/** Systems that serve people, are in this county by their number, and are in no ZIP area's list. */
function noZip(b: StateBundle, countyFips: string | null | undefined) {
  if (!countyFips) return [];
  const mine = b.water.filter((w) => w.population > 0 && numberCounty(w.pwsid) === String(countyFips));
  if (!mine.length) return [];
  const placed = new Set(b.zctaWater.flatMap((r) => r.systems.map((s) => s.pwsid)));
  return byName(mine.filter((w) => !placed.has(w.pwsid)));
}

export function buildReport(
  bundle: StateBundle,
  place: Place,
  opts: {
    boundaries?: FeatureCollection<Geometry, { pwsid: string }> | null;
    countyName?: string | null;
    zctaShapes?: FeatureCollection<Geometry, { zcta: string }> | null;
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
  const byId = new Map(bundle.water.map((w) => [w.pwsid, w]));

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
  if (zcta) {
    const row = bundle.zctaWater.find((r) => r.zcta === zcta.zcta);
    for (const s of row?.systems ?? []) {
      const sys = byId.get(s.pwsid);
      if (!sys) continue;
      if (s.match === "community") water.push({ system: sys, how: "community", places: s.places, places_es: s.places_es });
      else water.push({ system: sys, how: s.match === "zip_listed" ? "zip_listed" : "overlap", share: s.share });
    }
    water.sort((a, b) => (b.share ?? 0) - (a.share ?? 0));
    // A city's own system matched by its name goes first when no mapped system covers a tenth of the ZIP area
    // and none on the map carries the city's name.
    if ((water[0]?.share ?? 0) < 0.1) {
      const own = (w: Report["water"][number]) => (w.how === "community" && !tribalOverseer(w.system.pwsid) && !water.some((o) => o.how !== "community" && o.system.name.toUpperCase().includes((w.places?.[0] ?? "").toUpperCase())) ? 0 : 1);
      water.sort((a, b) => own(a) - own(b));
    }
    // Slivers (under 1% of the ZIP) aren't shown in full when a bigger system is there, except a town's own; they are named under the list.
    if (water.some((w) => (w.share ?? 0) >= 0.01)) {
      for (let i = water.length - 1; i >= 0; i--) if (water[i].how === "overlap" && (water[i].share ?? 0) < 0.01 && !atSpot.includes(water[i].system) && !isTown(water[i].system.name)) slivers.push(...water.splice(i, 1).map((w) => w.system));
    }
  }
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
    const inCounty = new Set(bundle.zctas.filter((z) => (z.county_name ?? "").toLowerCase().replace(/\s+county$/, "") === key).map((z) => z.zcta));
    // A big system next door can overlap the edge of one ZIP here, so keep a
    // system only if the records say it serves this county, or (when they
    // don't list counties) if it covers a real part of one of its ZIPs.
    const norm = (c: unknown) => String(typeof c === "object" && c ? (c as { name?: string }).name ?? "" : c ?? "").toLowerCase().replace(/\s+county$/, "").trim();
    const best = new Map<string, number>();
    // How much of the county each system covers: its shares added up over the county's ZIPs.
    const covers = new Map<string, number>();
    for (const r of bundle.zctaWater) {
      if (!inCounty.has(r.zcta)) continue;
      for (const s of r.systems) {
        const share = s.match === "zip_listed" || s.match === "community" ? 1 : s.share ?? 0;
        best.set(s.pwsid, Math.max(best.get(s.pwsid) ?? 0, share));
        // Matched by community, so nothing is known of how much land it covers: it never leads the county list.
        covers.set(s.pwsid, (covers.get(s.pwsid) ?? 0) + (s.match === "community" ? 0 : share));
      }
    }
    for (const [pwsid, share] of best) {
      const sys = byId.get(pwsid);
      if (!sys) continue;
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
  // Only when the spot is truly in no service area: a spot inside an area whose
  // system we have no record for isn't "likely on a well".
  const outsideWaterAreas = pinWithAreas && !inAnyArea;
  const waterScope: Report["waterScope"] =
    water.length === 0 ? null : countyList ? "county" : water[0].atSpot ? "spot" : outsideWaterAreas ? "zip_near" : "zip";

  // Real tests beat a model: use the nearest cell that has well tests, and
  // take the arsenic model from the nearest cell that has it.
  let well: WellCell | null = null;
  let wellD = Infinity;
  let model: number | null = null;
  let modelD = Infinity;
  for (const c of bundle.wells) {
    const km = milesBetween(place.lat, place.lon, c.lat, c.lon) * 1.609;
    const tested = !!(c.arsenic || c.fluoride || c.nitrate || c.sulfate);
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

  const shown = toShow(water);
  const others = byName([...water.filter((w) => !shown.includes(w)).map((w) => w.system), ...slivers]);

  return {
    state: bundle.state ?? "TX",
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
    unplaced: bundle.missing?.includes("water") ? [] : noZip(bundle, zcta?.county_fips),
    missing: bundle.missing ?? [],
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
    tri: within(bundle.tri, place.lat, place.lon, MILES_NEARBY).slice(0, 6),
    studies: (bundle.studies ?? []).filter(
      (s) =>
        s.places.some((p) => Number.isFinite(p.lat) && Number.isFinite(p.lon) && milesBetween(place.lat, place.lon, p.lat, p.lon) <= (p.radius_miles ?? 0)) ||
        (!!zcta && Array.isArray(s.also_zips) && s.also_zips.includes(zcta.zcta)),
    ),
    superfund: within(bundle.superfund, place.lat, place.lon, MILES_NEARBY),
    dataCenters: within(bundle.dataCenters, place.lat, place.lon, MILES_DATA_CENTERS).slice(0, 6),
    hazards: zcta ? (bundle.hazards.find((h) => h.zcta === zcta.zcta) ?? null) : null,
  };
}
