// Page check for water over a federal limit: the built site on port 8765, run like tests/smoke-box.cjs.
// Each row: ZIP code, those that its box must have (in order), and words the box must have. A state that isn't offered is skipped, and says so.
const { JSDOM, VirtualConsole } = require(process.env.JSDOM_PATH || "jsdom");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const BASE = "http://localhost:8765/";
const ROWS = [
  ["TX", "76305", ["nitrate"], [/Burkburnett/, /25 mg\/L/, /2026/]],
  ["TX", "76624", ["arsenic"], [/ppb/, /2026/]],
  ["TX", "76837", ["radium"], [/Millersview/i, /66 pCi\/L/]],
  ["TX", "78389", ["alpha"], [/Skidmore/i, /17 pCi\/L/]],
  ["TX", "76837", ["radium"], [/93 pCi\/L/]],
  ["TX", "78611", ["radium"], [/Council Creek Village: 39 pCi\/L/i, /nothing newer|nada más nuevo/, /115 pCi\/L/]],
  ["TX", "79706", ["nitrate", "arsenic", "uranium"], [/Margies/i, /512\) 239-4691/]],
  ["MO", "63601", ["radium"], [/Clubb Villa/i, /9\.18 pCi\/L/, /2026/]],
  ["FL", "33982", ["radium"], [/North Charlotte/i, /6\.498 pCi\/L/, /2026/]],
  ["ME", "04681", ["alpha"], [/Stonington/i, /15\.9 pCi\/L/, /2026/]],
  ["ME", "04988", ["arsenic"], [/Unity by the Stream/i, /26 ppb/]],
  ["ME", "04578", ["uranium"], [/Whippoorwill Hill/i, /34/]],
  ["GA", "31539", ["alpha"], [/Hazlehurst/i, /17 pCi\/L/, /2026/]],
  ["GA", "31773", ["arsenic"], [/Sugar Mill/i, /11 ppb/]],
  ["NM", "88007", ["uranium"], [/48 ppb/, /only bottled water|solo agua embotellada/]],
  ["SC", "29054", ["radium"], [/Gilbert/i, /6\.2 pCi\/L/]],
  ["WI", "53048", ["radium"], [/Lomira/i, /18\.55 pCi\/L/]],
  ["AZ", "86322", ["nitrate", "arsenic"], [/Krazy K/i, /still open|todavía abierto/]],
];
const DO = { nitrate: [/baby under 6 months.*Boiling makes nitrate/, /bebé de menos de 6 meses.*Hervir el agua concentra/], arsenic: [/Boiling doesn't take arsenic/, /Hervir el agua no quita el arsénico/], uranium: [/Boiling doesn't take uranium/, /Hervir el agua no quita el uranio/], radium: [/Boiling doesn't take radium/, /Hervir el agua no quita el radio/], alpha: [/isn't one substance.*Boiling doesn't take these metals/, /no es una sola sustancia.*Hervir el agua no quita estos metales/] };
async function open(lang) {
  const vc = new VirtualConsole(); const errs = [];
  vc.on("jsdomError", (e) => errs.push("jsdomError " + e.message.slice(0, 200)));
  vc.on("error", (e) => errs.push("console.error " + String(e).slice(0, 200)));
  const dom = await JSDOM.fromURL(BASE, {
    runScripts: "dangerously", resources: "usable", pretendToBeVisual: true, virtualConsole: vc,
    beforeParse(w) {
      w.fetch = (u, o) => fetch(new URL(u, BASE).href, o);
      w.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {} });
      w.scrollTo = () => {}; w.HTMLElement.prototype.scrollIntoView = function () {};
      for (const k of ["TextEncoder", "TextDecoder", "ReadableStream", "TransformStream", "WritableStream", "MessageChannel", "structuredClone", "Response", "Request", "Headers", "AbortController"]) if (!w[k]) w[k] = globalThis[k];
      w.crypto.subtle = globalThis.crypto.subtle; w.requestIdleCallback = (f) => setTimeout(f, 1);
      w.localStorage.setItem("gt-lang", lang);
    },
  });
  await wait(2500);
  return { w: dom.window, d: dom.window.document, errs };
}
const said = (el) => el?.textContent.replace(/\s+/g, " ").trim() ?? "";
(async () => {
  let bad = 0;
  const { offered } = JSON.parse(require("node:fs").readFileSync("src/lib/states.gen.json", "utf8"));
  for (const [i, lang] of ["en", "es"].entries()) {
    const { w, d, errs } = await open(lang);
    for (const [st, z, want, words] of ROWS) {
      if (!offered.includes(st)) { if (!i) console.log("skip", st, z, "(this build doesn't offer it)"); continue; }
      const box = d.getElementById("zip");
      Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(box, z);
      box.dispatchEvent(new w.Event("input", { bubbles: true })); await wait(100);
      d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true })); await wait(3500);
      const report = d.getElementById("gt-report"), advice = report?.querySelector("[data-advice]"), text = said(advice), missing = [];
      const groups = [...(advice?.querySelectorAll("[data-limit-group]") ?? [])].map((x) => x.getAttribute("data-limit-group"));
      if (groups.join() !== want.join()) missing.push(`groups ${want} (has ${groups})`);
      for (const x of [...words, ...want.map((g) => DO[g][i])]) if (!x.test(text)) missing.push(String(x));
      if (!/not an order from the state|no una orden del estado/.test(text)) missing.push("that it isn't an order");
      if (!advice?.querySelector("button, a[href^='tel:'], a[href*='epa.gov'], a[href*='cdc.gov']")) missing.push("a link");
      // The system's own record: marked, and one line that points up to the box.
      const ids = new Set([...(advice?.querySelectorAll("[data-limit]") ?? [])].map((x) => x.getAttribute("data-limit")));
      if (!ids.size) missing.push("a system in the box");
      if (!/Worth a closer look|Vale la pena/i.test(said(report))) missing.push("the mark");
      if (!(said(report).match(/Read what to do in the box above|Lea qué hacer en el recuadro de arriba/g) ?? []).length) missing.push("the line that points up");
      if ([...report.querySelectorAll("details[data-section][open]")].length) missing.push("every part closed");
      if (missing.length) bad++;
      console.log(missing.length ? "NOT" : "ok ", z, lang, [...ids].join(" "), missing.length ? `lacks ${missing.join(", ")} in: ${text.slice(0, 500)}` : "");
      [...d.querySelectorAll("button")].find((b) => /Look up another place|Buscar otro lugar/.test(b.textContent)).click(); await wait(500);
    }
    if (errs.length) { bad++; console.log("NOT errors on the page", errs.slice(0, 3)); }
    w.close();
  }
  console.log(bad ? `FAIL: ${bad}` : "PASS");
  process.exit(bad ? 1 : 0);
})();
