require("./strict.cjs"); // a line with a false in it fails the test
// Page check for ZIP codes of post office boxes: the built site on port 8765, run like tests/smoke-states.cjs.
// It takes its examples from the lists the site was built with.
const { JSDOM, VirtualConsole } = require(process.env.JSDOM_PATH || "jsdom");
const { choices } = require("./pick-state.cjs");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const BASE = "http://localhost:8765/";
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
const said = (el) => el?.textContent.replace(/\s+/g, " ").trim() ?? "nothing";
async function type(w, d, z) {
  const box = d.getElementById("zip");
  Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(box, z);
  box.dispatchEvent(new w.Event("input", { bubbles: true })); await wait(100);
  d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true })); await wait(3000);
}
const back = async (d) => { [...d.querySelectorAll("button")].find((b) => /Look up another place|Buscar otro lugar/.test(b.textContent)).click(); await wait(500); };
(async () => {
  let bad = 0;
  const say = (ok, ...x) => { if (!ok) bad++; console.log(ok ? "ok " : "NOT", ...x); };
  const { offered } = JSON.parse(require("node:fs").readFileSync("src/lib/states.gen.json", "utf8"));
  const box = {};
  for (const st of offered) for (const [z, x] of Object.entries((await (await fetch(`${BASE}data/local/${st}.json`)).json()).box_zips ?? {})) box[z] = { ...x, st };
  const first = (f) => Object.keys(box).sort().find((z) => f(box[z], z));
  // Known ones first, else the first of its kind on the list.
  const far = box["99635"]?.to ? "99635" : null, one = first((x, z) => x.to && z !== far), list = box["78627"]?.zips?.length ? "78627" : first((x) => x.zips?.length), none = first((x) => !x.to && !x.zips?.length);
  for (const lang of ["en", "es"]) {
    const { w, d, errs } = await open(lang);
    for (const z of [far, one].filter(Boolean)) {
      await type(w, d, z);
      const line = said(d.getElementById("gt-asked"));
      say(line.includes(z) && line.includes(box[z].town) && line.includes(box[z].to) && said(d.querySelector("#gt-report h1")).includes(box[z].to), `${z} (${lang}) opens ${said(d.querySelector("#gt-report h1"))}:`, line);
      await back(d);
    }
    if (none) {
      await type(w, d, none);
      say(!d.getElementById("gt-report") && said(d.getElementById("zip-error")).includes(box[none].town) && choices(d).now === box[none].st && !d.getElementById("gt-town-zips"), `${none} (${lang}):`, said(d.getElementById("zip-error")));
    }
    if (list) {
      await type(w, d, list);
      const b = [...d.querySelectorAll("#gt-town-zips button")];
      say(said(d.getElementById("zip-error")).includes(box[list].town) && b.map(said).join() === box[list].zips.join(), `${list} (${lang}):`, said(d.getElementById("zip-error")), b.map(said).join(" "));
      b[0].click(); await wait(3000);
      say(said(d.querySelector("#gt-report h1")).includes(box[list].zips[0]) && !d.getElementById("gt-asked"), `its first button (${lang}) opens`, said(d.querySelector("#gt-report h1")));
      await back(d);
      say(!d.getElementById("zip-error"), "and back on the first page the message is gone");
    }
    await type(w, d, "78000");
    say(!d.getElementById("gt-report") && /post office boxes|apartados postales/.test(said(d.getElementById("zip-error"))), `78000 (${lang}), a number nobody has:`, said(d.getElementById("zip-error")));
    await type(w, d, "78626");
    say(said(d.querySelector("#gt-report h1")).includes("78626") && !d.getElementById("gt-asked"), `78626 (${lang}) as before:`, said(d.querySelector("#gt-report h1")));
    say(!errs.length, "page errors:", errs.slice(0, 5).join("\n") || "none");
  }
  console.log(bad ? `box ZIP codes: ${bad} NOT as they should be` : "box ZIP codes: ok");
  process.exit(bad ? 1 : 0);
})();
