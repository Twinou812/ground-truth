// Page check for the newest lead tests: the built site on port 8765, run like tests/smoke-box.cjs.
// Each row: ZIP code, the water system's number, and words its record must have in English and in Spanish. The last true is for a test period that is over. A state that isn't offered is skipped, and says so.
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
  ["MO", "64477", "Plattsburg", [/15\.5 ppb/, /1\.1 ppb/], true],
  ["MO", "65076", "Cole County Public Water Supply District 5", [/15\.1 ppb/, /3\.6 ppb/], true],
  ["IA", "52721", "Bennett", [/\b60 ppb/, /\b6 ppb/], true, true],
  ["IA", "50021", "Greenwood Acres", [/\b25 ppb/, /\b12 ppb/], true, true],
  ["IA", "52347", "Victor", [/18\.2 ppb/, /3\.1 ppb/], true, true],
  ["IA", "51462", "Scranton", [/\b17 ppb/, /8\.4 ppb/], true, true],
  ["ND", "58324", "Cando", [/15\.2 ppb/, /9\.9 ppb/], true, true],
  ["ND", "58795", "Wildrose", [/26\.3 ppb/, /overlaps this one|coincide en parte/], true, true],
  ["MN", "56215", "Benson", [/\b16 ppb/, /\b2 ppb/], true, true],
  ["MN", "56368", "Richmond", [/\b85 ppb/, /\b2 ppb/], true, true],
  ["DE", "19958", "Lewes Board of Public Works", [/\b21\.6 ppb/], true, true],
  ["NH", "03809", "Alton Water Works", [/\b210 ppb/], true, true],
  ["NH", "03846", "Black Mountain Meadow Condominiums", [/\b31 ppb/], true, true],
  ["UT", "84640", "Lynndyl", [/\b36 ppb/, /1\.1 ppb/], true],
  ["UT", "84401", "Wildwood Water LLC", [/\b17 ppb/], true, true],
  ["WA", "99037", "Vera Water & Power", [/20\.8 ppb/, /1\.3 ppb/], true, true],
  ["WA", "98586", "South Bend Water Department", [/23 ppb/, /7 ppb/], true, true],
  ["KS", "66070", "Jefferson County Rural Water District 11", [/48\.1 ppb/, /\b0 ppb/], true],
  ["KS", "67301", "Montgomery County Rural Water District 2C", [/46\.5 ppb/, /3\.1 ppb/], true],
  ["KS", "66757", "Wilson County Rural Water District 4", [/15\.4 ppb/, /1\.6 ppb/], true, true],
  ["MD", "21783", "Smithsburg", [/\b16 ppb/, /1993/], true, true],
  ["MD", "21801", "Steeplechase", [/18\.3 ppb/, /2022/], true, true],
  ["VT", "05001", "Woodside", [/98 ppb/, /3\.2 ppb/], true, true],
  ["VT", "05701", "Killington Gateway", [/118 ppb/, /\b3\.3 (parts per billion|partes por mil millones)/], true, true],
  ["FL", "32177", "Palatka", [/16\.8 ppb/, /\b0 ppb/], true, true],
  ["ME", "04062", "322 Roosevelt Trail", [/28\.9 ppb/, /5\.8 ppb/], true, true],
  ["GA", "30823", "Stapleton", [/\b19 ppb/, /6\.5 ppb/], true],
  ["GA", "30516", "Bowersville", [/\b23 ppb/, /1\.2 ppb/], true],
  ["CO", "81089", "Walsenburg", [/\b18 ppb/], true, true],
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
    for (const [st, z, name, words, flagged, closed] of ROWS) {
      if (!offered.includes(st)) { if (!i) console.log("skip", st, z, "(this build doesn't offer it)"); continue; }
      const box = d.getElementById("zip");
      Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(box, z);
      box.dispatchEvent(new w.Event("input", { bubbles: true })); await wait(100);
      d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true })); await wait(3500);
      // The system's own record: the smallest list item with its name and its lead result.
      const li = [...d.querySelectorAll("#gt-report li")].filter((x) => said(x).toLowerCase().includes(name.toLowerCase()) && /ppb/.test(said(x))).sort((a, b) => said(a).length - said(b).length)[0];
      const text = said(li);
      const missing = [...words, ...(closed ? [] : [OPEN[i]])].filter((x) => !x.test(text)).map(String);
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
