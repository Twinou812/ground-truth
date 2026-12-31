// The names of what EPA's violation records are about, in Spanish. The data files have them in English only, and the app
// sorts and matches by the English name, so the name is turned into Spanish only where it's shown.
// Names not listed here stay in English and are marked as English for a screen reader. tests/contaminants.test.ts lists any in a state's files.

const BYPRODUCT = "subproducto de la desinfección";
/** The English name in lower case, and the Spanish one as it reads in the middle of a sentence. A name that is a rule starts
 * with "norma": the rule was broken, which isn't the same as something found in the water. */
const ES: Record<string, string> = {
  // Names our own pipeline gives, for EPA's short codes and rules.
  "total trihalomethanes (disinfection byproduct)": `trihalometanos totales (${BYPRODUCT})`,
  "haloacetic acids (disinfection byproduct)": `ácidos haloacéticos (${BYPRODUCT})`,
  "lead and copper (rule requirements)": "norma del plomo y el cobre (requisitos)",
  "gross alpha radioactivity": "radiactividad alfa total",
  "radium-226 and -228 (radioactive)": "radio-226 y radio-228 (radiactivos)",
  uranium: "uranio",
  "coliform bacteria (total coliform rule)": "bacterias coliformes (norma de coliformes totales)",
  "coliform bacteria": "bacterias coliformes",
  "e. coli bacteria (total coliform rule)": "bacteria E. coli (norma de coliformes totales)",
  "e. coli bacteria": "bacteria E. coli",
  "surface water treatment (long term 2 rule)": "norma de tratamiento del agua superficial (Long Term 2)",
  "surface water treatment (interim enhanced rule)": "norma de tratamiento del agua superficial (provisional mejorada)",
  "surface water treatment": "norma de tratamiento del agua superficial",
  "groundwater rule (treatment/source problems)": "norma de aguas subterráneas (problemas de tratamiento o de la fuente)",
  "disinfection byproducts rule (treatment)": "norma de subproductos de la desinfección (tratamiento)",
  "operator license rule (about staffing, not a water test)": "norma de la licencia del operador (sobre el personal, no una prueba del agua)",
  "pfas (the state's own limit)": "PFAS (límite del propio estado)",
  "chlorine (disinfectant)": "cloro (desinfectante)",
  // New York's own limits. Its script (pipeline-ny/ny.py names) gives these names, so a limit set for taste doesn't read as one for health.
  "chloride (new york limit, set for taste)": "cloruro (límite del estado de Nueva York, puesto por el sabor)",
  "iron (new york limit, set for color and stains)": "hierro (límite del estado de Nueva York, puesto por el color y las manchas)",
  "manganese (new york limit)": "manganeso (límite del estado de Nueva York)",
  "sulfate (new york limit)": "sulfato (límite del estado de Nueva York)",
  "zinc (new york limit, set for taste)": "zinc (límite del estado de Nueva York, puesto por el sabor)",
  "odor (new york limit, set for smell)": "olor (límite del estado de Nueva York, puesto por el olor)",
  "color (new york limit, set for looks)": "color (límite del estado de Nueva York, puesto por el aspecto)",
  nitrate: "nitrato",
  nitrite: "nitrito",
  "nitrate + nitrite": "nitrato y nitrito",
  // EPA's own names for what has a legal limit, or had one once.
  "coliform (pre-tcr)": "bacterias coliformes (norma anterior)", "fecal coliform": "coliformes fecales", silver: "plata", lead: "plomo", copper: "cobre", tritium: "tritio", "strontium-90": "estroncio-90",
  "gross alpha, excl. radon & u": "radiactividad alfa total", "gross alpha, incl. radon & u": "radiactividad alfa total", "gross alpha, excl. radon and u": "radiactividad alfa total", aldicarb: "aldicarb", "aldicarb sulfoxide": "sulfóxido de aldicarb", "aldicarb sulfone": "sulfona de aldicarb",
  "filter backwash rule": "norma del lavado de filtros", "total coliform": "coliformes totales",
  arsenic: "arsénico", "antimony, total": "antimonio total", asbestos: "asbesto", barium: "bario", "beryllium, total": "berilio total", cadmium: "cadmio",
  chromium: "cromo", cyanide: "cianuro", fluoride: "fluoruro", mercury: "mercurio", nickel: "níquel", selenium: "selenio", "thallium, total": "talio total",
  "carbon, total": "carbono orgánico total", turbidity: "turbidez", "copper, free": "cobre", "lead summary": "plomo", "copper summary": "cobre",
  bromate: "bromato", chlorite: "clorito", chloramine: "cloramina", chlorine: "cloro", "chlorine dioxide": "dióxido de cloro",
  "gross beta particle activity": "radiactividad beta total", "combined radium (-226 & -228)": "radio-226 y radio-228 (radiactivos)", "radium-226": "radio-226", "radium-228": "radio-228",
  // Names from pipeline/rule500.py: limits and rules that EPA files as outside its national ones.
  "pfoa (a forever chemical)": "PFOA (un «químico eterno»)", "pfos (a forever chemical)": "PFOS (un «químico eterno»)", "1,4-dioxane": "1,4-dioxano",
  "treatment rule (epa's record doesn't say which)": "norma de tratamiento (el registro de la EPA no dice cuál)", "mtbe (a gasoline additive)": "MTBE (un aditivo de la gasolina)",
  chloride: "cloruro", iron: "hierro", manganese: "manganeso", zinc: "zinc", aluminum: "aluminio", odor: "olor", color: "color", "total dissolved solids (tds)": "sólidos disueltos totales (TDS)", chloromethane: "clorometano", bromomethane: "bromometano",
  chloroethane: "cloroetano", "1,2,4-trimethylbenzene": "1,2,4-trimetilbenceno", "dichloroethylene, total": "dicloroetileno total", "o-xylene": "o-xileno",
  "1,1-dichloroethylene": "1,1-dicloroetileno", "cis-1,2-dichloroethylene": "cis-1,2-dicloroetileno", "trans-1,2-dichloroethylene": "trans-1,2-dicloroetileno",
  "1,2-dichloroethane": "1,2-dicloroetano", "1,1,1-trichloroethane": "1,1,1-tricloroetano", "1,1,2-trichloroethane": "1,1,2-tricloroetano", "1,2-dichloropropane": "1,2-dicloropropano",
  "1,2,4-trichlorobenzene": "1,2,4-triclorobenceno", "o-dichlorobenzene": "o-diclorobenceno", "p-dichlorobenzene": "p-diclorobenceno", chlorobenzene: "clorobenceno",
  benzene: "benceno", toluene: "tolueno", ethylbenzene: "etilbenceno", "xylenes, total": "xilenos totales", tetrahydrofuran: "tetrahidrofurano", hexanal: "hexanal", sulfate: "sulfato", "free residual chlorine": "cloro libre residual", styrene: "estireno", "vinyl chloride": "cloruro de vinilo",
  "carbon tetrachloride": "tetracloruro de carbono", dichloromethane: "diclorometano", trichloroethylene: "tricloroetileno", tetrachloroethylene: "tetracloroetileno",
  "1,2,3-trichloropropane": "1,2,3-tricloropropano", perchlorate: "perclorato",
  "heterotrophic bacteria (hpc or spc)": "bacterias comunes del agua (conteo de heterótrofas)",
  "1,2-dibromo-3-chloropropane": "1,2-dibromo-3-cloropropano", "ethylene dibromide": "dibromuro de etileno", acrylamide: "acrilamida", epichlorohydrin: "epiclorohidrina",
  "di(2-ethylhexyl) phthalate": "ftalato de di(2-etilhexilo)", "di(2-ethylhexyl) adipate": "adipato de di(2-etilhexilo)", "benzo(a)pyrene": "benzo(a)pireno",
  hexachlorobenzene: "hexaclorobenceno", hexachlorocyclopentadiene: "hexaclorociclopentadieno", pentachlorophenol: "pentaclorofenol", "total polychlorinated biphenyls (pcb)": "bifenilos policlorados totales (PCB)",
  atrazine: "atrazina", simazine: "simazina", lasso: "alacloro (Lasso)", carbofuran: "carbofurano", chlordane: "clordano", dalapon: "dalapón", dinoseb: "dinoseb", diquat: "diquat",
  endothall: "endotal", endrin: "endrín", glyphosate: "glifosato", heptachlor: "heptacloro", "heptachlor epoxide": "epóxido de heptacloro", "bhc-gamma": "lindano", lindane: "lindano",
  methoxychlor: "metoxicloro", oxamyl: "oxamilo", picloram: "picloram", toxaphene: "toxafeno", "2,4-d": "2,4-D", "2,4,5-tp": "2,4,5-TP",
};

/** EPA's file calls total organic carbon "Carbon, total". */
const EN: Record<string, string> = { "carbon, total": "Total organic carbon", "copper, free": "Copper", "heterotrophic bacteria (hpc or spc)": "Common water bacteria (heterotrophic plate count)" };

/** Whether the name has a Spanish one. */
export const hasSpanish = (name: string) => Object.prototype.hasOwnProperty.call(ES, name.trim().toLowerCase());

/** The name in the reader's language. `start` is for the first word of a line, which gets a capital. */
export function contaminantName(name: string, lang: "en" | "es", start = false): string {
  if (lang !== "es") return EN[name.trim().toLowerCase()] ?? name;
  if (!hasSpanish(name)) return name;
  const es = ES[name.trim().toLowerCase()];
  return start ? es.charAt(0).toUpperCase() + es.slice(1) : es;
}

const isRule = (name: string) => hasSpanish(name) && ES[name.trim().toLowerCase()].startsWith("norma ");

/** The name after "the violation for" or "la infracción": a rule is broken ("de la norma de..."), a substance is over its
 * limit ("por arsénico"). */
export function violationFor(name: string, lang: "en" | "es"): string {
  if (lang !== "es") return contaminantName(name, lang);
  return isRule(name) ? `de la ${contaminantName(name, lang)}` : `por ${contaminantName(name, lang)}`;
}

/** The name that starts a line. Before "not fixed yet", Spanish says that a rule was broken, so it doesn't read as the rule
 * being what isn't fixed. */
export function violationStart(name: string, lang: "en" | "es", open: boolean): string {
  return lang === "es" && open && isRule(name) ? `Infracción ${violationFor(name, lang)}` : contaminantName(name, lang, true);
}
