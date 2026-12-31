// The one-line words at the top of a part of the report, where they come from more than one file.
// A state's own list can know something EPA's record doesn't, so a line on top must never say "nothing" over it.
import { translate } from "./i18n";
import type { Report } from "./lookup";
import type { LocalFact, StateNote } from "./types";

/** EPA's yearly standard for fine particles (PM2.5), in µg/m³. */
export const PM_YEARLY = 9;

/** What a state's list says about one water system has the system's number in its key: an open notice (boil_AK2271025), a place on the state's list of
 * failing systems (failing_CA1000009), a legal limit it is over (over_AZ0407039), PFAS over EPA's coming limit in the state's tests (pfas_AZ0402000). The most urgent first. */
const KINDS = ["boil", "failing", "over", "pfas"];
const ABOUT_A_SYSTEM = /^(boil|failing|over|pfas)_([A-Z]{2}\d{7}|\d{9})$/;

export interface SystemNotice {
  en: string;
  es: string;
  /** What to do about it, in the state list's own line, to stand right beside the notice. PFAS has its own words in the record. */
  todo?: { en: string; es: string };
  /** The line of the state's list it comes from. */
  from?: Pick<LocalFact, "key" | "url" | "en" | "es">;
}

/** Words that tell people what to drink or not to drink now. "Ask the system what to drink" isn't one of them. */
const FIRM = /[Dd]on't drink|[Dd]on't give this water|bottled water|boil it hard|full rolling boil|through a filter/;
/** What a state's list has in force on one water system, with advice like that: it stands in a box above the list of systems.
 * California's list of failing systems only says to ask, so it stays with the system. */
export const isFirmAdvice = (f: Pick<LocalFact, "key" | "section" | "en">) =>
  f.section === "water" && /^(boil|over)_/.test(f.key) && ABOUT_A_SYSTEM.test(f.key) && FIRM.test(f.en.note ?? "");

/** What the state's list has open on each water system, by its number, in the words the report prints in full further down. */
export function systemNotices(facts: LocalFact[]): Record<string, SystemNotice> {
  const rows = facts.flatMap((f) => {
    const m = ABOUT_A_SYSTEM.exec(f.key);
    return m ? [{ kind: KINDS.indexOf(m[1]), id: m[2], words: { en: f.en.one, es: f.es.one, from: { key: f.key, url: f.url, en: f.en, es: f.es }, ...(m[1] !== "pfas" && f.en.note && f.es.note ? { todo: { en: f.en.note, es: f.es.note } } : {}) } }] : [];
  });
  // One line for each system: written last wins, so the most urgent is written last.
  return Object.fromEntries(rows.sort((a, b) => b.kind - a.kind).map((r) => [r.id, r.words]));
}

/** The systems a note with a heading names. */
export const namedIn = (n: StateNote): string[] => (n.heading ? (n.about ?? n.action?.systems ?? []) : []);
/** A line in a system's record that sends the reader to the box above the list. */
export const pointsUp = (n: StateNote) => !!n.systems && /in the box above/.test(n.en);
/** Every system the state's own notes give advice on: in a box above the list, or only in the system's record. */
export function advisedSystems(notes: StateNote[]): Record<string, { where: "box" | "record"; basis?: StateNote["basis"] }> {
  const say = (where: "box" | "record", n: StateNote, ids: string[]) => ids.map((p) => [p, { where, ...(n.basis ? { basis: n.basis } : {}) }] as const);
  return Object.fromEntries([...notes.flatMap((n) => (n.advice ? say("record", n, n.systems ?? []) : [])), ...notes.flatMap((n) => say("box", n, namedIn(n)))]);
}

/** What stands in the box above the list of systems: firm advice, and "ask the system" for a place that has no record here to hold it, like a school with its own well. */
export function adviceLines(r: Pick<Report, "facts" | "water" | "unplaced" | "nowhere">): Report["facts"] {
  const has = new Set([...r.water.map((w) => w.system.pwsid), ...[...r.unplaced, ...r.nowhere].map((x) => x.pwsid)]);
  return r.facts.filter((f) => isFirmAdvice(f) || (f.section === "water" && /^(boil|over)_/.test(f.key) && ABOUT_A_SYSTEM.test(f.key) && !!f.en.note && !has.has(f.key.split("_")[1])));
}

const DAY = { en: /[A-Z][a-z]+ \d{1,2}, 20\d\d|(first|second|third|fourth) quarter of 20\d\d/, es: /\d{1,2}(\.º)? de [a-z]+ de 20\d\d|(primer|segundo|tercer|cuarto) trimestre de 20\d\d/ };
/** The short line in a system's record when its notice stands in full in the box above the list, with the day of the state's list. Null when the
 * box doesn't have it: then the record has to say it in full. */
export function noticeAbove(r: Parameters<typeof adviceLines>[0] & Pick<Report, "notices">, pwsid: string, lang: "en" | "es"): string | null {
  const from = r.notices[pwsid]?.from;
  const date = from && adviceLines(r).some((f) => f.key === from.key) && DAY[lang].exec(from[lang].one)?.[0];
  return date ? translate(lang, from.key.startsWith("boil_") ? "notice_above" : "limit_above", { date }) : null;
}

/** Sentences of a note that the short form at the top of the report leaves out or says once in its own words. Any other sentence stays. */
const LEFT_OUT = /^(This is only (about|for) |A notice may cover only part|It may have ended since|Ask your water system, or look at|The state's list has today's|If your system isn't named here|The reason listed: |The state's drinking water office is at|Ask the people who run the water what they are doing|The list doesn't say if the problem is over|Your tap may have more or less|Ask for a test of your own tap)/;
export const sentences = (s: string) => s.split(/(?<=[.!?]) (?=[A-ZÁÉÍÓÚÑ¿])/);
/** Firm advice in force here, as one thing to do at the top of the report, in the words of the state's own lines. Null when there is none. */
export function firstThing(facts: Report["facts"]): { en: string; es: string } | null {
  const list = facts.filter(isFirmAdvice).map((f) => {
    const keep = sentences(f.en.note!).map((x) => !LEFT_OUT.test(x));
    const todo = (l: "en" | "es") => sentences(f[l].note!).filter((_, i) => keep[i]).join(" ");
    return { en: { what: f.en.one, todo: todo("en") }, es: { what: f.es.one, todo: todo("es") } };
  });
  if (!list.length) return null;
  const say = (l: "en" | "es") => {
    // Notices with the same thing to do stand together, and it is said once.
    const groups = new Map<string, string[]>();
    for (const x of list) groups.set(x[l].todo, [...(groups.get(x[l].todo) ?? []), x[l].what]);
    return translate(l, list.length === 1 ? "act_notice" : "act_notices", { lines: [...groups].map(([todo, what]) => `${what.join(" ")} ${todo}`).join(" ") });
  };
  return { en: say("en"), es: say("es") };
}

/** The yearly number for fine particles that the Air part leads with: the one for this place, or else the closest monitor's. Null when there is neither. */
export function yearlyAir(r: Pick<Report, "hazards" | "facts">): { v: number; year: number | null; from: "area" | "monitor"; over: boolean } | null {
  const area = r.hazards?.pm25?.slice().sort((a, b) => b.year - a.year)[0];
  if (area) return { v: area.value, year: area.year, from: "area", over: area.value > PM_YEARLY };
  const n = r.facts.find((f) => f.key === "pm25_mean")?.n;
  return typeof n === "number" ? { v: n, year: null, from: "monitor", over: n > PM_YEARLY } : null;
}
