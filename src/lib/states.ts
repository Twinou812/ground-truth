// The states Ground Truth covers. Each has its own data folder (public/data/XX).
export type StateCode = "TX" | "LA";
/** The states this build offers. Texas only unless the build sets NEXT_PUBLIC_STATES=TX,LA (Louisiana is in testing). */
export const STATES: StateCode[] = (process.env.NEXT_PUBLIC_STATES ?? "TX")
  .split(",")
  .map((x) => x.trim().toUpperCase())
  .filter((x): x is StateCode => x === "TX" || x === "LA");
if (STATES.length === 0) STATES.push("TX");
/** Wording for messages that name the states covered: Texas alone, or both. */
export const ONE_STATE = STATES.length === 1;

export const STATE_INFO: Record<
  StateCode,
  {
    /** Where the map is centered for drawing (degrees west). */
    rotate: number;
    parallels: [number, number];
    /** Texas's or Louisiana's own lookup for every public water system's test results. */
    waterViewer: string;
    /** First 3 digits of the state's ZIP codes. */
    zip3: [number, number][];
  }
> = {
  TX: { rotate: 100, parallels: [27.5, 35], waterViewer: "https://www.tceq.texas.gov/goto/dwv", zip3: [[750, 799], [885, 885]] },
  LA: { rotate: 92, parallels: [29.5, 32.5], waterViewer: "https://ldh.la.gov/drinkingwaterwatch", zip3: [[700, 714]] },
};

/** The state a 5-digit ZIP belongs to, from its first 3 digits. */
export function stateForZip(zip: string): StateCode | null {
  const p = Number(zip.slice(0, 3));
  if (!/^\d{5}$/.test(zip)) return null;
  for (const s of ["TX", "LA"] as StateCode[]) if (STATE_INFO[s].zip3.some(([a, b]) => p >= a && p <= b)) return s;
  return null;
}

export function isState(s: unknown): s is StateCode {
  return s === "TX" || s === "LA";
}
