require("./strict.cjs"); // a line with a false in it fails the test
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
    console.log(`typed ${z} (${lang}) -> tribal land named:`, /Quapaw Nation|Osage Nation|Chickasaw Nation/.test(t), "| Tar Creek note:", /Tar Creek/.test(t), "| mine waste list:", (es ? /Desechos de minas viejas/ : /Old lead (?:\(Pb\) )?and zinc (?:\(Zn\) )?mine waste/).test(t),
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
      "| state phone:", (ak ? /907-\d{3}-\d{4}/ : /602-\d{3}-\d{4}|\(602\) \d{3}-\d{4}/).test(t), "| no other state left over:", !/TCEQ|NMED|LDEQ|Texas|Louisiana|Luisiana|Oklahoma/.test(t), "| no raw words:", !/\{\w+\}|\b[a-z]+_[a-z_]+\b/.test(t));
    console.log("errors:", errs.slice(0, 5).join("\n") || "none");
    if (process.env.SHOW === z + lang) console.log(t);
  }
  // Kentucky. Each phone number and name comes from a note that content/states/KY/state.json ties to Martin, McCracken or Pike County.
  for (const [z, lang, phone, expect] of [
    ["41224", "en", /606-298-3885/, /The Martin County Water District lost about half/], ["41224", "es", /606-298-3885/, /El distrito de agua del condado de Martin perdió/],
    ["42001", "en", /270-554-3004/, /old Paducah uranium \(U\) plant/], ["42001", "es", /270-554-3004/, /antigua planta de uranio \(U\) de Paducah/],
    ["41501", "en", /502-564-6046/, /Pike County isn't on the state's January 2025 list/],
  ]) {
    ({ w, d, errs } = await open());
    if (lang === "es") { [...d.querySelectorAll("button")].find((b) => /Espa/.test(b.textContent)).click(); await wait(500); }
    const box = d.getElementById("zip");
    Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(box, z);
    box.dispatchEvent(new w.Event("input", { bubbles: true }));
    await wait(100);
    d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true })); await wait(2500);
    t = text(d).replace(/\(globalThis\[[\s\S]*$/, "");
    console.log(`typed ${z} (${lang}) -> phone in its note:`, phone.test(t), "| the note:", expect.test(t), "| no other state's office:", !/TCEQ|NMED|LDEQ|AgriLife|ODEQ/.test(t), "| no raw words:", !/\{\w+\}|\b[a-z]+_[a-z_]+\b/.test(t));
    console.log("errors:", errs.slice(0, 5).join("\n") || "none");
    if (process.env.SHOW === z + lang) console.log(t);
  }
  // 7. States with their own wells, coal and stream records: every phone the place should show, its numbers, and no other state's offices.
  for (const [z, lang, phone, expect] of [
    ["71730", "en", [/870-862-4965/, /479-502-9843/], /orphaned well/], ["71730", "es", [/870-862-4965/, /479-502-9843/], /pozos? huérfanos?/], ["72201", "en", [/501-661-2623/], /Little Rock|Central Arkansas/],
    // Marion's months without a licensed operator are one line, not one for each month.
    ["72301", "en", [/501-661-2623/], /EPA's file lists it \d+ times, from \w+ 20\d\d to \w+ 20\d\d, and none is marked fixed yet/], ["72301", "es", [/501-661-2623/], /la tiene \d+ veces, de \w+ de 20\d\d a \w+ de 20\d\d, y ninguna/],
    ["39120", "en", [/1-800-222-6362/, /601-576-4917/, /1-855-220-0192/], /78 old wells/], ["39120", "es", [/1-800-222-6362/, /601-576-4917/, /1-855-220-0192/], /78 pozos viejos/], ["39204", "en", [/601-500-5200/, /601-576-7518/], /JXN Water/], ["39350", "en", [/1-855-220-0192/, /1-800-222-6362/], /Choctaw/],
    ["57770", "en", [/605-867-5804/, /605-455-2878/], /Oglala Sioux Tribe's Water and Sewer/], ["57770", "es", [/605-867-5804/, /605-455-2878/], /tribu Oglala Sioux/], ["57625", "en", [/605-964-7766/], /Mni Waste' Water Company/], ["57104", "en", [/605-773-3754/], /shut off its wells where PFAS/], ["57747", "en", [/605-773-3352/, /605-773-3754/], /At Igloo, southwest of Hot Springs/],
    ["82514", "en", [/307-332-3458/, /1-800-227-8917/], /Tribal water on the Wind River Reservation/], ["82514", "es", [/307-332-3458/, /1-800-227-8917/], /Agua tribal en la reserva Wind River/], ["82240", "en", [/1-800-227-8917/, /307-742-2984/], /Water advice for Cottonwood Acres/], ["82240", "es", [/1-800-227-8917/], /Consejo sobre el agua para Cottonwood Acres/],
    ["44437", "en", [/614-644-2752/], /Water advice for the village of McDonald.*What to do about PFAS is in the box above/], ["45140", "es", [/614-644-2752/], /Consejo sobre el agua para la ciudad de Loveland/], ["43952", "en", [/614-644-2752/], /no operator with the state license the rule asks for/], ["44413", "en", [/800-621-8431/], /went off the tracks in East Palestine/],
    ["02767", "en", [/508-824-0020/], /Water advice for Raynham Center Water District.*What to do about PFAS is in the box above/], ["02767", "es", [/508-824-0020/], /Consejo sobre el agua para Raynham Center Water District/], ["01719", "en", [/617-292-5770/], /Water advice for Enclave at Boxborough.*Water advice for five small systems in Boxborough/], ["01760", "en", [/508-647-6557/], /38\.7 parts per trillion at the Morses Pond well/], ["02155", "es", [/617-292-5770/], /río Malden.*nadie coma ningún pescado/],
    ["29340", "en", [/864-488-8800/, /864-489-7777/], /Water advice for the Gaffney Board of Public Works.*What to do about PFAS is in the box above/], ["29340", "es", [/864-488-8800/], /Consejo sobre el agua para la compañía de agua de Gaffney/], ["29180", "en", [/803-635-4121/], /Water advice for the Town of Winnsboro/], ["29072", "en", [/803-699-2422/], /What to do about lead \(Pb\) is in the box above/], ["29142", "es", [/803-854-2152/], /Consejo sobre el agua para McCord's Ferry/],
    ["50309", "en", [/515-725-8200/], /Des Moines/], ["50309", "es", [/515-725-8200/], /Des Moines/], ["51101", "en", [/515-725-8200/], /Sioux City's system had PFHxS/], ["51101", "es", [/515-725-8200/], /sistema de Sioux City tenía PFHxS/], ["50112", "en", [/515-725-8200/], /nine quarters from January 2024/], ["50112", "es", [/515-725-8200/], /nueve trimestres de enero de 2024/], ["52401", "en", [/515-725-8200/], /Cedar Rapids/], ["52401", "es", [/515-725-8200/], /Cedar Rapids/], ["50144", "en", [/515-725-8200/], /own yearly reports list 8 health rule violations/], ["50144", "es", [/515-725-8200/], /8 infracciones de normas de salud/], ["50171", "en", [/515-725-8200/], /own yearly reports list 1 health rule violation/], ["50171", "es", [/515-725-8200/], /1 infracción de normas de salud/], ["50066", "en", [/515-725-8200/], /Water advice for the city of Dawson/], ["50066", "es", [/515-725-8200/], /Consejo sobre el agua para la ciudad de Dawson/], ["50611", "en", [/515-725-8200/], /Water advice for the city of Bristow/], ["50611", "es", [/515-725-8200/], /Consejo sobre el agua para la ciudad de Bristow/], ["51053", "en", [/515-725-8200/], /Water advice for the city of Schaller/], ["51053", "es", [/515-725-8200/], /Consejo sobre el agua para la ciudad de Schaller/], ["52205", "en", [/515-725-8200/], /a step in how the water is treated/], ["52205", "es", [/515-725-8200/], /un paso en cómo se trata el agua/], ["52339", "en", [/515-725-8200/], /Meskwaki Settlement/], ["52339", "es", [/515-725-8200/], /Meskwaki Settlement/], ["52531", "en", [/515-725-8200/], /only a sliver of Albia/], ["52531", "es", [/515-725-8200/], /una parte muy pequeña de Albia/],
    ["58102", "en", [/701-328-5211/], /Fargo/], ["58102", "es", [/701-328-5211/], /Fargo/], ["58201", "en", [/701-328-5211/], /Grand Forks Regional Water Treatment Plant/], ["58201", "es", [/701-328-5211/], /Grand Forks Regional Water Treatment Plant/], ["58501", "en", [/701-328-5211/], /Bismarck/], ["58501", "es", [/701-328-5211/], /Bismarck/], ["58701", "en", [/701-328-5211/], /Minot/], ["58324", "en", [/701-328-5211/], /Water advice for the city of Cando/], ["58324", "es", [/701-328-5211/], /Consejo sobre el agua para la ciudad de Cando/], ["58228", "en", [/701-328-5211/], /everyone in Emerado not to use the city's water/], ["58228", "es", [/701-328-5211/], /todos en Emerado que no usaran el agua/], ["58329", "en", [/701-328-5211/], /It isn't a test that found E\. coli/], ["58041", "en", [/701-328-5211/], /This casino's water system is on tribal land/],
    ["55401", "en", [/651-201-4700/], /Minneapolis/], ["55401", "es", [/651-201-4700/], /Minneapolis/], ["55125", "en", [/651-201-4700/], /all nine of those wells are now treated/], ["55125", "es", [/651-201-4700/], /Woodbury/], ["55077", "en", [/651-201-4700/], /3\.1 for radium .Ra. and 12\.2 for gross alpha/], ["55077", "es", [/651-201-4700/], /Inver Grove Heights/], ["55033", "en", [/651-201-4700/], /Water advice for the city of Hastings/], ["55033", "es", [/651-201-4700/], /Consejo sobre el agua para la ciudad de Hastings/], ["56387", "en", [/651-201-4700/], /Water advice for the city of Waite Park/], ["55021", "en", [/651-201-4700/], /Water advice for the city of Faribault/], ["55021", "es", [/651-201-4700/], /Consejo sobre el agua para la ciudad de Faribault/], ["55068", "en", [/651-201-4700/], /so we haven't read it/], ["55912", "en", [/651-201-4700/], /City Limits/],
    ["19801", "en", [/302-741-8630/], /Wilmington Water Department/], ["19801", "es", [/302-741-8630/], /Wilmington Water Department/], ["19711", "en", [/302-741-8630/], /in 2024 and 2025 found no PFAS/], ["19711", "es", [/302-741-8630/], /en 2024 y 2025 no encontraron PFAS/], ["19901", "en", [/302-741-8630/], /Dover Water Department/], ["19947", "en", [/302-741-8630/], /Water advice for Georgetown Water Department/], ["19947", "es", [/302-741-8630/], /Consejo sobre el agua para Georgetown Water Department/], ["19958", "en", [/302-741-8630/], /Lewes Board of Public Works.*Lotus Blossom/], ["19958", "es", [/302-741-8630/], /Lotus Blossom/], ["19977", "en", [/302-741-8630/], /Evergreen Post Acute/],
    ["03101", "en", [/603-271-3503/], /Manchester Water Works/], ["03101", "es", [/603-271-3503/], /Manchester Water Works/], ["03801", "en", [/603-271-3503/], /Portsmouth Water Works/], ["03301", "en", [/603-271-3503/], /Concord Water Department/], ["03748", "en", [/603-271-3503/], /31, 32, 32 and 34/], ["03748", "es", [/603-271-3503/], /31, 32, 32 y 34/], ["03844", "en", [/603-271-3503/], /153 Lafayette Road.*DO NOT DRINK/], ["03844", "es", [/603-271-3503/], /153 Lafayette Road.*no se tome/], ["03576", "en", [/603-271-3503/], /T and T Mobile Home Park.*boil your water/], ["03809", "en", [/603-271-3503/], /Is your water from Alton Water Works/], ["03894", "es", [/603-271-3503/], /Point Breeze Condominiums/], ["03229", "en", [/603-271-3503/], /haloacetic acids \(HAA5\) here at 150/i],
    ["84101", "en", [/801-536-4200/], /Salt Lake City/], ["84101", "es", [/801-536-4200/], /Salt Lake City/], ["84784", "en", [/801-536-4200/], /averaged 13 parts per trillion/], ["84784", "es", [/801-536-4200/], /Hildale/], ["84720", "en", [/801-536-4200/], /lifted a boil order on October 24, 2026/], ["84060", "en", [/801-536-4200/], /Our line for a box with advice is 12/], ["84049", "en", [/801-536-4200/], /Is your water from Oak Haven Water Company/], ["84049", "es", [/801-536-4200/], /Oak Haven Water Company/], ["84640", "es", [/801-536-4200/], /Lynndyl/], ["84536", "en", [/801-536-4200/], /Navajo Nation as the one that does/], ["84321", "en", [/801-536-4200/], /Logan/],
    ["98101", "en", [/360-236-3100/], /Seattle/], ["98101", "es", [/360-236-3100/], /Seattle/], ["98661", "en", [/360-236-3100/], /Water advice for the City of Vancouver.*18\.4/], ["98661", "es", [/360-236-3100/], /Consejo sobre el agua para la ciudad de Vancouver/], ["98837", "en", [/360-236-3100/], /Moses Lake/], ["98264", "en", [/360-236-3100/], /Water advice for Delta Water Association.*14\.8/], ["98264", "es", [/360-236-3100/], /Consejo sobre el agua para Delta Water Association/], ["98390", "en", [/360-236-3100/], /lifted the boil water notice for all of Sumner/], ["98335", "en", [/360-236-3100/], /won't be used until treatment is in/], ["99037", "es", [/360-236-3100/], /Consejo sobre el agua para Vera/],
    ["67202", "en", [/785-296-5514/], /Wichita/], ["67202", "es", [/785-296-5514/], /Wichita/], ["66442", "en", [/785-296-5514/], /Water advice for Fort Riley.*14\.1/], ["66442", "es", [/785-296-5514/], /Consejo sobre el agua para Fort Riley/], ["66018", "en", [/785-296-5514/], /De Soto/], ["67530", "en", [/785-296-5514/], /That averages 8/], ["67530", "es", [/785-296-5514/], /El promedio es 8/], ["67575", "en", [/785-296-5514/], /over the limit for uranium \(U\) through December 31, 2025/], ["67401", "en", [/785-296-5514/], /took it off on December 18, 2025/], ["66070", "es", [/785-296-5514/], /Consejo sobre el agua para Jefferson County/],
    ["21201", "en", [/410-537-3702/], /Baltimore/], ["21201", "es", [/410-537-3702/], /Baltimore/], ["20850", "en", [/410-537-3702/], /Rockville/], ["21788", "en", [/410-537-3702/], /Water advice for Thurmont.*44\.5/], ["21788", "es", [/410-537-3702/], /Consejo sobre el agua para Thurmont/], ["21663", "en", [/410-537-3702/], /St\. Michaels.*11\.1/], ["21663", "es", [/410-537-3702/], /Consejo sobre el agua para St\. Michaels/], ["21783", "en", [/410-537-3702/], /is from 1993/], ["21783", "es", [/410-537-3702/], /es de 1993/], ["21921", "en", [/410-537-3702/], /Water advice for Golden Kay Apartments/], ["21773", "en", [/410-537-3702/], /that plant was closed in 2025/], ["21801", "es", [/410-537-3702/], /Naylor Mill Village/],
    ["05401", "en", [/802-828-1535/], /Burlington/], ["05401", "es", [/802-828-1535/], /En casi todo Vermont no podemos saber/], ["05201", "en", [/802-828-1535/], /On a well near Bennington\?.*1,200 home wells/], ["05201", "es", [/802-828-1535/], /¿Tiene un pozo cerca de Bennington/], ["05701", "en", [/802-828-1535/], /118/], ["05602", "en", [/802-828-1535/], /Montpelier/], ["05672", "en", [/802-828-1535/], /Water advice for Mountainside Resort.*What to do about PFAS is in the box above/], ["05672", "es", [/802-828-1535/], /Consejo sobre el agua para Mountainside Resort/], ["05674", "en", [/802-828-1535/], /58/], ["05354", "en", [/802-828-1535/], /Vermont's limit is 20/], ["05352", "en", [/802-828-1535/], /doesn't say if that takes in the North Branch/], ["05751", "es", [/802-828-1535/], /73\.9/],
    ["33101", "en", [/850-245-2118/], /Miami-Dade/i], ["33130", "en", [/850-245-2118/], /Water advice for Miami-Dade County's main system.*What to do about PFAS is in the box above/], ["33161", "en", [/850-245-2118/], /Water advice for North Miami/], ["33161", "es", [/850-245-2118/], /Consejo sobre el agua para North Miami/], ["32177", "en", [/850-245-2118/], /Water advice for Palatka.*What to do about lead \(Pb\) is in the box above/], ["32177", "es", [/850-245-2118/], /Consejo sobre el agua para Palatka/], ["32301", "en", [/850-245-2118/], /Tallahassee/], ["32301", "es", [/850-245-2118/], /es para las tormentas/], ["33154", "en", [/850-245-2118/], /Water advice for Surfside/], ["33068", "en", [/850-245-2118/], /Water advice for North Lauderdale/], ["33040", "en", [/850-245-2118/], /Water advice for the Florida Keys Aqueduct Authority/], ["33920", "en", [/850-245-2118/], /Water advice for Oak Park Mobile Home Village/], ["32445", "es", [/850-245-2118/], /Consejo sobre el agua para Malone/], ["32501", "en", [/850-245-2118/], /Water advice for Emerald Coast Utilities/], ["33139", "es", [/850-245-2118/], /Consejo sobre el agua para Miami Beach/], ["34429", "en", [/850-245-2118/], /Charles A\. Black/],
    ["04101", "en", [/207-287-2070/], /Portland Water District/], ["04073", "en", [/207-287-2070/], /Sanford Water District/], ["04073", "es", [/207-287-2070/], /No encontramos un lugar estatal donde buscar una dirección/], ["04937", "en", [/207-287-2070/], /Water advice for Sunrise Serenity.*boil order here\. What to do is in the box above/], ["04937", "es", [/207-287-2070/], /Consejo sobre el agua para Sunrise Serenity/], ["04330", "en", [/207-287-2070/], /Water advice for Hallowell Water District.*What to do about PFAS is in the box above/], ["04236", "es", [/207-287-2070/], /Consejo sobre el agua para The Meadows/], ["04640", "en", [/207-287-2070/], /Water advice for Coastal Estates/], ["04062", "en", [/207-287-2070/], /What to do about lead \(Pb\) and PFAS is in the box above/], ["04062", "es", [/207-287-2070/], /Consejo sobre el agua para 322 Roosevelt Trail/], ["04038", "en", [/207-287-2070/], /Dollar General store in Gorham/], ["04965", "en", [/207-287-2070/], /Water advice for Pleasant Acres/], ["04011", "en", [/207-287-2070/], /old Navy air base in Brunswick/], ["04750", "es", [/207-287-2070/], /base aérea Loring/], ["04605", "en", [/207-287-2070/], /tomalley/], ["04553", "en", [/207-287-2070/], /which water you drink/],
    ["30303", "en", [/404-463-1511/], /Westside of Atlanta|Atlanta's Westside/], ["31901", "en", [/404-463-1511/], /Water advice for Columbus.*What to do about PFAS is in the box above/], ["31901", "es", [/404-463-1511/], /Consejo sobre el agua para Columbus/], ["30728", "en", [/404-463-1511/], /Water advice for LaFayette/], ["30648", "en", [/404-463-1511/], /706-743-3322.*Water advice for Lexington/], ["30648", "es", [/404-463-1511/], /Consejo sobre el agua para Lexington/], ["31539", "en", [/404-463-1511/], /10\.4 and 8\.58/], ["31636", "en", [/404-463-1511/], /Water advice for Little River Estates/], ["30474", "es", [/404-463-1511/], /Consejo sobre el agua para Petross Subdivision/], ["31031", "en", [/404-463-1511/], /The two records don't match/], ["31024", "en", [/404-463-1511/], /Great Waters at Reynolds Plantation/], ["31401", "es", [/404-463-1511/], /Dean Forest Road/], ["31520", "en", [/404-463-1511/], /clams, mussels or oysters/], ["30553", "es", [/404-463-1511/], /lago Hartwell/], ["30901", "en", [/404-463-1511/], /Water advice for Augusta-Richmond County/], ["39815", "en", [/404-463-1511/], /Good news on arsenic/],
    ["63101", "en", [/573-751-5331|800-361-4827/], /THE STATE OF MISSOURI MAKES NO REPRESENTATIONS OR WARRANTY/], ["63401", "es", [/573-751-5331|800-361-4827/], /THE STATE OF MISSOURI EXPRESSLY DISCLAIMS ALL WARRANTIES/], ["64108", "en", [/573-751-5331|800-361-4827/], /Blue River/], ["63640", "en", [/573-751-5331|800-361-4827/], /Farmington Assisted Living Center/], ["63435", "en", [/573-751-5331|800-361-4827/], /Water advice for Canton/], ["65582", "es", [/573-751-5331|800-361-4827/], /Consejo sobre el agua para Vienna/], ["65650", "en", [/573-751-5331|800-361-4827/], /October 26, 2026/], ["64836", "es", [/573-751-5331|800-361-4827/], /15 de septiembre de 2026/], ["64477", "en", [/573-751-5331|800-361-4827/], /816-539-2148/], ["65076", "es", [/573-751-5331|800-361-4827/], /Cole County Public Water Supply District 5/], ["63601", "en", [/573-751-5331|800-361-4827/], /9\.18/], ["63020", "en", [/573-751-5331|800-361-4827/], /Leonards Mobile Home Park/],
    ["81090", "en", [/303-692-3556/], /What to do about nitrate \(NO3\) and radium \(Ra\) is in the box above/], ["80202", "en", [/303-692-3556/], /41 lakes and rivers/], ["80911", "en", [/303-692-3556/], /11\.85 parts per trillion/], ["81089", "en", [/303-692-3556/], /719-831-6673/], ["80229", "es", [/303-692-3556/], /Thornton/], ["80435", "en", [/303-692-3556/], /970-468-0328/], ["81047", "en", [/303-692-3556/], /Water advice for Holly/], ["81058", "es", [/303-692-3556/], /Consejo sobre el agua para Manzanola/], ["81401", "en", [/303-692-3556/], /Water advice for Fruitland Domestic Water Company/], ["81050", "en", [/303-692-3556/], /Water advice for nine small water systems in Otero County/], ["80521", "en", [/303-692-3556/], /EPA lists part of this county/],
    ["02840", "en", [/401-845-5600/], /27\.7 parts per billion.*4\.4/], ["02857", "en", [/401-222-6867/], /Water advice for JEMP 1 LLC.*What to do about lead \(Pb\) and PFAS is in the box above/], ["02822", "es", [/401-222-6867/], /Consejo sobre el agua para Exeter Job Corps Center/], ["02881", "en", [/401-222-6867/], /December 4, 2026/], ["02891", "es", [/401-222-6867/], /Grills Preserve Pond/], ["02878", "en", [/401-222-6867/], /Crandall Road/], ["02903", "en", [/401-222-6867/], /Woonasquatucket/],
    ["37336", "en", [/423-344-8440/], /Water advice for Savannah Valley Utility District.*What to do about PFAS is in the box above/], ["37336", "es", [/423-344-8440/], /Consejo sobre el agua para Savannah Valley Utility District/], ["38301", "en", [/731-422-7500/], /Water advice for Jackson Energy Authority/], ["38382", "es", [/731-855-2341/], /Consejo sobre el agua para la ciudad de Trenton/], ["37148", "en", [/615-325-6776/], /before treatment/], ["37830", "en", [/615-741-7247/], /East Fork Poplar Creek/], ["38109", "es", [/615-741-7247/], /McKellar/],
    ["53080", "en", [/262-284-3185/], /Water advice for the village of Saukville.*What to do about PFAS is in the box above/], ["53080", "es", [/262-284-3185/], /Consejo sobre el agua para el pueblo de Saukville/], ["53821", "en", [/608-326-8213/], /Water advice for the city of Prairie du Chien, or from Bridgeport/], ["53191", "en", [/262-245-2700/], /What to do about lead \(Pb\) is in the box above/], ["53555", "es", [/608-592-3246/], /Consejo sobre el agua para la ciudad de Lodi/], ["54603", "en", [/1-866-220-4841/], /French Island/],
    ["60403", "en", [/217-782-1020/], /Water advice for the city of Crest Hill.*What to do about PFAS is in the box above/], ["60505", "es", [/217-782-1020/], /Consejo sobre el agua para la ciudad de Aurora/], ["60911", "en", [/217-782-1020/], /Water advice for the village of Ashkum/], ["60112", "es", [/217-782-1020/], /Consejo sobre el agua para Cortland Corners/],
    ["59457", "en", [/406-444-4400/], /Water advice for King Ranch Colony.*What to do about nitrate/], ["59526", "en", [/406-353-8313/], /Water advice for Fort Belknap Agency/], ["59527", "es", [/406-353-8313/], /Consejo sobre el agua para Hays\/White Cow Canyon/], ["59923", "en", [/406-291-5335/], /old vermiculite from the mine can hold asbestos/i],
    ["07450", "en", [/201-670-5521/], /Water advice for Ridgewood Water.*What to do about PFAS/], ["07450", "es", [/201-670-5521/], /Consejo sobre el agua para Ridgewood Water/], ["07876", "en", [/973-448-2018/], /Water advice for Roxbury Township Water Department - Skyview/], ["08318", "es", [/609-292-5550/], /Consejo sobre el agua para Village I/], ["07044", "en", [/973-857-4805/], /44\.5 parts per trillion in treated water at the Fairview Avenue plant/],
    ["83703", "en", [/208-472-2949/], /Water advice for Garden City customers.*What to do about PFAS/], ["83703", "es", [/208-472-2949/], /Consejo para clientes del agua de Garden City/], ["83805", "en", [/208-373-0140/], /Water advice for Mission Creek Water Association/], ["83686", "es", [/208-373-0140/], /Consejo sobre el agua para Indian Village/], ["83860", "en", [/208-373-0140/], /Water advice for Cedar Springs Community Water/],
    ["06040", "en", [/860-647-3131/], /Water advice for the town of Manchester.*What to do about PFAS/], ["06040", "es", [/860-647-3131/], /Consejo sobre el agua para el pueblo de Manchester/], ["06259", "en", [/\(860\) 509-7333/], /Water advice for Seely-Brown Village/], ["06423", "es", [/860-509-7333/], /Consejo sobre el agua para Goodspeed Actor Housing/], ["06830", "en", [/860-509-7300/], /Ground Truth split that area along town lines/],
    ["27401", "en", [/919-707-9100/, /1-888-774-0071/], /Water advice for the City of Greensboro/], ["27401", "es", [/919-707-9100/, /1-888-774-0071/], /Consejo sobre el agua para la ciudad de Greensboro/], ["27560", "en", [/919-707-9100/], /do(es)?n't? eat any fish from Brier Creek|not to eat any fish from Brier Creek/], ["28401", "es", [/1-888-774-0071/], /corvinón rojo/], ["28719", "en", [/919-707-9100/], /Cherokee/], ["28748", "en", [/919-707-9100/], /one EPA file says this was resolved, the other says it's still open.*EPA's two public files disagree on this violation/], ["27545", "es", [/919-707-9100/], /Los dos archivos públicos de la EPA coinciden en esta infracción/],
    ["18049", "en", [/717-787-9633/, /1-800-541-2050/], /Water advice for Emmaus Borough/], ["18049", "es", [/717-787-9633/, /1-800-541-2050/], /Consejo sobre el agua para el municipio de Emmaus/], ["18603", "en", [/570-327-3636/, /888-357-2674/], /Water advice for Brookside Village Mobile Home Park/], ["15222", "en", [/412-350-4636/], /Pittsburgh Water/], ["19002", "en", [/717-787-9633|1-800-541-2050/], /Do you fish in Neshaminy Creek\?.*Do you fish in Wissahickon Creek\?/], ["19153", "es", [/717-787-9633|1-800-541-2050/], /¿Pesca en Darby Creek o Cobbs Creek\?.*anguila americana/], ["16505", "en", [/717-787-9633|1-800-541-2050/], /Do you fish in Lake Erie\?/], ["19606", "en", [/717-787-9633|1-800-541-2050/], /Do you fish in the Schuylkill River\?/], ["18603", "es", [/570-327-3636/, /888-357-2674/], /incendio de carbón bajo Centralia.*Pensilvania/],
    ["36040", "en", [/334-206-5373/, /334-548-7800/, /1-888-844-4785/], /The soil is the reason, not the family/], ["36040", "es", [/334-206-5373/, /334-548-7800/, /1-888-844-4785/], /La causa es el suelo, no la familia/], ["35207", "en", [/1-800-241-1754/, /205-930-1276/], /35th Avenue site/], ["36610", "en", [/251-457-5700/], /Is your water from Prichard/],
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
    // A system that a box or a note gives advice on is marked, never "nothing flagged", and says what the "no violations" line covers.
    const named = { 18603: "Brookside Village Mobile Home Park", 18049: "Emmaus Borough" }[z];
    if (named) {
      const li = [...d.querySelectorAll("#sec-water li")].find((x) => x.querySelector("h3")?.textContent.startsWith(named.split(" ")[0]))?.textContent ?? "";
      console.log(`${named} is marked:`, (lang === "es" ? /Vale la pena revisar esto/ : /Worth a closer look/).test(li), "| never as nothing flagged:", !!li && !/Nothing flagged|nada marcado/i.test(li), "| what no violations covers:", !/No health rule violations in EPA's file|no muestra ninguna infracción de normas de salud/.test(li) || (lang === "es" ? /atraso y puede no incluir/ : /months behind and can miss violations/).test(li));
      console.log("do-not-eat fish advice:", z !== "18603" || (lang === "es" ? /¿Pesca en Briar Creek\?/ : /Do you fish in Briar Creek\?/).test(t));
    }
    // Violations that EPA's two public files say something different about: each one that a listed system has is stated in its record.
    const two = { "28748": 2, "27545": 5 }[z];
    if (two) console.log("where EPA's two files differ, each one stated:", d.querySelectorAll("[data-differs]").length === two);
    // Fish nobody should eat: one line in the green box, or right under it where the box is full of things about drinking water, and always in the open.
    const fish = { "19002": "any fish from Neshaminy Creek or Wissahickon Creek", "19153": "ningún pescado de Cobbs Creek ni de la parte baja de Darby Creek", "16505": "from the open waters of Lake Erie", "18603": lang === "es" ? "ningún pescado de Briar Creek" : "any fish from Briar Creek", "19606": "American eel from the Schuylkill River", "27560": "any fish from Brier Creek", "28401": "corvinón rojo (red drum) del río Brunswick" }[z];
    if (fish) {
      const inBox = [...d.querySelectorAll("section.on-green li")].filter((x) => x.textContent.includes(fish)), under = d.getElementById("fish-line");
      const at = z === "19606" ? (inBox.length ? null : under) : (under ? null : inBox[0]);
      console.log("fish line in its place:", !!at && at.textContent.includes(fish) && inBox.length === (z === "19606" ? 0 : 1), "| in the open:", !!at && !at.closest("details"), "| with its date, and pointing to the section:", !!at?.querySelector('a[href="#sec-fish"]') && /2026/.test(at.textContent));
    }
    if (process.env.SHOW === z + lang) console.log(t);
  }
  // 8. Oregon and California. Each phone number and name comes from a note that content/states/XX/state.json ties to the ZIP code or its county,
  // so it's there whatever the state's numbers say that day.
  const WEST = [
    ["14303", "en", /844-612-8144/, /checking yards in Niagara and Erie counties/], ["14303", "es", /844-612-8144/, /revisando patios en los condados de Niagara y Erie/], ["10001", "en", /888-982-4748/, /Most of the water isn't filtered/], ["14779", "en", /716-945-1790/, /Do you live on Seneca Nation land\?/],
    ["97838", "en", /541-952-9254/, /Lower Umatilla Basin/], ["97838", "es", /541-952-9254/, /cuenca Lower Umatilla/], ["97761", "en", /503-986-6470/, /Do you live on the Warm Springs Reservation\?/],
    ["90023", "en", /844-225-3887/, /The Exide battery plant in Vernon/], ["90023", "es", /844-225-3887/, /La planta de baterías Exide, en Vernon/], ["93640", "en", /559-802-1285/, /free nitrate \(NO3\) test for a home well/], ["93640", "es", /559-802-1285/, /análisis gratis de nitrato/],
  ];
  // Nevada: from the notes for Yerington, White Pine County, Fallon and Las Vegas.
  WEST.push(
    ["89447", "en", /775-687-4670/, /close to the old Anaconda copper \(Cu\) mine/], ["89447", "es", /775-687-4670/, /la vieja mina de cobre \(Cu\) Anaconda/],
    ["89301", "en", /702-992-6887/, /Open-air nuclear tests dropped radioactive dust/], ["89406", "es", /775-687-9521/, /del río Carson entre Dayton y la presa Lahontan/],
    ["89101", "en", /702-385-3878/, /main air problem in the Las Vegas area/],
  );
  for (const [z, lang, phone, expect] of WEST) {
    ({ w, d, errs } = await open());
    if (lang === "es") { [...d.querySelectorAll("button")].find((b) => /Espa/.test(b.textContent)).click(); await wait(500); }
    const box = d.getElementById("zip");
    Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(box, z);
    box.dispatchEvent(new w.Event("input", { bubbles: true }));
    await wait(100);
    d.querySelector("form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true })); await wait(2500);
    t = text(d).replace(/\(globalThis\[[\s\S]*$/, "");
    console.log(`typed ${z} (${lang}) -> phone in its note:`, phone.test(t), "| the note:", expect.test(t), "| no other state's office:", !/TCEQ|NMED|LDEQ|AgriLife|ODEQ/.test(t), "| no raw words:", !/\{\w+\}|\b[a-z]+_[a-z_]+\b/.test(t));
    console.log("errors:", errs.slice(0, 5).join("\n") || "none");
    if (process.env.SHOW === z + lang) console.log(t);
  }
  // 8. "Fish you catch": what the state says nobody should eat, a list we read with nothing here, and a list we haven't read. One section, after the ones on drinking water, closed like the rest.
  const FISH = [
    ["50801", "read", /McKinley Lake, in Union County\?.*no more than 1 serving a week/, /McKinley Lake, en el condado de Union\?.*más de 1 porción a la semana/],
    ["52801", "read", /Mississippi River at Davenport\?/, /río Mississippi en Davenport\?/],
    ["58301", "found", /Devils Lake\?.*no one should eat walleye over 26 inches.*July 2003, and we found nothing newer/, /Devils Lake\?.*nadie coma walleye de más de 26 pulgadas.*julio de 2003, y no encontramos nada más nuevo/],
    ["58201", "found", /Red River\?.*Minnesota shares the Red River/, /Red River\?.*Minnesota comparte el río Red River/],
    ["58601", "found", /white bass over 21 inches/, /más de 21 pulgadas/],
    ["55128", "partly", /Raleigh Creek.*no one should eat any fish/, /Raleigh Creek.*nadie coma ningún pescado/],
    ["55350", "partly", /South Fork of the Crow River/, /brazo sur del río Crow/],
    ["55401", "limits", /LakeFinder.*that doesn't mean there is none/, /LakeFinder.*eso no quiere decir que no haya uno/],
    ["19709", "read", /Do you fish in the C&D Canal\?.*one meal a year/, /¿Pesca en el canal C&D\?.*una comida al año/],
    ["19958", "read", /should not eat striped bass, channel catfish/, /no deben comer striped bass, channel catfish/],
    ["19947", "read", /no more than one meal a week of the fish you catch/, /no más de una comida a la semana de lo que pesca/],
    ["03570", "partly", /Do you fish in the Androscoggin River.*no one should eat any freshwater fish/, /¿Pesca en el río Androscoggin.*nadie debe comer ningún pescado/],
    ["03055", "partly", /Do you fish in the Souhegan River in Milford/, /¿Pesca en el río Souhegan en Milford/],
    ["03801", "partly", /no one should eat the tomalley/, /nadie debe comer el tomalley/],
    ["03748", "limits", /Do you fish in Mascoma Lake.*haven't checked/, /¿Pesca en el lago Mascoma.*No hemos revisado/],
    ["03101", "limits", /state's 2021 sheet.*haven't checked/, /hoja del estado de 2021.*No hemos revisado/],
    ["84035", "read", /covers all fish and ducks/, /Stewart/],
    ["98326", "partly", /Do you fish in Lake Ozette.*nobody should eat/, /¿Pesca en el lago Ozette/],
    ["67901", "found", /Do you fish in the lakes at Arkalon Park.*nobody should eat any fish/, /¿Pesca en los lagos de Arkalon Park/],
    ["66603", "read", /We read Kansas's fish advice/, /Leímos los consejos de Kansas sobre el pescado/],
    ["20710", "found", /Do you fish in the Anacostia River\?.*everyone should avoid eating/, /¿Pesca en el río Anacostia/],
    ["21740", "read", /We read Maryland's fish advice/, /Leímos los consejos de Maryland sobre el pescado/],
    ["05260", "found", /Do you fish in the Hoosic River\?.*no one should eat any fish/, /¿Pesca en el río Hoosic/],
    ["05701", "read", /We read Vermont's fish advice/, /Leímos los consejos de Vermont sobre el pescado/],
    ["33136", "found", /Do you fish in Wagner Creek, in Miami\?.*checkered puffer/, /¿Pesca en el arroyo Wagner Creek, en Miami\?/],
    ["32968", "read", /We read Florida's fish advice/, /Leímos los consejos de Florida sobre el pescado/],
    ["75211", "found", /Do you fish in Mountain Creek Lake\?.*common carp, freshwater drum or smallmouth buffalo/, /¿Pesca en Mountain Creek Lake\?/],
    ["71765", "found", /Do you fish in the Felsenthal Wildlife Refuge\?.*pickerel/, /¿Pesca en el refugio de vida silvestre Felsenthal\?/],
    ["70802", "found", /Do you fish in Capitol Lake in Baton Rouge\?/, /¿Pesca en Capitol Lake, en Baton Rouge\?/],
    ["74728", "found", /Do you fish in Broken Bow Lake\?/, /¿Pesca en Broken Bow Lake\?/],
    ["86301", "found", /Watson Lake, [\d.]+ miles away: don't eat largemouth bass/, /Watson Lake, a [\d.]+ millas: no coma lobina negra/],
    ["78701", "read", /We read Texas's fish advice on December 29, 2026\. We found no water.*doesn't mean every fish here is safe/, /Leímos los consejos de Texas sobre el pescado el 29 de diciembre de 2026.*no quiere decir que todo el pescado de aquí sea seguro/],
    ["87102", "unread", /We haven't checked New Mexico's fish advice/, /No hemos revisado los consejos de Nuevo México sobre el pescado/],
    ["99501", "unread", /We haven't checked Alaska's fish advice/, /No hemos revisado los consejos de Alaska sobre el pescado/],
    ["25301", "unread", /We haven't checked West Virginia's fish advice/, /No hemos revisado los consejos de Virginia Occidental sobre el pescado/],
    // partly: advice from a list we haven't read all of. limits: only advice to eat less, or for some people.
    ["36203", "partly", /Do you fish in Choccolocco Creek\?.*haven't checked the rest of Alabama's/, /¿Pesca en Choccolocco Creek\?.*No hemos revisado el resto de los consejos de Alabama/],
    ["43302", "found", /Little Scioto River near Marion.*no one should eat any fish/, /río Little Scioto cerca de Marion.*nadie coma ningún pescado/], ["44114", "read", /we read the state's whole 2026 booklet.*If your water isn't named here/, /leímos todo el folleto de 2026.*Si su agua no se nombra aquí/],
    ["60633", "found", /Calumet River.*no one should eat common carp 12 inches or longer/, /río Calumet.*nadie coma carpa común/], ["62701", "read", /we read the state's whole April 2026 list.*If your water isn't named here/, /leímos toda la lista de abril de 2026.*Si su agua no se nombra aquí/],
    ["59846", "found", /Clark Fork River between the Bitterroot and Flathead.*no one should eat any fish/, /río Clark Fork, entre los ríos Bitterroot y Flathead.*nadie coma ningún pescado/], ["59301", "read", /We read Montana's fish advice on December 29, 2026.*A lake or river that isn't named here/, /Leímos los consejos de Montana sobre el pescado.*Un lago o río que no se nombra aquí/],
    ["07105", "found", /lower Passaic River\?.*no one should eat any fish or shellfish/, /parte baja del río Passaic\?.*nadie coma ningún pescado ni marisco/], ["08872", "found", /Do you fish in Raritan Bay.*no one should eat gizzard shad/, /¿Pesca en Raritan Bay.*nadie coma gizzard shad/], ["08825", "read", /We read New Jersey's fish advice on December 29, 2026.*your water isn't named here/, /Leímos los consejos de Nueva Jersey sobre el pescado.*no aparece aquí/],
    ["83837", "read", /We read Idaho's fish advice on December 29, 2026\. We found no water.*doesn't mean every fish here is safe.*none that tells everyone to eat no fish/, /Leímos los consejos de Idaho sobre el pescado.*ninguna que diga a todos que no coman/],
    ["06042", "found", /Do you fish in Union Pond in Manchester\?.*no one should eat any fish from it/, /¿Pesca en Union Pond, en Manchester\?.*nadie coma ningún pescado de ahí/], ["06488", "found", /Do you fish in Lake Lillinonah, Lake Zoar or Lake Housatonic\?/, /¿Pesca en los lagos Lillinonah, Zoar o Housatonic\?/], ["06103", "read", /We read Connecticut's fish advice on December 29, 2026.*your water isn't named here/, /Leímos los consejos de Connecticut sobre el pescado.*no aparece aquí/],
    ["27560", "partly", /Do you fish near the Raleigh-Durham airport\?/, /¿Pesca cerca del aeropuerto Raleigh-Durham\?/],
    ["28301", "limits", /Do you fish in the Cape Fear River below Fayetteville\?.*haven't checked the rest/, /¿Pesca en el río Cape Fear más abajo de Fayetteville\?.*No hemos revisado el resto/],
    ["12414", "partly", /Fish from the Hudson River hold PCBs/, /Los peces del río Hudson tienen PCB/],
    ["18603", "found", /Do you fish in Briar Creek\?/, /¿Pesca en Briar Creek\?/],
    ["17101", "read", /We read Pennsylvania's fish advice on December 29, 2026/, /Leímos los consejos de Pensilvania sobre el pescado/],
    ["89406", "found", /Don't eat any fish from the Carson River/, /No coma ningún pescado del río Carson/],
    ["89101", "read", /We read Nevada's fish advice/, /Leímos los consejos de Nevada sobre el pescado/],
    ["82001", "unread", /We haven't checked Wyoming's fish advice/, /No hemos revisado los consejos de Wyoming sobre el pescado/],
    ["57401", "limits", /South Dakota/, /Dakota del Sur/],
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
    const advice = kind === "found" || kind === "partly";
    const mark = (lang === "es" ? /Vale la pena revisar esto/ : /Worth a closer look/).test(sec?.querySelector("summary")?.textContent ?? "");
    // Source credits aren't counted: each of Arizona's lists has its own, and it must stay.
    const links = [...(sec?.querySelectorAll(":scope a.font-semibold[href^='https://']") ?? [])].filter((x) => !x.closest("details:not([data-section])")).map((x) => x.href);
    const none = lang === "es" ? /No encontramos ningún lago/ : /We found no water/, unread = lang === "es" ? /No hemos revisado/ : /We haven't checked/;
    console.log(`fish in ${z} (${lang}, ${kind}) -> its words:`, (lang === "es" ? es : en).test(own), "| right after the well section:", ids.indexOf("sec-fish") > 0 && ids[ids.indexOf("sec-fish") - 1] === "sec-well", "| every section closed:", main.length > 5 && main.every((x) => !x.open),
      "| same header as the next section:", !!sec && !!nb && sec.querySelector("h2")?.className === nb.querySelector("h2")?.className, "| marked only with advice:", mark === advice, "| one line at the top only with advice:", top.length === (advice ? 1 : 0),
      "| none said only when read:", none.test(own) === (kind === "read"), "| not checked said only then:", unread.test(own) === ["unread", "partly", "limits"].includes(kind), "| link to the state's list:", !!sec?.querySelector('a[href^="https://"]'), "| the link to that list once:", links.length > 0 && links.filter((x) => x === links[links.length - 1]).length === 1, "| nothing twice:", twice.length === 0, twice[0] ?? "", "| no raw words:", !/\{\w+\}/.test(own));
    console.log("errors:", errs.slice(0, 5).join("\n") || "none");
    if (process.env.SHOW === z + lang) console.log(own);
  }
  // 9. A violation that EPA's two public files give another status: its system's record says what each file says.
  for (const [z, lang] of [["85325", "en"], ["85346", "es"], ["86322", "en"], ["87508", "en"], ["87508", "es"], ["10512", "en"], ["10512", "es"]]) {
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
