/** Small amounts and chances said right in both languages: "1 pound", not "1 pounds"; "less than 1 pound", not "0 pounds". */
type Lang = "en" | "es";

/** Pounds released, for amounts above zero. */
export function pounds(lbs: number, lang: Lang) {
  const n = Math.round(lbs);
  if (n < 1) return lang === "es" ? "menos de 1 libra" : "less than 1 pound";
  if (n === 1) return lang === "es" ? "1 libra" : "1 pound";
  return `${n.toLocaleString(lang === "es" ? "es-US" : "en-US")} ${lang === "es" ? "libras" : "pounds"}`;
}

/** A chance from 0 to 1, as words that fit after "at" and after "una probabilidad de". */
export function chance(share: number, lang: Lang) {
  if (share < 0.01) return lang === "es" ? "menos del 1%" : "less than 1%";
  return `${lang === "es" ? "más o menos el" : "about"} ${Math.round(share * 100)}%`;
}

/** A data center's own name, or that it has none and who runs it. */
export function dataCenterName(d: { name?: string | null; operator?: string | null }, lang: Lang) {
  if (d.name) return d.name;
  const none = lang === "es" ? "Centro de datos sin nombre" : "Unnamed data center";
  return d.operator ? `${none} (${lang === "es" ? "lo opera" : "run by"} ${d.operator})` : none;
}
