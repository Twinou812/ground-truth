// Water systems over a federal limit for nitrate, arsenic, uranium or radium in EPA's newest records (pipeline/limits.py picks them and the numbers).
// The report says what to do in the box above the list of systems: once for each of the four, over the names of the systems it is for,
// so a ZIP code with six of them stays as short as one with two.
import { adviceLines } from "./headlines";
import type { Report } from "./lookup";
import { niceName } from "./names";
import type { OverLimit } from "./types";

/** The most urgent first: nitrate can harm a baby within days. The other three do their harm over years. */
export const LIMITED = ["nitrate", "arsenic", "uranium", "radium"] as const;
export type Limited = (typeof LIMITED)[number];

/** The names EPA's file uses for each, in a violation. */
const IN_RECORDS: Record<Limited, RegExp> = { nitrate: /nitrate|nitrite/i, arsenic: /arsenic/i, uranium: /uranium/i, radium: /radium/i };
export const isAbout = (what: Limited, contaminant: string) => IN_RECORDS[what].test(contaminant);

/** Where the advice comes from: read on `READ`. */
export const ADVICE_URL: Record<Limited, string> = {
  nitrate: "https://www.epa.gov/system/files/documents/2023-05/CWS_NTNC%20PN%20Handbook_508_March%202023.pdf",
  arsenic: "https://wwwn.cdc.gov/TSP/ToxFAQs/ToxFAQsDetails.aspx?faqid=19&toxid=3",
  uranium: "https://wwwn.cdc.gov/TSP/ToxFAQs/ToxFAQsDetails.aspx?faqid=439&toxid=77",
  radium: "https://www.epa.gov/radtown/natural-radionuclides-private-wells",
};
export const READ = "2026-12-30";

export interface LimitItem extends OverLimit {
  pwsid: string;
  name: string;
  phone: string | null;
  /** In no ZIP code's list: only its county is known. */
  far: boolean;
}
export type LimitGroup = { what: Limited; items: LimitItem[] };

type Needs = Pick<Report, "facts" | "water" | "waterOthers" | "unplaced" | "nowhere">;

/** The systems listed here that are over one of these limits, by what they are over for. One that the state's own firm advice in the same box already
 * covers for the same thing is left out: it would say the same twice. */
export function limitGroups(r: Needs): LimitGroup[] {
  const all = [
    ...r.water.map((w) => ({ s: w.system, phone: w.system.phone ?? null, far: false })),
    ...(r.waterOthers ?? []).map((s) => ({ s, phone: null, far: false })),
    ...[...(r.unplaced ?? []), ...(r.nowhere ?? [])].map((s) => ({ s, phone: null, far: true })),
  ].filter((x) => x.s.over?.length);
  if (!all.length) return [];
  const firm = adviceLines(r);
  const said = (pwsid: string, what: Limited) => firm.some((f) => f.key.endsWith(`_${pwsid}`) && isAbout(what, f.en.one));
  return LIMITED.flatMap((what) => {
    const items = all.flatMap(({ s, phone, far }) =>
      (s.over ?? []).filter((o) => o.what === what && !said(s.pwsid, what)).map((o) => ({ ...o, pwsid: s.pwsid, name: niceName(s.name), phone, far })));
    return items.length ? [{ what, items }] : [];
  });
}

/** What the box says one system is over for, to point to it from the system's own record. */
export const boxedFor = (r: Needs, pwsid: string): Limited[] => limitGroups(r).filter((g) => g.items.some((x) => x.pwsid === pwsid)).map((g) => g.what);
