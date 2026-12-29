// Run: npx jiti tests/headlines.test.ts  (npm test does).
// The words on top of a part must not say "nothing" over what the state's own list says further down: open water notices, and the closest air monitor.
import { existsSync, readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { cardsFor, needsLook, pickActions } from "../src/lib/actions";
import { adviceLines, firstThing, isFirmAdvice, noticeAbove, sentences, systemNotices, yearlyAir } from "../src/lib/headlines";
import { addWords, translate } from "../src/lib/i18n";
import { buildReport, communityIntro, COUNTY_MILES, milesBetween } from "../src/lib/lookup";
import { niceName } from "../src/lib/names";
import { STATES } from "../src/lib/states";
import { weightiestFirst } from "../src/lib/violations";
import { WHOLESALERS } from "../src/lib/wholesalers";
import type { LocalFact, StateBundle, StateLocal, WaterSystem, Zcta, ZctaHazards, ZctaWater } from "../src/lib/types";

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

// Chignik Bay's boil notice stood in the reports of villages hundreds of miles away, because a place with no system of its own lists its county's.
t("a place with no water system lists its county's only when they are near", () => {
  const zctas = [["99564", 56.3, -158.4], ["99549", 56.9, -158.6], ["99653", 60.2, -154.3]].map(([zcta, lat, lon]) => ({ zcta, lat, lon, county_name: "Lake and Peninsula Borough" })) as unknown as Zcta[];
  const b = (miles?: number) => bundle({ zctas, water: [sys("AK2260228")], zctaWater: [{ zcta: "99564", systems: [{ pwsid: "AK2260228", share: 0.4, match: "boundary" }] }] as unknown as ZctaWater[],
    facts: [fact("boil_AK2260228", "water", { "99564": 1 })], ...(miles ? { local: { county_miles: miles } as unknown as StateLocal } : {}) });
  const ids = (r: ReturnType<typeof at>) => [...r.water.map((w) => w.system.pwsid), ...r.waterOthers.map((o) => o.pwsid)];
  assert.deepEqual(ids(at(b(20), "99564")), ["AK2260228"]);
  for (const zip of ["99549", "99653"]) { assert.deepEqual(ids(at(b(20), zip)), []); assert.equal(at(b(20), zip).waterScope, null); }
  assert.deepEqual(ids(at(b(), "99653")), [], "too far in any state");
  assert.deepEqual(ids(at(b(50), "99549")), ["AK2260228"], "near enough where the state allows it");
});

t("a system that serves nobody itself comes after the ones that do, in a ZIP code's list and in a county's", () => {
  const zctas = [{ zcta: "77401", lat: 29.7, lon: -95.4, county_name: "Harris County" }, { zcta: "77402", lat: 29.75, lon: -95.4, county_name: "Harris County" }] as unknown as Zcta[];
  const b = bundle({ state: "TX", zctas, water: [sys("TX0000001", { population: 0, counties_served: ["Harris"] }), sys("TX0000002", { counties_served: ["Harris"] })],
    zctaWater: [{ zcta: "77401", systems: [{ pwsid: "TX0000001", share: 0.9, match: "overlap" }, { pwsid: "TX0000002", share: 0.3, match: "overlap" }] }] });
  for (const z of ["77401", "77402"]) assert.deepEqual(at(b, z).water.map((w) => w.system.pwsid), ["TX0000002", "TX0000001"], z);
  assert.equal(at(b, "77402").waterScope, "county");
});
t("a system placed by hand says where, and isn't listed for the rest of the county", () => {
  const zctas = [["70001", 30, -91], ["70002", 30.1, -91], ["70003", 30.2, -91]].map(([zcta, lat, lon]) => ({ zcta, lat, lon, county_name: "X Parish" })) as unknown as Zcta[];
  const b = bundle({ zctas, water: [sys("LA0000001"), sys("LA0000002")], zctaWater: [{ zcta: "70001", systems: [{ pwsid: "LA0000001", match: "zip_listed", places: ["Lena"], places_es: ["Lena"] }] },
    { zcta: "70002", systems: [{ pwsid: "LA0000002", share: 0.4, match: "overlap" }] }] as unknown as ZctaWater[] });
  const r = at(b, "70001");
  assert.equal(r.waterScope, "zip"); assert.deepEqual(r.water.map((w) => [w.how, w.places]), [["zip_listed", ["Lena"]]]);
  assert.deepEqual(at(b, "70003").water.map((w) => w.system.pwsid), ["LA0000002"]);
  for (const l of ["en", "es"] as const) assert.match(translate(l, "water_by_hand", { places: "Lena" }), /Lena/);
  // Nobody knows if it reaches the reader's home, so what to do starts with "if".
  assert.ok(!pickActions(at(bundle({ ...b, water: [sys("LA0000001", { violations_5y: [{ contaminant: "Nitrate", rule: "Nitrates", begin: "2026-01-01", end: "open", returned_to_compliance: false, status: "Unaddressed", fixed: null }] as unknown as WaterSystem["violations_5y"] })] }), "70001")).some((a) => /^act_(water|germs|staff|pipe|pfas|outage)/.test(a.key) && !a.key.endsWith("_if")));
});

t("a base's own system is listed for the base only", () => {
  const zctas = [["99704", 64.29, -149.17], ["99744", 64.35, -149.19]].map(([zcta, lat, lon]) => ({ zcta, lat, lon, county_name: "Denali Borough" })) as unknown as Zcta[];
  const b = (own?: string[]) => bundle({ zctas, water: [sys("AK2390756")], zctaWater: [{ zcta: "99704", systems: [{ pwsid: "AK2390756", match: "community", places: ["the base"], places_es: ["la base"] }] }] as unknown as ZctaWater[],
    ...(own ? { local: { own_place_only: own } as unknown as StateLocal } : {}) });
  const ids = (r: ReturnType<typeof at>) => r.water.map((w) => w.system.pwsid);
  assert.deepEqual(ids(at(b(), "99744")), ["AK2390756"], "listed as the borough's without the setting");
  assert.deepEqual(ids(at(b(["AK2390756"]), "99744")), []);
  assert.deepEqual(ids(at(b(["AK2390756"]), "99704")), ["AK2390756"]);
});

// Every state's real files: how far the systems on a county list are.
for (const st of STATES) {
  const dir = `public/data/${st}/`;
  if (!existsSync(`${dir}water-systems.json`)) continue;
  const rows = (f: string) => (existsSync(dir + f) ? JSON.parse(readFileSync(dir + f, "utf8")).rows : []);
  const local = JSON.parse(readFileSync(`public/data/local/${st}.json`, "utf8")) as StateLocal;
  const b = bundle({ state: st, local, zctas: rows("zcta.json") as Zcta[], water: rows("water-systems.json") as WaterSystem[], zctaWater: rows("zcta-water.json") as ZctaWater[] });
  const middle = new Map(b.zctas.map((z) => [z.zcta, z]));
  const areas = new Map<string, Zcta[]>();
  for (const r of b.zctaWater) for (const s of r.systems) if (middle.has(r.zcta)) areas.set(s.pwsid, [...(areas.get(s.pwsid) ?? []), middle.get(r.zcta)!]);
  const reach = local.county_miles ?? COUNTY_MILES;
  let lists = 0, none = 0, most = 0;
  for (const z of b.zctas) {
    const r = at(b, z.zcta);
    if (!r.water.length) none++;
    if (r.waterScope !== "county") continue;
    lists++;
    for (const id of [...r.water.map((w) => w.system.pwsid), ...r.waterOthers.map((o) => o.pwsid)]) {
      const far = Math.min(...(areas.get(id) ?? []).map((a) => milesBetween(z.lat, z.lon, a.lat, a.lon)));
      assert.ok(far <= reach, `${z.zcta} lists ${id}, whose closest ZIP code area is ${Math.round(far)} miles away`);
      most = Math.max(most, far);
    }
  }
  console.log(`ok ${st}: ${lists} ZIP codes list their county's systems, none over ${reach} miles away (the farthest ${Math.round(most)}); ${none} have none to list`);
}

// Advice on what to drink stands above the list of systems, and "ask the system" beside its warning. New words from a state have to be read and sorted by a person.
for (const st of STATES) {
  const f = `public/data/${st}/local-facts.json`;
  if (!existsSync(f)) continue;
  let firm = 0, ask = 0;
  for (const x of JSON.parse(readFileSync(f, "utf8")).facts as LocalFact[]) {
    if (!/^(boil|over|failing)_/.test(x.key) || !systemNotices([x])[x.key.split("_")[1]]) { assert.ok(!isFirmAdvice(x), x.key); continue; }
    assert.ok(x.en.note && x.es.note && x.en.source && x.es.source && /\b20\d\d\b/.test(x.en.one) && /\b20\d\d\b/.test(x.es.one), `${x.key}: what to do, the source and the date`);
    assert.equal(systemNotices([x])[x.key.split("_")[1]].todo!.en, x.en.note);
    if (isFirmAdvice(x)) firm++;
    else { assert.match(x.en.note!, /^(This is only about the water at that place\. )?Don't count on boiling to fix this\. Ask the system what to drink|Ask your water company what is wrong/, x.key); ask++; }
  }
  if (firm + ask) console.log(`ok ${st}: ${firm} lines with advice on what to drink stand above the list of systems, ${ask} that say to ask stand beside the warning`);
}

// Every ZIP code with such advice: it is the first of the things to do, it names each system, and nothing in the state's lines is lost.
for (const st of STATES) {
  const dir = `public/data/${st}/`;
  if (!existsSync(`${dir}local-facts.json`) || !existsSync(`${dir}water-systems.json`)) continue;
  const rows = (f: string) => (existsSync(dir + f) ? JSON.parse(readFileSync(dir + f, "utf8")).rows : []);
  const b = bundle({ state: st, zctas: rows("zcta.json"), water: rows("water-systems.json"), zctaWater: rows("zcta-water.json"), hazards: rows("zcta-hazards.json"), facts: JSON.parse(readFileSync(`${dir}local-facts.json`, "utf8")).facts });
  let first = 0, alone = 0;
  for (const z of b.zctas) {
    const r = at(b, z.zcta), firm = r.facts.filter(isFirmAdvice), top = pickActions(r);
    assert.ok(top.length <= 3, z.zcta);
    assert.equal(top.findIndex((a) => a.key === "act_notice"), firm.length ? 0 : -1, z.zcta);
    const said = firstThing(r.facts);
    for (const f of firm) {
      first++;
      for (const l of ["en", "es"] as const) assert.ok(said![l].includes(f[l].one) && !said![l].includes("{"), `${z.zcta} ${f.key} ${l}`);
      assert.equal(sentences(f.en.note!).length, sentences(f.es.note!).length, `${f.key}: the same sentences in both languages`);
      // The sentence that says what to do is there, whole.
      assert.ok(sentences(f.en.note!).some((x) => said!.en.includes(x) && /drink|boil/.test(x)), f.key);
    }
    const has = new Set([...r.water.map((w) => w.system.pwsid), ...[...r.unplaced, ...r.nowhere].map((x) => x.pwsid)]);
    // A record is short only when the box above has the whole notice, and then it gives the day.
    for (const id of has) if (r.notices[id]) {
      const boxed = adviceLines(r).some((f) => f.key === r.notices[id].from!.key);
      for (const l of ["en", "es"] as const) {
        const short = noticeAbove(r, id, l);
        assert.equal(!!short, boxed, `${z.zcta} ${id} ${l}`);
        if (short) assert.match(short, /20\d\d\)/, id);
      }
    }
    for (const f of r.facts.filter((x) => /^(boil|over)_/.test(x.key) && !isFirmAdvice(x))) {
      assert.equal(adviceLines(r).includes(f), !has.has(f.key.split("_")[1]), `${z.zcta} ${f.key}: beside its warning, or above the list when it has no record here`);
      if (adviceLines(r).includes(f)) alone++;
    }
  }
  if (first) console.log(`ok ${st}: ${first} lines of advice lead the things to do, ${alone} that say to ask stand above the list because the place has no record`);
}

// Every state's real files: what the state's own list has open.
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
t("an older record's science cards follow the whole list, and its short line names what weighs on health first", () => {
  const past = ["Aluminum", "Copper, free", "Iron", "Lead", "Manganese", "Uranium", "Fluoride"].map((contaminant) => ({ contaminant, limit: true, n: 1, from: "2005-01-01", to: "2005-12-31", runs: 1 }));
  assert.deepEqual(cardsFor(sys("NM3566026", { older: { past } })), ["lead", "uranium", "fluoride"]);
  assert.deepEqual(weightiestFirst(past).map((v) => v.contaminant), ["Lead", "Uranium", "Fluoride", "Aluminum", "Copper, free", "Iron", "Manganese"]);
  // The lead and copper rule isn't one of the light ones, and a list without any stays as it is.
  const kept = ["Lead and copper (rule requirements)", "Coliform bacteria", "Uranium"].map((contaminant) => ({ ...past[0], contaminant }));
  assert.deepEqual(weightiestFirst(kept), kept);
});

t("a wholesaler comes after the systems that serve homes, and doesn't say it covers the ZIP code", () => {
  const both = (order: string[]) => bundle({ water: [sys("CA1210013", { population: 680 }), sys("CA1210004", { population: 41000 })],
    zctaWater: [{ zcta: "99559", systems: order.map((pwsid) => ({ pwsid, share: pwsid === "CA1210013" ? 1 : 0.19, match: "overlap" })) }] as unknown as ZctaWater[] });
  for (const order of [["CA1210013", "CA1210004"], ["CA1210004", "CA1210013"]]) assert.deepEqual(at(both(order)).water.map((w) => w.system.pwsid), ["CA1210004", "CA1210013"]);
  // Alone, it is still there.
  assert.deepEqual(at(both(["CA1210013"])).water.map((w) => w.system.pwsid), ["CA1210013"]);
  // On a map pick that both areas hold, too.
  const area = (pwsid: string) => ({ type: "Feature", properties: { pwsid }, geometry: { type: "Polygon", coordinates: [[[-162, 60], [-161, 60], [-161, 61], [-162, 61], [-162, 60]]] } });
  const pin = buildReport(both(["CA1210013", "CA1210004"]), { kind: "pin", lat: 60.8, lon: -161.7 }, { boundaries: { type: "FeatureCollection", features: [area("CA1210013"), area("CA1210004")] } as never });
  assert.deepEqual(pin.water.map((w) => [w.system.pwsid, !!w.atSpot]), [["CA1210004", true], ["CA1210013", true]]);
  for (const id of WHOLESALERS) assert.match(id, /^[A-Z]{2}\d{7}$/);
});

t("Lafayette, Louisiana, has its own water system first in its own ZIP codes", () => {
  const read = (n: string) => JSON.parse(readFileSync(`public/data/LA/${n}.json`, "utf8")).rows;
  const b = bundle({ zctas: read("zcta"), water: read("water-systems"), zctaWater: read("zcta-water") });
  for (const z of ["70501", "70503", "70506", "70507", "70508"]) assert.equal(at(b, z).water[0].system.pwsid, "LA1055017", z);
  // Where only a corner of the city reaches in, the town's own system stays ahead of it.
  assert.deepEqual(at(b, "70583").water.slice(0, 1).map((w) => w.system.pwsid), ["LA1055026"]);
  assert.ok(at(b, "70583").water.some((w) => w.system.pwsid === "LA1055017" && w.how === "zip_listed"));
});

t("a system isn't named on another one's land because their names are alike", () => {
  for (const [st, gone, there] of [
    ["AR", { AR0000204: ["72002", "72019", "72022", "72210"], AR0000257: ["72923", "72933", "72941"] }, { AR0000492: ["72002", "72019", "72022", "72210"], AR0001077: ["72923", "72933", "72941"], AR0000204: ["72576"], AR0000257: ["72536"] }],
    ["AZ", { AZ0413023: ["86326"] }, { AZ0413104: ["86326"], AZ0413105: ["86326"], AZ0413106: ["86326"], AZ0413023: ["86333"] }],
  ] as [string, Record<string, string[]>, Record<string, string[]>][]) {
    const ties = new Map((JSON.parse(readFileSync(`public/data/${st}/zcta-water.json`, "utf8")).rows as ZctaWater[]).map((r) => [r.zcta, r.systems.map((x) => x.pwsid)]));
    for (const [id, zips] of Object.entries(gone)) for (const z of zips) assert.ok(!ties.get(z)?.includes(id), `${id} is in ${z}`);
    for (const [id, zips] of Object.entries(there)) for (const z of zips) assert.ok(ties.get(z)?.includes(id), `${id} isn't in ${z}`);
  }
});

t("every new line on water is there in both languages", () => {
  for (const k of ["water_intro_county", "water_intro_county_across", "water_intro_sellers_few", "pin_no_zip", "pin_no_zip_plain", "no_zip_data", "water_share_seller"]) assert.notEqual(translate("es", k), translate("en", k));
});

t("the line above a list says 'tribal land' only when every system matched by hand was matched by it", () => {
  const w = (...ids: string[]) => ids.map((id) => ({ how: id.startsWith("m") ? "overlap" : "community", system: sys(id.replace("m", "")) })) as Parameters<typeof communityIntro>[0];
  assert.equal(communityIntro(w("090400001", "090400002", "mAZ0400001")), "water_intro_community_land");
  assert.equal(communityIntro(w("090400001", "AZ0400001")), "water_intro_community_mixed");
  assert.equal(communityIntro(w("AZ0400001", "m090400001")), "water_intro_community_town");
  assert.equal(communityIntro(w("NN0403008", "AZ0400001")), "water_intro_community");
  assert.notEqual(translate("es", "water_intro_community_mixed"), translate("en", "water_intro_community_mixed"));
});

t("a system matched by its name or an address only 'may' serve the ZIP, and says it may not reach your home", () => {
  for (const st of ["LA", "AK", "NM"]) addWords(st, JSON.parse(readFileSync(`content/states/${st}/words.json`, "utf8")));
  for (const [lang, may, not] of [["en", /may also serve/, /may not reach your home/], ["es", /Es posible que/, /Puede que no llegue a su casa/]] as const) {
    for (const k of ["water_missing_zip", "water_missing_zip_1"]) assert.match(translate(lang, k, {}, "LA"), may);
    assert.match(translate(lang, "water_community_town", { places: "X" }, "AK"), not);
    for (const k of ["who_town_match", "who_tribal_match"]) assert.doesNotMatch(translate(lang, k, {}, "NM"), /chapter/);
  }
  const tie = (JSON.parse(readFileSync("public/data/AZ/zcta-water.json", "utf8")).rows as ZctaWater[]).find((z) => z.zcta === "86028")!.systems.find((x) => x.pwsid === "AZ0401704")!;
  assert.match(translate("es", "water_community_town", { places: tie.places_es!.join(", ") }, "AZ"), /(al|el) Parque Nacional del Bosque Petrificado/);
});

console.log(`${n} headline tests passed`);
