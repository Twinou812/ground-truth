// Test results newer than EPA's file, which our own notes carry (content/states/XX/tests.json): each goes in the part of the record for its kind of test, newest first,
// with EPA's older result under it. Nothing here works out a number.
import { fullDate, monthSpan, monthYear, period } from "./dates";
import { joinList } from "./i18n";
import { levelOf, levelWords } from "./levels";
import type { Level, NewerTest, NewerTests, TestedFor, WaterSystem } from "./types";

type T = (key: string, params?: Record<string, string | number>) => string;
export type TestPart = "lead" | "pfas" | "rad" | "arsenic" | "nitrate" | "dbp" | "barium" | "lindane";

const PARTS: Record<TestedFor, TestPart> = {
  lead: "lead", uranium: "rad", radium: "rad", alpha: "rad", arsenic: "arsenic", nitrate: "nitrate", tthm: "dbp", haa5: "dbp", barium: "barium", lindane: "lindane",
  pfas: "pfas", pfas6: "pfas", pfoa: "pfas", pfos: "pfas", pfhxs: "pfas", pfna: "pfas",
};
/** The parts with no place of their own in every record. They stand under the violations, which are EPA's older word on the same thing. */
export const OWN_PARTS: TestPart[] = ["rad", "arsenic", "nitrate", "dbp", "barium", "lindane"];
/** What EPA's file calls each. */
const IN_EPA: Partial<Record<TestedFor, RegExp>> = { uranium: /^Uranium/, radium: /^Radium/, alpha: /^Gross alpha/, arsenic: /^Arsenic/, nitrate: /^Nitrate/, tthm: /^Total trihalo/, haa5: /^Haloacetic/, barium: /^Barium/, lindane: /^Bhc/ };

export const rowsFor = (x: NewerTests | undefined, part: TestPart): NewerTest[] => x?.rows.filter((r) => PARTS[r.what] === part) ?? [];
/** The parts of their own that a system has, in order. */
export const ownParts = (x: NewerTests | undefined) => OWN_PARTS.filter((p) => rowsFor(x, p).length > 0);

const day = (s: string, lang: "en" | "es") => (s.length === 4 ? s : s.length === 7 ? monthYear(s, lang) : fullDate(s, lang));
const upper = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** When it was: "October 27, 2026", "July to December 2026", "Last 4 quarters, through September 2026". */
export function testWhen(r: NewerTest, t: T, lang: "en" | "es"): string {
  const [a, b] = Array.isArray(r.when) ? r.when : [null, r.when];
  if (r.q) return t(r.read ? "nt_quarters_read" : "nt_quarters", { n: r.q, date: day(b, lang) });
  if (r.through) return t("nt_through", { date: day(b, lang) });
  if (!a) return upper(day(b, lang));
  return upper(a.length === 4 ? t("nt_years", { a, b }) : period(a, b, lang));
}

function amount(r: NewerTest, t: T, lang: "en" | "es"): string {
  const show = (v: number) => v.toLocaleString(lang === "es" ? "es-US" : "en-US", { maximumFractionDigits: 3 });
  const unit = t(`nt_unit_${PARTS[r.what] === "pfas" ? "ppt" : PARTS[r.what] === "nitrate" ? "ppm" : r.what === "radium" || r.what === "alpha" ? "pci" : "ppb"}`);
  const v = r.v!;
  if (v === 0) return t("nt_none");
  const said = Array.isArray(v) ? t(v[0] === 0 ? "nt_range_none" : "nt_range", { a: show(v[0]), b: show(v[1]), unit }) : t(r.about ? "nt_about" : "nt_value", { v: show(v), unit });
  if (r.avg === "gt") return t(r.n ? "nt_avg_gt_n" : "nt_avg_gt", { said, n: r.n ?? 0 });
  return r.avg ? t(r.avg === "year" ? "nt_avg_year" : "nt_avg", { said }) : said;
}

/** One result in words: "October 27, 2026: uranium, 17 parts per billion". */
export function testLine(r: NewerTest, t: T, lang: "en" | "es"): { when: string; said: string } {
  const when = testWhen(r, t, lang);
  if (r.en) return { when, said: r[lang]! };
  if (r.what === "lead") return { when, said: t(r.v === 0 ? "nt_lead_zero" : "nt_lead", { v: r.v as number }) };
  const at = r.at ? ` ${r.at[lang]}` : "", more = r.more ? `, ${r.more[lang]}` : "";
  return { when, said: `${t(`nt_what_${r.what}`)}, ${amount(r, t, lang)}${more}${at && `,${at}`}` };
}

/** The limits for what these rows tested for, in one sentence. */
export function testLimits(rows: NewerTest[], pwsid: string, t: T, lang: "en" | "es"): string {
  const key = (w: TestedFor) => (w === "uranium" && pwsid.startsWith("VT") ? "nt_limit_uranium_VT" : w === "arsenic" && /^(NJ|NH)/.test(pwsid) ? "nt_limit_arsenic_5" : `nt_limit_${w}`);
  const all = [...new Set(rows.map((r) => r.what))].map((w) => t(key(w)));
  return t(all.length === 1 ? "nt_limit_one" : "nt_limit_many", { list: joinList(lang, all) });
}

type Span = Level & { contaminant: string; begin: string | null; end: string | null };
/** EPA's newest time over the limit for one thing. */
function epaNewest(s: Pick<WaterSystem, "violations_5y" | "older">, what: TestedFor): Span | undefined {
  const rx = IN_EPA[what];
  if (!rx) return undefined;
  const all: Span[] = [
    ...s.violations_5y.filter((v) => rx.test(v.contaminant)).map((v) => ({ ...v, end: v.end === "open" ? null : v.end })),
    ...(s.older?.past ?? []).filter((v) => rx.test(v.contaminant)).map((v) => ({ ...v, begin: v.runs === 1 ? v.from : v.to, end: v.to })),
  ];
  return all.sort((a, b) => (b.end ?? "9").localeCompare(a.end ?? "9") || (b.begin ?? "").localeCompare(a.begin ?? ""))[0];
}
/** False where the newest of these tests is from the same months as EPA's newest time over the limit, and the two disagree. */
export function epaIsOlder(s: Pick<WaterSystem, "violations_5y" | "older">, rows: NewerTest[]): boolean {
  return rows.some((r) => { const e = epaNewest(s, r.what), d = [r.when].flat().at(-1)!; return e && `${d}-99-99`.slice(0, 10) > (e.end ?? e.begin ?? ""); });
}

/** EPA's newest time over the limit for the same thing, in words. */
export function epaOlder(s: Pick<WaterSystem, "violations_5y" | "older">, what: TestedFor, t: T, lang: "en" | "es"): string | null {
  const last = epaNewest(s, what);
  if (!last?.begin) return null;
  const old = !s.violations_5y.some((v) => v.contaminant === last.contaminant);
  const level = old ? null : levelWords(last.contaminant, levelOf(last), 1, t, lang);
  const p = { what: t(`nt_what_${what}`), when: last.end ? (old ? t("nt_epa_until", { date: monthYear(last.end, lang) }) : monthSpan(last.begin, last.end, lang)) : "", date: monthYear(last.begin, lang), level: level && last.lv !== undefined ? ` (${level})` : "" };
  return t(last.end ? "nt_epa_over" : "nt_epa_open", p);
}
