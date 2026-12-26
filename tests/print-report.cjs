// Writes reports out as plain text, to read or compare (needs jsdom and the built site served on a port):
// JSDOM_PATH=/path/to/jsdom node tests/print-report.cjs 8765 en OUTDIR 74354 74056
const { JSDOM, VirtualConsole } = require(process.env.JSDOM_PATH || "jsdom");
const fs = require("fs");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const [port, lang, outdir, ...zips] = process.argv.slice(2);
(async () => {
  const vc = new VirtualConsole(); const errs = [];
  vc.on("jsdomError", (e) => errs.push("jsdomError " + e.message.slice(0, 300)));
  vc.on("error", (e) => errs.push("console.error " + String(e).slice(0, 300)));
  const base = `http://localhost:${port}/`;
  const dom = await JSDOM.fromURL(base, { runScripts: "dangerously", resources: "usable", pretendToBeVisual: true, virtualConsole: vc,
    beforeParse(w) {
      w.fetch = (u, o) => fetch(new URL(u, base).href, o);
      w.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {} });
      w.scrollTo = () => {}; w.HTMLElement.prototype.scrollIntoView = function () {};
      for (const k of ["TextEncoder","TextDecoder","ReadableStream","TransformStream","WritableStream","MessageChannel","structuredClone","Response","Request","Headers","AbortController"]) if (!w[k]) w[k] = globalThis[k];
      w.crypto.subtle = globalThis.crypto.subtle; w.requestIdleCallback = (f) => setTimeout(f, 1);
      w.localStorage.setItem("gt-lang", lang);
    } });
  const w = dom.window, d = w.document;
  const until = async (f, ms = 15000) => { const t = Date.now(); while (Date.now() - t < ms) { if (f()) return true; await wait(50); } return false; };
  await until(() => d.getElementById("zip"));
  await wait(1200);
  const text = (n) => { let s = ""; const walk = (x) => { if (x.nodeType === 3) { s += x.data; return; } if (x.nodeType !== 1) return; const b = /^(P|LI|H1|H2|H3|H4|SUMMARY|DIV|SECTION|DETAILS|UL|OL|ARTICLE|LABEL)$/.test(x.tagName) || (x.tagName === "SPAN" && /\bblock\b/.test(x.className)); if (b) s += "\n"; x.childNodes.forEach(walk); if (b) s += "\n"; }; walk(n); return s.split("\n").map((l) => l.replace(/\s+/g, " ").trim()).filter(Boolean).join("\n"); };
  fs.mkdirSync(outdir, { recursive: true });
  fs.writeFileSync(`${outdir}/home.${lang}.txt`, text(d.body));
  for (const z of zips) {
    const box = d.getElementById("zip");
    Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(box, z);
    box.dispatchEvent(new w.Event("input", { bubbles: true })); await wait(50);
    d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true }));
    const ok = await until(() => d.getElementById("gt-report") || d.getElementById("zip-error"));
    await wait(500);
    const rep = d.getElementById("gt-report");
    fs.writeFileSync(`${outdir}/${z}.${lang}.txt`, rep ? text(rep) : "NO REPORT " + (d.getElementById("zip-error")?.textContent ?? ok));
    if (rep) { [...rep.querySelectorAll("button")].find((b) => /Look up another|Buscar otro/.test(b.textContent)).click(); await until(() => d.getElementById("zip")); await wait(50); }
  }
  if (errs.length) console.log("errors:", [...new Set(errs)].slice(0, 5).join("\n"));
  process.exit(0);
})();
