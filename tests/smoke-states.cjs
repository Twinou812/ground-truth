// Optional page check for the state choice (needs jsdom and the built
// site served on port 8765): JSDOM_PATH=/path/to/jsdom node tests/smoke-states.cjs
const { JSDOM, VirtualConsole } = require(process.env.JSDOM_PATH || "jsdom");
const { readFileSync } = require("node:fs");
const { choices, pick } = require("./pick-state.cjs");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
async function open() {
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
  await wait(3500);
  return { w: dom.window, d: dom.window.document, errs };
}
const text = (d) => d.body.textContent.replace(/\s+/g, " ");
(async () => {
  // 1. Pick Louisiana, then a parish and a ZIP.
  let { w, d, errs } = await open();
  const setSel = (el, v) => { Object.getOwnPropertyDescriptor(w.HTMLSelectElement.prototype, "value").set.call(el, v); el.dispatchEvent(new w.Event("change", { bubbles: true })); };
  const { offered } = JSON.parse(readFileSync("src/lib/states.gen.json", "utf8"));
  const seen = choices(d);
  console.log(`state ${seen.as}:`, seen.codes.length, "| every state the app has, once:", [...seen.codes].sort().join() === [...offered].sort().join(), "| in order by name:", seen.names.join() === [...seen.names].sort((a, b) => a.localeCompare(b, "en")).join(), "| none picked:", seen.now === "", "| no map or towns yet:", !d.getElementById("gt-map") && !d.getElementById("gt-county"));
  pick(w, d, "LA"); await wait(2000);
  console.log("picked:", choices(d).now);
  console.log("map label:", d.querySelector("svg[aria-label], [aria-label^='Map of']")?.getAttribute("aria-label"));
  const c = d.getElementById("gt-county");
  console.log("parish label:", d.querySelector('label[for="gt-county"]')?.textContent, "options:", c && c.options.length);
  setSel(c, "St. James"); await wait(300);
  const zs = d.getElementById("gt-county-zip");
  console.log("zips:", zs && [...zs.options].map((o) => o.value).filter(Boolean).join(","));
  setSel(zs, "70086"); await wait(200);
  [...d.querySelectorAll("button")].find((b) => /ZIP 70086/.test(b.textContent)).click(); await wait(1500);
  let t = text(d);
  console.log("report St. James Parish:", /St\. James Parish/.test(t), "| grade:", /gave this system a grade of [A-F] for \d{4}/.test(t), "| hurricane:", /Hurricane risk/.test(t));
  console.log("LDH link:", [...d.querySelectorAll("a")].some((a) => a.href === "https://sdw.ldh.la.gov/"));
  console.log("source lines:", /Reported by EPA\./.test(t), /Worked out by Ground Truth from EPA's water service area maps/.test(t), /Reported by the Louisiana Department of Health/.test(t), /low grade doesn't by itself/.test(t), "| not affiliated:", /independent project/.test(t));
  console.log("LDEQ action:", /225-219-3640/.test(t), "| no TCEQ:", !/TCEQ/.test(t.replace(/Texas[^.]*\./g, "")));
  console.log("errors:", errs.slice(0, 5).join("\n") || "none");
  // The same choices in Spanish. Passing over a state with the arrow keys doesn't download it. A ZIP code of another state moves the choice.
  ({ w, d, errs } = await open());
  [...d.querySelectorAll("button")].find((b) => /Espa/.test(b.textContent)).click(); await wait(500);
  const es = choices(d), group = d.querySelector(seen.as === "list" ? "#gt-state" : 'input[name="gt-state"]').closest("fieldset");
  console.log("in Spanish:", es.codes.length === seen.codes.length, "| Luisiana, Nuevo México:", es.names.includes("Luisiana") && es.names.includes("Nuevo México"), "| in order by name:", es.names.join() === [...es.names].sort((a, b) => a.localeCompare(b, "es")).join(), "| the group's question:", group.querySelector("legend").textContent,
    ...(seen.as === "list" ? ["| the list's own name:", d.getElementById("gt-state").getAttribute("aria-label"), "| before a choice it says:", d.getElementById("gt-state").options[0].textContent] : []));
  if (seen.as === "list") {
    const got = [], real = w.fetch;
    w.fetch = (u, o) => { got.push(String(u)); return real(u, o); };
    pick(w, d, "NM"); await wait(100); pick(w, d, "TX"); await wait(2500);
    console.log("passed over New Mexico:", !got.some((u) => u.startsWith("/data/NM/")), "| loaded Texas:", got.some((u) => u.startsWith("/data/TX/")), "| picked:", choices(d).now);
  } else { pick(w, d, "TX"); await wait(2000); }
  pick(w, d, "NM"); // and at once a ZIP code of another state: the ZIP code wins
  const other = d.getElementById("zip");
  Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(other, "70068");
  other.dispatchEvent(new w.Event("input", { bubbles: true })); await wait(100);
  d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true })); await wait(2500);
  [...d.querySelectorAll("button")].find((b) => /Buscar otro lugar/.test(b.textContent)).click(); await wait(500);
  console.log("after a Louisiana ZIP code the choice is:", choices(d).now, "| parishes listed:", d.getElementById("gt-county")?.options.length);
  console.log("errors:", errs.slice(0, 5).join("\n") || "none");
  // 2. A Louisiana ZIP typed before any state is picked.
  ({ w, d, errs } = await open());
  const zip = d.getElementById("zip");
  Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(zip, "70068");
  zip.dispatchEvent(new w.Event("input", { bubbles: true }));
  await wait(100);
  d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true })); await wait(2000);
  t = text(d);
  console.log("typed 70068 -> water systems:", /water systems? serves?/.test(t), "| LaPlace studies:", /Chloroprene in the air near the LaPlace/.test(t), "| study who:", /Johns Hopkins University \(a university\), with Aerodyne Research, February 2023/.test(t), "| parish:", /St\. John the Baptist Parish/.test(t));
  // 3. Texas still says county.
  ({ w, d, errs } = await open());
  const zip2 = d.getElementById("zip");
  Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(zip2, "76537");
  zip2.dispatchEvent(new w.Event("input", { bubbles: true }));
  await wait(100);
  d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true })); await wait(2000);
  t = text(d);
  console.log("typed 76537 -> Williamson County:", /Williamson County/.test(t), "| TCEQ viewer link:", [...d.querySelectorAll("a")].some((a) => a.href === "https://www.tceq.texas.gov/goto/dwv"));
  console.log("errors:", errs.slice(0, 5).join("\n") || "none");
  // 4. A New Mexico ZIP on the Navajo Nation, typed before any state is picked.
  for (const [z, lang] of [["87420", "en"], ["87420", "es"], ["88220", "en"], ["88345", "en"]]) {
    ({ w, d, errs } = await open());
    if (lang === "es") { [...d.querySelectorAll("button")].find((b) => /Espa/.test(b.textContent)).click(); await wait(500); }
    const box = d.getElementById("zip");
    Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(box, z);
    box.dispatchEvent(new w.Event("input", { bubbles: true }));
    await wait(100);
    d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true })); await wait(2500);
    t = text(d);
    const es = lang === "es";
    console.log(`typed ${z} (${lang}) -> Navajo land:`, (es ? /incluye tierras de: [^.]*Navajo Nation/ : /includes land of: [^.]*Navajo Nation/).test(t), "| by community:", (es ? /por el nombre de la comunidad/ : /match those by community name/).test(t),
      "| overseer:", /928-871-7692/.test(t), "| oil and gas:", (es ? /pozos? (activos? )?de petr/ : /oil (and|or) gas wells?/).test(t), "| fire:", (es ? /Incendios forestales de 300/ : /Wildfires of 300 acres/).test(t),
      "| wildfire rating:", (es ? /Riesgo de incendios forestales en esta zona/ : /Wildfire risk for this area/).test(t), "| uranium card:", (es ? /uranio/i : /What the science says about uranium|Uranium/).test(t), "| no Texas or Louisiana left over:", !/TCEQ|Texas|Louisiana|Luisiana|LDEQ/.test(t), "| no raw words:", !/\{\w+\}|\b[a-z]+_[a-z_]+\b/.test(t.replace(/\(globalThis\[[\s\S]*$/, "")));
    console.log("errors:", errs.slice(0, 5).join("\n") || "none");
    if (process.env.SHOW === z + lang) console.log(t);
  }
  // 5. Oklahoma: Tar Creek's county, a county the state's well list leaves out, a place with neither, and two ZIP codes that are partly in that county.
  for (const [z, lang] of [["74354", "en"], ["74354", "es"], ["74056", "en"], ["73069", "en"], ["74003", "en"], ["74003", "es"], ["74022", "en"]]) {
    ({ w, d, errs } = await open());
    if (lang === "es") { [...d.querySelectorAll("button")].find((b) => /Espa/.test(b.textContent)).click(); await wait(500); }
    const box = d.getElementById("zip");
    Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(box, z);
    box.dispatchEvent(new w.Event("input", { bubbles: true }));
    await wait(100);
    d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true })); await wait(2500);
    t = text(d);
    const es = lang === "es";
    console.log(`typed ${z} (${lang}) -> tribal land named:`, /Quapaw Nation|Osage Nation|Chickasaw Nation/.test(t), "| Tar Creek note:", /Tar Creek/.test(t), "| mine waste list:", (es ? /Desechos de minas viejas/ : /Old lead and zinc mine waste/).test(t),
      "| wells not plugged:", (es ? /sin sellar/ : /not plugged|aren't plugged|unplugged/).test(t), "| Osage note:", (es ? /no lleva registros de los pozos/ : /keeps no records of oil and gas wells in Osage County/).test(t),
      "| counts said to be for a part (0, or 2 where it's partly in Osage County):", (t.match(es ? /solo para la parte de la zona de este c\u00f3digo postal que est\u00e1 fuera del condado de Osage/g : /only for the part of this ZIP code area outside Osage County/g) ?? []).length, "| earthquakes:", (es ? /terremotos? de magnitud 3/ : /earthquakes? of magnitude 3/).test(t),
      "| DEQ number:", /800-522-0206/.test(t), "| no other state left over:", !/TCEQ|NMED|LDEQ|Texas|Louisiana|Luisiana|New Mexico/.test(t.replace(/\(globalThis\[[\s\S]*$/, "")), "| no raw words:", !/\{\w+\}|\b[a-z]+_[a-z_]+\b/.test(t.replace(/\(globalThis\[[\s\S]*$/, "")));
    console.log("errors:", errs.slice(0, 5).join("\n") || "none");
    if (process.env.SHOW === z + lang) console.log(t);
  }
  // 6. Alaska: Bethel, where water is hauled, Fairbanks's air, and Nome. Arizona: Hopi and Navajo land, the uranium mines, and Phoenix's heat.
  for (const [z, lang] of [["99559", "en"], ["99559", "es"], ["99705", "en"], ["99762", "en"], ["86045", "en"], ["86045", "es"], ["86033", "en"], ["86515", "en"], ["86515", "es"], ["85009", "en"], ["85009", "es"], ["85541", "en"]]) {
    ({ w, d, errs } = await open());
    if (lang === "es") { [...d.querySelectorAll("button")].find((b) => /Espa/.test(b.textContent)).click(); await wait(500); }
    const box = d.getElementById("zip");
    Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(box, z);
    box.dispatchEvent(new w.Event("input", { bubbles: true }));
    await wait(100);
    d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true })); await wait(2500);
    t = text(d).replace(/\(globalThis\[[\s\S]*$/, "");
    const es = lang === "es", ak = z.startsWith("99");
    console.log(`typed ${z} (${lang}) -> county line:`, (t.match(/[A-Z][\w ]+ (Borough|Census Area|County|Municipality)|[Cc]ondado de [A-Z]\w+/) ?? ["NONE"])[0],
      "| state notice:", (es ? /la lista del estado mostraba|el estado tenía/ : /state's list showed|the state listed/).test(t), "| tribal land named:", /Navajo Nation|Nación Navajo|Hopi|Native village|ANVSA|Bethel/.test(t), "| old mines:", (es ? /minas? de uranio/ : /uranium mines?/).test(t),
      ak ? "| no air number:" : "| air number:", ak ? (es ? /No tenemos un dato anual del aire/ : /We don't have a yearly air number/).test(t) : /µg|microgram/.test(t),
      "| state phone:", (ak ? /907-\d{3}-\d{4}/ : /602-\d{3}-\d{4}/).test(t), "| no other state left over:", !/TCEQ|NMED|LDEQ|Texas|Louisiana|Luisiana|Oklahoma/.test(t), "| no raw words:", !/\{\w+\}|\b[a-z]+_[a-z_]+\b/.test(t));
    console.log("errors:", errs.slice(0, 5).join("\n") || "none");
    if (process.env.SHOW === z + lang) console.log(t);
  }
  // 7. States with their own wells, coal and stream records: every phone the place should show, its numbers, and no other state's offices.
  for (const [z, lang, phone, expect] of [
    ["71730", "en", [/870-862-4965/, /479-502-9843/], /orphaned well/], ["71730", "es", [/870-862-4965/, /479-502-9843/], /pozos? huérfanos?/], ["72201", "en", [/501-661-2623/], /Little Rock|Central Arkansas/],
    // Marion's months without a licensed operator are one line, not one for each month.
    ["72301", "en", [/501-661-2623/], /EPA's file lists it \d+ times, from \w+ 20\d\d to \w+ 20\d\d, and none is marked fixed yet/], ["72301", "es", [/501-661-2623/], /la tiene \d+ veces, de \w+ de 20\d\d a \w+ de 20\d\d, y ninguna/],
    ["25661", "en", [/1-304-926-0499/, /304-965-2694/], /65 old coal mine problem areas/], ["25661", "es", [/1-304-926-0499/, /304-965-2694/], /65 zonas con problemas de minas/], ["25301", "en", [/1-304-926-0499/, /304-965-2694/], /shows no unplugged oil or gas wells/],
  ]) {
    ({ w, d, errs } = await open());
    if (lang === "es") { [...d.querySelectorAll("button")].find((b) => /Espa/.test(b.textContent)).click(); await wait(500); }
    const box = d.getElementById("zip");
    Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(box, z);
    box.dispatchEvent(new w.Event("input", { bubbles: true }));
    await wait(100);
    d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true })); await wait(2500);
    t = text(d).replace(/\(globalThis\[[\s\S]*$/, "");
    console.log(`typed ${z} (${lang}) -> state phone:`, phone.every((p) => p.test(t)), "| its own records:", expect.test(t), "| no other state's office:", !/TCEQ|NMED|LDEQ|AgriLife|ODEQ/.test(t), "| no raw words:", !/\{\w+\}|\b[a-z]+_[a-z_]+\b/.test(t));
    console.log("errors:", errs.slice(0, 5).join("\n") || "none");
    if (process.env.SHOW === z + lang) console.log(t);
  }
  // 8. "Fish you catch": what the state says nobody should eat, a list we read with nothing here, and a list we haven't read. One section, after the ones on drinking water, closed like the rest.
  const FISH = [
    ["75211", "found", /Do you fish in Mountain Creek Lake\?.*common carp, freshwater drum or smallmouth buffalo/, /¿Pesca en Mountain Creek Lake\?/],
    ["71765", "found", /Do you fish in the Felsenthal Wildlife Refuge\?.*pickerel/, /¿Pesca en el refugio de vida silvestre Felsenthal\?/],
    ["70802", "found", /Do you fish in Capitol Lake in Baton Rouge\?/, /¿Pesca en Capitol Lake, en Baton Rouge\?/],
    ["74728", "found", /Do you fish in Broken Bow Lake\?/, /¿Pesca en Broken Bow Lake\?/],
    ["86301", "found", /Watson Lake, [\d.]+ miles away: don't eat largemouth bass/, /Watson Lake, a [\d.]+ millas: no coma lobina negra/],
    ["78701", "read", /We read Texas's fish advice on December 29, 2026\. We found no water.*doesn't mean every fish here is safe/, /Leímos los consejos de Texas sobre el pescado el 29 de diciembre de 2026.*no quiere decir que todo el pescado de aquí sea seguro/],
    ["87102", "unread", /We haven't checked New Mexico's fish advice/, /No hemos revisado los consejos de Nuevo México sobre el pescado/],
    ["99501", "unread", /We haven't checked Alaska's fish advice/, /No hemos revisado los consejos de Alaska sobre el pescado/],
    ["25301", "unread", /We haven't checked West Virginia's fish advice/, /No hemos revisado los consejos de Virginia Occidental sobre el pescado/],
  ];
  for (const [z, kind, en, es] of FISH) for (const lang of ["en", "es"]) {
    ({ w, d, errs } = await open());
    if (lang === "es") { [...d.querySelectorAll("button")].find((b) => /Espa/.test(b.textContent)).click(); await wait(500); }
    const box = d.getElementById("zip");
    Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(box, z);
    box.dispatchEvent(new w.Event("input", { bubbles: true }));
    await wait(100);
    d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true })); await wait(2500);
    const main = [...d.querySelectorAll("#gt-report section > details[data-section]")], ids = main.map((x) => x.closest("section").id || x.id || x.parentElement.id);
    const sec = d.getElementById("sec-fish"), own = sec?.textContent.replace(/\s+/g, " ") ?? "", nb = d.getElementById("sec-nearby");
    const all = d.getElementById("gt-report").textContent.replace(/\s+/g, " ");
    // Each line of advice, and each fish card, is on the page once.
    const lines = (sec ? [...sec.querySelectorAll("p, li")] : []).map((x) => x.textContent.replace(/\s+/g, " ").trim()).filter((x) => x.length > 60);
    const twice = lines.filter((x) => all.split(x).length > 2);
    const top = [...d.querySelectorAll("section.on-green li, #fish-line")].filter((x) => x.querySelector('a[href="#sec-fish"]'));
    const mark = (lang === "es" ? /Vale la pena revisar esto/ : /Worth a closer look/).test(sec?.querySelector("summary")?.textContent ?? "");
    const none = lang === "es" ? /No encontramos ningún lago/ : /We found no water/, unread = lang === "es" ? /No hemos revisado/ : /We haven't checked/;
    console.log(`fish in ${z} (${lang}, ${kind}) -> its words:`, (lang === "es" ? es : en).test(own), "| right after the well section:", ids.indexOf("sec-fish") > 0 && ids[ids.indexOf("sec-fish") - 1] === "sec-well", "| every section closed:", main.length > 5 && main.every((x) => !x.open),
      "| same header as the next section:", !!sec && !!nb && sec.querySelector("h2")?.className === nb.querySelector("h2")?.className, "| marked only with advice:", mark === (kind === "found"), "| one line at the top only with advice:", top.length === (kind === "found" ? 1 : 0),
      "| none said only when read:", none.test(own) === (kind === "read"), "| not checked said only then:", unread.test(own) === (kind === "unread"), "| link to the state's list:", !!sec?.querySelector('a[href^="https://"]'), "| its link once:", !!sec && [...sec.querySelectorAll('a[href^="https://"]')].filter((x) => /Read the state's|Leer l/.test(x.textContent)).length === 0, "| nothing twice:", twice.length === 0, twice[0] ?? "", "| no raw words:", !/\{\w+\}/.test(own));
    console.log("errors:", errs.slice(0, 5).join("\n") || "none");
    if (process.env.SHOW === z + lang) console.log(own);
  }
  // 9. A violation that EPA's two public files give another status: its system's record says what each file says.
  for (const [z, lang] of [["85325", "en"], ["85346", "es"], ["86322", "en"], ["87508", "en"], ["87508", "es"]]) {
    ({ w, d, errs } = await open());
    if (lang === "es") { [...d.querySelectorAll("button")].find((b) => /Espa/.test(b.textContent)).click(); await wait(500); }
    const box = d.getElementById("zip");
    Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(box, z);
    box.dispatchEvent(new w.Event("input", { bubbles: true }));
    await wait(100);
    d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true })); await wait(2500);
    const said = [...d.querySelectorAll("[data-differs]")].map((x) => x.textContent.replace(/\s+/g, " "));
    console.log(`EPA's two files in ${z} (${lang}) -> said once:`, said.length === 1, "| what each one says:", (lang === "es" ? /"Unaddressed" \(sin atender\).*"Known" \(conocida\)/ : /"Unaddressed": it isn't resolved.*"Known"/).test(said[0] ?? ""), "| no raw words:", !/\{\w+\}/.test(said.join(" ")));
    console.log("errors:", errs.slice(0, 5).join("\n") || "none");
    if (process.env.SHOW === z + lang) console.log(said.join("\n"));
  }
  process.exit(0);
})();
