// The states Ground Truth covers. Nothing here names one: scripts/states.mjs builds the list from
// content/states/XX/state.json, and each state has its own data folder (public/data/XX).
import gen from "./states.gen.json";

/** Two letters, like "TX". */
export type StateCode = string;
type Info = {
  /** Where the map is centered for drawing (degrees west). */
  rotate: number;
  parallels: [number, number];
  /** The state's own lookup for every public water system's test results. */
  waterLookup: string | null;
  /** The state's drinking water office, for a system whose own number isn't here. phone, and free (toll-free): ten digits. */
  waterOffice: { phone: string; free?: string; en: string; es: string } | null;
};
const info = gen.states as unknown as Record<string, Info>;
const names = gen.names as Record<string, { fips: string; en: string; es: string }>;
const zip3 = gen.zip3 as Record<string, string>;
const except = gen.except as Record<string, string>;

/** The states this build offers, by name. A build can set NEXT_PUBLIC_STATES=TX to offer Texas alone. */
export const STATES: StateCode[] = gen.offered;
export const ONE_STATE = STATES.length === 1;

export function stateInfo(state: string): Info {
  return info[state] ?? { rotate: 98, parallels: [29.5, 45.5], waterLookup: null, waterOffice: null };
}

/** "Texas"; "Luisiana" in Spanish. Knows every state and territory, not only the ones covered. */
export function stateName(state: string, lang: "en" | "es") {
  return names[state]?.[lang] ?? state;
}

/** The state a Census number belongs to: "48" is Texas. */
export function stateFromFips(fips: string): StateCode | null {
  return Object.keys(names).find((s) => names[s].fips === fips) ?? null;
}

/** The state a 5-digit ZIP belongs to, covered or not. Null when no list we have places it. */
export function stateForZip(zip: string): StateCode | null {
  if (!/^\d{5}$/.test(zip)) return null;
  return except[zip] ?? zip3[zip.slice(0, 3)] ?? null;
}

/** The county (FIPS code) in a Texas or Louisiana system number. Texas numbers its counties 1 to 254 in the
 * alphabet's order; Louisiana uses the FIPS code. Null for any other number: other states' files name the counties. */
export function numberCounty(pwsid: string): string | null {
  const tx = /^TX(\d{3})\d{4}$/.exec(pwsid);
  if (tx) return `48${String(Number(tx[1]) * 2 - 1).padStart(3, "0")}`;
  const la = /^LA1(\d{3})\d{3}$/.exec(pwsid);
  return la ? `22${la[1]}` : null;
}

/** Who oversees a system on tribal land, from the start of its number. EPA gives these systems numbers without the
 * state's letters: NN is Navajo Nation EPA, and nine digits start with the EPA region's number (06 is Region 6).
 * Null for a system the state oversees. */
export function tribalOverseer(pwsid: string): { by: "nnepa" } | { by: "epa"; region: number } | null {
  if (/^NN\d{7}$/.test(pwsid)) return { by: "nnepa" };
  const r = /^(\d{2})\d{7}$/.exec(pwsid);
  return r && Number(r[1]) >= 1 && Number(r[1]) <= 10 ? { by: "epa", region: Number(r[1]) } : null;
}

/** Very small systems often list an owner's own phone, so the app shows none. */
export const tooSmall = (people: number) => people <= 500;
/** The line in place of a phone number. */
export const noPhone = (people: number) => (people === 0 ? "water_no_phone_none" : tooSmall(people) ? "water_no_phone_small" : "water_no_phone");
