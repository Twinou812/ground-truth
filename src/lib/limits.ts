// Water systems over a federal limit for nitrate, arsenic, uranium, radium or gross alpha in EPA's newest records (pipeline/limits.py picks them and the numbers).
// The report says what to do in the box above the list of systems: once for each of the five, over the names of the systems it is for,
// so a ZIP code with six of them stays as short as one with two.
import { adviceLines, namedIn } from "./headlines";
import type { Report } from "./lookup";
import { niceName } from "./names";
import type { OverLimit } from "./types";

/** The most urgent first: nitrate can harm a baby within days. The others do their harm over years. */
export const LIMITED = ["nitrate", "arsenic", "uranium", "radium", "alpha"] as const;
export type Limited = (typeof LIMITED)[number];

/** The names EPA's file uses for each, in a violation. */
const IN_RECORDS: Record<Limited, RegExp> = { nitrate: /nitrate|nitrite/i, arsenic: /arsenic/i, uranium: /uranium/i, radium: /radium/i, alpha: /gross alpha/i };
export const isAbout = (what: Limited, contaminant: string) => IN_RECORDS[what].test(contaminant);

/** Where the advice comes from: read on `READ`. */
export const ADVICE_URL: Record<Limited, string> = {
  nitrate: "https://www.epa.gov/system/files/documents/2023-05/CWS_NTNC%20PN%20Handbook_508_March%202023.pdf",
  arsenic: "https://wwwn.cdc.gov/TSP/ToxFAQs/ToxFAQsDetails.aspx?faqid=19&toxid=3",
  uranium: "https://wwwn.cdc.gov/TSP/ToxFAQs/ToxFAQsDetails.aspx?faqid=439&toxid=77",
  radium: "https://www.epa.gov/radtown/natural-radionuclides-private-wells",
  alpha: "https://www.epa.gov/system/files/documents/2024-10/508_radionuclides-rule-training-presentation_9-12-24-1.pdf",
};
export const READ = "2026-12-30";

export interface LimitItem extends OverLimit {
  pwsid: string;
  name: string;
  phone: string | null;
  /** Over for gross alpha too, in a system listed for radium. The advice is the same, so it is said once. */
  alpha?: OverLimit;
  /** In no ZIP code's list: only its county is known. */
  far: boolean;
}
export type LimitGroup = { what: Limited; items: LimitItem[] };

type Needs = Pick<Report, "facts" | "water" | "waterOthers" | "unplaced" | "nowhere"> & Partial<Pick<Report, "notes">>;

/** What the state's own notes already say about one system and one of these: advice, in a box or in its record, or a newer test under the limit.
 * Advice on radium covers gross alpha too: that test counts radium, and the advice is the same. */
export function noteCovers(r: Pick<Needs, "notes">, pwsid: string, what: Limited): boolean {
  return (r.notes ?? []).some((n) => (n.newer_under && n.systems?.includes(pwsid) && n.newer_under.includes(what)) ||
    ((namedIn(n).includes(pwsid) || (n.advice && n.systems?.includes(pwsid))) && (isAbout(what, n.en) || (what === "alpha" && isAbout("radium", n.en)))));
}

/** The systems listed here that are over one of these limits, by what they are over for. One that the state's own firm advice in the same box already
 * covers for the same thing is left out, and so is one that the state's own notes cover: it would say the same twice. */
export function limitGroups(r: Needs): LimitGroup[] {
  const all = [
    ...r.water.map((w) => ({ s: w.system, phone: w.system.phone ?? null, far: false })),
    ...(r.waterOthers ?? []).map((s) => ({ s, phone: null, far: false })),
    ...[...(r.unplaced ?? []), ...(r.nowhere ?? [])].map((s) => ({ s, phone: null, far: true })),
  ].filter((x) => x.s.over?.length);
  if (!all.length) return [];
  const firm = adviceLines(r);
  const said = (pwsid: string, what: Limited) => firm.some((f) => f.key.endsWith(`_${pwsid}`) && isAbout(what, f.en.one)) || noteCovers(r, pwsid, what);
  const alphaOf = (s: { pwsid: string; over?: OverLimit[] }) => (said(s.pwsid, "alpha") ? undefined : s.over?.find((o) => o.what === "alpha"));
  const radium = new Set(all.filter(({ s }) => s.over!.some((o) => o.what === "radium") && !said(s.pwsid, "radium")).map(({ s }) => s.pwsid));
  return LIMITED.flatMap((what) => {
    const items = all.flatMap(({ s, phone, far }) =>
      (s.over ?? []).filter((o) => o.what === what && !said(s.pwsid, what) && !(what === "alpha" && radium.has(s.pwsid))).map((o) => ({ ...o, ...(what === "radium" && alphaOf(s) ? { alpha: alphaOf(s) } : {}), pwsid: s.pwsid, name: niceName(s.name), phone, far })));
    return items.length ? [{ what, items }] : [];
  });
}

/** What the box says one system is over for, to point to it from the system's own record. */
export const boxedFor = (r: Needs, pwsid: string): Limited[] => limitGroups(r).flatMap((g) => g.items.filter((x) => x.pwsid === pwsid).flatMap((x): Limited[] => (x.alpha ? [g.what, "alpha"] : [g.what])));
