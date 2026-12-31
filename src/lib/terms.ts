// The elements and chemicals a report names, with the short form that a water report prints for each (As, Pb, NO3, TTHM), and the science
// card that goes with it. src/components/Terms.tsx shows the short form, and the link, at the first mention in each list item and paragraph of the report.

export interface Term {
  /** The same for every way of writing it, so one line gives the short form once. */
  key: string;
  /** What a water report prints for it. None where the name is the short form already (PFAS). */
  abbr?: string;
  /** Science card id. It is a link only in a state that has the card. */
  card?: string;
  /** The card for a state that doesn't have that one. */
  other?: string;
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

const NITRATE = "nitrate", DBP = "disinfection-byproducts", OTHER = "other-chemicals", PM = "fine-particles-pm25", GERMS = "coliform-and-e-coli";
/** A longer name comes before a shorter one that it holds: "vinyl chloride" before "chloride". */
const TERMS: (Term & { en: string; es: string })[] = [
  { key: "arsenic", abbr: "As", card: "arsenic", en: "arsenic", es: "arsénico" },
  // The paint has a card of its own.
  { key: "lead", abbr: "Pb", card: "lead-paint-old-homes", en: "lead(?=(?:-based)? paint)", es: "(?<=pintura (?:con|de|a base de) )plomo" },
  { key: "lead", abbr: "Pb", card: "lead", en: "lead(?! (?:to|you|agency|author|scientist|the)\\b)", es: "plomo" },
  { key: "copper", abbr: "Cu", card: "copper", en: "copper", es: "cobre" },
  { key: "fluoride", abbr: "F", card: "fluoride", en: "fluoride", es: "fluoruro|flúor" },
  { key: "nitrate", abbr: "NO3", card: NITRATE, en: "nitrates?", es: "nitratos?" },
  { key: "nitrite", abbr: "NO2", card: NITRATE, en: "nitrites?", es: "nitritos?" },
  { key: "uranium", abbr: "U", card: "uranium", en: "uranium", es: "uranio" },
  { key: "radium", abbr: "Ra", card: "radium", en: "combined radium \\(-226 & -228\\)|radium-226 and -228|radium(?:-22[68])?", es: "radio-226 y radio-228|radio-22[68]|(?<!\\b(?:un|una|la|weather) )radio(?! (?:meteorológico|del tiempo|de pilas))" },
  // Not one element but a test, so it has no short form.
  { key: "alpha", card: "gross-alpha", en: "gross alpha(?: radioactivity| radiation)?", es: "(?:radiactividad |radiación )?alfa total(?: \\(Gross alpha\\))?" },
  { key: "radon", abbr: "Rn", card: "radon", en: "radon", es: "radón" },
  { key: "tthm", abbr: "TTHM", card: DBP, en: "(?:total )?trihalomethanes", es: "trihalometanos(?: totales)?" },
  { key: "haa5", abbr: "HAA5", card: DBP, en: "haloacetic acids", es: "ácidos haloacéticos" },
  // The names of both groups come first: right after one of them this is the same card again.
  { key: "dbp", card: DBP, en: "disinfection byproducts?", es: "subproductos? de la desinfección" },
  { key: "toc", abbr: "TOC", card: DBP, en: "total organic carbon", es: "carbono orgánico total" },
  { key: "sulfate", abbr: "SO4", card: "sulfate-and-sulfur-smell", en: "sulfates?", es: "sulfatos?" },
  { key: "h2s", abbr: "H2S", card: "sulfate-and-sulfur-smell", en: "hydrogen sulfide", es: "sulfuro de hidrógeno" },
  { key: "germs", card: GERMS, en: "(?:total )?coliform bacteria|(?:total )?coliforms?|E\\. ?coli(?: bacteria)?", es: "bacterias? coliformes?|coliformes?(?: totales)?|(?:bacterias? )?E\\. ?coli" },
  { key: "pm25", abbr: "PM2.5", card: PM, en: "fine particles(?: in the air)?|fine dust", es: "partículas finas(?: en el aire)?|polvo fino" },
  { key: "pm25", card: PM, en: "PM2\\.5", es: "PM2\\.5" },
  { key: "vc", abbr: "VC", card: OTHER, en: "vinyl chloride", es: "cloruro de vinilo" },
  { key: "pce", abbr: "PCE", card: OTHER, en: "tetrachloroethylene", es: "tetracloroetileno" },
  { key: "tcp", abbr: "TCP", card: "tcp-123", en: "1,2,3-trichloropropane", es: "1,2,3-tricloropropano" },
  { key: "tcp", card: "tcp-123", en: "1,2,3-TCP", es: "1,2,3-TCP" },
  { key: "dbcp", abbr: "DBCP", card: OTHER, en: "1,2-dibromo-3-chloropropane", es: "1,2-dibromo-3-cloropropano" },
  { key: "edb", abbr: "EDB", card: OTHER, en: "ethylene dibromide", es: "dibromuro de etileno" },
  { key: "perchlorate", abbr: "ClO4", card: "perchlorate", other: OTHER, en: "perchlorate", es: "perclorato" },
  { key: "tce", abbr: "TCE", card: OTHER, en: "trichloroethylene", es: "tricloroetileno" },
  { key: "clo2", abbr: "ClO2", card: OTHER, en: "chlorine dioxide", es: "dióxido de cloro" },
  { key: "chlorine", abbr: "Cl2", card: OTHER, en: "chlorine", es: "cloro" },
  { key: "chloride", abbr: "Cl", card: OTHER, en: "(?<!methylene |ethyl |polyvinyl |hydrogen )chloride", es: "cloruro(?! de)" },
  { key: "manganese", abbr: "Mn", card: OTHER, en: "manganese", es: "manganeso" },
  { key: "iron", abbr: "Fe", card: OTHER, en: "iron", es: "hierro" },
  { key: "zinc", abbr: "Zn", card: OTHER, en: "zinc", es: "zinc|cinc" },
  { key: "aluminum", abbr: "Al", card: OTHER, en: "aluminum", es: "aluminio" },
  { key: "mercury", abbr: "Hg", card: "mercury-in-fish", other: OTHER, en: "mercury", es: "mercurio" },
  { key: "cadmium", abbr: "Cd", card: OTHER, en: "cadmium", es: "cadmio" },
  { key: "chromium6", abbr: "Cr6", card: "chromium-6", other: OTHER, en: "chromium-6|hexavalent chromium", es: "cromo[ -]6|cromo hexavalente" },
  { key: "chromium", abbr: "Cr", card: OTHER, en: "chromium", es: "cromo" },
  { key: "barium", abbr: "Ba", card: OTHER, en: "barium", es: "bario" },
  { key: "beryllium", abbr: "Be", card: OTHER, en: "beryllium", es: "berilio" },
  { key: "antimony", abbr: "Sb", card: OTHER, en: "antimony", es: "antimonio" },
  { key: "selenium", abbr: "Se", card: OTHER, en: "selenium", es: "selenio" },
  { key: "thallium", abbr: "Tl", card: OTHER, en: "thallium", es: "talio" },
  { key: "nickel", abbr: "Ni", card: OTHER, en: "nickel", es: "níquel" },
  { key: "silver", abbr: "Ag", card: OTHER, en: "silver", es: "plata" },
  { key: "cyanide", abbr: "CN", card: OTHER, en: "cyanide", es: "cianuro" },
  { key: "ammonia", abbr: "NH3", card: OTHER, en: "ammonia", es: "amoniaco|amoníaco" },
  { key: "asbestos", card: "asbestos", other: OTHER, en: "asbestos", es: "asbesto" },
  { key: "benzene", card: OTHER, en: "benzene", es: "benceno" },
  { key: "dce", abbr: "DCE", card: OTHER, en: "1,1-dichloroethylene", es: "1,1-dicloroetileno" },
  { key: "dehp", abbr: "DEHP", card: OTHER, en: "di\\(2-ethylhexyl\\) phthalate", es: "ftalato de di\\(2-etilhexilo\\)" },
  { key: "chloramine", card: OTHER, en: "chloramines?", es: "cloraminas?" },
  { key: "chlorite", card: OTHER, en: "chlorite", es: "clorito" },
  { key: "thorium", abbr: "Th", card: OTHER, en: "thorium", es: "torio" },
  { key: "cobalt", abbr: "Co", card: OTHER, en: "cobalt", es: "cobalto" },
  { key: "vanadium", abbr: "V", card: OTHER, en: "vanadium", es: "vanadio" },
  { key: "molybdenum", abbr: "Mo", card: OTHER, en: "molybdenum", es: "molibdeno" },
  { key: "bromine", abbr: "Br", card: OTHER, en: "bromine", es: "bromo" },
  { key: "phosphorus", abbr: "P", card: OTHER, en: "phosphorus", es: "fósforo" },
  { key: "atrazine", card: OTHER, en: "atrazine", es: "atrazina" },
  { key: "bap", card: OTHER, en: "benzo\\(a\\)pyrene", es: "benzo\\(a\\)pireno" },
  { key: "bromate", card: OTHER, en: "bromate", es: "bromato" },
  { key: "ccl4", card: OTHER, en: "carbon tetrachloride", es: "tetracloruro de carbono" },
  { key: "chlorobenzene", card: OTHER, en: "chlorobenzene", es: "clorobenceno" },
  { key: "24d", card: OTHER, en: "2,4-D", es: "2,4-D" },
  { key: "pdcb", card: OTHER, en: "(?:p|1,4)-dichlorobenzene", es: "(?:p|1,4)-diclorobenceno" },
  { key: "dca", card: OTHER, en: "1,2-dichloroethane", es: "1,2-dicloroetano" },
  { key: "dce12", card: OTHER, en: "(?:cis-|trans-)?1,2-dichloroethylene|dichloroethylene, total", es: "(?:cis-|trans-)?1,2-dicloroetileno|dicloroetileno total" },
  { key: "dcm", card: OTHER, en: "dichloromethane|methylene chloride", es: "diclorometano|cloruro de metileno" },
  { key: "dcp", card: OTHER, en: "1,2-dichloropropane", es: "1,2-dicloropropano" },
  { key: "endothall", card: OTHER, en: "endothall", es: "endotal" },
  { key: "endrin", card: OTHER, en: "endrin", es: "endrín" },
  { key: "epichlorohydrin", card: OTHER, en: "epichlorohydrin", es: "epiclorohidrina" },
  { key: "ethylbenzene", card: OTHER, en: "ethylbenzene", es: "etilbenceno" },
  { key: "beta", card: OTHER, en: "gross beta(?: particle activity)?", es: "radiactividad beta total" },
  { key: "heptachlor", card: OTHER, en: "heptachlor(?: epoxide)?", es: "epóxido de heptacloro|heptacloro" },
  { key: "lindane", card: OTHER, en: "lindane|BHC-gamma", es: "lindano" },
  { key: "methoxychlor", card: OTHER, en: "methoxychlor", es: "metoxicloro" },
  { key: "pcp", card: OTHER, en: "pentachlorophenol", es: "pentaclorofenol" },
  { key: "pcb", abbr: "PCB", card: OTHER, en: "(?:total )?polychlorinated biphenyls", es: "bifenilos policlorados(?: totales)?" },
  { key: "pcb", card: OTHER, en: "PCBs?", es: "PCBs?" },
  { key: "simazine", card: OTHER, en: "simazine", es: "simazina" },
  { key: "styrene", card: OTHER, en: "styrene", es: "estireno" },
  { key: "toluene", card: OTHER, en: "toluene(?![- ](?:2,|diiso))", es: "tolueno(?! diiso)" },
  { key: "toxaphene", card: OTHER, en: "toxaphene", es: "toxafeno" },
  { key: "silvex", card: OTHER, en: "2,4,5-TP", es: "2,4,5-TP" },
  { key: "tca", card: OTHER, en: "1,1,[12]-trichloroethane", es: "1,1,[12]-tricloroetano" },
  { key: "xylene", card: OTHER, en: "(?:[omp]-)?xylenes?", es: "(?:[omp]-)?xilenos?" },
  { key: "acrylamide", card: OTHER, en: "acrylamide", es: "acrilamida" },
  { key: "chloromethane", card: OTHER, en: "chloromethane", es: "clorometano" },
  { key: "bromomethane", card: OTHER, en: "bromomethane", es: "bromometano" },
  { key: "chloroethane", card: OTHER, en: "chloroethane", es: "cloroetano" },
  { key: "dioxane", card: OTHER, en: "1,4-dioxane", es: "1,4-dioxano" },
  { key: "tmb", card: OTHER, en: "1,2,4-trimethylbenzene", es: "1,2,4-trimetilbenceno" },
  { key: "hexanal", card: OTHER, en: "hexanal", es: "hexanal" },
  { key: "thf", card: OTHER, en: "tetrahydrofuran", es: "tetrahidrofurano" },
  { key: "aldicarb", card: OTHER, en: "aldicarb sulfone", es: "sulfona de aldicarb" },
  { key: "mtbe", abbr: "MTBE", card: OTHER, en: "methyl tert-butyl ether", es: "éter metil terbutílico" },
  { key: "mtbe", card: OTHER, en: "MTBE", es: "MTBE" },
  { key: "strontium", abbr: "Sr-90", en: "strontium-90", es: "estroncio-90" },
  { key: "pfas", card: "pfas", en: "PFAS|PFOA|PFOS", es: "PFAS|PFOA|PFOS" },
];

/** What our own names (src/lib/contaminants.ts) have in parentheses. */
const TAIL = / \((disinfection byproduct|radioactive|rule requirements|disinfectant|subproducto de la desinfección|radiactivos|requisitos|desinfectante|New York limit[^)]*|límite del estado de Nueva York[^)]*)\)/iy;

// Lead is also a town in South Dakota: "Lead, Lawrence County", "the gold mine at Lead". With a capital after words like
// these it's the town. The violation "for Lead and copper" isn't.
const isTown = (line: string, at: number, word: string) =>
  word === "Lead" && ((/(?:\b(?:at|in|of|is|near|to|from|and)|[\p{L}],) $/u.test(line.slice(0, at)) && !/^ and copper/.test(line.slice(at + 4))) || /^, (?:Lawrence|South Dakota|Whitewood)/.test(line.slice(at + 4)));

// "Silver Creek" is a place, and silver carp is a fish.
const finders = Object.fromEntries((["en", "es"] as const).map((l) => [l, new RegExp(`(?<![\\p{L}\\d-])(?:${TERMS.map((x) => `(${x[l]})`).join("|")})(?![\\p{L}\\d])(?! (?:Creek|City|Lake|Springs?|Mountain|Butte|County|Valley|carp)\\b)`, "giu")])) as Record<"en" | "es", RegExp>;

/** Cuts a line into plain words and the names in it. Put back together, the pieces say exactly what the line said. */
export function termPieces(line: string, lang: "en" | "es"): (string | TermPiece)[] {
  const out: (string | TermPiece)[] = [];
  line.split(new RegExp(`(${OPEN}[^${CLOSE}]*${CLOSE})`)).forEach((part) => {
    if (part.startsWith(OPEN)) return void out.push(part.slice(1, -1));
    let at = 0;
    for (const m of part.matchAll(finders[lang])) {
      // "Fine particles (PM2.5)": the short form in there is taken already.
      if (m.index < at) continue;
      // La Plata is a county in Colorado.
      if (isTown(part, m.index, m[0]) || (m[0] === "Plata" && /\bLa $/.test(part.slice(0, m.index)))) continue;
      const hit = TERMS[m.slice(1).findIndex((x) => x !== undefined)];
      // "Total trihalomethanes (TTHM), disinfection byproduct": the name before it has the link to that card already.
      const last = out[out.length - 1];
      if (hit.key === "dbp" && m.index - at < 4 && typeof last === "object" && last.card === DBP) continue;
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
      out.push({ key: hit.key, text, ...(abbr ? { abbr } : {}), ...(hit.card ? { card: hit.card } : {}), ...(hit.other ? { other: hit.other } : {}), ...(tail ? { tail } : {}) });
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

/** What one line of the report is, for the names in it: the closest of these around a name. */
export const LINE = "p, li, summary, dt, dd, td, th, h2, h3, h4, div";

/** Which names get their short form: in each line (a list item, a test or violation, a paragraph) the first of its kind, whatever stood in the lines before.
 * Names that are joined get it together, so "Lead (Pb) and copper (Cu)" never has just one. */
export function pickNames<T extends { key: string; line: unknown; run?: string }>(names: T[]): T[] {
  const seen = new Map<unknown, Set<string>>(), picked = new Set<T>();
  for (const x of names) {
    const mine = seen.get(x.line) ?? new Set<string>();
    seen.set(x.line, mine);
    if (!mine.has(x.key)) picked.add(x);
    mine.add(x.key);
  }
  const runs = new Set([...picked].map((x) => x.run).filter(Boolean));
  return names.filter((x) => picked.has(x) || (x.run && runs.has(x.run)));
}

/** The cards every state has (public/data/cards). A state's own list, in its local file, adds the rest. */
export const SHARED = new Set([
  "arsenic", "lead", "lead-paint-old-homes", "fluoride", "nitrate", "sulfate-and-sulfur-smell", "coliform-and-e-coli", "fine-particles-pm25",
  "copper", "gross-alpha", "radium", "uranium", "radon", "pfas", "other-chemicals",
]);
export const hasTermCard = (id: string, own: string[] | undefined) => SHARED.has(id) || !!own?.includes(id);

/** States whose uranium card is "Uranium, radium and gross alpha": the card for radium and gross alpha there (tests/limits.test.ts compares this with the cards). */
export const ONE_CARD = new Set(["CO", "CT", "DE", "FL", "GA", "IA", "ID", "IL", "KS", "MA", "MD", "ME", "MN", "MO", "MT", "NC", "ND", "NH", "NJ", "OH", "RI", "SC", "SD", "TN", "UT", "VT", "WA", "WI", "WY"]);
export const cardIn = (id: string, st: string | null | undefined) => ((id === "radium" || id === "gross-alpha") && st && ONE_CARD.has(st) ? "uranium" : id);

/** The names and what they have, for the test that a name in the data has a short form and a card. */
export const termOf = (words: string, lang: "en" | "es") => termPieces(words, lang).filter((x): x is TermPiece => typeof x !== "string");
