// The states Ground Truth covers. Each has its own data folder (public/data/XX).
export type StateCode = "TX" | "LA" | "NM";
/** Every state the code knows, in the order the page lists them. */
const ALL: StateCode[] = ["TX", "LA", "NM"];
/** The states this build offers. A build can set NEXT_PUBLIC_STATES=TX to offer Texas alone. */
export const STATES: StateCode[] = (process.env.NEXT_PUBLIC_STATES ?? "TX,LA,NM")
  .split(",")
  .map((x) => x.trim().toUpperCase())
  .filter((x): x is StateCode => (ALL as string[]).includes(x));
if (STATES.length === 0) STATES.push("TX");
/** Wording for messages that name the states covered: Texas alone, or several. */
export const ONE_STATE = STATES.length === 1;

export const STATE_INFO: Record<
  StateCode,
  {
    /** Where the map is centered for drawing (degrees west). */
    rotate: number;
    parallels: [number, number];
    /** The state's own lookup for every public water system's test results. */
    waterViewer: string;
    /** First 3 digits of the state's ZIP codes. */
    zip3: [number, number][];
  }
> = {
  TX: { rotate: 100, parallels: [27.5, 35], waterViewer: "https://www.tceq.texas.gov/goto/dwv", zip3: [[750, 799], [885, 885]] },
  LA: { rotate: 92, parallels: [29.5, 32.5], waterViewer: "https://sdw.ldh.la.gov/", zip3: [[700, 714]] },
  NM: { rotate: 106, parallels: [32.5, 36], waterViewer: "https://dww.water.env.nm.gov/", zip3: [[870, 884]] },
};

/** The state a 5-digit ZIP belongs to, from its first 3 digits. */
export function stateForZip(zip: string): StateCode | null {
  const p = Number(zip.slice(0, 3));
  if (!/^\d{5}$/.test(zip)) return null;
  for (const s of ALL) if (STATE_INFO[s].zip3.some(([a, b]) => p >= a && p <= b)) return s;
  return null;
}

export function isState(s: unknown): s is StateCode {
  return (ALL as unknown[]).includes(s);
}

/** The county (FIPS code) in a Texas or Louisiana system number. Texas numbers its counties 1 to 254 in the
 * alphabet's order; Louisiana uses the FIPS code. Null for any other number. */
export function numberCounty(pwsid: string): string | null {
  const tx = /^TX(\d{3})\d{4}$/.exec(pwsid);
  if (tx) return `48${String(Number(tx[1]) * 2 - 1).padStart(3, "0")}`;
  const la = /^LA1(\d{3})\d{3}$/.exec(pwsid);
  return la ? `22${la[1]}` : null;
}

/** Who oversees a system on tribal land, from the start of its number. EPA gives these systems
 * numbers without the state's letters: NN35 (Navajo Nation EPA), 06 (EPA Region 6; 0635 in New Mexico), 0935 (EPA Region 9).
 * Null for a system the state oversees. */
export function tribalOverseer(pwsid: string): "nnepa" | "epa6" | "epa9" | null {
  if (/^NN35\d{5}$/.test(pwsid)) return "nnepa";
  if (/^06\d{7}$/.test(pwsid)) return "epa6";
  if (/^0935\d{5}$/.test(pwsid)) return "epa9";
  return null;
}
