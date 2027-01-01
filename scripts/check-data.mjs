// Release check for public/data: every file must be real JSON, none may be the
// made-up sample data, and the main files must have the fields the site reads.
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
const { offered, names, zip3, except } = JSON.parse(readFileSync("src/lib/states.gen.json", "utf8"));
const problems = [];
/** Violations that EPA's two public files say something different about, for each state (written by pipeline/rule500.py). The report has to state each one. */
const differences = JSON.parse(readFileSync("pipeline/status-differences.json", "utf8"));
const limits = JSON.parse(readFileSync("content/violation-limits.json", "utf8")).limits;
/** What every state's report is made of. */
const CORE = ["zcta.json", "zcta-shapes.json", "counties.json", "towns.json", "water-systems.json", "zcta-water.json", "water-boundaries.json", "wells-grid.json", "facilities.json", "zcta-hazards.json", "water-limits.json", "pfas.json", "flood-claims.json"];
const notes = [];
// States that don't say yet what to drink where a system is over a limit (pipeline/limits.py). Each is named in every release check until it does.
const later = existsSync("content/limit-advice-later.json") ? JSON.parse(readFileSync("content/limit-advice-later.json", "utf8")).states : [];
const RULES = JSON.parse(readFileSync("content/water-names.json", "utf8")).rules.map((r) => ({ ...r, from: new RegExp(r.from) }));
const used = new Set();
const TERRITORIES = ["AS", "GU", "MP", "PR", "VI"];
/** Files a place can honestly have nothing in: a small territory with no tested wells or no flood claims, or any state whose
 * file says why in meta.none. The water-limits list can be empty in a wet year. */
const mayBeEmpty = (p, name, j) =>
  name === "water-limits.json" ||
  (["wells-grid.json", "flood-claims.json", "pfas.json", "lands.json", "oil-gas.json"].includes(name) &&
    (TERRITORIES.some((t) => p.split(/[\\/]/).includes(t)) || (typeof j?.meta?.none === "string" && j.meta.none.length > 0)));
function walk(d) {
  for (const f of readdirSync(d)) {
    const p = join(d, f);
    if (statSync(p).isDirectory()) walk(p);
    else if (/\.(json|geojson)$/.test(f)) check(p);
  }
}
function check(p) {
  let j;
  try {
    j = JSON.parse(readFileSync(p, "utf8"));
  } catch (e) {
    problems.push(`${p}: not valid JSON (${e.message})`);
    return;
  }
  if (j?.meta?.sample === true || /"sample"\s*:\s*true/.test(JSON.stringify(j?.meta ?? {}))) problems.push(`${p}: sample data`);
  const name = p.split(/[\\/]/).pop();
  const need = {
    "zcta.json": ["zcta", "lat", "lon"],
    "water-systems.json": ["pwsid", "name", "violations_5y"],
    "zcta-water.json": ["zcta", "systems"],
    "wells-grid.json": ["id", "lat", "lon"],
    "zcta-hazards.json": ["zcta"],
    "water-limits.json": ["pwsid", "reported"],
    "pfas.json": ["pwsid", "samples"],
    "flood-claims.json": ["zcta", "claims"],
    "towns.json": ["name", "lat", "lon"],
    "lands.json": ["zcta", "lands"],
    "oil-gas.json": ["zcta", "wells"],
  }[name];
  // The science card on PFAS has the same file name as the test results, and no rows.
  if (need && !p.startsWith("public/data/cards/")) {
    const rows = j?.rows;
    if (!Array.isArray(rows) || (rows.length === 0 && !mayBeEmpty(p, name, j))) problems.push(`${p}: no rows`);
    else {
      const bad = rows.filter((r) => need.some((k) => r?.[k] === undefined || r?.[k] === null)).length;
      if (bad) problems.push(`${p}: ${bad} rows missing one of ${need.join(", ")}`);
    }
  }
}
walk("public/data");

// Cross-file checks: names that must match between files, and text fields the
// site calls text methods on.
// Every state this build offers needs its data, and only those are looked at below.
for (const st of offered) {
  if (!existsSync(join("public/data", st, "zcta.json"))) problems.push(`public/data/${st}: no data for a state this build offers`);
  else {
    for (const f of CORE) if (!existsSync(join("public/data", st, f)) && !(f === "water-boundaries.json" && (TERRITORIES.includes(st) || existsSync(join("public/data", st, "water-boundaries.geojson"))))) problems.push(`public/data/${st}/${f}: missing`);
    checkState(st);
  }
  checkWords(st);
}
RULES.forEach((x, i) => {
  if (!used.has(i) && x.states.every((s) => offered.includes(s))) notes.push(`content/water-names.json: no system has a name for the line "${x.from.source}" (${x.states.join(", ")})`);
});
/** A state is ready when its cards give its own steps. A shared card that names Texas would send people to the wrong office. */
function checkWords(st) {
  if (st === "TX") return;
  const { cards } = JSON.parse(readFileSync(`public/data/cards/all.${st}.en.json`, "utf8"));
  const es = JSON.parse(readFileSync(`public/data/cards/all.${st}.es.json`, "utf8")).cards;
  const texan = cards.filter((c) => c.local_for === "TX").map((c) => c.id);
  if (texan.length) problems.push(`content/cards-${st}: no ${names[st].en} steps yet for ${texan.join(", ")}`);
  const english = es.filter((c) => c.english).map((c) => c.id);
  if (english.length) problems.push(`content/cards-${st}/es: no Spanish for ${english.join(", ")}`);
  const w = JSON.parse(readFileSync(`content/states/${st}/words.json`, "utf8")).en;
  const general = ["water_tests_link", "boil_notices_note", "act_well_test", "act_lead_paint", "act_tri", "moving_flood"].filter((k) => !w[k]);
  if (general.length) notes.push(`${st} uses the general wording for ${general.join(", ")}`);
}
function checkState(st) {
const must = JSON.parse(readFileSync(`content/states/${st}/state.json`, "utf8")).must_have ?? {};
const read = (f) => {
  try {
    return JSON.parse(readFileSync(join("public/data", st, f), "utf8"));
  } catch {
    return null;
  }
};
const zcta = read("zcta.json");
const zips = new Set((zcta?.rows ?? []).map((r) => String(r.zcta)));
// A ZIP code on the line can be in two states' files. Then it opens the one it's mapped to.
const inFile = (s, z) => existsSync(join("public/data", s, "zcta.json")) && JSON.parse(readFileSync(join("public/data", s, "zcta.json"), "utf8")).rows.some((r) => String(r.zcta) === z);
const elsewhere = [...zips].filter((z) => {
  const s = except[z] ?? zip3[z.slice(0, 3)];
  return s !== st && !(s && inFile(s, z));
});
if (elsewhere.length) problems.push(`${st}: typing ${elsewhere.length} of its ZIP codes would open another state or none (${elsewhere.slice(0, 8).join(", ")}): fix zip3 or add them to zips in content/states/${st}/state.json`);
// Two counties with one name (Baltimore the city and Baltimore the county) would share each other's systems.
const plain = (c) => String(c ?? "").toLowerCase().replace(/\s+county$/, "").trim();
const fipsOf = new Map();
for (const r of zcta?.rows ?? []) fipsOf.set(plain(r.county_name), new Set([...(fipsOf.get(plain(r.county_name)) ?? []), r.county_fips]));
for (const [c, f] of fipsOf) if (f.size > 1) problems.push(`${st}/zcta.json: ${f.size} counties are called "${c}" (${[...f].join(", ")}): give each its full name`);
const shapes = read("zcta-shapes.json");
if (shapes && zips.size) {
  const geoms = shapes.type === "Topology" ? (shapes.objects?.zcta?.geometries ?? []) : (shapes.features ?? []);
  const missing = geoms.map((g) => String(g.properties?.zcta)).filter((z) => !zips.has(z));
  if (missing.length) problems.push(`${st}/zcta-shapes.json: ${missing.length} outlines have no row in zcta.json (e.g. ${missing.slice(0, 5).join(", ")})`);
}
// The same letters can be another owner in another state: SCWA is Sacramento County's in California, Saratoga County's in New York (content/water-names.json).
for (const r of [...(read("water-systems.json")?.rows ?? []), ...(read("neighbors.json")?.systems ?? [])]) {
  const n = String(r.name ?? "").trim().replace(/\s+/g, " ").replace(/ \(PUC\)$/, "");
  if (/[a-z]/.test(n)) continue;
  RULES.forEach((x, i) => {
    if (!x.from.test(n)) return;
    if (x.states.includes(r.state ?? st)) used.add(i);
    else problems.push(`${st}: ${r.pwsid} "${n}" would be renamed by the line "${x.from.source}" in content/water-names.json, which is only for ${x.states.join(", ")}`);
  });
}
const systems = new Set((read("water-systems.json")?.rows ?? []).map((r) => r.pwsid));
for (const r of read("water-systems.json")?.rows ?? []) {
  for (const v of r.violations_5y ?? []) if (typeof v.contaminant !== "string") { problems.push(`${st}/water-systems.json: ${r.pwsid} has a violation with no contaminant name`); break; }
}
// Violations from before the five years a report lists (pipeline/older.py). A data refresh that forgets them would hide the ones still open.
for (const [f, rows] of [["water-systems.json", "rows"], ["neighbors.json", "systems"]]) {
  const j = read(f);
  if (!j) continue;
  if (f === "water-systems.json") for (const d of differences[st]?.differs ?? []) {
    const said = j.rows.find((r) => r.pwsid === d.pwsid)?.differs?.some((x) => x.kind === d.kind && x.contaminant === d.contaminant && x.begin === d.begin && x.says === d.says && x.letter === d.letter);
    if (!said) problems.push(`${st}/${f}: ${d.pwsid} ${d.contaminant}: EPA's two files differ on it (pipeline/status-differences.json), and its record doesn't say so`);
    if (said && d.kind === "status" && !(["Addressed", "Unaddressed", "Resolved"].includes(d.says) && d.letter === "K")) problems.push(`${st}/${f}: ${d.pwsid}: the report's line on EPA's two files is written for Addressed, Unaddressed or Resolved and K, not for ${d.says} and ${d.letter}`);
  }
  if (!j.meta?.rule500) problems.push(`${st}/${f}: the violations that EPA's download leaves out aren't in: run pipeline/rule500.py release/public/data ${st} --write, after older.py`);
  if (!j.meta?.lead) problems.push(`${st}/${f}: the newest lead tests aren't picked: run pipeline/lead.py release/public/data ${st} --write`);
  // EPA's file has results for test periods that aren't over, in every state so far but Pennsylvania. If none of them shows, they were skipped again, and an old number would be called the latest.
  if (f === "water-systems.json" && j.meta?.lead) {
    const leads = j.rows.map((r) => r.lead_copper).filter(Boolean);
    const inFile = j.meta.lead.systems_with_open; // counted in EPA's own rows by pipeline/lead.py
    if (typeof inFile !== "number" || (inFile > 0) !== leads.some((l) => l.open && l.period_end > j.meta.lead.epa_file_made)) problems.push(`${st}/${f}: EPA's file has ${inFile} systems with lead results from test periods that are still open, and they don't show here: were they skipped?`);
    const wrong = j.rows.filter((r) => r.lead_copper && ((r.lead_copper.period_end > j.meta.lead.epa_file_made) !== !!r.lead_copper.open || (r.lead_copper.keep && !(r.lead_copper.other?.ppb > 15))));
    if (wrong.length) problems.push(`${st}/${f}: ${wrong.length} lead results that weren't picked by pipeline/lead.py (${wrong.slice(0, 3).map((r) => r.pwsid).join(", ")})`);
  }
  // A system over a federal limit now must have "over": the box that says what to drink is made from it (src/lib/limits.ts, tests/limits.test.ts).
  if (later.includes(st)) { if (j.meta?.over) problems.push(`content/limit-advice-later.json: ${st} has its limits picked: take it off the list`); }
  else if (!j.meta?.over?.since) problems.push(`${st}/${f}: the systems over a limit for nitrate, arsenic, uranium, radium or gross alpha aren't picked, so nobody is told what to drink: run pipeline/limits.py release/public/data ${st} --write`);
  else {
    const FOUR = { nitrate: /nitrate|nitrite/i, arsenic: /arsenic/i, uranium: /uranium/i, radium: /radium/i, alpha: /gross alpha/i };
    const quiet = (j[rows] ?? []).flatMap((r) => Object.entries(FOUR).filter(([what, re]) => !r.over?.some((o) => o.what === what) && (
      (r.violations_5y ?? []).some((v) => re.test(v.contaminant) && (!v.end || (j.meta.over.since?.[what] && v.end >= j.meta.over.since[what]))) || (r.older?.open ?? []).some((v) => re.test(v.contaminant)))).map(([what]) => `${r.pwsid} ${what}`));
    if (quiet.length) problems.push(`${st}/${f}: ${quiet.length} over a federal limit in the newest records, and nothing says what to drink (${quiet.slice(0, 5).join(", ")}): run pipeline/limits.py again`);
    const odd = (j[rows] ?? []).filter((r) => r.over?.some((o) => !FOUR[o.what] || !/^\d{4}-\d\d-\d\d$/.test(o.begin) || (o.end !== null && !/^\d{4}-\d\d-\d\d$/.test(o.end)) || (o.v !== undefined && !(o.v > { nitrate: 10, arsenic: 10, uranium: 30, radium: 5, alpha: 15 }[o.what]))));
    if (odd.length) problems.push(`${st}/${f}: ${odd.length} systems with an odd entry in "over" (${odd.slice(0, 3).map((r) => r.pwsid).join(", ")})`);
  }
  // The level behind each violation of a measured limit, or why there is none. The words are in src/lib/levels.ts.
  if (!j.meta?.levels) problems.push(`${st}/${f}: the violations don't say their levels: run pipeline/levels.py release/public/data ${st} --write, after older.py and rule500.py`);
  else {
    const all = (j[rows] ?? []).flatMap((r) => [...(r.violations_5y ?? []), ...(r.older?.open ?? []), ...(r.older?.past ?? [])].map((v) => [r.pwsid, v]));
    const wrong = all.filter(([, v]) => {
      const [lo, hi] = [v.lv].flat().length === 2 ? v.lv : [v.lv, v.lv];
      const L = limits[v.contaminant];
      return (v.lv !== undefined && v.no !== undefined) || (v.no !== undefined && !"nuwhlcm".includes(v.no)) || (v.lv === undefined && v.miss !== undefined) || (v.lv !== undefined && !(lo > 0 && hi >= lo)) ||
        // A number that isn't over its limit, in the limit's own unit, must not be on a line that says "over the limit".
        (v.lv !== undefined && (v.lu === undefined ? !L || !(lo > (v.era === "old" ? L.was : L.limit)) : v.lm !== undefined ? v.lm !== null && !(lo > v.lm) : !(v.contaminant === "Uranium" && v.lu === "pCi/L" && lo >= 20)));
    });
    if (wrong.length) problems.push(`${st}/${f}: ${wrong.length} violations with an odd level (${wrong.slice(0, 3).map(([id, v]) => `${id} ${v.contaminant} ${JSON.stringify(v.lv ?? v.no)}`).join(", ")})`);
    const silent = all.filter(([, v]) => limits[v.contaminant] && v.limit !== false && v.lv === undefined && v.no === undefined && !(v.limit === undefined && /treatment/i.test(v.rule ?? "")));
    // Every other violation says which step of the rule it was, except the two whose names say it all.
    const mute = all.filter(([, v]) => v.lv === undefined && v.no === undefined && !v.s?.length && !/^(pipe list|operator license)/i.test(v.contaminant));
    if (mute.length) problems.push(`${st}/${f}: ${mute.length} violations give no level and no step (${mute.slice(0, 3).map(([id, v]) => `${id} ${v.contaminant} ${v.begin ?? v.from}`).join(", ")})`);
    if (silent.length) problems.push(`${st}/${f}: ${silent.length} violations of a measured limit give no level and no reason (${silent.slice(0, 3).map(([id, v]) => `${id} ${v.contaminant} ${v.begin ?? v.from}`).join(", ")})`);
  }
  if (!j.meta?.older) problems.push(`${st}/${f}: no older violations: run pipeline/older.py release/public/data ${st}`);
  const odd = (j[rows] ?? []).filter((r) => [...(r.older?.open ?? []), ...(r.older?.past ?? [])].some((v) => typeof v.contaminant !== "string" || !(v.n > 0) || (v.from && !/^(19[789]|20)\d+-\d\d-\d\d$/.test(v.from))));
  if (odd.length) problems.push(`${st}/${f}: ${odd.length} systems with an older violation that has no name, no count or an odd date (${odd.slice(0, 3).map((r) => r.pwsid).join(", ")})`);
}
// Systems on tribal land that EPA numbers without the state's letters (must_have in the state's file). A data refresh must not lose them.
for (const id of must.tribal ?? []) {
  const row = (read("water-systems.json")?.rows ?? []).find((r) => r.pwsid === id);
  if (!row) problems.push(`${st}/water-systems.json: tribal system ${id} is missing`);
  if (!(read("zcta-water.json")?.rows ?? []).some((r) => r.systems.some((s) => s.pwsid === id && (s.match !== "community" || s.places?.length)))) problems.push(`${st}/zcta-water.json: tribal system ${id} isn't tied to a ZIP code`);
}
// Cities whose own system EPA's service map leaves out, tied to their ZIP code by name.
for (const [id, zip] of must.towns ?? []) {
  const links = (read("zcta-water.json")?.rows ?? []).filter((r) => r.systems.some((s) => s.pwsid === id));
  if (!links.length) problems.push(`${st}/zcta-water.json: ${id} isn't tied to a ZIP code (it was ${zip})`);
}
// Systems placed by hand from their sources (pipeline-us/places/by_hand.csv). A data refresh would put EPA's map back.
const offMap = new Set();
{
  const f = "pipeline-us/places/by_hand.csv";
  const links = read("zcta-water.json")?.rows ?? [];
  // The first four columns have no commas or quotes.
  for (const l of existsSync(f) ? readFileSync(f, "utf8").trim().split("\n").slice(1) : []) {
    const [s, id, what, zip] = l.split(",");
    if (s !== st) continue;
    if (what === "cut") continue;       // one piece of an outline: its untie rows say which ZIP codes it left
    if (what === "unmap" || what === "give") offMap.add(id);
    const at = links.filter((r) => (!zip || r.zcta === zip) && r.systems.some((x) => x.pwsid === id && (what === "tie" || x.match === "overlap")));
    const drawn = (what === "unmap" || what === "give") && read("water-boundaries.json")?.objects?.water?.geometries?.some((g) => g.properties?.pwsid === id);
    if (what === "tie" ? !at.length : at.length || drawn) problems.push(`${st}: ${id} ${what} ${zip} isn't in the data as by_hand.csv says: run pipeline-us/by_hand.py public/data ${st} --write`);
  }
}
const zw = read("zcta-water.json")?.rows ?? [];
const cut = [...new Set(zw.flatMap((r) => (r.systems ?? []).flatMap((s) => [...(s.places ?? []), ...(s.places_es ?? [])])))].filter((p) => / (and|of|the|y|de|del|la)$/i.test(p));
if (cut.length) problems.push(`${st}/zcta-water.json: a place's name is cut off: ${cut.join(" | ")}`);
const unknown = zw.flatMap((r) => (r.systems ?? []).map((s) => s.pwsid)).filter((id) => systems.size && !systems.has(id));
if (unknown.length) problems.push(`${st}/zcta-water.json: ${unknown.length} system ids not in water-systems.json`);
// FEMA's ratings go by where people live (pipeline-us/risk_by_people.py). By land, a suburb with a lot of desert got the desert's rating.
if ((read("zcta-hazards.json")?.rows ?? []).some((r) => r.nri) && !read("zcta-hazards.json").meta?.ratings_by_people) problems.push(`${st}/zcta-hazards.json: FEMA's ratings are still by land: run pipeline-us/risk_by_people.py release/public/data ${st} --write`);
for (const r of read("zcta-hazards.json")?.rows ?? []) {
  for (const k of ["heat_wave", "riverine_flooding", "coastal_flooding", "hurricane", "wildfire"]) {
    const rating = r.nri?.[k]?.rating;
    if (rating !== undefined && rating !== null && typeof rating !== "string") { problems.push(`${st}/zcta-hazards.json: ${r.zcta} ${k} rating isn't text`); break; }
    // The rating shown is the middle one, and a higher part of the ZIP code is only named from these shares.
    const people = r.nri?.[k]?.people;
    if (!people) continue;
    const at = ["Very Low", "Relatively Low", "Relatively Moderate", "Relatively High", "Very High"].indexOf(rating), sum = (xs) => xs.reduce((a, b) => a + b, 0);
    if (people.length !== 5 || sum(people) > 1.03 || !sum(people.slice(at + 1)) || (at >= 0 && (sum(people.slice(at)) < sum(people) / 2 - 0.03 || sum(people.slice(0, at + 1)) < sum(people) / 2 - 0.03)))
      problems.push(`${st}/zcta-hazards.json: ${r.zcta} ${k}: its people's shares don't fit its rating`);
  }
}
const fac = read("facilities.json");
if (fac) {
  for (const k of ["tri", "superfund", "data_centers"]) if (!Array.isArray(fac[k])) problems.push(`${st}/facilities.json: ${k} is not a list`);
  const noPlace = ["tri", "superfund", "data_centers"].flatMap((k) => (fac[k] ?? []).filter((x) => !Number.isFinite(x?.lat) || !Number.isFinite(x?.lon)));
  if (noPlace.length) problems.push(`${st}/facilities.json: ${noPlace.length} places without a location`);
}
// Files only some states have. A refresh must not lose one the state counts on.
for (const f of must.files ?? []) if (!read(f)) problems.push(`${st}/${f}: missing or not JSON`);
if (must.mines && !fac?.uranium_mines?.length) problems.push(`${st}/facilities.json: no uranium_mines`);
if ((fac?.uranium_mines ?? []).some((m) => !Number.isFinite(m?.lat) || !Number.isFinite(m?.lon))) problems.push(`${st}/facilities.json: a uranium mine without a location`);
const pts = read("oil-gas-points.json");
if (pts && (pts.lat?.length !== pts.lon?.length || pts.lat?.some((x, i) => i && x < pts.lat[i - 1]))) problems.push(`${st}/oil-gas-points.json: lat and lon don't pair up, or aren't sorted by lat`);
const fr = read("fires.json");
const known = new Set((fr?.fires ?? []).map((f) => f.id));
if ((fr?.rows ?? []).some((r) => r.fires.some((i) => !known.has(i)))) problems.push(`${st}/fires.json: a ZIP lists a fire that isn't there`);
const kinds = new Set((read("lands.json")?.rows ?? []).flatMap((r) => r.lands.map((l) => l.kind ?? "land")));
for (const k of kinds) if (!["land", "trust land", "statistical area", "native village area", "home land"].includes(k)) problems.push(`${st}/lands.json: the app has no wording for the kind "${k}"`);
// The phone of a system this small is often its owner's. Texas's and Louisiana's files still hold them, and the app leaves them out.
const phones = ["TX", "LA"].includes(st) ? 0 : (read("water-systems.json")?.rows ?? []).filter((r) => r.phone && r.population <= 500).length;
if (phones) problems.push(`${st}/water-systems.json: ${phones} systems of 500 people or fewer show a phone`);
// Every system that serves people is in a ZIP code's list, or has a county to be named under, or is named on every report.
const placed = new Set(zw.flatMap((r) => (r.systems ?? []).map((s) => s.pwsid)));
const lost = (read("water-systems.json")?.rows ?? []).filter((r) => r.population > 0 && !placed.has(r.pwsid) && r.counties_served?.length && !r.counties_served.some((c) => fipsOf.has(plain(c))));
if (lost.length) problems.push(`${st}/water-systems.json: ${lost.length} systems are in no ZIP code and their county has none by that name, so no report names them (${lost.slice(0, 5).map((r) => `${r.pwsid} ${r.counties_served[0]}`).join(", ")})`);
const nowhere = (read("water-systems.json")?.rows ?? []).filter((r) => r.population > 0 && !placed.has(r.pwsid) && !r.counties_served?.length && !["TX", "LA"].includes(st) && !r.pwsid.startsWith("NN"));
if (nowhere.length) notes.push(`${st}: ${nowhere.length} systems have no ZIP code and no county, so every report in the state names them (${nowhere.slice(0, 5).map((r) => r.pwsid).join(", ")})`);
if (nowhere.length > 25) problems.push(`${st}/water-systems.json: ${nowhere.length} systems with no ZIP code and no county is too many to name on every report`);
// The state's own places and numbers.
const SECTIONS = ["water", "well", "nearby", "home", "safe", "climate", "air", "moving", "fish"];
for (const g of read("local-sites.json")?.groups ?? []) {
  if (!g.key || !SECTIONS.includes(g.section) || !(g.miles > 0)) problems.push(`${st}/local-sites.json: ${g.key ?? "a group"} needs a key, a section and miles`);
  for (const l of ["en", "es"]) for (const k of ["title", "item", "note", "source"]) if (!g[l]?.[k]) problems.push(`${st}/local-sites.json: ${g.key} has no ${l} ${k}`);
  if (!g.sites?.length || g.sites.some((x) => !Number.isFinite(x?.lat) || !Number.isFinite(x?.lon))) problems.push(`${st}/local-sites.json: ${g.key} has no places, or one without a location`);
  if (g.sites?.some((x) => x.fish) && !(/^\d{4}-\d\d-\d\d$/.test(g.fish_as_of ?? "") && g.url && g.sites.every((x) => !x.fish || (x.name && x.fish.en && x.fish.es)))) problems.push(`${st}/local-sites.json: ${g.key} has fish nobody should eat, so it needs the day it was read, a link, and each water's name and fish in both languages`);
}
for (const f of read("local-facts.json")?.facts ?? []) {
  if (!f.key || !SECTIONS.includes(f.section)) problems.push(`${st}/local-facts.json: ${f.key ?? "a fact"} needs a key and a section`);
  for (const l of ["en", "es"]) for (const k of ["one", "many", "source"]) if (!f[l]?.[k]) problems.push(`${st}/local-facts.json: ${f.key} has no ${l} ${k}`);
  // A note on one water system (failing_CA1000009) also stands beside that system's name, so it can be in no ZIP code when nobody knows which one is right.
  const about = /^(?:boil|failing|over|pfas|fault)_([A-Z]{2}\d{7}|\d{9})$/.exec(f.key ?? "")?.[1];
  if (about) {
    const ties = zw.filter((r) => (r.systems ?? []).some((s) => s.pwsid === about)).map((r) => String(r.zcta));
    // One that no ZIP code names was placed by the state's own point, unless by_hand.csv took it off the map there.
    const stray = Object.keys(f.zips ?? {}).filter((z) => (ties.length ? !ties.includes(z) : offMap.has(about)));
    const missing = ties.filter((z) => !(z in (f.zips ?? {})));
    if (missing.length) problems.push(`${st}/local-facts.json: ${f.key} isn't in ${missing.join(", ")}, which that system serves`);
    if (stray.length) problems.push(`${st}/local-facts.json: ${f.key} is in ${stray.join(", ")}, and that system ${ties.length ? `serves ${ties.join(", ")}` : "was taken off the map there (by_hand.csv)"}`);
  }
  // The app shows these four beside a system's name (src/lib/headlines.ts). Any other note needs a ZIP code, and so does one on a system that is tied to some.
  const beside = /^(?:boil|failing|over|pfas)_/.test(f.key ?? "") && about && !zw.some((r) => (r.systems ?? []).some((s) => s.pwsid === about));
  if ((!beside && !Object.keys(f.zips ?? {}).length) || Object.keys(f.zips ?? {}).some((z) => !zips.has(z))) problems.push(`${st}/local-facts.json: ${f.key} has no ZIP codes, or one that isn't in zcta.json`);
  if (f.part?.length && (!f.en?.part_many || !f.es?.part_many || !f.en?.part_one || !f.es?.part_one || f.part.some((z) => !(z in f.zips)))) problems.push(`${st}/local-facts.json: ${f.key} counts only a part of some ZIP codes, and has no line that says so, or names one without a number`);
}
// Systems from across a state line: each says which state it's in, and each ZIP code's list finds them.
const nb = read("neighbors.json");
if (nb) {
  const theirs = new Map((nb.systems ?? []).map((r) => [r.pwsid, r]));
  if (!theirs.size || !nb.zctas?.length) problems.push(`${st}/neighbors.json: no systems or no ZIP codes`);
  const home = [...theirs.values()].filter((r) => !/^[A-Z]{2}$/.test(r.state ?? "") || r.state === st);
  if (home.length) problems.push(`${st}/neighbors.json: ${home.length} systems don't name another state (${home.slice(0, 3).map((r) => r.pwsid).join(", ")})`);
  const lostRows = (nb.zctas ?? []).filter((r) => !zips.has(r.zcta) || !r.systems?.length || r.systems.some((s) => !theirs.has(s.pwsid)));
  if (lostRows.length) problems.push(`${st}/neighbors.json: ${lostRows.length} ZIP codes aren't in zcta.json, or list a system the file doesn't have (${lostRows.slice(0, 3).map((r) => r.zcta).join(", ")})`);
  const own = [...theirs.values()].filter((r) => r.phone && r.population <= 500).length;
  if (own) problems.push(`${st}/neighbors.json: ${own} systems of 500 people or fewer show a phone`);
  if ([...theirs.values()].some((r) => (r.violations_5y ?? []).some((v) => typeof v.contaminant !== "string"))) problems.push(`${st}/neighbors.json: a violation with no contaminant name`);
}
if (read("water-grades.json")) {
  const w = JSON.parse(readFileSync(`content/states/${st}/words.json`, "utf8")).en;
  for (const k of ["who_ldh", "water_grade", "water_grade_score", "water_grade_note"]) if (!w[k]) problems.push(`content/states/${st}/words.json: water-grades.json needs the line ${k}`);
}
for (const g of read("water-grades.json")?.rows ?? []) {
  if (typeof g?.pwsid !== "string" || !/^[A-F]$/.test(g?.grade ?? "")) { problems.push(`${st}/water-grades.json: a row without a system id or an A–F grade`); break; }
}
}
// The sites tied to Anthropic are looked at again before each release (content/DATA-CENTER-RULES.md, rule 7).
for (const f of ["anthropic-data-centers", "data-centers"]) {
  const dcChecked = JSON.parse(readFileSync(`content/${f}.json`, "utf8")).checked;
  if (!(Date.now() - Date.parse(dcChecked) < 30 * 86400000)) problems.push(`content/${f}.json: last looked at on ${dcChecked}, more than 30 days ago. Look again in every state, then change "checked"`);
}
if (problems.length) {
  console.error("Not shipping:\n" + problems.join("\n"));
  process.exit(1);
}
if (later.some((s) => offered.includes(s))) notes.push(`not ready to go live, no advice yet for systems over a limit (content/limit-advice-later.json): ${later.filter((s) => offered.includes(s)).join(", ")}`);
for (const n of notes) console.log(`note: ${n}`);
console.log(`public/data looks ready to ship: ${offered.join(", ")}`);
