require("./strict.cjs"); // a line with a false in it fails the test
// Optional page check: a page that was open before an update says so, and so does a report from the copy saved on the device.
// Run like tests/smoke.cjs, with out/ on 8765.
const { JSDOM, VirtualConsole } = require(process.env.JSDOM_PATH || "jsdom");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const BASE = "http://localhost:8765/";
async function open(lang, answer, tried, saved) {
  const vc = new VirtualConsole(); const errs = []; let asked = 0;
  vc.on("jsdomError", (e) => errs.push("jsdomError " + e.message.slice(0, 200)));
  vc.on("error", (e) => errs.push("console.error " + String(e).slice(0, 200)));
  const dom = await JSDOM.fromURL(BASE, {
    runScripts: "dangerously", resources: "usable", pretendToBeVisual: true, virtualConsole: vc,
    beforeParse(w) {
      w.fetch = async (u, o) => {
        // Marked the way sw.js marks a file from the saved copy.
        if (!String(u).includes("version.json")) {
          const r = await fetch(new URL(u, BASE).href, o);
          return saved && r.ok && /^\/data\/TX\//.test(u) ? new Response(await r.blob(), { headers: { "X-Saved-Copy": "1" } }) : r;
        }
        asked++;
        if (answer === null) throw new TypeError("Failed to fetch");
        return answer ? new Response(JSON.stringify({ version: answer })) : fetch(new URL(u, BASE).href, o);
      };
      w.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {} });
      w.scrollTo = () => {};
      for (const k of ["TextEncoder", "TextDecoder", "ReadableStream", "TransformStream", "WritableStream", "MessageChannel", "structuredClone", "Request", "Headers", "AbortController", "Response"]) if (!w[k]) w[k] = globalThis[k];
      w.requestIdleCallback = (f) => setTimeout(f, 1);
      w.localStorage.setItem("gt-lang", lang);
      if (tried) w.sessionStorage.setItem("gt-reloaded-for", tried);
    },
  });
  await wait(2500);
  const d = dom.window.document;
  const said = d.getElementById("gt-new-version")?.textContent.replace(/\s+/g, " ") ?? "nothing";
  console.log(`page ${d.body.dataset.version} | asked ${asked} | says: ${said} | errors: ${errs.slice(0, 3).join(" / ") || "none"}`);
  return { said, w: dom.window, d, errs };
}
/** The line at the top of Jarrell's report, or "nothing". */
async function report(lang, saved) {
  const { w, d, errs } = await open(lang, undefined, undefined, saved);
  const box = d.getElementById("zip");
  Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(box, "76537");
  box.dispatchEvent(new w.Event("input", { bubbles: true }));
  await wait(100);
  d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true }));
  await wait(2500);
  if (!/76537/.test(d.querySelector("h1")?.textContent ?? "")) return "NO REPORT";
  const line = d.getElementById("gt-saved-copy")?.textContent.replace(/\s+/g, " ") ?? "nothing";
  console.log(`report 76537 ${lang}${saved ? " from the saved copy" : ""} says: ${line} | errors: ${errs.slice(0, 3).join(" / ") || "none"}`);
  return line;
}
(async () => {
  const newer = "gt-version-0123456789ab";
  const same = await open("en", undefined), en = await open("en", newer), es = await open("es", newer), again = await open("en", newer, newer), none = await open("en", null);
  const ok = same.said === "nothing" && /was updated/.test(en.said) && /se actualizó/.test(es.said) && again.said === "nothing" && none.said === "nothing";
  console.log(ok ? "new version: ok" : "new version: FAILED");
  const live = await report("en", false), copy = await report("en", true), copia = await report("es", true);
  const fine = live === "nothing" && /saved on this device\. Most of the copy's data was put together on \w+ \d+, 20\d\d\. Notices/.test(copy) && /guardada en este aparato\. La mayoría de los datos de esa copia se reunieron el \d+ de \w+ de 20\d\d\. Puede/.test(copia);
  console.log(fine ? "saved copy: ok" : "saved copy: FAILED");
  process.exit(ok && fine ? 0 : 1);
})();
