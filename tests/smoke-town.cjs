require("./strict.cjs"); // a line with a false in it fails the test
// Optional page check: a state, a county, a town, then its report. Run like tests/smoke.cjs.
const { JSDOM, VirtualConsole } = require(process.env.JSDOM_PATH || "jsdom");
const { pick } = require("./pick-state.cjs");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const vc = new VirtualConsole(); const errs = [];
  vc.on("jsdomError", (e) => errs.push("jsdomError " + e.message.slice(0, 200)));
  vc.on("error", (e) => errs.push("console.error " + String(e).slice(0, 200)));
  const dom = await JSDOM.fromURL("http://localhost:8765/", {
    runScripts: "dangerously", resources: "usable", pretendToBeVisual: true, virtualConsole: vc,
    beforeParse(w) {
      w.fetch = (u, o) => fetch(new URL(u, "http://localhost:8765/").href, o);
      w.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {} });
      w.scrollTo = () => {}; w.HTMLElement.prototype.scrollIntoView = function () {};
      for (const k of ["TextEncoder","TextDecoder","ReadableStream","TransformStream","WritableStream","MessageChannel","structuredClone","Response","Request","Headers","AbortController"]) if (!w[k]) w[k] = globalThis[k];
      w.crypto.subtle = globalThis.crypto.subtle; w.requestIdleCallback = (f) => setTimeout(f, 1);
    },
  });
  const w = dom.window, d = w.document;
  await wait(3500);
  pick(w, d, "TX"); await wait(2500);
  const c = d.getElementById("gt-county");
  console.log("county select:", !!c, c && c.options.length);
  const setSel = (el, v) => { Object.getOwnPropertyDescriptor(w.HTMLSelectElement.prototype, "value").set.call(el, v); el.dispatchEvent(new w.Event("change", { bubbles: true })); };
  setSel(c, "Williamson"); await wait(300);
  const tw = d.getElementById("gt-town");
  console.log("towns:", tw && [...tw.options].map((o) => o.textContent).join(" / "));
  const jar = [...tw.options].find((o) => o.textContent.startsWith("Jarrell"));
  setSel(tw, jar.value); await wait(300);
  const btn = [...d.querySelectorAll("button")].find((b) => /middle of Jarrell/.test(b.textContent));
  console.log("map text labels at zoom:", [...d.querySelectorAll("svg text")].map((x) => x.textContent).filter((x) => /Jarrell|Weir/.test(x)).join(","));
  btn.click(); await wait(1500);
  const text = d.body.textContent.replace(/\s+/g, " ");
  console.log("report:", /Report for the spot you picked/.test(text));
  console.log("sections:", d.querySelectorAll("#gt-report details[data-section]").length, "open:", [...d.querySelectorAll("#gt-report section > details[data-section]")].map((x) => x.open ? "O" : "c").join(""));
  console.log("menus:", [...d.querySelectorAll("nav")].map((n) => n.getAttribute("aria-label")).join(" | "));
  console.log(errs.slice(0, 8).join("\n"));
  process.exit(0);
})();
