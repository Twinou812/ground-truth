// Release check for public/data: every file must be real JSON, none may be the
// made-up sample data, and the main files must have the fields the site reads.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
const problems = [];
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
  }[name];
  if (need) {
    const rows = j?.rows;
    // The water-limits list can honestly be empty in a wet year.
    if (!Array.isArray(rows) || (rows.length === 0 && name !== "water-limits.json")) problems.push(`${p}: no rows`);
    else {
      const bad = rows.filter((r) => need.some((k) => r?.[k] === undefined || r?.[k] === null)).length;
      if (bad) problems.push(`${p}: ${bad} rows missing one of ${need.join(", ")}`);
    }
  }
}
walk("public/data");

// Cross-file checks: names that must match between files, and text fields the
// site calls text methods on.
for (const st of readdirSync("public/data").filter((d) => /^[A-Z]{2}$/.test(d))) checkState(st);
function checkState(st) {
const read = (f) => {
  try {
    return JSON.parse(readFileSync(join("public/data", st, f), "utf8"));
  } catch {
    return null;
  }
};
const zcta = read("zcta.json");
const zips = new Set((zcta?.rows ?? []).map((r) => String(r.zcta)));
const shapes = read("zcta-shapes.json");
if (shapes && zips.size) {
  const geoms = shapes.type === "Topology" ? (shapes.objects?.zcta?.geometries ?? []) : (shapes.features ?? []);
  const missing = geoms.map((g) => String(g.properties?.zcta)).filter((z) => !zips.has(z));
  if (missing.length) problems.push(`${st}/zcta-shapes.json: ${missing.length} outlines have no row in zcta.json (e.g. ${missing.slice(0, 5).join(", ")})`);
}
const systems = new Set((read("water-systems.json")?.rows ?? []).map((r) => r.pwsid));
for (const r of read("water-systems.json")?.rows ?? []) {
  for (const v of r.violations_5y ?? []) if (typeof v.contaminant !== "string") { problems.push(`${st}/water-systems.json: ${r.pwsid} has a violation with no contaminant name`); break; }
}
// Systems on tribal land that EPA numbers without the state's letters (pipeline/tribal_systems.csv). A data refresh must not lose them.
for (const id of { TX: ["061620001", "061870043", "061870124"], LA: ["061800001"] }[st] ?? []) {
  const row = (read("water-systems.json")?.rows ?? []).find((r) => r.pwsid === id);
  if (!row) problems.push(`${st}/water-systems.json: tribal system ${id} is missing`);
  if (!(read("zcta-water.json")?.rows ?? []).some((r) => r.systems.some((s) => s.pwsid === id && s.match === "community" && s.places?.length))) problems.push(`${st}/zcta-water.json: tribal system ${id} isn't tied to a ZIP code`);
}
// Cities whose own system EPA's service map leaves out (pipeline/add_by_town.py ties them to their ZIP code by name).
for (const [id, zip] of { TX: [["TX0200832", "77583"], ["TX0710163", "79821"], ["TX1050187", "78620"]], LA: [["LA1033030", "70791"], ["LA1055193", "70518"], ["LA1055035", "70592"]] }[st] ?? []) {
  const links = (read("zcta-water.json")?.rows ?? []).filter((r) => r.systems.some((s) => s.pwsid === id));
  if (!links.length) problems.push(`${st}/zcta-water.json: ${id} isn't tied to a ZIP code (it was ${zip})`);
}
const zw = read("zcta-water.json")?.rows ?? [];
const unknown = zw.flatMap((r) => (r.systems ?? []).map((s) => s.pwsid)).filter((id) => systems.size && !systems.has(id));
if (unknown.length) problems.push(`${st}/zcta-water.json: ${unknown.length} system ids not in water-systems.json`);
for (const r of read("zcta-hazards.json")?.rows ?? []) {
  for (const k of ["heat_wave", "riverine_flooding", "coastal_flooding", "hurricane"]) {
    const rating = r.nri?.[k]?.rating;
    if (rating !== undefined && rating !== null && typeof rating !== "string") { problems.push(`${st}/zcta-hazards.json: ${r.zcta} ${k} rating isn't text`); break; }
  }
}
const fac = read("facilities.json");
if (fac) {
  for (const k of ["tri", "superfund", "data_centers"]) if (!Array.isArray(fac[k])) problems.push(`${st}/facilities.json: ${k} is not a list`);
  const noPlace = ["tri", "superfund", "data_centers"].flatMap((k) => (fac[k] ?? []).filter((x) => !Number.isFinite(x?.lat) || !Number.isFinite(x?.lon)));
  if (noPlace.length) problems.push(`${st}/facilities.json: ${noPlace.length} places without a location`);
}
for (const g of read("water-grades.json")?.rows ?? []) {
  if (typeof g?.pwsid !== "string" || !/^[A-F]$/.test(g?.grade ?? "")) { problems.push(`${st}/water-grades.json: a row without a system id or an A–F grade`); break; }
}
}
if (problems.length) {
  console.error("Not shipping:\n" + problems.join("\n"));
  process.exit(1);
}
console.log("public/data looks ready to ship.");
