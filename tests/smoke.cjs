require("./strict.cjs"); // a line with a false in it fails the test
// Fake-browser smoke test of the built site with sample data.
// Run: npm run build, serve out/ on port 8765 (python3 -m http.server 8765 -d out), then
// node tests/smoke.cjs  (set the jsdom path below to wherever jsdom is installed)
const { JSDOM, VirtualConsole } = require(process.env.JSDOM_PATH || "jsdom");
(async () => {
  const vc = new VirtualConsole();
  const errs = [];
  vc.on("jsdomError", (e) => errs.push("jsdomError " + e.message.slice(0, 200)));
  vc.on("error", (e) => errs.push("console.error " + String(e).slice(0, 200)));
  const dom = await JSDOM.fromURL("http://localhost:8765/", {
    runScripts: "dangerously", resources: "usable", pretendToBeVisual: true, virtualConsole: vc,
    beforeParse(w) {
      w.fetch = (u, o) => fetch(new URL(u, "http://localhost:8765/").href, o);
      w.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {} });
      w.scrollTo = () => {};
      for (const k of ["TextEncoder","TextDecoder","ReadableStream","TransformStream","WritableStream","MessageChannel","structuredClone","Response","Request","Headers","AbortController"]) if (!w[k]) w[k] = globalThis[k];
      w.crypto.subtle = globalThis.crypto.subtle;
      w.requestIdleCallback = (f) => setTimeout(f, 1);
    },
  });
  const w = dom.window, d = w.document;
  await new Promise((r) => setTimeout(r, 3000));
  console.log("banner:", /Sample data/.test(d.body.textContent));
  const input = d.querySelector("input[inputmode=numeric], input[name=zip], input");
  console.log("input:", !!input);
  const setter = Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set;
  setter.call(input, "79936");
  input.dispatchEvent(new w.Event("input", { bubbles: true }));
  await new Promise((r) => setTimeout(r, 200));
  input.form.requestSubmit ? input.form.requestSubmit() : input.form.dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true }));
  await new Promise((r) => setTimeout(r, 1500));
  const text = d.body.textContent.replace(/\s+/g, " ");
  console.log("report:", /Report for ZIP 79936/.test(text), "| lead action:", /filter certified to remove lead/.test(text));
  console.log(text.slice(text.indexOf("Report for"), text.indexOf("Report for") + 4500));
  console.log(errs.slice(0, 8).join("\n"));
  process.exit(0);
})();
