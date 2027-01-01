// Turns each state's own files into what the app reads, so adding a state needs no code:
//   content/states/XX/state.json    on or off, the map, its water lookup and links, notes (see content/states/README.md)
//   content/states/XX/words.json    wording only this state has, English and Spanish
//   content/states/XX/studies.json  its studies (Texas, Louisiana and New Mexico are in content/studies.json)
//   content/cards-XX/               its science cards
//   public/data/XX/                 its data
// Writes src/lib/states.gen.json (built into the app), public/data/local/XX.json (fetched with that state's data)
// and public/data/us-states.json (state outlines, to tell which state a phone is in). None of them is in git.
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { feature } from "topojson-client";
const root = new URL("../", import.meta.url);
const at = (p) => new URL(p, root);
const read = (p) => JSON.parse(readFileSync(at(p), "utf8"));
const maybe = (p, or) => (existsSync(at(p)) ? read(p) : or);

const us = read("content/us.json");
const dirs = readdirSync(at("content/states/")).filter((d) => /^[A-Z]{2}$/.test(d)).sort();
for (const d of dirs) if (!us[d]) throw new Error(`content/states/${d}: no such state in content/us.json`);
const info = Object.fromEntries(dirs.map((d) => [d, read(`content/states/${d}/state.json`)]));
// NEXT_PUBLIC_STATES=TX,LA builds only those. Without it, every state that is turned on.
const asked = process.env.NEXT_PUBLIC_STATES?.toUpperCase().split(",").map((x) => x.trim()).filter(Boolean);
for (const a of asked ?? []) if (!info[a]) throw new Error(`NEXT_PUBLIC_STATES asks for ${a}, which has no content/states/${a}/state.json`);
const offered = (asked ?? dirs.filter((d) => info[d].on)).sort((a, b) => us[a].en.replace(/^the /, "").localeCompare(us[b].en.replace(/^the /, "")));
if (!offered.length) throw new Error("no state is turned on");

// Which state a ZIP code is in. One file for the whole country when there is one, else each state's own ranges.
const all = maybe("content/zip-state.json", null);
const zip3 = {};
if (all) Object.assign(zip3, all.zip3);
for (const d of dirs) for (const [a, b] of info[d].zip3 ?? []) for (let p = a; p <= b; p++) zip3[String(p).padStart(3, "0")] ??= d;
// Single ZIP codes that sit in a state its first three digits don't say.
const except = { ...all?.except };
for (const d of dirs) for (const z of info[d].zips ?? []) except[z] = d;

// State outlines from the Census Bureau (us-atlas): they center each map, and tell which state a phone is in.
const topo = read("node_modules/us-atlas/states-10m.json");
delete topo.objects.nation;
const outlines = new Map(feature(topo, topo.objects.states).features.map((f) => [String(f.id), f]));
/** Where to center a state's map, when its file doesn't say. */
function mapFor(d) {
  const points = JSON.stringify(outlines.get(us[d].fips).geometry.coordinates).match(/-?[\d.]+,-?[\d.]+/g).map((x) => x.split(",").map(Number));
  // Alaska's islands cross the 180th meridian, so count the far side as further west.
  const lon = points.map((p) => (p[0] > 0 && d === "AK" ? p[0] - 360 : p[0]));
  const lat = points.map((p) => p[1]);
  const [w, e, s, n] = [Math.min(...lon), Math.max(...lon), Math.min(...lat), Math.max(...lat)];
  const r = (x) => Math.round(x * 100) / 100;
  return { rotate: r(-(w + e) / 2), parallels: [r(s + (n - s) / 6), r(n - (n - s) / 6)] };
}

/** The words around a state's lookup, where it isn't a list of test results or takes a few steps to use: a report of the state next door says them too. */
function lookupWords(d) {
  const w = maybe(`content/states/${d}/words.json`, {});
  const of = (l) => ({ before: w[l]?.water_tests_before, link: w[l]?.water_tests_link, after: w[l]?.water_tests_after });
  const both = { en: of("en"), es: of("es") };
  const all = [both.en, both.es].flatMap(Object.values);
  if (!both.en.before && !both.es.before) return null;
  if (!all.every(Boolean)) throw new Error(`content/states/${d}/words.json: water_tests_before needs water_tests_link and water_tests_after beside it, in both languages`);
  return both;
}

const states = Object.fromEntries(
  offered.map((d) => {
    const s = { ...info[d], map: info[d].map ?? mapFor(d) };
    if (!(Number.isFinite(s.map?.rotate) && s.map.parallels?.length === 2)) throw new Error(`content/states/${d}/state.json: map needs rotate and two parallels`);
    if (s.water_lookup && !/^https?:\/\//.test(s.water_lookup)) throw new Error(`content/states/${d}/state.json: water_lookup isn't a web address`);
    const o = s.water_office;
    if (!o) console.log(`content/states/${d}/state.json: no water_office, so a water system with no phone number has no state office to call in its place`);
    else if (!/^\d{10}$/.test(o.phone ?? "") || (o.free && !/^\d{10}$/.test(o.free)) || !o.en || !o.es) throw new Error(`content/states/${d}/state.json: water_office needs phone (ten digits), en and es`);
    return [d, { rotate: s.map.rotate, parallels: s.map.parallels, waterLookup: s.water_lookup ?? null, waterOffice: o ?? null, ...(lookupWords(d) ? { waterLookupWords: lookupWords(d) } : {}) }];
  }),
);
// States whose violations EPA's file mostly lacks: none of their systems may read as clean, in a report of the state next door either.
const gaps = offered.filter((d) => info[d].records_gap);
for (const d of gaps) {
  const g = info[d].records_gap, w = `content/states/${d}/state.json: records_gap`;
  for (const x of [g, g.heading, ...(g.links ?? [])]) if (!x?.en || !x?.es) throw new Error(`${w} needs a heading, its text and its links in both languages`);
  if (!g.links?.length || g.links.some((x) => !/^https:\/\//.test(x.url ?? ""))) throw new Error(`${w} needs a link to the state's own list`);
}
// Who to call about one water system, where EPA's file has no number for it.
for (const d of offered) for (const c of info[d].contacts ?? []) {
  const w = `content/states/${d}/state.json: contacts`;
  if (!c.system || !c.call?.length || c.call.some((x) => !/^(311|\d{10})$/.test(x.tel) || !x.en || !x.es)) throw new Error(`${w} needs a system, and a number (311 or ten digits) with its words in both languages`);
  if (!/^https:\/\//.test(c.url ?? "") || !c.link?.en || !c.link?.es) throw new Error(`${w} needs a link with its words in both languages`);
}
/** Test results newer than EPA's file, by state: content/states/XX/tests.json. */
const TESTED = new Set(["lead", "uranium", "radium", "alpha", "arsenic", "nitrate", "tthm", "haa5", "barium", "lindane", "pfas", "pfas6", "pfoa", "pfos", "pfhxs", "pfna"]);
const newer = Object.fromEntries(offered.map((d) => [d, maybe(`content/states/${d}/tests.json`, { systems: {} })]));
for (const d of offered) for (const [p, x] of Object.entries(newer[d].systems)) {
  const w = `content/states/${d}/tests.json: ${p}`;
  if (!/^[A-Z0-9]{9}$/.test(p) || !/^https:\/\//.test(x.url ?? "") || !x.rows?.length) throw new Error(`${w} needs a link and its results`);
  for (const r of x.rows) {
    if (!TESTED.has(r.what) || ![r.when].flat().every((t) => /^\d{4}(-\d\d){0,2}$/.test(t))) throw new Error(`${w}: a result needs what was tested for, and when`);
    const words = !!(r.en && r.es), number = [r.v].flat().every((v) => typeof v === "number" && v >= 0);
    if (words === number) throw new Error(`${w}: a result is a number, or words in both languages`);
  }
  for (const y of [newer[d].pfas_limit, x.by, ...x.rows.flatMap((r) => [r.at, r.more])]) if (y && !(y.en && y.es)) throw new Error(`${w} needs its words in both languages`);
}
writeFileSync(at("src/lib/states.gen.json"), JSON.stringify({ offered, states, names: us, zip3, except, ...(gaps.length ? { gaps } : {}) }));

// Each state's own wording, links, notes, studies and list of extra layers, in one small file.
const WORDS = /^\s*(\w+): "(.*)",$/gm;
const lines = [...readFileSync(at("src/lib/i18n.ts"), "utf8").matchAll(WORDS)];
const known = new Set(lines.map((m) => m[1]));
/** The blanks each line has, like {county}. */
const fills = new Map();
for (const m of lines) fills.set(m[1], new Set([...(fills.get(m[1]) ?? []), ...[...m[2].matchAll(/\{(\w+)\}/g)].map((x) => x[1])]));
// The app fills in the system's number here too, though the shared line doesn't use it.
fills.get("water_community_town").add("id");
// A sentence on what else to ask the lab for (act_well_also), or nothing.
fills.get("act_well_test").add("also");
/** Words a state can add that no other state has. */
const ONLY = new Set(["air_radiation", "well_hauled", "pfas_state", "pfas_state_link", "who_ldh", "water_grade", "water_grade_score", "water_grade_note"]);
const LAYERS = { fires: "fires.json", oilgas: "oil-gas.json", lands: "lands.json", grades: "water-grades.json", sites: "local-sites.json", facts: "local-facts.json", oilgas_points: "oil-gas-points.json", land_shapes: "lands-shapes.json", neighbors: "neighbors.json" };
const SECTIONS = ["water", "well", "nearby", "home", "safe", "climate", "air", "moving", "fish"];
const both = (o, where) => {
  for (const l of ["en", "es"]) if (!o?.[l]) throw new Error(`${where}: needs both en and es`);
};
// Data centers tied to Anthropic, for the open part of reports near them (content/DATA-CENTER-RULES.md). A state also gets those close to its line.
const dcs = read("content/anthropic-data-centers.json");
// Every other company's, by the same rules.
const otherDcs = read("content/data-centers.json");
const namedDcs = (d, list) => {
  const rows = maybe(`public/data/${d}/zcta.json`, {}).rows ?? [];
  const close = ([, , lat, lon]) => rows.some((z) => Math.abs(z.lat - lat) < 0.5 && Math.abs(z.lon - lon) < 0.6);
  return Object.entries(list.states).flatMap(([st, sites]) => sites.filter((s) => s.near && (st === d || s.near.towns.some(close))))
    .map(({ kind, status, place, by, now, sources, mapped, near }) => ({ kind, status, place, by, now, sources, mapped, near }));
};
rmSync(at("public/data/local/"), { recursive: true, force: true });
mkdirSync(at("public/data/local/"), { recursive: true });
/** Is this spot inside the shape? On a flat map, which is fine for a ZIP code area. */
const holds = (rings, x, y) => {
  let inside = false;
  for (const r of rings) for (let i = 1; i < r.length; i++) {
    const [a, b] = r[i - 1], [c, e] = r[i];
    if (b > y !== e > y && x < ((c - a) * (y - b)) / (e - b) + a) inside = !inside;
  }
  return inside;
};
/** Miles between two spots, as in src/lib/lookup.ts. */
const milesApart = (a, b, c, d) => {
  const r = Math.PI / 180;
  const h = Math.sin(((c - a) * r) / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin(((d - b) * r) / 2) ** 2;
  return 3958.8 * 2 * Math.asin(Math.sqrt(h));
};
/** Miles from a spot to the nearest edge of a shape, on a flat map. */
const milesToEdge = (rings, x, y) => {
  const kx = 69.172 * Math.cos((y * Math.PI) / 180), ky = 69;
  let best = Infinity;
  for (const r of rings) for (let i = 1; i < r.length; i++) {
    const ax = (r[i - 1][0] - x) * kx, ay = (r[i - 1][1] - y) * ky, dx = (r[i][0] - x) * kx - ax, dy = (r[i][1] - y) * ky - ay;
    const len = dx * dx + dy * dy, u = len ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / len)) : 0;
    best = Math.min(best, Math.hypot(ax + u * dx, ay + u * dy));
  }
  return best;
};
const EDGE = 3, FARTHEST = 15; // miles from a ZIP code area's edge
/**
 * Factories, cleanup sites and old uranium mines that a ZIP code's report has to list beside those within 3 miles of its middle.
 * in: they stand inside the area but far from its middle, so a big ZIP code would read "0" with a site inside it (only from 2 miles on).
 * near: they stand on land that is in no ZIP code area, like Borger's refinery in Texas, so no ZIP code would show them. They go to every
 * area whose edge is within 3 miles, or else to the nearest one within 15. Both are { zcta: [ids] }.
 */
function farInZip(d) {
  const sites = maybe(`public/data/${d}/facilities.json`, null);
  const shapes = maybe(`public/data/${d}/zcta-shapes.json`, null);
  const zips = maybe(`public/data/${d}/zcta.json`, null)?.rows;
  if (!sites || !shapes || !zips) return { in: {}, near: {} };
  const middle = new Map(zips.map((z) => [String(z.zcta), z]));
  const fc = shapes.type === "Topology" ? Object.values(shapes.objects).flatMap((o) => feature(shapes, o).features ?? []) : (shapes.features ?? []);
  const areas = fc.filter((f) => f.geometry && middle.has(String(f.properties?.zcta))).map((f) => {
    const rings = f.geometry.type === "MultiPolygon" ? f.geometry.coordinates.flat() : f.geometry.coordinates;
    const xs = rings.flatMap((r) => r.map((p) => p[0])), ys = rings.flatMap((r) => r.map((p) => p[1]));
    const [w, e, s, n] = [xs, ys].flatMap((v) => [v.reduce((a, b) => Math.min(a, b)), v.reduce((a, b) => Math.max(a, b))]);
    return { zip: String(f.properties.zcta), rings, w, e, s, n };
  });
  const out = {}, near = {};
  for (const x of [...(sites.tri ?? []), ...(sites.superfund ?? []), ...(sites.uranium_mines ?? [])]) {
    if (!x.id || !Number.isFinite(x.lat) || !Number.isFinite(x.lon)) continue;
    const area = areas.find((a) => x.lon >= a.w && x.lon <= a.e && x.lat >= a.s && x.lat <= a.n && holds(a.rings, x.lon, x.lat));
    if (area && milesApart(middle.get(area.zip).lat, middle.get(area.zip).lon, x.lat, x.lon) > 2) (out[area.zip] ??= []).push(x.id);
    if (area) continue;
    const edges = areas.map((a) => ({ zip: a.zip, miles: milesToEdge(a.rings, x.lon, x.lat) })).sort((a, b) => a.miles - b.miles);
    for (const e of edges.filter((q, i) => q.miles <= EDGE || (i === 0 && q.miles <= FARTHEST))) (near[e.zip] ??= []).push(x.id);
  }
  return { in: out, near };
}
/** ZIP codes with no area of their own, or one far from their town (content/box-zips.json). Only those whose numbers open this
 * state, and only toward areas its data has, so a ZIP code that moved to another state's files can't leave a dead end. */
const boxes = maybe("content/box-zips.json", { states: {} }).states;
function boxZips(d) {
  const has = new Set((maybe(`public/data/${d}/zcta.json`, null)?.rows ?? []).map((r) => String(r.zcta)));
  const out = {};
  for (const [z, x] of Object.entries(boxes[d] ?? {})) {
    if ((except[z] ?? zip3[z.slice(0, 3)]) !== d || !x.town) continue;
    if (x.to && has.has(x.to) && x.to !== z) out[z] = { town: x.town, to: x.to };
    else if (!has.has(z) || x.far) out[z] = { town: x.town, zips: (x.zips ?? (x.to ? [x.to] : [])).filter((q) => has.has(q)), ...(has.has(z) ? { far: true } : {}) };
  }
  return out;
}
const shared = maybe("content/studies.json", { rows: [] }).rows;
const baseCards = new Set(readdirSync(at("public/data/cards/")).filter((f) => f.endsWith(".json")).map((f) => f.slice(0, -5)));
for (const d of offered) {
  const s = info[d];
  const words = maybe(`content/states/${d}/words.json`, { en: {}, es: {} });
  const where = `content/states/${d}`;
  for (const k of new Set([...Object.keys(words.en), ...Object.keys(words.es)])) {
    if (!words.en[k] || !words.es[k]) throw new Error(`${where}/words.json: ${k} needs both languages`);
    for (const l of ["en", "es"]) for (const [, x] of words[l][k].matchAll(/\{(\w+)\}/g)) if (x !== "state" && known.has(k) && !fills.get(k).has(x)) throw new Error(`${where}/words.json: ${k} (${l}) has {${x}}, which the app doesn't fill in there`);
    if (!known.has(k) && !ONLY.has(k)) throw new Error(`${where}/words.json: the app has no line called ${k}`);
  }
  for (const [k, u] of Object.entries(s.links ?? {})) if (!/^https:\/\//.test(u)) throw new Error(`${where}/state.json: link ${k} must start with https://`);
  for (const [i, n] of (s.notes ?? []).entries()) {
    both(n, `${where}/state.json note ${i + 1}`);
    if (!SECTIONS.includes(n.section)) throw new Error(`${where}/state.json note ${i + 1}: section must be one of ${SECTIONS.join(", ")}`);
    if (n.url && !/^https:\/\//.test(n.url)) throw new Error(`${where}/state.json note ${i + 1}: link must start with https://`);
    if (n.fish && n.section !== "fish") throw new Error(`${where}/state.json note ${i + 1}: a note with do-not-eat fish advice stands in section fish`);
    if (n.fish) {
      if (!n.url || !/^\d{4}-\d\d(-\d\d)?$/.test(n.fish.as_of ?? "") || !n.fish.none?.length) throw new Error(`${where}/state.json note ${i + 1}: its fish advice needs the day we last saw it (or, for old advice, the month it was written), the note's link and at least one water`);
      for (const x of n.fish.none) {
        both(x.what ?? {}, `${where}/state.json note ${i + 1} fish, which`);
        both(x.from ?? {}, `${where}/state.json note ${i + 1} fish, where`);
        if (x.short) both(x.short, `${where}/state.json note ${i + 1} fish, in short`);
        if (x.zips && !(x.zips.length && (n.counties || x.zips.every((z) => n.zips?.includes(z))))) throw new Error(`${where}/state.json note ${i + 1}: its fish advice names a ZIP code the note isn't shown for`);
      }
    }
    if (n.heading) both(n.heading, `${where}/state.json note ${i + 1} heading`);
    if (n.heading && n.section !== "water") throw new Error(`${where}/state.json note ${i + 1}: only a water note has a heading`);
    if (n.systems && !(n.systems.length && n.systems.every((p) => /^[A-Z0-9]{9}$/.test(p)))) throw new Error(`${where}/state.json note ${i + 1}: systems is a list of water system numbers`);
    // The systems a box names are marked in the list, so the box must say which they are.
    if (n.heading && !(n.about ?? n.action?.systems)?.length) throw new Error(`${where}/state.json note ${i + 1}: a note with a heading says which water systems it names (about, or its action's systems)`);
    if (n.about && !(n.heading && n.about.every((p) => /^[A-Z0-9]{9}$/.test(p)))) throw new Error(`${where}/state.json note ${i + 1}: about is a list of water system numbers, for a note with a heading`);
    if (n.advice !== undefined && !(n.advice === true && n.systems)) throw new Error(`${where}/state.json note ${i + 1}: advice is true, for a note inside a water system's record`);
    if (n.first !== undefined && !(n.first === true && n.systems)) throw new Error(`${where}/state.json note ${i + 1}: first is true, for a note inside a water system's record`);
    if (n.newer_under && !(n.systems?.length === 1 && n.newer_under.length && n.newer_under.every((w) => ["nitrate", "arsenic", "uranium", "radium", "alpha"].includes(w) && n.en.toLowerCase().includes(w)))) throw new Error(`${where}/state.json note ${i + 1}: newer_under is what a newer test of one system is under the limit for, and the note says so`);
    if (n.basis) both(n.basis, `${where}/state.json note ${i + 1} basis`);
    if (n.systems && (n.section !== "water" || n.counties || n.zips || n.not_counties || n.heading)) throw new Error(`${where}/state.json note ${i + 1}: a note inside a water system's record is in section water and has no places or heading of its own`);
    if (n.action) {
      both(n.action, `${where}/state.json note ${i + 1} action`);
      if (typeof n.action.priority !== "number") throw new Error(`${where}/state.json note ${i + 1}: its action needs a priority`);
      if (n.action.systems && !(n.action.systems.length && n.action.systems.every((p) => /^[A-Z0-9]{9}$/.test(p)))) throw new Error(`${where}/state.json note ${i + 1}: its action's systems is a list of water system numbers`);
    }
  }
  // Every report says if the state's fish list was read, so silence is never taken for "no warning".
  if (!/^https:\/\//.test(s.fish_list?.url ?? "") || (s.fish_list.read !== undefined && !/^\d{4}-\d\d-\d\d$/.test(s.fish_list.read)) || (s.fish_list.miles !== undefined && !(s.fish_list.miles > 0))) throw new Error(`${where}/state.json: fish_list needs the url of the state's fish advice, and read (the day) only when all of it was read`);
  if (s.county_miles !== undefined && !(s.county_miles > 0)) throw new Error(`${where}/state.json: county_miles is a number of miles`);
  if (s.own_place_only !== undefined && !(s.own_place_only.length && s.own_place_only.every((p) => /^[A-Z0-9]{9}$/.test(p)))) throw new Error(`${where}/state.json: own_place_only is a list of water system numbers`);
  for (const w of s.well_ask ?? []) if (!w.counties?.length || !w.for?.length || w.for.some((x) => !known.has(`ask_${x}`))) throw new Error(`${where}/state.json: well_ask needs counties and what to ask for`);
  if (s.well_ask && !["en", "es"].every((l) => words[l].act_well_test?.includes("{also}"))) throw new Error(`${where}: well_ask shows only where words.json's act_well_test has {also}`);
  const studies = [...shared.filter((r) => r.state === d), ...maybe(`content/states/${d}/studies.json`, { rows: [] }).rows.map((r) => ({ ...r, state: d }))];
  const cardDir = `content/cards-${d}/`;
  const own = existsSync(at(cardDir)) ? readdirSync(at(cardDir)).filter((f) => f.endsWith(".json")).map((f) => f.slice(0, -5)) : [];
  // Cards the app has no fixed place for go at the end of the section their category belongs to.
  const placed = new Set(["radon", "uranium", "disinfection-byproducts"]);
  // Every state has a card for these since 2026-12-30. A state that wrote its own still shows it at the end of its section, linked to or not.
  const wrote = new Set(["radium", "pfas"]);
  const extra = own.filter((id) => (!baseCards.has(id) || wrote.has(id)) && !placed.has(id)).map((id) => ({ id, category: read(`${cardDir}${id}.json`).category }));
  const layers = Object.keys(LAYERS).filter((k) => existsSync(at(`public/data/${d}/${LAYERS[k]}`)));
  const far = farInZip(d);
  const near = namedDcs(d, dcs), others = namedDcs(d, otherDcs);
  // A system from the state next door brings that state's own notes on it, so its advice doesn't stop at the line.
  const beside = new Map((maybe(`public/data/${d}/neighbors.json`, {}).systems ?? []).map((w) => [w.pwsid, w.state]));
  const nextDoor = offered.filter((o) => o !== d).flatMap((o) => (info[o].notes ?? [])
    .filter((n) => (n.systems ?? (n.heading ? (n.about ?? n.action?.systems) : []) ?? []).some((p) => beside.get(p) === o))
    .map(({ zips, counties, not_counties, ...n }) => ({ ...n, next_door: o })));
  // Newer test results than EPA's file has, for this state's systems and for those of the state next door that it lists.
  const tests = Object.fromEntries(offered.flatMap((o) => Object.entries(newer[o].systems).filter(([p]) => o === d || beside.get(p) === o)
    .map(([p, x]) => [p, { ...x, ...(newer[o].pfas_limit && x.rows.some((r) => r.what.startsWith("pf")) ? { pfas_limit: newer[o].pfas_limit } : {}) }])));
  writeFileSync(
    at(`public/data/local/${d}.json`),
    JSON.stringify({ state: d, words, links: s.links ?? {}, notes: [...(s.notes ?? []), ...nextDoor], fish_list: s.fish_list, ...(s.records_gap ? { records_gap: s.records_gap } : {}), ...(s.contacts ? { contacts: s.contacts } : {}), ...(Object.keys(tests).length ? { tests } : {}), ...(s.well_ask ? { well_ask: s.well_ask } : {}), ...(s.county_miles ? { county_miles: s.county_miles } : {}), ...(s.own_place_only ? { own_place_only: s.own_place_only } : {}), ...(near.length ? { named_dc: { checked: dcs.checked, sites: near } } : {}), ...(others.length ? { other_dc: { checked: otherDcs.checked, sites: others } } : {}), community_intro: s.community_intro !== false, layers, cards: own, extra_cards: extra, studies, in_zip: far.in, near_zip: far.near, box_zips: boxZips(d) }),
  );
}
writeFileSync(at("public/data/us-states.json"), JSON.stringify(topo));
console.log(`states: ${offered.join(", ")}${dirs.length > offered.length ? ` (not on: ${dirs.filter((d) => !offered.includes(d)).join(", ")})` : ""}`);
