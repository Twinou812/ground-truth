// Dates from the data, shown in the reader's language. Data files may give
// "2026-09", "2026-09-30" or an English "September 2026"; none of them should
// reach a Spanish page as English words.
const EN_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"];

/** "2026-09", "2026-09-30" or "September 2026" → [2026, 8] (month from 0), else null. */
export function parseMonth(s: string | null | undefined): [number, number] | null {
  const v = (s ?? "").trim();
  const iso = /^(\d{4})-(\d{2})/.exec(v);
  if (iso) return [Number(iso[1]), Number(iso[2]) - 1];
  const words = /^([a-z]+)\.?,?\s+(\d{4})$/i.exec(v);
  if (words) {
    const m = EN_MONTHS.findIndex((x) => x.startsWith(words[1].toLowerCase().slice(0, 3)));
    if (m >= 0) return [Number(words[2]), m];
  }
  return null;
}

/** "September 2026" or "septiembre de 2026". Anything unreadable is shown as a dash, not raw text. */
export function monthYear(s: string | null | undefined, lang: "en" | "es") {
  const p = parseMonth(s);
  if (!p) return "—";
  return new Date(p[0], p[1], 1).toLocaleDateString(lang === "es" ? "es-US" : "en-US", { month: "long", year: "numeric" });
}

/** "January to December 2026", "January 2024 to December 2026", or the end alone when the start isn't known. */
export function period(start: string | null | undefined, end: string | null | undefined, lang: "en" | "es") {
  const a = parseMonth(start), b = parseMonth(end);
  if (!a || !b || (a[0] === b[0] && a[1] === b[1])) return monthYear(end, lang);
  const from = a[0] === b[0] ? new Date(a[0], a[1], 1).toLocaleDateString(lang === "es" ? "es-US" : "en-US", { month: "long" }) : monthYear(start, lang);
  return `${from} ${lang === "es" ? "a" : "to"} ${monthYear(end, lang)}`;
}

/** "December 23, 2026" or "23 de diciembre de 2026", from "2026-12-23". */
export function fullDate(s: string | null | undefined, lang: "en" | "es") {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec((s ?? "").trim());
  if (!m) return monthYear(s, lang);
  return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])).toLocaleDateString(lang === "es" ? "es-US" : "en-US", {
    month: "long",
    day: "numeric",
    year: "numeric",
  });
}

/** "from January 2022 to June 2026", "from April to June 2026" or "in June 2026"; "de abril a junio de 2026" in Spanish. */
export function monthSpan(from: string, to: string, lang: "en" | "es") {
  const a = parseMonth(from);
  const b = parseMonth(to);
  if (!a || !b) return "—";
  const month = (m: number) => new Date(2000, m, 1).toLocaleDateString(lang === "es" ? "es-US" : "en-US", { month: "long" });
  if (a[0] === b[0] && a[1] === b[1]) return `${lang === "es" ? "en" : "in"} ${monthYear(to, lang)}`;
  const start = a[0] === b[0] ? month(a[1]) : monthYear(from, lang);
  return lang === "es" ? `de ${start} a ${monthYear(to, lang)}` : `from ${start} to ${monthYear(to, lang)}`;
}
