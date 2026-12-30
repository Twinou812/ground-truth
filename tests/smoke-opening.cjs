// Optional page check: the opening screen. Run like tests/smoke.cjs, with out/ on 8765 (built with NEXT_PUBLIC_OPENING=every: add "every").
require("./strict.cjs");
const { JSDOM, VirtualConsole } = require(process.env.JSDOM_PATH || "jsdom");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const FIRST = !process.argv.includes("every"), KEY = "gt-opening-ok";
async function open(path, lang, saved) {
  const vc = new VirtualConsole(); const errs = [];
  vc.on("jsdomError", (e) => { if (!/navigation|Could not parse CSS/i.test(e.message)) errs.push(e.message.slice(0, 200)); });
  const url = "http://localhost:8765" + path;
  const dom = await JSDOM.fromURL(url, {
    runScripts: "dangerously", resources: "usable", pretendToBeVisual: true, virtualConsole: vc,
    beforeParse(w) {
      w.fetch = (u, o) => fetch(new URL(u, url).href, o);
      w.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {} });
      w.scrollTo = () => {}; w.Element.prototype.scrollIntoView = function () { w.went = this.id; };
      for (const k of ["TextEncoder", "TextDecoder", "ReadableStream", "TransformStream", "WritableStream", "MessageChannel", "structuredClone", "Request", "Headers", "AbortController", "Response"]) if (!w[k]) w[k] = globalThis[k];
      w.requestIdleCallback = (f) => setTimeout(f, 1);
      w.localStorage.setItem("gt-lang", lang);
      if (saved) w.localStorage.setItem(KEY, "1");
    },
  });
  await wait(2000);
  return { w: dom.window, d: dom.window.document, errs };
}
(async () => {
  for (const [lang, words] of [["en", "Ground Truth isn't perfect."], ["es", "Ground Truth no es perfecto."]]) {
    const { w, d, errs } = await open("/about/#limits", lang), box = d.getElementById("gt-opening"), up = () => d.documentElement.hasAttribute("data-opening");
    const shown = up(), text = box.textContent.includes(words);
    box.querySelector("button[lang]").click(); await wait(100);
    const swapped = !box.textContent.includes(words) && up();
    box.querySelector("button[lang]").click(); await wait(100);
    [...box.querySelectorAll("button")].find((b) => b.textContent === "OK").click(); await wait(100);
    const kept = w.localStorage.getItem(KEY) === "1";
    console.log(`${lang} | shown: ${shown} | text: ${text} | language switch: ${swapped} | gone after OK: ${!up()} | went to the part: ${w.went === "limits"} | focus in page: ${d.activeElement.id === "main"} | OK kept only when it should be: ${kept === FIRST} | errors: ${errs.join(" / ") || "none"}`);
    w.close();
  }
  const { w, d } = await open("/", "en", true);
  console.log(`opened again after an OK | right: ${d.documentElement.hasAttribute("data-opening") === !FIRST} | short line under the ZIP box, only for first: ${!!d.getElementById("gt-limits") === FIRST}`);
  w.close();
  process.exit(process.exitCode ?? 0);
})();
