// Reads finished reports the way a person does: every section, with every fold and science card open. In each line (a list item, a paragraph, a
// heading inside a section) the first mention of an element, a chemical or anything else we have a science card for must be a link to that card,
// and have its short form where it has one. The list of names below is this check's own, on purpose: it doesn't ask src/lib/terms.ts what to look for.
//   JSDOM_PATH=/path/to/jsdom node tests/smoke-links.cjs 8765 [ZIP codes]      (the built site on that port)
//   COUNT=1 only counts, and fails on nothing.
const { JSDOM, VirtualConsole } = require(process.env.JSDOM_PATH || "jsdom");
const { readFileSync, readdirSync, existsSync } = require("node:fs");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const [port, ...asked] = process.argv.slice(2);
const LINE = "p, li, summary, dt, dd, td, th, h2, h3, h4, div";
const DBP = "disinfection-byproducts", OTHER = "other-chemicals";
// key: [card, short form, English, Spanish]
const NAMES = {
  arsenic: ["arsenic", "As", "arsenic", "arsénico"],
  lead: [/^lead/, "Pb", "lead(?! (?:to|you|agency|author|scientist|the)\\b)", "plomo"],
  copper: ["copper", "Cu", "copper", "cobre"],
  fluoride: ["fluoride", "F", "fluoride", "fluoruro|flúor"],
  nitrate: ["nitrate", "NO3", "nitrates?", "nitratos?"],
  nitrite: ["nitrate", "NO2", "nitrites?", "nitritos?"],
  uranium: ["uranium", "U", "uranium", "uranio"],
  radium: [/^(radium|uranium)$/, "Ra", "radium", "(?<!(?:un|una|la|weather) )radio(?! (?:meteorológico|del tiempo|de pilas))"],
  alpha: [/^(gross-alpha|uranium)$/, null, "gross alpha", "alfa total"],
  radon: ["radon", "Rn", "radon", "radón"],
  tthm: [DBP, "TTHM", "trihalomethanes", "trihalometanos"],
  haa5: [DBP, "HAA5", "haloacetic acids", "ácidos haloacéticos"],
  dbp: [DBP, null, "disinfection byproducts?", "subproductos? de la desinfección"],
  toc: [DBP, "TOC", "total organic carbon", "carbono orgánico total"],
  sulfate: ["sulfate-and-sulfur-smell", "SO4", "sulfates?", "sulfatos?"],
  h2s: ["sulfate-and-sulfur-smell", "H2S", "hydrogen sulfide", "sulfuro de hidrógeno"],
  germs: ["coliform-and-e-coli", null, "coliforms?|E\\. ?coli", "coliformes?|E\\. ?coli"],
  pfas: ["pfas", null, "PFAS|PFOA|PFOS", "PFAS|PFOA|PFOS"],
  pm25: ["fine-particles-pm25", "PM2.5", "fine particles|PM2\\.5", "partículas finas|PM2\\.5"],
  selenium: [OTHER, "Se", "selenium", "selenio"], chromium: [OTHER, "Cr", "(?<!hexavalent )chromium(?!-6)", "cromo(?! hexavalente|[ -]6)"], cadmium: [OTHER, "Cd", "cadmium", "cadmio"],
  barium: [OTHER, "Ba", "barium", "bario"], beryllium: [OTHER, "Be", "beryllium", "berilio"], antimony: [OTHER, "Sb", "antimony", "antimonio"],
  thallium: [OTHER, "Tl", "thallium", "talio"], cyanide: [OTHER, "CN", "cyanide", "cianuro"], asbestos: [/^(asbestos|other-chemicals)$/, null, "asbestos", "asbesto"],
  benzene: [OTHER, null, "benzene", "benceno"], vc: [OTHER, "VC", "vinyl chloride", "cloruro de vinilo"], pce: [OTHER, "PCE", "tetrachloroethylene", "tetracloroetileno"],
  tce: [OTHER, "TCE", "trichloroethylene", "tricloroetileno"], dce: [OTHER, "DCE", "1,1-dichloroethylene", "1,1-dicloroetileno"], dehp: [OTHER, "DEHP", "di\\(2-ethylhexyl\\) phthalate", "ftalato de di\\(2-etilhexilo\\)"],
  chloramine: [OTHER, null, "chloramines?", "cloraminas?"], chlorite: [OTHER, null, "chlorite", "clorito"], clo2: [OTHER, "ClO2", "chlorine dioxide", "dióxido de cloro"], chlorine: [OTHER, "Cl2", "chlorine(?! dioxide)", "(?<!dióxido de )cloro"],
  silver: [OTHER, "Ag", "silver", "plata"], chloride: [OTHER, "Cl", "(?<!vinyl |methylene |ethyl |polyvinyl )chloride", "cloruro(?! de)"], perchlorate: [/^(perchlorate|other-chemicals)$/, "ClO4", "perchlorate", "perclorato"],
  thorium: [OTHER, "Th", "thorium", "torio"], cobalt: [OTHER, "Co", "cobalt", "cobalto"], vanadium: [OTHER, "V", "vanadium", "vanadio"], molybdenum: [OTHER, "Mo", "molybdenum", "molibdeno"],
  bromine: [OTHER, "Br", "bromine", "bromo"], phosphorus: [OTHER, "P", "phosphorus", "fósforo"], dbcp: [OTHER, "DBCP", "1,2-dibromo-3-chloropropane", "1,2-dibromo-3-cloropropano"], edb: [OTHER, "EDB", "ethylene dibromide", "dibromuro de etileno"],
  tcp: ["tcp-123", null, "1,2,3-trichloropropane|1,2,3-TCP", "1,2,3-tricloropropano|1,2,3-TCP"], chromium6: [/^(chromium-6|other-chemicals)$/, "Cr6", "chromium-6|hexavalent chromium", "cromo[ -]6|cromo hexavalente"],
  mercury: [/^(mercury-in-fish|other-chemicals)$/, "Hg", "mercury", "mercurio"], manganese: [OTHER, "Mn", "manganese", "manganeso"], iron: [OTHER, "Fe", "iron", "hierro"], zinc: [OTHER, "Zn", "zinc", "zinc|cinc"],
  "atrazine": [OTHER, null, "atrazine", "atrazina"],
  "bap": [OTHER, null, "benzo\\(a\\)pyrene", "benzo\\(a\\)pireno"],
  "bromate": [OTHER, null, "bromate", "bromato"],
  "ccl4": [OTHER, null, "carbon tetrachloride", "tetracloruro de carbono"],
  "chlorobenzene": [OTHER, null, "chlorobenzene", "clorobenceno"],
  "24d": [OTHER, null, "2,4-D", "2,4-D"],
  "pdcb": [OTHER, null, "(?:p|1,4)-dichlorobenzene", "(?:p|1,4)-diclorobenceno"],
  "dca": [OTHER, null, "1,2-dichloroethane", "1,2-dicloroetano"],
  "dce12": [OTHER, null, "(?:cis-|trans-)?1,2-dichloroethylene|dichloroethylene, total", "(?:cis-|trans-)?1,2-dicloroetileno|dicloroetileno total"],
  "dcm": [OTHER, null, "dichloromethane|methylene chloride", "diclorometano|cloruro de metileno"],
  "dcp": [OTHER, null, "1,2-dichloropropane", "1,2-dicloropropano"],
  "endothall": [OTHER, null, "endothall", "endotal"],
  "endrin": [OTHER, null, "endrin", "endrín"],
  "epichlorohydrin": [OTHER, null, "epichlorohydrin", "epiclorohidrina"],
  "ethylbenzene": [OTHER, null, "ethylbenzene", "etilbenceno"],
  "beta": [OTHER, null, "gross beta(?: particle activity)?", "radiactividad beta total"],
  "heptachlor": [OTHER, null, "heptachlor(?: epoxide)?", "epóxido de heptacloro|heptacloro"],
  "lindane": [OTHER, null, "lindane|BHC-gamma", "lindano"],
  "methoxychlor": [OTHER, null, "methoxychlor", "metoxicloro"],
  "pcp": [OTHER, null, "pentachlorophenol", "pentaclorofenol"],
  "pcb": [OTHER, null, "(?:total )?polychlorinated biphenyls|PCBs?", "bifenilos policlorados(?: totales)?|PCBs?"],
  "simazine": [OTHER, null, "simazine", "simazina"],
  "styrene": [OTHER, null, "styrene", "estireno"],
  "toluene": [OTHER, null, "toluene(?![- ](?:2,|diiso))", "tolueno(?! diiso)"],
  "toxaphene": [OTHER, null, "toxaphene", "toxafeno"],
  "silvex": [OTHER, null, "2,4,5-TP", "2,4,5-TP"],
  "tca": [OTHER, null, "1,1,[12]-trichloroethane", "1,1,[12]-tricloroetano"],
  "xylene": [OTHER, null, "(?:[omp]-)?xylenes?", "(?:[omp]-)?xilenos?"],
  "acrylamide": [OTHER, null, "acrylamide", "acrilamida"],
  "chloromethane": [OTHER, null, "chloromethane", "clorometano"],
  "bromomethane": [OTHER, null, "bromomethane", "bromometano"],
  "chloroethane": [OTHER, null, "chloroethane", "cloroetano"],
  "dioxane": [OTHER, null, "1,4-dioxane", "1,4-dioxano"],
  "tmb": [OTHER, null, "1,2,4-trimethylbenzene", "1,2,4-trimetilbenceno"],
  "hexanal": [OTHER, null, "hexanal", "hexanal"],
  "thf": [OTHER, null, "tetrahydrofuran", "tetrahidrofurano"],
  "aldicarb": [OTHER, null, "aldicarb sulfone", "sulfona de aldicarb"],
  "mtbe": [OTHER, null, "methyl tert-butyl ether|MTBE", "éter metil terbutílico|MTBE"],
  nickel: [OTHER, "Ni", "nickel", "níquel"], aluminum: [OTHER, "Al", "aluminum", "aluminio"], ammonia: [OTHER, "NH3", "ammonia", "amoniaco|amoníaco"],
};
const PLACE = "(?! (?:Creek|City|Lake|Springs?|Mountain|Butte|Canyon|Valley|County|Hill|Oaks|Schist|carp|smelter town)\\b)";
const FIND = Object.fromEntries(["en", "es"].map((l, i) => [l, Object.entries(NAMES).map(([k, x]) => [k, new RegExp(`(?<![\\p{L}\\d-]|sodium |barium |hydrogen )(?:${x[2 + i]})(?![\\p{L}\\d])${PLACE}`, "giu")])]));
// The list above has to know every name that the data can print: each violation in every state's records, and each entry on the list card.
{
  const RULE = /^(Groundwater rule|Pipe list|Surface water|Operator|Long Term|Interim Enhanced|Filter Backwash|Public notice|Consumer|Treatment rule|Turbidity|Color|Odor|pH|Total dissolved|Heterotrophic)/i;
  const names = new Set(), root = `${__dirname}/../public/data/`;
  for (const st of readdirSync(root).filter((x) => /^[A-Z]{2}$/.test(x) && existsSync(`${root}${x}/water-systems.json`)))
    for (const r of JSON.parse(readFileSync(`${root}${st}/water-systems.json`, "utf8")).rows) for (const v of [r.violations_5y, r.older?.open, r.older?.past].flatMap((x) => x ?? [])) names.add(v.contaminant === "Carbon, total" ? "Total organic carbon" : v.contaminant) /* as the page prints it */;
  const unknown = [...names].filter((x) => !RULE.test(x) && !FIND.en.some(([, re]) => x.search(re) >= 0)).map((x) => `en ${x}`);
  for (const [l, dir] of [["en", ""], ["es", "es/"]]) for (const x of JSON.parse(readFileSync(`${root}cards/${dir}other-chemicals.json`, "utf8")).limits)
    for (const n of (x.value === "none" ? x.label.split(/, (?!\d)| and | y (?=\S+$)/) : [x.label.replace(/, (?:EPA|límite legal|guía).*/, "")])) if (!FIND[l].some(([, re]) => n.search(re) >= 0)) unknown.push(`${l} card: ${n}`);
  if (unknown.length) { console.log(`FAIL: this check doesn't look for ${unknown.join("; ")}`); process.exit(1); }
}
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
async function open(lang, page = "") {
  const vc = new VirtualConsole(), errs = [], base = `http://${process.env.HOST || "localhost"}:${port}/`;
  vc.on("jsdomError", (e) => errs.push(e.message.slice(0, 200))); vc.on("error", (e) => errs.push(String(e).slice(0, 200)));
  const dom = await JSDOM.fromURL(base + page, { runScripts: "dangerously", resources: "usable", pretendToBeVisual: true, virtualConsole: vc, beforeParse(w) {
    w.fetch = (u, o) => fetch(new URL(u, base).href, o);
    w.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {} });
    w.scrollTo = () => {}; w.HTMLElement.prototype.scrollIntoView = function () {};
    for (const k of ["TextEncoder", "TextDecoder", "ReadableStream", "TransformStream", "WritableStream", "MessageChannel", "structuredClone", "Response", "Request", "Headers", "AbortController"]) if (!w[k]) w[k] = globalThis[k];
    w.crypto.subtle = globalThis.crypto.subtle; w.requestIdleCallback = (f) => setTimeout(f, 1); w.localStorage.setItem("gt-lang", lang);
  } });
  return { w: dom.window, d: dom.window.document, errs };
}
const until = async (f, ms = 15000) => { const t = Date.now(); while (Date.now() - t < ms) { if (f()) return true; await wait(40); } return false; };
/** Waits until the page has stopped changing, however busy the computer is. */
const still = async (rep, wait) => { for (let was = -1, same = 0, i = 0; same < 3 && i < 100; i++) { await wait(100); const now = rep.innerHTML.length; same = now === was ? same + 1 : 0; was = now; } };
/** What stays without a link, and why. */
function excuse(el, rep, word) {
  const a = el.closest("a:not(.term)"); if (a && rep.contains(a)) return "words of another link";
  if (el.closest("button, select, label")) return "a button";
  if (el.closest("summary")) return "the title of a fold: pressing it opens the fold";
  if (el.closest("h1, h2, h3, h4")) return "a heading";
  if (word.length > 3 && !/pf|coli/i.test(word) && word === word.toUpperCase()) return "a company's name, in capitals as EPA prints it";
  return null;
}
/** Every line's first mention of each name, in reading order: { section, line, key, word, bad, why }. */
function read(rep, lang, w, page = null) {
  const lines = new Map(), F = w.NodeFilter, walk = rep.ownerDocument.createTreeWalker(rep, F.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    const el = n.parentElement; if (el.closest("script, style, [hidden], .sr-only")) continue;
    const line = el.closest(LINE); if (!line) continue;
    const x = lines.get(line) ?? { text: "", at: [] }; lines.set(line, x);
    x.at.push([x.text.length, el]); x.text += n.data;
  }
  const out = [];
  // A short form printed twice in a row, "(PM2.5)PM2.5)" or "(Pb) (Pb)".
  for (const [line, { text }] of lines) { const m = /\(([\w.-]+)\) ?\(?\1\)/.exec(text); if (m) out.push({ section: line.closest("section[id]")?.id ?? "top", key: "twice", word: m[0], text, line, bad: ["short form that stands there once"], at: text.slice(Math.max(0, m.index - 60), m.index + 40) }); }
  for (const [line, { text, at }] of lines) for (const [key, re] of FIND[lang]) {
    const [card, abbr] = NAMES[key]; let hits = [...text.matchAll(re)].filter((h) => !/^[^,.(]* \((?:mine|mina|mill|molino)\)/.test(text.slice(h.index))); // "Silver Spur (mine)" is a name
    // La Plata is a county, and Lead is also a town in South Dakota: "a gold mine at Lead".
    if (key === "silver") hits = hits.filter((h) => !(h[0] === "Plata" && text.slice(0, h.index).endsWith("La ")));
    // Two water systems in Florida, by their whole names: a club and a mobile home park. The word isn't about silver in water. Any other "silver" still counts.
    if (key === "silver") hits = hits.filter((h) => !/^Silver (?:Dollar Shooters Club|Palm Mobile Homes)(?![\p{L}\d])/u.test(text.slice(h.index)));
    // One factory chemical, by its whole name as EPA prints it (a plant in Delaware). It isn't the sulfate that a water test finds. Any other "sulfate" still counts.
    if (key === "sulfate") hits = hits.filter((h) => !(/Hydrazine $/.test(text.slice(0, h.index)) && /^sulfate \(1:1\)/.test(text.slice(h.index))));
    // One factory chemical, by its whole name as EPA prints it (a flour mill and a pasta plant in North Dakota). It is a gas that kills insects in food plants, not the fluoride that a water test finds, so a link to the fluoride card would be wrong. Any other "fluoride" still counts.
    if (key === "fluoride") hits = hits.filter((h) => !(/(?<![\p{L}\d])Sulfuryl $/u.test(text.slice(0, h.index)) && /^fluoride(?![\p{L}\d])/.test(text.slice(h.index))));
    // One water system in Minnesota, by its whole name: a mobile home park. The word isn't about iron in water. Any other "iron" still counts.
    if (key === "iron") hits = hits.filter((h) => !/^Iron Bowl Mobile Home Park(?![\p{L}\d])/u.test(text.slice(h.index)));
    if (key === "lead") hits = hits.filter((h) => !(h[0] === "Lead" && / at $/.test(text.slice(0, h.index))));
    if (!hits.length) continue;
    const elAt = (i) => at.filter(([s]) => s <= i).pop()[1];
    const own = line.closest("details[data-card]")?.getAttribute("data-card") ?? page, isCard = (id) => (card instanceof RegExp ? card.test(id) : id === card);
    const free = hits.filter((m) => !excuse(elAt(m.index), rep, m[0])), m = free[0];
    const section = page ? "a card's own page" : own ? "inside a science card" : line.closest("[data-advice]") ? "advice box" : line.closest("[data-limit]") ? "advice box" : line.closest("section[id], details[id]")?.id ?? line.closest("[id]")?.id ?? "top";
    const base = { section, key, text: text.replace(/\s+/g, " ").trim(), line };
    const title = hits.find((h) => /^(the title|a heading)/.test(excuse(elAt(h.index), rep, h[0]) ?? ""));
    // A title or a heading gets no link (pressing it opens the fold), but it has the short form.
    if (!m && title && abbr && !new RegExp(`(?<![\\p{L}\\d])${esc(abbr)}s?(?![\\p{L}\\d])`, "u").test(text)) { out.push({ ...base, word: title[0], bad: ["short form"], at: text.slice(0, 120).replace(/\s+/g, " ") }); continue; }
    if (!m) { out.push({ ...base, word: hits[0][0], why: excuse(elAt(hits[0].index), rep, hits[0][0]) }); continue; }
    const linked = free.some((h) => { const a = elAt(h.index).closest("a.term"); return a && isCard(a.getAttribute("href").split("/")[2]); });
    const bad = [];
    // "Total trihalomethanes (TTHM), disinfection byproduct": one link to that card is enough.
    const near = key === "dbp" && [...line.querySelectorAll("a.term")].some((a) => a.getAttribute("href") === `/science/${DBP}/`);
    if (card && !linked && !near && !(own && isCard(own))) bad.push("link");
    if (abbr && !new RegExp(`(?<![\\p{L}\\d])${esc(abbr)}s?(?![\\p{L}\\d])`, "u").test(text)) bad.push("short form");
    out.push({ ...base, word: m[0], bad, at: text.slice(Math.max(0, m.index - 60), m.index + 60).replace(/\s+/g, " ") });
  }
  return out;
}
// The names left out above must not hide a real miss: a line about silver in the water still fails with no link, also beside one of those names, and passes with one.
{
  const bad = (html) => { const { window: w } = new JSDOM(`<section id="sec-water">${html}</section>`); return read(w.document.body, "en", w).filter((x) => x.key === "silver" && x.bad?.length).length; };
  const LINK = '<a class="term" href="/science/other-chemicals/">Silver</a> (Ag)';
  for (const [html, want] of [["<p>Silver Dollar Shooters Club</p>", 0], ["<p>Silver Palm Mobile Homes</p>", 0], ["<p>Silver: over the limit in May 2024</p>", 1], ["<p>Silver Dollar Shooters Club: silver, over the limit in May 2024</p>", 1],
    ["<p>Silver Palm Estates</p>", 1], ["<p>Silver Dollar Park</p>", 1], [`<p>${LINK}: over the limit in May 2024</p>`, 0]]) if (bad(html) !== want) { console.log(`FAIL self-check on silver: ${html}`); process.exit(1); }
}
// The same for the factory chemical: sulfate in the water still fails with no link, also beside that name.
{
  const bad = (html) => { const { window: w } = new JSDOM(`<section id="sec-nearby">${html}</section>`); return read(w.document.body, "en", w).filter((x) => x.key === "sulfate" && x.bad?.length).length; };
  for (const [html, want] of [["<p>Hydrazine sulfate (1:1)</p>", 0], ["<p>Sulfate: over 250 mg/L</p>", 1], ["<p>Hydrazine sulfate (1:1), and sulfate in the water</p>", 1], ["<p>Hydrazine sulfate</p>", 1]])
    if (bad(html) !== want) { console.log(`FAIL self-check on sulfate: ${html}`); process.exit(1); }
}
// The same for that gas: fluoride in the water still fails with no link, also beside that name.
{
  const bad = (html) => { const { window: w } = new JSDOM(`<section id="sec-nearby">${html}</section>`); return read(w.document.body, "en", w).filter((x) => x.key === "fluoride" && x.bad?.length).length; };
  for (const [html, want] of [["<p>(Sulfuryl fluoride)</p>", 0], ["<p>Fluoride, tested in 3 nearby wells</p>", 1], ["<p>Sulfuryl fluoride, and fluoride in a well</p>", 1], ["<p>Calcium fluoride</p>", 1]])
    if (bad(html) !== want) { console.log(`FAIL self-check on fluoride: ${html}`); process.exit(1); }
}
// The same for the mobile home park: iron in the water still fails with no link, also beside that name.
{
  const bad = (html) => { const { window: w } = new JSDOM(`<section id="sec-water">${html}</section>`); return read(w.document.body, "en", w).filter((x) => x.key === "iron" && x.bad?.length).length; };
  for (const [html, want] of [["<p>Iron Bowl Mobile Home Park</p>", 0], ["<p>Iron: over the limit in May 2024</p>", 1], ["<p>Iron Bowl Mobile Home Park: iron, over the limit in May 2024</p>", 1], ["<p>Iron Bowl Estates</p>", 1]])
    if (bad(html) !== want) { console.log(`FAIL self-check on iron: ${html}`); process.exit(1); }
}
/** Places that between them show every kind of line, from the data the site was built with. */
const part0 = () => (process.env.PART ?? "0/1").startsWith("0/");
function places(offered) {
  const out = [];
  for (const st of offered) {
    const j = (f) => (existsSync(`public/data/${st}/${f}`) ? JSON.parse(readFileSync(`public/data/${st}/${f}`, "utf8")).rows ?? [] : []);
    const ties = j("zcta-water.json"), need = new Map();
    for (const r of j("water-systems.json")) for (const v of [...(r.violations_5y ?? []), ...(r.older?.open ?? []), ...(r.older?.past ?? [])]) { const s = need.get(v.contaminant) ?? new Set(); s.add(r.pwsid); need.set(v.contaminant, s); }
    // As few ZIP codes as show every violation name the state has.
    const left = new Set(need.keys()), names = new Map(ties.map((z) => [z.zcta, new Set([...need].filter(([, ids]) => z.systems.some((s) => ids.has(s.pwsid))).map(([k]) => k))]));
    const mine = [];
    while (left.size) {
      const [z, n] = [...names].map(([z, s]) => [z, [...s].filter((x) => left.has(x)).length]).sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1))[0];
      if (!n) { if (require.main === module && part0()) console.log(`${st}: no ZIP code shows ${[...left].join(", ")}`); break; }
      mine.push(z); names.get(z).forEach((x) => left.delete(x));
    }
    out.push(...mine);
  }
  return [...new Set([...out, "76837", "77002", "70112", "87020", "74104", "72201", "85003", "99501", "25301", "71119", "87045"])];
}
module.exports = { places };
if (require.main === module) (async () => {
  const { offered } = JSON.parse(readFileSync("src/lib/states.gen.json", "utf8"));
  const part = (process.env.PART ?? "0/1").split("/").map(Number), zips = (asked.length ? asked : places(offered)).filter((_, i) => i % part[1] === part[0]);
  const sum = {}, why = {}; let bad = 0, read_ = 0; const shown = new Set();
  for (const lang of (process.env.LANGS ?? "en,es").split(",")) {
    const { w, d, errs } = await open(lang);
    await until(() => d.getElementById("zip")); await wait(1000);
    for (const z of zips) {
      for (let i = 0; i < 3 && !d.getElementById("gt-report"); i++) {
        Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(d.getElementById("zip"), z);
        d.getElementById("zip").dispatchEvent(new w.Event("input", { bubbles: true })); await wait(50);
        d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true }));
        await until(() => d.getElementById("gt-report"), 8000);
      }
      const rep = d.getElementById("gt-report");
      if (!rep) { console.log(`NOT ${z} ${lang}: no report`); bad++; continue; }
      await wait(500);
      const start = rep.querySelectorAll("details[open]").length;
      if (start) { console.log(`NOT ${z} ${lang}: ${start} parts open by themselves`); bad++; }
      // Open everything. A card has its words only while it's open, and may bring links, and cards, of its own.
      for (let i = 0; i < 6; i++) { const shut = [...rep.querySelectorAll("details:not([open])")]; if (!shut.length) break; shut.forEach((x) => { x.open = true; }); await still(rep, wait); }
      const all = read(rep, lang, w); read_ += all.length;
      for (const x of all) {
        const s = (sum[`${lang} ${x.section}`] ??= { names: 0, link: 0, "short form": 0 }); s.names++;
        if (x.why) { why[x.why] = (why[x.why] ?? 0) + 1; continue; }
        x.bad.forEach((b) => { s[b]++; });
        if (x.bad.length) { bad++; const id = `${lang} ${x.section} ${x.key} ${x.text.slice(0, 90)}`; if (!shown.has(id)) { shown.add(id); console.log(`NOT ${z} ${lang} ${x.section}: ${x.key} has no ${x.bad.join(" or ")}: …${x.at}…`); } }
      }
      // A link opens a card that is really there.
      const dead = [...new Set([...rep.querySelectorAll("a.term")].map((a) => a.getAttribute("href").split("/")[2]))].filter((id) => !rep.querySelector(`details[data-card="${id}"]`));
      if (dead.length) { bad++; console.log(`NOT ${z} ${lang}: links to cards that aren't on the page: ${dead}`); }
      [...d.querySelectorAll("button")].find((b) => /Look up another|Buscar otro/.test(b.textContent)).click(); await until(() => d.getElementById("zip")); await wait(50);
    }
    // Each card's own page too, with no state picked.
    if (part[0] === 0 && !asked.length) for (const id of readdirSync("out/science").filter((x) => existsSync(`out/science/${x}/index.html`) && !x.startsWith("_"))) {
      const { w, d, errs } = await open(lang, `science/${id}/`), box = () => d.getElementById("gt-card");
      await until(() => box() && (lang === "en" || d.documentElement.lang === "es")); await still(box(), wait);
      for (const x of read(box(), lang, w, id)) {
        const s = (sum[`${lang} ${x.section}`] ??= { names: 0, link: 0, "short form": 0 }); s.names++; read_++;
        if (!x.why && x.bad.length) { bad++; x.bad.forEach((b) => { s[b]++; }); console.log(`NOT science/${id} ${lang}: ${x.key} has no ${x.bad.join(" or ")}: …${x.at}…`); }
      }
      const dead = [...d.querySelectorAll("#gt-card a.term")].map((a) => a.getAttribute("href")).filter((h) => !existsSync(`out${h}index.html`));
      if (dead.length || errs.length) { bad++; console.log(`NOT science/${id} ${lang}: ${dead} ${errs.slice(0, 2)}`); }
      w.close();
    }
    if (errs.length) { bad++; console.log(`NOT errors on the page (${lang}):`, [...new Set(errs)].slice(0, 3).join(" | ")); }
    w.close();
  }
  console.log("SUM", JSON.stringify(sum)); console.log("WHY", JSON.stringify(why));
  console.log(`${zips.length} places, ${read_} first mentions, ${bad} not as they should be, ${shown.size} different lines`);
  console.log(bad ? "FAIL" : "PASS"); process.exit(bad && !process.env.COUNT ? 1 : 0);
})();
