// The one-line words at the top of a part of the report, where they come from more than one file.
// A state's own list can know something EPA's record doesn't, so a line on top must never say "nothing" over it.
import type { Report } from "./lookup";
import type { LocalFact } from "./types";

/** EPA's yearly standard for fine particles (PM2.5), in µg/m³. */
export const PM_YEARLY = 9;

/** What a state's list says about one water system has the system's number in its key: an open notice (boil_AK2271025), a legal limit it is over
 * (over_AZ0407039), PFAS over EPA's coming limit in the state's tests (pfas_AZ0402000). The most urgent first. */
const KINDS = ["boil", "over", "pfas"];
const ABOUT_A_SYSTEM = /^(boil|over|pfas)_([A-Z]{2}\d{7}|\d{9})$/;

export interface SystemNotice { en: string; es: string }

/** What the state's list has open on each water system, by its number, in the words the report prints in full further down. */
export function systemNotices(facts: LocalFact[]): Record<string, SystemNotice> {
  const rows = facts.flatMap((f) => {
    const m = ABOUT_A_SYSTEM.exec(f.key);
    return m ? [{ kind: KINDS.indexOf(m[1]), id: m[2], words: { en: f.en.one, es: f.es.one } }] : [];
  });
  // One line for each system: written last wins, so the most urgent is written last.
  return Object.fromEntries(rows.sort((a, b) => b.kind - a.kind).map((r) => [r.id, r.words]));
}

/** The yearly number for fine particles that the Air part leads with: the one for this place, or else the closest monitor's. Null when there is neither. */
export function yearlyAir(r: Pick<Report, "hazards" | "facts">): { v: number; year: number | null; from: "area" | "monitor"; over: boolean } | null {
  const area = r.hazards?.pm25?.slice().sort((a, b) => b.year - a.year)[0];
  if (area) return { v: area.value, year: area.year, from: "area", over: area.value > PM_YEARLY };
  const n = r.facts.find((f) => f.key === "pm25_mean")?.n;
  return typeof n === "number" ? { v: n, year: null, from: "monitor", over: n > PM_YEARLY } : null;
}
