import type { LocalFact, Meta, StateLocal } from "./types";

const DAY = /^\d{4}-\d{2}-\d{2}/;
const day = (x: unknown) => (typeof x === "string" && DAY.test(x) ? x.slice(0, 10) : null);
export const builtDay = (m: Meta | null | undefined) => day(m?.built ?? m?.date_built);

/** The day most of a list of files carry. With a tie it is the older day, so nothing looks newer than it is. */
export function mostDay(days: (string | null | undefined)[]): string | null {
  const count = new Map<string, number>();
  for (const d of days) if (day(d)) count.set(day(d)!, (count.get(day(d)!) ?? 0) + 1);
  return [...count].sort(([a, x], [b, y]) => y - x || (a < b ? -1 : 1))[0]?.[0] ?? null;
}

/** The day most of a state's files were put together, and what was read after it: open notices from the state's list ("notices"), only other
 * things ("some"), or nothing. It goes by the dates the data carries, never by days named in the text, which can lie ahead. */
export function dataDays(meta: Record<string, Meta>, local?: StateLocal, facts: LocalFact[] = []): { most: string; newer: "notices" | "some" | null } | null {
  const most = mostDay(Object.values(meta).map(builtDay));
  if (!most) return null;
  const later = (x: unknown) => (day(x) ?? "") > most;
  const fileLater = (m?: Meta) => later(builtDay(m)) || !!m?.sources?.some((s) => later(s.pulled));
  if (fileLater(meta.facts) && facts.some((f) => /^(boil|over)_/.test(f.key))) return { most, newer: "notices" };
  const some = Object.values(meta).some(fileLater) || !!local?.notes?.some((n) => later(n.fish?.as_of)) || later(local?.named_dc?.checked) || later(local?.other_dc?.checked);
  return { most, newer: some ? "some" : null };
}
