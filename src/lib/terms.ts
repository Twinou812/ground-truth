// The elements and chemicals a report names, with the short form that a water report prints for each (As, Pb, NO3, TTHM), and the science
// card that goes with it. src/components/Terms.tsx shows the short form, and the link, at the first mention in each part of the report.

export interface Term {
  /** The same for every way of writing it, so one part of the report gives the short form once. */
  key: string;
  /** What a water report prints for it. None where the name is the short form already (PFAS). */
  abbr?: string;
  /** Science card id. It is a link only in a state that has the card. */
  card?: string;
}
export interface TermPiece extends Term {
  /** The words as the sentence has them. */
  text: string;
  /** What our own names have in parentheses right after, like "disinfection byproduct": with a short form there it follows a comma, or two
   * parentheses would stand side by side. */
  tail?: string;
}

/** Names that aren't ours to split (a water system's, a mine's) stand between these two marks. */
const [OPEN, CLOSE] = ["\uE000", "\uE001"];
export const asName = (s: string) => `${OPEN}${s}${CLOSE}`;

const NITRATE = "nitrate", DBP = "disinfection-byproducts";
/** A longer name comes before a shorter one that it holds: "vinyl chloride" before "chloride". */
const TERMS: (Term & { en: string; es: string })[] = [
  { key: "arsenic", abbr: "As", card: "arsenic", en: "arsenic", es: "arsénico" },
  // The paint has a card of its own.
  { key: "lead", abbr: "Pb", card: "lead-paint-old-homes", en: "lead(?=(?:-based)? paint)", es: "(?<=pintura (?:con|de|a base de) )plomo" },
  { key: "lead", abbr: "Pb", card: "lead", en: "lead(?! (?:to|you|agency|author|scientist|the)\\b)", es: "plomo" },
  { key: "copper", abbr: "Cu", en: "copper", es: "cobre" },
  { key: "fluoride", abbr: "F", card: "fluoride", en: "fluoride", es: "fluoruro|flúor" },
  { key: "nitrate", abbr: "NO3", card: NITRATE, en: "nitrates?", es: "nitratos?" },
  { key: "nitrite", abbr: "NO2", card: NITRATE, en: "nitrites?", es: "nitritos?" },
  { key: "uranium", abbr: "U", card: "uranium", en: "uranium", es: "uranio" },
  { key: "radium", abbr: "Ra", card: "radium", en: "combined radium \\(-226 & -228\\)|radium-226 and -228|radium(?:-22[68])?", es: "radio-226 y radio-228|radio-22[68]|radio(?= \\(Radium\\))" },
  { key: "radon", abbr: "Rn", card: "radon", en: "radon", es: "radón" },
  { key: "tthm", abbr: "TTHM", card: DBP, en: "(?:total )?trihalomethanes", es: "trihalometanos(?: totales)?" },
  { key: "haa5", abbr: "HAA5", card: DBP, en: "haloacetic acids", es: "ácidos haloacéticos" },
  { key: "toc", abbr: "TOC", en: "total organic carbon", es: "carbono orgánico total" },
  { key: "sulfate", abbr: "SO4", card: "sulfate-and-sulfur-smell", en: "sulfates?", es: "sulfatos?" },
  { key: "h2s", abbr: "H2S", card: "sulfate-and-sulfur-smell", en: "hydrogen sulfide", es: "sulfuro de hidrógeno" },
  { key: "vc", abbr: "VC", en: "vinyl chloride", es: "cloruro de vinilo" },
  { key: "pce", abbr: "PCE", en: "tetrachloroethylene", es: "tetracloroetileno" },
  { key: "tce", abbr: "TCE", en: "trichloroethylene", es: "tricloroetileno" },
  { key: "clo2", abbr: "ClO2", en: "chlorine dioxide", es: "dióxido de cloro" },
  { key: "chlorine", abbr: "Cl2", en: "chlorine", es: "cloro" },
  { key: "chloride", abbr: "Cl", en: "(?<!methylene |ethyl |polyvinyl |hydrogen )chloride", es: "cloruro(?! de)" },
  { key: "manganese", abbr: "Mn", en: "manganese", es: "manganeso" },
  { key: "iron", abbr: "Fe", en: "iron", es: "hierro" },
  { key: "zinc", abbr: "Zn", en: "zinc", es: "zinc|cinc" },
  { key: "aluminum", abbr: "Al", en: "aluminum", es: "aluminio" },
  { key: "mercury", abbr: "Hg", en: "mercury", es: "mercurio" },
  { key: "cadmium", abbr: "Cd", en: "cadmium", es: "cadmio" },
  { key: "chromium", abbr: "Cr", en: "chromium", es: "cromo" },
  { key: "barium", abbr: "Ba", en: "barium", es: "bario" },
  { key: "beryllium", abbr: "Be", en: "beryllium", es: "berilio" },
  { key: "antimony", abbr: "Sb", en: "antimony", es: "antimonio" },
  { key: "selenium", abbr: "Se", en: "selenium", es: "selenio" },
  { key: "thallium", abbr: "Tl", en: "thallium", es: "talio" },
  { key: "nickel", abbr: "Ni", en: "nickel", es: "níquel" },
  { key: "silver", abbr: "Ag", en: "silver", es: "plata" },
  { key: "cyanide", abbr: "CN", en: "cyanide", es: "cianuro" },
  { key: "ammonia", abbr: "NH3", en: "ammonia", es: "amoniaco|amoníaco" },
  { key: "strontium", abbr: "Sr-90", en: "strontium-90", es: "estroncio-90" },
  { key: "pfas", card: "pfas", en: "PFAS|PFOA|PFOS", es: "PFAS|PFOA|PFOS" },
];

/** What our own names (src/lib/contaminants.ts) have in parentheses. */
const TAIL = / \((disinfection byproduct|radioactive|rule requirements|disinfectant|subproducto de la desinfección|radiactivos|requisitos|desinfectante)\)/iy;

// "Silver Creek" is a place.
const finders = Object.fromEntries((["en", "es"] as const).map((l) => [l, new RegExp(`(?<![\\p{L}\\d-])(?:${TERMS.map((x) => `(${x[l]})`).join("|")})(?![\\p{L}\\d])(?! (?:Creek|City|Lake|Springs?|Mountain|County)\\b)`, "giu")])) as Record<"en" | "es", RegExp>;

/** Cuts a line into plain words and the names in it. Put back together, the pieces say exactly what the line said. */
export function termPieces(line: string, lang: "en" | "es"): (string | TermPiece)[] {
  const out: (string | TermPiece)[] = [];
  line.split(new RegExp(`(${OPEN}[^${CLOSE}]*${CLOSE})`)).forEach((part) => {
    if (part.startsWith(OPEN)) return void out.push(part.slice(1, -1));
    let at = 0;
    for (const m of part.matchAll(finders[lang])) {
      const hit = TERMS[m.slice(1).findIndex((x) => x !== undefined)];
      let abbr = hit.abbr, end = m.index + m[0].length, text = m[0];
      // "trihalomethanes (TTHMs)": the line gives the short form itself.
      const said = abbr && new RegExp(`^ \\(${abbr}s?\\)`).exec(part.slice(end));
      if (said) {
        abbr = undefined;
        text += said[0];
        end += said[0].length;
      }
      TAIL.lastIndex = end;
      const tail = abbr ? TAIL.exec(part)?.[1] : undefined;
      if (m.index > at) out.push(part.slice(at, m.index));
      out.push({ key: hit.key, text, ...(abbr ? { abbr } : {}), ...(hit.card ? { card: hit.card } : {}), ...(tail ? { tail } : {}) });
      at = end + (tail ? tail.length + 3 : 0);
    }
    if (at < part.length) out.push(part.slice(at));
  });
  return out;
}

/** Only words like these stand between two names that go together: "lead and copper", "el plomo, el arsénico". */
const JOINED = /^(?:,|,? (?:and|or|y|e|o|u|ni|&|\+)|,(?: (?:and|or))?)(?: (?:el|la|los|las))? $/;
/** For each piece, the number of the run of joined names it is in, if it is in one. "Lead and lead compounds" is one name twice, not a run. */
export function termRuns(pieces: (string | TermPiece)[]): (number | undefined)[] {
  const out: (number | undefined)[] = pieces.map(() => undefined);
  let run = 0;
  for (let i = 2; i < pieces.length; i++) {
    const [a, between, b] = [pieces[i - 2], pieces[i - 1], pieces[i]];
    if (typeof a === "string" || typeof between !== "string" || typeof b === "string" || a.tail || !JOINED.test(between)) continue;
    if (pieces.some((x, j) => typeof x !== "string" && x.key === b.key && (j === i - 2 || (out[i - 2] !== undefined && out[j] === out[i - 2])))) continue;
    out[i] = out[i - 2] ??= ++run;
  }
  return out;
}

/** Which names get their short form: in each block (one water system, or else one part of the report) the first of its kind, and one in plain
 * view before one folded away deeper. Names that are joined get it together, so "Lead (Pb) and copper (Cu)" never has just one. */
export function pickNames<T extends { key: string; block: unknown; depth: number; run?: string }>(names: T[]): T[] {
  const best = new Map<unknown, Map<string, T>>();
  for (const x of names) {
    const mine = best.get(x.block) ?? new Map<string, T>();
    best.set(x.block, mine);
    const now = mine.get(x.key);
    if (!now || x.depth < now.depth) mine.set(x.key, x);
  }
  const picked = new Set([...best.values()].flatMap((m) => [...m.values()]));
  const runs = new Set([...picked].map((x) => x.run).filter(Boolean));
  return names.filter((x) => picked.has(x) || (x.run && runs.has(x.run)));
}

/** The cards every state has (public/data/cards). A state's own list, in its local file, adds the rest. */
const SHARED = new Set(["arsenic", "lead", "lead-paint-old-homes", "fluoride", "nitrate", "sulfate-and-sulfur-smell"]);
export const hasTermCard = (id: string, own: string[] | undefined) => SHARED.has(id) || !!own?.includes(id);
