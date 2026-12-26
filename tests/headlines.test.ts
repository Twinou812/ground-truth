// Run: npx jiti tests/headlines.test.ts  (npm test does).
// The words on top of a part must not say "nothing" over what the state's own list says further down: open water notices, and the closest air monitor.
import { existsSync, readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { needsLook } from "../src/lib/actions";
import { systemNotices, yearlyAir } from "../src/lib/headlines";
import { translate } from "../src/lib/i18n";
import { buildReport } from "../src/lib/lookup";
import { niceName } from "../src/lib/names";
import { STATES } from "../src/lib/states";
import type { LocalFact, StateBundle, WaterSystem, Zcta, ZctaHazards, ZctaWater } from "../src/lib/types";

let n = 0;
function t(name: string, fn: () => void) { fn(); n++; console.log("ok", name); }

const sys = (pwsid: string, more: Partial<WaterSystem> = {}) => ({ pwsid, name: pwsid, population: 500, source: "ground", violations_5y: [], ...more }) as unknown as WaterSystem;
const fact = (key: string, section: string, zips: Record<string, number>, words = key) => ({ key, section, zips, en: { one: `en ${words}`, many: `en ${words}`, source: "s" }, es: { one: `es ${words}`, many: `es ${words}`, source: "s" } }) as unknown as LocalFact;
const bundle = (more: Partial<StateBundle>) => ({
  state: "AK", zctas: [{ zcta: "99559", lat: 60.8, lon: -161.7, county_name: "Bethel Census Area" }], water: [], zctaWater: [], wells: [], tri: [], superfund: [], dataCenters: [],
  hazards: [], limits: [], pfas: [], flood: [], meta: {}, missing: [], sample: false, ...more }) as unknown as StateBundle;
const at = (b: StateBundle, zip = "99559") => { const z = b.zctas.find((x) => x.zcta === zip)!; return buildReport(b, { kind: "zip", zip, lat: z.lat, lon: z.lon }); };

t("a system with an open state notice is marked, and the line is the notice", () => {
  const b = bundle({ water: [sys("AK2271025")], zctaWater: [{ zcta: "99559", systems: [{ pwsid: "AK2271025", share: 0.03, match: "boundary" }] }] as unknown as ZctaWater[], facts: [fact("boil_AK2271025", "water", { "99559": 1 })] });
  const r = at(b);
  const s = r.water[0].system;
  assert.equal(r.notices[s.pwsid].en, "en boil_AK2271025");
  assert.equal(r.notices[s.pwsid].es, "es boil_AK2271025");
  assert.ok(needsLook(s, null, null, null, r.notices[s.pwsid]));
  assert.ok(!needsLook(s, null));
});

t("one with a notice is always shown, however many bigger systems the ZIP code has", () => {
  const ids = [1, 2, 3, 4, 5, 6, 7].map((i) => `AK200000${i}`);
  const b = bundle({ water: [...ids, "AK2271025"].map((x) => sys(x)), zctaWater: [{ zcta: "99559", systems: [...ids.map((pwsid) => ({ pwsid, share: 0.1, match: "boundary" })), { pwsid: "AK2271025", share: 0.001, match: "boundary" }] }] as unknown as ZctaWater[] });
  assert.ok(!at(b).water.some((w) => w.system.pwsid === "AK2271025"));
  assert.ok(at({ ...b, facts: [fact("boil_AK2271025", "water", { "99559": 1 })] }).water.some((w) => w.system.pwsid === "AK2271025"));
});

t("a boil notice comes before a limit, a limit before PFAS, and a fact about a ZIP code marks no system", () => {
  const all = [fact("boil_AK2271025", "water", {}), fact("over_AK2271025", "water", {}), fact("pfas_AK2271025", "water", {})];
  assert.equal(systemNotices(all)["AK2271025"].en, "en boil_AK2271025");
  assert.equal(systemNotices(all.slice().reverse())["AK2271025"].en, "en boil_AK2271025");
  assert.equal(systemNotices(all.slice(1))["AK2271025"].en, "en over_AK2271025");
  assert.equal(Object.keys(systemNotices([fact("over_090400123", "water", {})]))[0], "090400123");
  assert.deepEqual(systemNotices([fact("pfas_99502", "water", {}), fact("unserved_chefornak", "water", {}), fact("cleanup", "nearby", {}), fact("pm25_mean", "air", {})]), {});
});

t("Air leads with the closest monitor where the place has no number, and marks it over 9", () => {
  const b = (v?: number, own?: number) => bundle({ facts: v === undefined ? [] : [fact("pm25_mean", "air", { "99559": v })], hazards: (own === undefined ? [] : [{ zcta: "99559", pm25: [{ year: 2020, value: 20 }, { year: 2021, value: own }] }]) as unknown as ZctaHazards[] });
  assert.deepEqual(yearlyAir(at(b(10.8))), { v: 10.8, year: null, from: "monitor", over: true });
  assert.equal(yearlyAir(at(b(5.3)))!.over, false);
  assert.equal(yearlyAir(at(b(9)))!.over, false);
  assert.equal(yearlyAir(at(b())), null);
  // The place's own number stays in front of a monitor's.
  assert.deepEqual(yearlyAir(at(b(10.8, 7))), { v: 7, year: 2021, from: "area", over: false });
  assert.equal(yearlyAir(at(b(undefined, 9.1)))!.over, true);
  for (const l of ["en", "es"] as const) for (const k of ["sum_air_monitor", "air_pm_monitor"]) assert.match(translate(l, k, { v: "10.8" }, "AK"), /10\.8 µg/);
});

t("Anchorage's system has no letters in front that only shorten its name", () => {
  assert.equal(niceName("MOA MUNICIPALITY OF ANCHORAGE"), "Municipality of Anchorage");
});

// Every state's real files.
for (const st of STATES) {
  const dir = `public/data/${st}/`;
  if (!existsSync(`${dir}local-facts.json`) || !existsSync(`${dir}water-systems.json`)) continue;
  const rows = (f: string) => (existsSync(dir + f) ? JSON.parse(readFileSync(dir + f, "utf8")).rows : []);
  const facts = JSON.parse(readFileSync(`${dir}local-facts.json`, "utf8")).facts as LocalFact[];
  const water = rows("water-systems.json") as WaterSystem[];
  const b = bundle({ state: st, zctas: rows("zcta.json") as Zcta[], water, zctaWater: rows("zcta-water.json") as ZctaWater[], hazards: rows("zcta-hazards.json") as ZctaHazards[], facts });
  const known = new Set(water.map((w) => w.pwsid));
  const noted = systemNotices(facts);
  let marked = 0, onlyNamed = 0, monitor = 0, over = 0;
  const seen = new Set<string>();
  for (const z of b.zctas) {
    const r = at(b, z.zcta);
    for (const w of r.water) if (noted[w.system.pwsid]) { assert.ok(needsLook(w.system, r.newestQuarter, null, null, r.notices[w.system.pwsid])); seen.add(w.system.pwsid); marked++; }
    for (const o of r.waterOthers) assert.ok(!noted[o.pwsid], `${z.zcta} only names ${o.pwsid}, which has something open on the state's list`);
    for (const o of [...r.unplaced, ...r.nowhere]) if (noted[o.pwsid]) { seen.add(o.pwsid); onlyNamed++; }
    const f = r.facts.find((x) => x.key === "pm25_mean");
    const air = yearlyAir(r);
    if (f) assert.ok(air, `${z.zcta} has a monitor's number and no line on top`);
    if (air?.from === "monitor") { monitor++; if (air.over) over++; }
  }
  const lost = Object.keys(noted).filter((id) => known.has(id) && !seen.has(id));
  // Its notice still stands in the water part of its ZIP codes. Said here so a person can look at why.
  if (lost.length) console.log(`LOOK ${st}: on the state's list and in no report by name: ${lost.join(", ")}`);
  console.log(`ok ${st}: ${seen.size} water systems with something open on the state's list are marked in ${marked} reports and named in ${onlyNamed} more (${Object.keys(noted).filter((id) => !known.has(id)).length} on the list aren't in our list of community systems); ${monitor} ZIP codes lead with the closest air monitor, ${over} of them over the yearly standard`);
}
console.log(`${n} headline tests passed`);
