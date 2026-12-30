// Page check for the newest lead tests: the built site on port 8765, run like tests/smoke-box.cjs.
// Each row: ZIP code, the water system's number, and words its record must have in English and in Spanish. A state that isn't offered is skipped, and says so.
const { JSDOM, VirtualConsole } = require(process.env.JSDOM_PATH || "jsdom");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const BASE = "http://localhost:8765/";
const OPEN = [/This test period runs through|This test period ended in/, /Este período de pruebas (llega hasta|terminó en)/];
const ROWS = [
  ["TX", "79512", "Mitchell County Utility", [/\b23\.8 ppb/, /5\.6 ppb/], true],
  ["TX", "76208", "Hidden Valley", [/\b39 ppb/, /12\.8 ppb/], true],
  ["TX", "77449", "Harris County MUD 144", [/\b34\.6 ppb/, /\b1 ppb/], true],
  ["TX", "75110", "Corbet", [/\b18\.2 ppb/, /2\.7 ppb/], true],
  ["TX", "79330", "South Garza", [/\b18\.3 ppb/, /\b0 ppb/], true],
  ["TX", "76519", "North Milam", [/\b15\.6 ppb/, /\b0 ppb/], true],
  ["TX", "78028", "Bear Paw", [/\b15\.1 ppb/, /2\.6 ppb/], true],
  ["OH", "45402", "Dayton", [/470 ppb/, /mistake in the record|error en el registro/], false],
  ["MA", "02169", "Quincy", [/\b21 ppb/, /8\.7 ppb/], true],
  ["RI", "02840", "Newport", [/4\.4 ppb/, /27\.7 ppb/], true],
];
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
    for (const [st, z, name, words, flagged] of ROWS) {
      if (!offered.includes(st)) { if (!i) console.log("skip", st, z, "(this build doesn't offer it)"); continue; }
      const box = d.getElementById("zip");
      Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(box, z);
      box.dispatchEvent(new w.Event("input", { bubbles: true })); await wait(100);
      d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true })); await wait(3500);
      // The system's own record: the smallest list item with its name and its lead result.
      const li = [...d.querySelectorAll("#gt-report li")].filter((x) => said(x).toLowerCase().includes(name.toLowerCase()) && /ppb/.test(said(x))).sort((a, b) => said(a).length - said(b).length)[0];
      const text = said(li);
      const missing = [...words, OPEN[i]].filter((x) => !x.test(text)).map(String);
      if (flagged && !/Worth a closer look|Vale la pena/i.test(text)) missing.push("the mark");
      if (missing.length) bad++;
      console.log(missing.length ? "NOT" : "ok ", z, lang, name, missing.length ? `lacks ${missing.join(", ")} in: ${text.slice(0, 400)}` : "");
      [...d.querySelectorAll("button")].find((b) => /Look up another place|Buscar otro lugar/.test(b.textContent)).click(); await wait(500);
    }
    if (errs.length) { bad++; console.log("NOT errors on the page", errs.slice(0, 3)); }
    w.close();
  }
  console.log(bad ? `FAIL: ${bad}` : "PASS");
  process.exit(bad ? 1 : 0);
})();
