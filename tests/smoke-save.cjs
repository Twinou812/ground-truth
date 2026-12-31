require("./strict.cjs"); // a line with a false in it fails the test
// Optional page check of saving a state for no signal, with a pretend browser cache. Run like tests/smoke.cjs.
const { JSDOM, VirtualConsole } = require(process.env.JSDOM_PATH || "jsdom");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const BASE = "http://localhost:8765/";
const pathOf = (r) => new URL(typeof r === "string" ? r : r.url, BASE).pathname;
const store = new Map();
const caches = {
  open: async (k) => {
    if (!store.has(k)) store.set(k, new Map());
    const m = store.get(k);
    return { match: async (r) => m.get(pathOf(r))?.clone(), put: async (r, x) => void m.set(pathOf(r), x.clone()), keys: async () => [...m.keys()].map((p) => ({ url: BASE + p.slice(1) })) };
  },
  keys: async () => [...store.keys()],
  delete: async (k) => store.delete(k),
};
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
      for (const k of ["TextEncoder", "TextDecoder", "ReadableStream", "TransformStream", "WritableStream", "MessageChannel", "structuredClone", "Request", "Headers", "AbortController"]) if (!w[k]) w[k] = globalThis[k];
      w.Response = globalThis.Response;
      Object.defineProperty(w, "crypto", { value: globalThis.crypto });
      w.Uint8Array = globalThis.Uint8Array;
      w.requestIdleCallback = (f) => setTimeout(f, 1);
      w.caches = caches;
      Object.defineProperty(w.navigator, "serviceWorker", { value: { register: async () => {} } });
      w.localStorage.setItem("gt-lang", lang);
    },
  });
  await wait(2500);
  return { w: dom.window, d: dom.window.document, errs };
}
const said = (el) => el?.textContent.replace(/\s+/g, " ") ?? "nothing";
(async () => {
  let { w, d, errs } = await open("en");
  const box = d.getElementById("zip");
  Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(box, "76537");
  box.dispatchEvent(new w.Event("input", { bubbles: true })); await wait(100);
  d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true })); await wait(2500);
  const top = () => d.getElementById("gt-save-top"), end = () => d.getElementById("gt-save");
  console.log("nothing saved by looking:", store.size === 0, "| box at the end:", said(end()), "| top:", said(top()));
  top().querySelector("button").click(); await wait(20);
  console.log("while saving:", said(top()));
  await wait(4000);
  console.log("after saving, top:", said(top()), "| box at the end:", said(end()), "| caches:", [...store.keys()].join(), "| files:", [...store.values()].map((m) => m.size).join());
  end().querySelector("button").click(); await wait(500);
  console.log("after removing, top:", said(top()), "| box at the end:", said(end()), "| caches left:", store.size);
  // No signal: the list of files doesn't come. Then it does.
  const real = w.fetch;
  w.fetch = async () => { throw new w.TypeError("Failed to fetch"); };
  [...d.querySelectorAll("button")].find((x) => /Look up another place/.test(x.textContent)).click(); await wait(300);
  console.log("first page:", said(d.getElementById("gt-save-hint")));
  const again = d.getElementById("zip");
  Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(again, "76537");
  again.dispatchEvent(new w.Event("input", { bubbles: true })); await wait(100);
  d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true })); await wait(1500);
  console.log("no signal:", said(top()));
  w.fetch = real;
  top().querySelector("button").click(); await wait(800);
  console.log("signal is back:", said(top()));
  top().querySelector("button").click(); await wait(4000);
  console.log("saved again:", store.size === 1, "| errors:", errs.slice(0, 5).join("\n") || "none");
  // Pretend an older version of the site had saved it.
  for (const m of store.values()) for (const [k, r] of m) if (k.startsWith("/saved/")) m.set(k, new Response(JSON.stringify({ ...(await r.clone().json()), from: "before" })));
  ({ w, d, errs } = await open("es"));
  const list = () => [...d.querySelectorAll("section")].find((x) => /Guardado en este aparato/.test(x.textContent));
  console.log("first page, Spanish:", said(d.getElementById("gt-save-hint")), "|", said(list()));
  [...list().querySelectorAll("button")].at(-1).click(); await wait(500);
  console.log("after keeping them:", said(list()));
  [...list().querySelectorAll("button")][0].click(); await wait(500);
  console.log("after removing it:", said(list()), "| caches left:", store.size);
  console.log("errors:", errs.slice(0, 5).join("\n") || "none");
  process.exit(0);
})();
