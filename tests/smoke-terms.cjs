require("./strict.cjs"); // a line with a false in it fails the test
// Opens reports in both languages and reads every list item and paragraph: the first time it names an element or chemical, the short form stands there,
// with a link where the state has the card. Names in plain text that nothing marks are printed, for a person to read (needs jsdom and the built site served on a port):
// JSDOM_PATH=/path/to/jsdom node tests/smoke-terms.cjs 8765 39209 57732
const { JSDOM, VirtualConsole } = require(process.env.JSDOM_PATH || "jsdom");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const [port, ...asked] = process.argv.slice(2);
// With no ZIP code given it still reads a few, so a run by itself never passes on nothing. tests/smoke-links.cjs is the one that reads every section.
const zips = asked.length ? asked : ["76837", "78611", "88007", "71119"];
// A test for radiation, germs, a group of chemicals and four chemicals: a water report prints no short form for these.
const NO_SHORT = ["alpha", "germs", "dbp", "asbestos", "benzene", "chloramine", "chlorite", "atrazine", "bap", "bromate", "ccl4", "chlorobenzene", "24d", "pdcb", "dca", "dce12", "dcm", "dcp", "endothall", "endrin", "epichlorohydrin", "ethylbenzene", "beta", "heptachlor", "lindane", "methoxychlor", "pcp", "pcb", "simazine", "styrene", "toluene", "toxaphene", "silvex", "tca", "xylene", "acrylamide", "chloromethane", "bromomethane", "chloroethane", "dioxane", "tmb", "hexanal", "thf", "aldicarb", "mtbe"];
const LINE = "p, li, summary, dt, dd, td, th, h2, h3, h4, div";
const PLAIN = { en: /\b(?:lead(?! (?:to|you|agency|author|scientist|the)\b)|copper|arsenic|nitrates?|nitrites?|uranium|radium|radon|fluoride|trihalomethanes|haloacetic acids|manganese|mercury|PFAS)\b/i, es: /(?<!\p{L})(?:plomo|cobre|arsénico|nitratos?|nitritos?|uranio|radón|fluoruro|flúor|trihalometanos|ácidos haloacéticos|manganeso|mercurio|PFAS)(?!\p{L})/iu };
(async () => {
  let bad = 0;
  for (const lang of ["en", "es"]) {
    const vc = new VirtualConsole(), errs = [];
    vc.on("jsdomError", (e) => errs.push(e.message.slice(0, 200)));
    vc.on("error", (e) => errs.push(String(e).slice(0, 200)));
    const base = `http://localhost:${port}/`;
    const dom = await JSDOM.fromURL(base, { runScripts: "dangerously", resources: "usable", pretendToBeVisual: true, virtualConsole: vc, beforeParse(w) {
      w.fetch = (u, o) => fetch(new URL(u, base).href, o);
      w.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {} });
      w.scrollTo = () => {}; w.HTMLElement.prototype.scrollIntoView = function () {};
      for (const k of ["TextEncoder", "TextDecoder", "ReadableStream", "TransformStream", "WritableStream", "MessageChannel", "structuredClone", "Response", "Request", "Headers", "AbortController"]) if (!w[k]) w[k] = globalThis[k];
      w.crypto.subtle = globalThis.crypto.subtle; w.requestIdleCallback = (f) => setTimeout(f, 1);
      w.localStorage.setItem("gt-lang", lang);
    } });
    const w = dom.window, d = w.document;
    const until = async (f, ms = 15000) => { const t = Date.now(); while (Date.now() - t < ms) { if (f()) return true; await wait(50); } return false; };
    await until(() => d.getElementById("zip")); await wait(1000);
    for (const z of zips) {
      // Typed too early, before the page's own code has taken over the box, the number is wiped: type it again, up to three times.
      for (let i = 0; i < 3 && !d.getElementById("gt-report"); i++) {
        Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(d.getElementById("zip"), z);
        d.getElementById("zip").dispatchEvent(new w.Event("input", { bubbles: true })); await wait(50);
        d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true }));
        await until(() => d.getElementById("gt-report") || !d.getElementById("zip")?.value, 15000);
      }
      await wait(500);
      const rep = d.getElementById("gt-report");
      if (!rep) { console.log(`${z} ${lang}: NO REPORT`); bad++; continue; }
      const open = rep.querySelectorAll("details[open]").length;
      const seen = new Map(), missing = []; let names = 0, links = 0, again = 0; const said = new Map();
      for (const el of rep.querySelectorAll("[data-term]")) {
        const line = el.closest(LINE), key = el.dataset.term, mine = seen.get(line) ?? new Set(); seen.set(line, mine);
        if (mine.has(key)) continue;
        mine.add(key); names++;
        const record = el.closest("[data-term-block]");
        if (record) { const s = said.get(record) ?? new Set(); if (s.has(key)) again++; s.add(key); said.set(record, s); }
        if (el.querySelector("a.term")) links++;
        // The short form, or a name that is one itself or that the line gives in parentheses. A card's name without a link: the state doesn't have that card.
        if (NO_SHORT.includes(key)) continue;
        if (!/\((?:[A-Z][A-Za-z0-9.-]*)\)/.test(el.textContent) && !/PFAS|PFOA|PFOS|TCP/.test(el.textContent)) missing.push(`${key}: ${line.textContent.slice(0, 90)}`);
      }
      const bare = new Set();
      const walk = (x) => { if (x.nodeType === 3) { const m = PLAIN[lang].exec(x.data); if (m) bare.add(`"${m[0]}" in: ${x.data.trim().slice(Math.max(0, m.index - 50), m.index + 50)}`); return; }
        if (x.nodeType !== 1 || x.matches("a, button, summary, [data-term], [data-card], [lang], cite, script, style")) return; x.childNodes.forEach(walk); };
      walk(rep);
      console.log(`${z} ${lang}: ${names} first names in ${seen.size} lines, ${links} links, ${again} of them named before in the same record, ${missing.length} without the short form, ${open} parts open by themselves`);
      missing.slice(0, 10).forEach((x) => console.log(`  MISSING ${x}`));
      [...bare].slice(0, 25).forEach((x) => console.log(`  not marked: ${x}`));
      if (missing.length || open) bad++;
      if (z !== zips[zips.length - 1]) { [...rep.querySelectorAll("button")].find((b) => /Look up another|Buscar otro/.test(b.textContent)).click(); await until(() => d.getElementById("zip")); await wait(50); }
    }
    console.log(`errors ${lang}:`, [...new Set(errs)].slice(0, 3).join(" | ") || "none");
    if (errs.length) bad++;
  }
  console.log(bad ? "FAIL" : "PASS");
  process.exit(bad ? 1 : 0);
})();
