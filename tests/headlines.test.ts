// Run: npx jiti tests/headlines.test.ts  (npm test does).
// The words on top of a part must not say "nothing" over what the state's own list says further down: open water notices, and the closest air monitor.
import { existsSync, readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { cardsFor, needsLook, pickActions } from "../src/lib/actions";
import { adviceLines, advisedSystems, firstThing, isFirmAdvice, namedIn, noticeAbove, pointsUp, sentences, systemNotices, yearlyAir } from "../src/lib/headlines";
import { hasSpanish } from "../src/lib/contaminants";
import { addWords, translate } from "../src/lib/i18n";
import { buildReport, communityIntro, COUNTY_MILES, milesBetween } from "../src/lib/lookup";
import { niceName } from "../src/lib/names";
import { recordsGap, STATES, whoseCopy } from "../src/lib/states";
import { asOpen, currentViolations, isOpen, stateLines, violationLines, weightiestFirst } from "../src/lib/violations";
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
  const listed = [fact("over_CA1000009", "water", {}), fact("failing_CA1000009", "water", {}), fact("failing_other_places", "water", {})];
  assert.deepEqual(Object.values(systemNotices(listed)).map((x) => x.en), ["en failing_CA1000009"]);
  assert.equal(systemNotices([...listed, fact("boil_CA1000009", "water", {})])["CA1000009"].en, "en boil_CA1000009");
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
t("a town's own system goes by the people who live in the town, where that says more than its land", () => {
  const zctas = [{ zcta: "39401", lat: 31.3, lon: -89.3, county_name: "X County" }] as unknown as Zcta[];
  const town = (people: number) => ({ pwsid: "MS0000002", match: "zip_listed", places: ["in Town"], places_es: ["en Town"], people });
  const b = (people: number) => bundle({ zctas, water: [sys("MS0000001"), sys("MS0000002"), sys("MS0000003")],
    zctaWater: [{ zcta: "39401", systems: [{ pwsid: "MS0000001", share: 0.23, match: "overlap" }, { pwsid: "MS0000003", share: 0.005, match: "overlap" }, town(people)] }] as unknown as ZctaWater[] });
  assert.deepEqual(at(b(0.7), "39401").water.map((w) => w.system.pwsid), ["MS0000002", "MS0000001"]);
  assert.deepEqual(at(b(0.1), "39401").water.map((w) => [w.system.pwsid, w.how]), [["MS0000001", "overlap"], ["MS0000002", "zip_listed"]]);
  // Where the map gives another one all of the land, the people still decide (AL).
  const all = b(1);
  Object.assign(all.zctaWater[0].systems[0], { share: 1 });
  assert.equal(at(all, "39401").water[0].system.pwsid, "MS0000002");
  // One that the map does have keeps its share of the land in the report.
  const drawn = b(0.7);
  Object.assign(drawn.zctaWater[0].systems[2], { match: "overlap", share: 0.02, places: undefined, places_es: undefined });
  assert.deepEqual(at(drawn, "39401").water.map((w) => [w.system.pwsid, w.how, w.share]), [["MS0000002", "overlap", 0.02], ["MS0000001", "overlap", 0.23]]);
});
t("a town where most of the ZIP area's people live comes before a rural system whose district covers more of the land", () => {
  const zctas = [{ zcta: "57401", lat: 45.46, lon: -98.49, county_name: "X County" }] as unknown as Zcta[];
  const b = (people: number) => bundle({ zctas, water: [sys("SD0000001"), sys("SD0000002")],
    zctaWater: [{ zcta: "57401", systems: [{ pwsid: "SD0000001", share: 0.97, match: "overlap" }, { pwsid: "SD0000002", share: 0.02, match: "overlap", people }] }] as unknown as ZctaWater[] });
  assert.deepEqual(at(b(0.9), "57401").water.map((w) => [w.system.pwsid, w.share]), [["SD0000002", 0.02], ["SD0000001", 0.97]]);
  assert.deepEqual(at(b(0.5), "57401").water.map((w) => w.system.pwsid), ["SD0000002", "SD0000001"]);
  assert.deepEqual(at(b(0.4), "57401").water.map((w) => w.system.pwsid), ["SD0000001", "SD0000002"]);
  // An outline on less than 1% of the land would only be named under the list. A town with most of the people isn't hidden like that.
  const small = (people?: number) => bundle({ zctas, water: [sys("SD0000001"), sys("SD0000002")], zctaWater: [{ zcta: "57401", systems: [{ pwsid: "SD0000001", share: 0.97, match: "overlap" }, { pwsid: "SD0000002", share: 0.004, match: "overlap", ...(people ? { people } : {}) }] }] as unknown as ZctaWater[] });
  assert.deepEqual(at(small(0.7), "57401").water.map((w) => w.system.pwsid), ["SD0000002", "SD0000001"]);
  assert.deepEqual(at(small(), "57401").water.map((w) => w.system.pwsid), ["SD0000001"]);
});
t("South Dakota: a base and a town of a shared name come first at home, and no ZIP code by address stands without its words", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/SD/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "SD", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Ellsworth has water of its own, and 57706 is the base. Two places are named Clear Lake: 57226 has the city.
  for (const [z, id] of [["57706", "SD4680004"], ["57719", "SD4600046"], ["57226", "SD4600092"], ["57401", "SD4600020"], ["57104", "SD4600294"]]) assert.equal(at(b, z).water[0].system.pwsid, id, z);
  const ties = rows("zcta-water") as ZctaWater[];
  for (const r of ties) for (const s of r.systems) assert.ok(s.match !== "zip_listed" || (s.places?.length && s.places_es?.length), `${s.pwsid} is in ${r.zcta} by its address alone`);
  // The company that runs these systems has its mail in Black Hawk; they are 15 to 32 miles away.
  for (const id of ["SD4602310", "SD4602212", "SD4602280"]) assert.ok(!ties.find((r) => r.zcta === "57718")?.systems.some((s) => s.pwsid === id), `${id} is in 57718`);
});
t("Wyoming: a base, a town and a tribal system come first at home, and where the records don't settle the order the report says so", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/WY/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "WY", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // F.E. Warren, Cheyenne, Fort Washakie, Ethete, Riverton, Torrington, Rock Springs, Jackson.
  for (const [z, id] of [["82005", "WY5680122"], ["82001", "WY5600011"], ["82009", "WY5600011"], ["82514", "085690003"], ["82510", "085690002"], ["82501", "WY5600047"], ["82240", "WY5600164"], ["83001", "WY5600213"]]) assert.equal(at(b, z).water[0].system.pwsid, id, z);
  assert.match(at(b, "82901").water[0].system.name, /ROCK SPRINGS, CITY OF/);
  const ties = rows("zcta-water") as ZctaWater[];
  for (const r of ties) for (const s of r.systems) assert.ok(s.match !== "zip_listed" || (s.places?.length && s.places_es?.length), `${s.pwsid} is in ${r.zcta} by its address alone`);
  // EPA's computer drew 20 spots of a system in Evanston around Jackson, 124 miles away.
  assert.ok(!ties.find((r) => r.zcta === "83001")!.systems.some((s) => s.pwsid === "WY5601019"));
  assert.deepEqual(ties.filter((r) => r.systems.some((s) => s.places?.[0].includes("may also serve homes"))).map((r) => r.zcta), ["82510", "82933", "83013"]);
});
t("Wyoming: advice on what to drink leads only where that system is, and every record that has a warning says what to do or where it stands", () => {
  const { notes } = JSON.parse(readFileSync("content/states/WY/state.json", "utf8")) as { notes: { en: string; es: string; heading?: { en: string }; systems?: string[]; zips?: string[]; action?: { priority: number; systems?: string[] } }[] };
  const ties = JSON.parse(readFileSync("public/data/WY/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  assert.equal(boxes.length, 2);
  for (const n of boxes) {
    const [id] = n.action!.systems!;
    assert.equal(n.action!.priority, -1);
    // The box stands in every ZIP code that lists the system, and in no other.
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => s.pwsid === id)).map((r) => r.zcta), n.zips);
    // What to do stands in full in the box and in the things to do, and the record points to the box.
    assert.ok([n, n.action as unknown as { en: string; es: string }].every((m) => /use bottled water/.test(m.en) && /use agua embotellada/.test(m.es)), id);
    assert.ok(notes.some((m) => m.systems?.includes(id) && /in the box above/.test(m.en) && /en el recuadro de arriba/.test(m.es)), id);
    // Nitrate and uranium get stronger when water is boiled, and the record doesn't show if the notice still stands.
    assert.match(n.en, /don't show if.*still stands.*Boiling makes/);
    assert.match(n.es, /No muestran si.*sigue vigente.*Hervir el agua/);
  }
});
t("Massachusetts: the system with the most people in the big towns comes first, and none is there by its office's address", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/MA/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "MA", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Boston, Worcester, Springfield, Lowell, Cambridge, Brockton, New Bedford, Fall River, Quincy, Lynn, Lawrence, Newton, Medford, Framingham, Haverhill, Raynham, Natick, Chicopee, Amherst.
  for (const [z, id] of [["02116", "MA3035000"], ["01602", "MA2348000"], ["01109", "MA1281000"], ["01852", "MA3160000"], ["02139", "MA3049000"], ["02301", "MA4044000"], ["02740", "MA4201000"], ["02721", "MA4095000"], ["02169", "MA3243000"], ["01902", "MA3163000"], ["01841", "MA3149000"], ["02459", "MA3207000"], ["02155", "MA3176000"], ["01701", "MA3100000"], ["01830", "MA3128000"], ["02767", "MA4245000"], ["01760", "MA3198000"], ["01020", "MA1061000"], ["01002", "MA1008000"]]) assert.equal(at(b, z).water[0].system.pwsid, id, z);
  // A system with no outline is in a ZIP code only by the town it serves: a person's row (pipeline-us/places/by_hand.csv), or one of these eight, whose number holds the state's own number for that town. Danvers also serves Middleton.
  const towns = ["MA1311002", "MA1124002", "MA1121011", "MA1249008", "MA1090000", "MA2226011", "MA3071000", "MA4318091"];
  for (const r of rows("zcta-water") as ZctaWater[]) for (const s of r.systems) assert.ok(s.match === "overlap" || s.places?.length || towns.includes(s.pwsid), `${s.pwsid} in ${r.zcta}`);
  // Systems that sell water to others, and six whose office is in another town, are in no ZIP code (pipeline-ma/ma_people.py).
  const tied = new Set((rows("zcta-water") as ZctaWater[]).flatMap((r) => r.systems.map((s) => s.pwsid)));
  for (const id of ["MA6000000", "MA1015006", "MA1225038", "MA2125025", "MA4300040", "MA4334092", "MA4296017"]) assert.ok(!tied.has(id), id);
});
t("Massachusetts: advice on what to drink leads only where that system is, and the system's own record points up to it in one short line", () => {
  type N = { en: string; es: string; section: string; url: string; heading?: object; systems?: string[]; zips?: string[]; fish?: { none: { zips: string[] }[] }; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const { notes } = JSON.parse(readFileSync("content/states/MA/state.json", "utf8")) as { notes: N[] };
  const ties = JSON.parse(readFileSync("public/data/MA/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  const kinds: [string[], RegExp, RegExp][] = [
    [["MA2037038", "MA3038020", "MA1150003"], /boil order since[^]*rolling boil for 1 minute[^]*or use bottled water/, /orden de hervir el agua desde[^]*borbotones por 1 minuto[^]*o use agua embotellada/],
    [["MA3295001"], /arsenic[^]*bottled water[^]*Don't boil it/, /arsénico[^]*agua embotellada[^]*No la hierva/],
    [["MA1074007", "MA4239051", "MA1124000"], /1 in 10 taps[^]*filter certified for lead, or bottled water[^]*Boiling doesn't help/, /1 de cada 10 llaves[^]*filtro certificado para plomo, o agua embotellada[^]*Hervir el agua no ayuda/],
    [["MA3056000", "MA4219000", "MA4245000", "MA2101000", "MA2037001", "MA2037002", "MA2037006", "MA2037007", "MA2037013", "MA2286018", "MA2002010", "MA3078001", "MA4145000", "MA4334078"], /six PFAS \(forever chemicals\) added together[^]*The state's limit for the six is 20[^]*Boiling doesn't help/, /seis PFAS \(químicos eternos\) sumados[^]*El límite del estado para los seis es 20[^]*Hervir no ayuda/],
  ];
  assert.deepEqual(boxes.flatMap((n) => n.action!.systems!).sort(), kinds.flatMap((k) => k[0]).sort());
  // The open orders lead.
  assert.deepEqual(boxes.slice(0, 3).map((n) => n.action!.systems![0]), kinds[0][0]);
  for (const n of boxes) {
    const ids = n.action!.systems!, [, en, es] = kinds.find((k) => k[0].includes(ids[0]))!;
    assert.equal(n.action!.priority, -1);
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => ids.includes(s.pwsid))).map((r) => r.zcta).sort(), n.zips, ids[0]);
    assert.match(n.en, en, ids[0]); assert.match(n.es, es, ids[0]);
    if (kinds[3][0].includes(ids[0])) { assert.match(n.action!.en, /not an order from the state/, ids[0]); assert.match(n.action!.es, /no una orden del estado/, ids[0]); }
    for (const id of ids) {
      const own = notes.filter((m) => m.systems?.includes(id));
      assert.equal(own.filter((m) => /in the box above/.test(m.en)).length, 1, id);
      for (const m of own) assert.doesNotMatch(m.en, /bottled/, id);
    }
  }
  // The state adds six PFAS together and EPA doesn't, so a note with a number for them says whose limit it is.
  for (const n of notes) if (/six PFAS/.test(n.en) && /\d parts per trillion/.test(n.en)) { assert.match(n.en, /The state's limit for the six is 20|the state's limit for the six is 20/); assert.match(n.es, /[Ee]l límite del estado para los seis es 20/); }
  // The notes about eating no fish hold the ZIP codes worked out from the map.
  const made = JSON.parse(readFileSync("pipeline-ma/fish-zips.json", "utf8")) as Record<string, string[]>;
  assert.deepEqual(notes.flatMap((n) => n.fish?.none.map((f) => [...f.zips].sort()) ?? []).sort(), Object.values(made).map((z) => [...z].sort()).sort());
  for (const n of notes.filter((m) => m.section === "fish" && /pregnant/.test(m.en))) assert.ok(!n.fish);
  for (const n of notes.filter((m) => m.fish)) assert.match(n.en, /no one should eat/);
});
t("South Carolina: the system with the most people in the big towns comes first, and none is there by its office's address", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/SC/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "SC", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Charleston, North Charleston, Columbia, Greenville, Spartanburg, Florence, Sumter, Myrtle Beach, Rock Hill, Anderson, Aiken, Gaffney, Winnsboro, Beaufort, Hilton Head, Mount Pleasant, Orangeburg, Greenwood.
  for (const [z, id] of [["29401", "SC1010001"], ["29405", "SC1010001"], ["29201", "SC4010001"], ["29601", "SC2310001"], ["29301", "SC4210001"], ["29501", "SC2110001"], ["29150", "SC4310001"], ["29577", "SC2610001"], ["29730", "SC4610002"], ["29621", "SC0410012"], ["29801", "SC0210001"], ["29340", "SC1110001"], ["29180", "SC2010001"], ["29902", "SC0720003"], ["29928", "SC0720001"], ["29464", "SC1010002"], ["29115", "SC3810001"], ["29646", "SC2410001"]] as const) assert.equal(at(b, z).water[0].system.pwsid, id, z);
});
t("South Carolina: advice on what to drink leads only where that system is, and the system's own record points up to it in one short line", () => {
  type N = { en: string; es: string; section: string; url: string; heading?: object; systems?: string[]; zips?: string[]; fish?: { none: { zips: string[] }[] }; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const { notes } = JSON.parse(readFileSync("content/states/SC/state.json", "utf8")) as { notes: N[] };
  const ties = JSON.parse(readFileSync("public/data/SC/zcta-water.json", "utf8")).rows as ZctaWater[];
  // One box isn't about a whole system: a boil notice on part of one street in Columbia, which the news reported and we couldn't confirm has ended.
  const street = notes.filter((n) => n.action?.systems?.includes("SC4010001"));
  assert.equal(street.length, 1);
  assert.deepEqual(street[0].zips, ["29205", "29206", "29209"]);
  assert.match(street[0].en, /We could not confirm if it has ended, as of [A-Z][a-z]+ \d+, 202\d\. Ask Columbia Water: 803-545-3300\.[^]*boil it hard for 1 minute[^]*not about the rest of the city/);
  assert.match(street[0].es, /No pudimos confirmar si ya terminó[^]*803-545-3300[^]*hierva el agua a borbotones por 1 minuto[^]*no es sobre el resto de la ciudad/i);
  const boxes = notes.filter((n) => n.heading && n !== street[0]);
  const kinds: [string[], RegExp, RegExp][] = [
    [["SC1110001", "SC1120002", "SC1120004", "SC2010001", "SC3250019", "SC3250013", "SC0450007", "SC3420002", "SC4050004", "SC4660105", "SC3250054"], /20\d\d[^]*forever chemical[^]*The federal limit is 4 for each, but it doesn't apply yet[^]*bottled water, or a filter certified to reduce PFAS[^]*Boiling doesn't help/, /20\d\d[^]*químicos? eternos?[^]*El límite federal es 4 para cada uno, pero todavía no se aplica[^]*agua embotellada, o un filtro certificado para reducir PFAS[^]*Hervir[^]*no ayuda/],
    [["SC3250002", "SC1550002", "SC3850004"], /1 in 10[^]*The action level is 15[^]*filter certified for lead, or bottled water[^]*Boiling doesn't help/, /1 de cada 10[^]*El nivel de acción es 15[^]*filtro certificado para plomo, o agua embotellada[^]*Hervir el agua no ayuda/],
  ];
  assert.deepEqual(boxes.flatMap((n) => n.action!.systems!).sort(), kinds.flatMap((k) => k[0]).sort());
  for (const n of boxes) {
    const ids = n.action!.systems!, [, en, es] = kinds.find((k) => k[0].includes(ids[0]))!;
    assert.equal(n.action!.priority, -1);
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => ids.includes(s.pwsid))).map((r) => r.zcta).sort(), n.zips, ids[0]);
    assert.match(n.en, en, ids[0]); assert.match(n.es, es, ids[0]);
    if (kinds[0][0].includes(ids[0])) { assert.match(n.action!.en, /not an order from the state/, ids[0]); assert.match(n.action!.es, /no una orden del estado/, ids[0]); }
    for (const id of ids) {
      const own = notes.filter((m) => m.systems?.includes(id));
      assert.equal(own.filter((m) => /in the box above/.test(m.en)).length, 1, id);
      for (const m of own) assert.doesNotMatch(m.en, /bottled/, id);
    }
  }
  // The notes about eating no fish hold the ZIP codes worked out from the map, and the stricter advice for some people stays out of the box at the top.
  for (const n of notes.filter((m) => m.section === "fish" && /pregnant/.test(m.en))) assert.ok(!n.fish);
  for (const n of notes.filter((m) => m.fish)) assert.match(n.en, /no one should eat/);
});
t("Iowa: the city's own system comes first where EPA's outline covers only a sliver of the town, and its tribal system is listed", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/IA/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "IA", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  for (const [z, id] of [["50309", "IA7727031"], ["51101", "IA9778054"], ["50112", "IA7930008"], ["50144", "IA2742076"], ["52401", "IA5715093"], ["52531", "IA6803010"], ["50701", "IA0790074"], ["51053", "IA8156028"]]) assert.equal(at(b, z).water[0].system.pwsid, id, z);
  assert.ok(at(b, "52339").water.some((w) => w.system.pwsid === "070000003"));
});
t("Iowa: nitrate advice never says to boil, what EPA's file lacks is said, and nothing reads as a clean bill", () => {
  type N = { en: string; es: string; section: string; heading?: object; systems?: string[]; zips?: string[]; some_none?: true; fish?: object; action?: { en: string; es: string; systems?: string[] } };
  const S = JSON.parse(readFileSync("content/states/IA/state.json", "utf8")) as { notes: N[]; fish_list: { read?: string } };
  const { notes } = S;
  const ties = JSON.parse(readFileSync("public/data/IA/zcta-water.json", "utf8")).rows as ZctaWater[];
  const water = JSON.parse(readFileSync("public/data/IA/water-systems.json", "utf8")).rows as WaterSystem[];
  const limits = water.filter((s) => s.over);
  const boxes = notes.filter((n) => n.heading);
  const nitrate = ["IA2525010", "IA1222044", "IA8156028"], lead = ["IA1603005", "IA7709395", "IA4875050", "IA3759031"];
  assert.deepEqual(boxes.flatMap((n) => n.action!.systems!), [...nitrate, ...lead]);
  assert.deepEqual(water.filter((s) => s.lead_copper?.lead_above_action).map((s) => s.pwsid).sort(), [...lead].sort());
  for (const n of boxes) {
    const id = n.action!.systems![0];
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => s.pwsid === id)).map((r) => r.zcta), n.zips);
    if (!nitrate.includes(id)) continue;
    assert.match(n.en, /not to boil it/); assert.match(n.es, /no la hierva/); assert.match(n.action!.en, /Never boil it/); assert.match(n.action!.es, /Nunca la hierva/);
  }
  // Iowa files nitrate by the month, which the limits file doesn't take. Any system with one from the newest quarter in EPA's file has a box of its own.
  assert.deepEqual(water.filter((s) => s.violations_5y.some((v) => /^nitr/i.test(v.contaminant) && v.end >= "2026-04-01")).map((s) => s.pwsid).sort(), [...nitrate].sort());
  assert.equal(limits.length, 4);
  for (const l of limits) assert.ok(ties.some((r) => r.systems.some((s) => s.pwsid === l.pwsid)), l.pwsid);
  // A line about boil orders never stands with nitrate advice.
  for (const n of notes) assert.ok(!(/rolling boil|boil hard/i.test(n.en) && /nitrate/i.test(n.en)), n.en);
  assert.ok(notes.some((n) => /missing 10 health violations.*We did not compare earlier years/.test(n.en) && /Le faltaban 10 infracciones.*No comparamos los años anteriores/.test(n.es)));
  assert.ok(notes.some((n) => /36 nitrate violations.*other 26/.test(n.en) && /36 infracciones por nitrato.*Las otras 26/.test(n.es)));
  assert.ok(notes.some((n) => /^Manganese.*That doesn't mean none was found/.test(n.en) && /^El manganeso.*Eso no quiere decir que no se haya encontrado/.test(n.es)));
  // No fish advice here is "eat none" for everyone, so nothing goes in the green box.
  assert.ok(S.fish_list.read); assert.equal(notes.filter((n) => n.fish).length, 0); assert.equal(notes.filter((n) => n.some_none).length, 1);
  assert.doesNotMatch(JSON.stringify(notes), /Upper Iowa/);
  const dm = water.find((s) => s.pwsid === "IA7727031")!;
  assert.equal(dm.violations_5y.length, 0); assert.ok(!notes.some((n) => /Des Moines/.test(n.en)));
  const words = JSON.parse(readFileSync("content/states/IA/words.json", "utf8")) as { en: Record<string, string>; es: Record<string, string> };
  assert.match(words.en.boil_notices_note, /can't tell you if there is.*nothing here means there is none/); assert.match(words.es.boil_notices_note, /no puede decirle si hay una.*nada de aquí quiere decir que no la haya/);
  assert.equal(ties.filter((r) => r.systems.length).length, 922); assert.equal(JSON.parse(readFileSync("public/data/IA/zcta.json", "utf8")).rows.length, 970);
});
t("what Iowa's own report lists and EPA's file doesn't have is shown, with the state as the source, and never as fixed", () => {
  const rows = JSON.parse(readFileSync("public/data/IA/water-systems.json", "utf8")).rows as WaterSystem[];
  const has = rows.filter((r) => r.state_reports);
  assert.deepEqual(has.map((r) => [r.pwsid, r.state_reports!.violations.length]).sort(), [["IA2742076", 8], ["IA7709601", 1], ["IA7950097", 1]]);
  const at = (id: string) => stateLines(rows.find((r) => r.pwsid === id)!);
  assert.deepEqual(at("IA2742076").map((l) => [l.contaminant, l.begin, l.end, l.now]), [["Haloacetic acids (disinfection byproduct)", "2025-01-01", "2025-12-31", true]]);
  assert.deepEqual(at("IA7950097").map((l) => [l.end, l.now]), [["2025-01-30", false]]);
  assert.deepEqual(at("IA7709601").map((l) => [l.end, l.now]), [["2025-09-30", false]]);
  assert.ok(needsLook(rows.find((r) => r.pwsid === "IA2742076")!, "2026-09-30")); // Leon must not read as a clean record
  for (const r of has) {
    assert.equal(r.state_reports!.notice, true);
    assert.ok(r.state_reports!.reports.every((x) => x.url.startsWith("https://www.iowadnr.gov/")));
    for (const v of r.state_reports!.violations) assert.ok(hasSpanish(v.contaminant) && !r.violations_5y.some((e) => e.contaminant === v.contaminant && e.begin === v.begin), `${r.pwsid} ${v.begin}`);
  }
  for (const lang of ["en", "es"] as const) for (const k of ["state_vio_note_notice", "state_vio_note_notice_one"] as const) assert.match(translate(lang, k), lang === "en" ? /notice of violation.*no date/ : /aviso de infracción.*ninguna fecha/);
});
t("North Dakota: the city's own system comes first, even where EPA's outline covers only a small part of town", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/ND/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "ND", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  for (const [z, id] of [["58102", "ND0900336"], ["58201", "ND1800410"], ["58203", "ND1800410"], ["58501", "ND0800080"], ["58701", "ND5100660"], ["58078", "ND0900999"], ["58324", "ND4800152"], ["58329", "ND4000277"]]) assert.equal(at(b, z).water[0].system.pwsid, id, z);
  // `rank` is that order. Without it, the share of people inside each outline decides.
  const zctas = [{ zcta: "58000", lat: 47, lon: -97, county_name: "X County" }] as unknown as Zcta[];
  const tie = (rank: object) => bundle({ zctas, water: [sys("ND0000001"), sys("ND0000002")], zctaWater: [{ zcta: "58000", systems: [{ pwsid: "ND0000001", share: 0.9, match: "overlap", inside: 0.8 }, { pwsid: "ND0000002", share: 0.1, match: "overlap", inside: 0.1, ...rank }] }] as unknown as ZctaWater[] });
  assert.deepEqual(at(tie({}), "58000").water.map((w) => w.system.pwsid), ["ND0000001", "ND0000002"]);
  assert.deepEqual(at(tie({ rank: 1 }), "58000").water.map((w) => w.system.pwsid), ["ND0000002", "ND0000001"]);
});
t("North Dakota: one box, old fish advice says its date, and what isn't in the report is said", () => {
  type N = { en: string; es: string; section: string; heading?: object; advice?: true; systems?: string[]; zips?: string[]; some_none?: true; fish?: { as_of: string }; action?: { en: string; es: string; systems?: string[] } };
  const S = JSON.parse(readFileSync("content/states/ND/state.json", "utf8")) as { notes: N[]; fish_list: { url: string; read?: string } };
  const { notes } = S;
  const ties = JSON.parse(readFileSync("public/data/ND/zcta-water.json", "utf8")).rows as ZctaWater[];
  const water = JSON.parse(readFileSync("public/data/ND/water-systems.json", "utf8")).rows as { pwsid: string; lead_copper?: { lead_above_action?: boolean } }[];
  const boxes = notes.filter((n) => n.heading);
  assert.deepEqual(boxes.flatMap((n) => n.action!.systems!), ["ND4800152"]);
  assert.deepEqual(water.filter((s) => s.lead_copper?.lead_above_action).map((s) => s.pwsid), ["ND4800152"]);
  assert.deepEqual(ties.filter((r) => r.systems.some((s) => s.pwsid === "ND4800152")).map((r) => r.zcta), boxes[0].zips);
  assert.match(boxes[0].action!.en, /This advice is ours/); assert.match(boxes[0].action!.es, /Este consejo es nuestro/);
  // Emerado's order ended June 12, 2026 by a news report. The page says who said so and that we haven't checked.
  const em = notes.find((n) => n.systems?.includes("ND1800311"))!;
  assert.equal(em.advice, undefined); assert.match(em.en, /News reports say the order ended on June 12/); assert.match(em.en, /We haven't checked with the city/); assert.match(em.es, /Las noticias dicen que la orden terminó el 12 de junio/);
  // Every line that gives the state's fish advice gives its date, in both languages.
  const fish = notes.filter((n) => n.section === "fish" && /the state says/i.test(n.en));
  assert.equal(fish.length, 6);
  for (const n of fish) { assert.match(n.en, /July 2003, and we found nothing newer/); assert.match(n.es, /julio de 2003, y no encontramos nada más nuevo/); }
  for (const n of notes.filter((x) => x.fish)) assert.equal(n.fish!.as_of, "2003-07");
  // Advice for some people only never goes in the green box as advice for everyone.
  assert.equal(notes.filter((n) => n.fish).length, 3);
  for (const n of notes.filter((x) => x.some_none && !x.fish)) assert.doesNotMatch(n.en, /no one should eat/i);
  assert.ok(notes.some((n) => /doesn't show oil and gas wells.*that doesn't mean nothing is there/.test(n.en) && /no muestra los pozos de petróleo y gas.*no quiere decir que no haya nada/.test(n.es)));
  assert.ok(notes.some((n) => /on tribal land.*EPA checks them, not the state/.test(n.en)));
  const words = JSON.parse(readFileSync("content/states/ND/words.json", "utf8")) as { en: Record<string, string>; es: Record<string, string> };
  assert.match(words.en.boil_notices_note, /can't tell you if there is one.*nothing here means there is none/); assert.match(words.es.boil_notices_note, /no puede decirle si hay una.*nada de aquí quiere decir que no la haya/);
  assert.equal(ties.filter((r) => r.systems.length).length, 363); assert.equal(JSON.parse(readFileSync("public/data/ND/zcta.json", "utf8")).rows.length, 388);
});
t("Minnesota: the system with the most people comes first", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/MN/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "MN", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  const sys = rows("water-systems") as { pwsid: string; name: string }[];
  for (const [z, name] of [["55401", /^Minneapolis/], ["55101", /^Saint Paul Regional/], ["55125", /^Woodbury/], ["55077", /^Inver Grove Heights/], ["55033", /^Hastings/], ["55068", /^Rosemount/], ["55021", /^Faribault/], ["56387", /^Waite Park/], ["55802", /^Duluth/], ["55901", /^Rochester/], ["56301", /^Saint Cloud/], ["56001", /^Mankato/], ["56560", /^Moorhead/], ["55337", /^Burnsville/], ["56601", /^Bemidji/], ["55912", /^Austin/]] as const) {
    const first = at(b, z).water[0].system.pwsid;
    assert.match(sys.find((s) => s.pwsid === first)!.name, name, z);
  }
});
t("Minnesota: advice on what to drink leads only where that system is, and an unread lake never reads as no warning", () => {
  type N = { en: string; es: string; section: string; heading?: object; advice?: true; systems?: string[]; zips?: string[]; some_none?: true; newer_under?: string[]; fish?: { none: { zips: string[] }[] }; action?: { en: string; es: string; systems?: string[] } };
  const S = JSON.parse(readFileSync("content/states/MN/state.json", "utf8")) as { notes: N[]; fish_list: { url: string; read?: string } };
  const { notes } = S;
  const ties = JSON.parse(readFileSync("public/data/MN/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  const LEAD = ["MN1660002", "MN1760008", "MN1860019", "MN1080008", "MN1730022", "MN1650009", "MN1500021"];
  // Hastings and Waite Park for PFAS, by each city's own newer report. The other seven are over 15 for lead.
  assert.deepEqual(boxes.flatMap((n) => n.action!.systems!), ["MN1190012", "MN1730039", ...LEAD]);
  for (const n of boxes) {
    const ids = n.action!.systems!;
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => ids.includes(s.pwsid))).map((r) => r.zcta).sort(), [...n.zips!].sort());
    assert.match(n.action!.en, /Boiling doesn't/); assert.match(n.action!.es, /Hervir/);
    assert.match(n.action!.en, /This advice is ours/); assert.match(n.action!.es, /Este consejo es nuestro/);
    for (const id of ids) assert.equal(notes.filter((m) => m.systems?.includes(id) && /in the box above/.test(m.en)).length, 1, id);
  }
  const water = JSON.parse(readFileSync("public/data/MN/water-systems.json", "utf8")).rows as { pwsid: string; lead_copper?: { lead_90th_ppb?: number | null } }[];
  assert.deepEqual(water.filter((s) => (s.lead_copper?.lead_90th_ppb ?? 0) > 15).map((s) => s.pwsid).sort(), [...LEAD].sort());
  // The city's newer averages are both under the limits, and the page still says EPA lists it.
  const igh = notes.find((n) => n.systems?.includes("MN1190014"))!;
  assert.deepEqual(igh.newer_under, ["radium", "alpha"]); assert.match(igh.en, /3\.1 for radium and 12\.2 for gross alpha.*EPA's file/);
  const words = JSON.parse(readFileSync("content/states/MN/words.json", "utf8")) as { en: Record<string, string>; es: Record<string, string> };
  assert.match(words.en.pfas_state, /yearly average.*until 2029.*One sample over 4 isn't a violation/); assert.match(words.es.pfas_state, /promedio del año.*hasta 2029.*no es una infracción/);
  // No PFAS line may call one sample a violation, or the state's guide numbers a limit.
  for (const n of notes) if (/PFAS|PFOA|PFOS/.test(n.en)) { assert.doesNotMatch(n.en.replace(/one sample over 4 isn't a violation/gi, ""), /violat/i); assert.doesNotMatch(n.es.replace(/no es una infracción/gi, ""), /infracci/i); }
  assert.ok(notes.some((n) => /Public water systems are not required to meet HBVs/.test(n.en)));
  assert.match(words.en.boil_notices_note, /can't tell you if there is a notice.*nothing here means there is none/); assert.match(words.es.boil_notices_note, /no puede decirle si hay un aviso.*nada de aquí quiere decir que no lo haya/);
  for (const n of notes) assert.doesNotMatch(n.en, /no (active )?(boil|do-not-drink|water) (water )?(orders|notices|advisories)/i);
  assert.ok(notes.some((n) => /returned to compliance/.test(n.en) && /That doesn't show if the water got better/.test(n.en) && /Eso no muestra si el agua mejoró/.test(n.es)));
  assert.ok(notes.some((n) => /tribal land. EPA checks them, not the state.*six have a violation that is still open/.test(n.en)));
  assert.equal(ties.filter((r) => r.systems.length).length, 773); assert.equal(JSON.parse(readFileSync("public/data/MN/zcta.json", "utf8")).rows.length, 881);
  // Lake-by-lake advice sits only in LakeFinder, which no script may read, so the page may not say the list was read.
  assert.equal(S.fish_list.read, undefined);
  assert.ok(notes.some((n) => n.section === "fish" && !n.zips && /LakeFinder.*that doesn't mean there is none/.test(n.en) && /LakeFinder.*eso no quiere decir que no haya uno/.test(n.es)));
  const all = notes.filter((n) => n.fish);
  assert.equal(all.length, 5);
  for (const n of all) { assert.match(n.en, /The state says no one should eat/); assert.match(n.es, /El estado dice que nadie coma/); }
  // Advice for some people only never goes in the green box as advice for everyone.
  for (const n of notes.filter((x) => x.some_none && !x.fish)) assert.doesNotMatch(n.en, /no one should eat/i);
});
t("Delaware: the system with the most people comes first", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/DE/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "DE", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  const sys = rows("water-systems") as { pwsid: string; name: string }[];
  for (const [z, name] of [["19801", /^WILMINGTON/], ["19711", /^NEWARK/], ["19702", /^ARTESIAN/], ["19720", /^ARTESIAN/], ["19808", /^ARTESIAN/], ["19901", /^DOVER/], ["19947", /^GEORGETOWN/], ["19958", /^LEWES/], ["19963", /^MILFORD/], ["19971", /^REHOBOTH BEACH/], ["19977", /^SMYRNA/]] as const) {
    const first = at(b, z).water[0].system.pwsid;
    assert.match(sys.find((s) => s.pwsid === first)!.name.toUpperCase(), name, z);
  }
});
t("Delaware: advice on what to drink leads only where that system is, and nothing calls one PFAS sample a violation", () => {
  type N = { en: string; es: string; section: string; heading?: object; systems?: string[]; zips?: string[]; some_none?: true; fish?: object; action?: { en: string; es: string; systems?: string[] } };
  const S = JSON.parse(readFileSync("content/states/DE/state.json", "utf8")) as { notes: N[]; fish_list: { read?: string } };
  const { notes } = S;
  const ties = JSON.parse(readFileSync("public/data/DE/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  // One for PFAS, one for lead. Fish Hook is over the nitrate limit in its newest quarter and gets the shared box.
  assert.deepEqual(boxes.flatMap((n) => n.action!.systems!), ["DE0000592", "DE0000602"]);
  for (const n of boxes) {
    const ids = n.action!.systems!;
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => ids.includes(s.pwsid))).map((r) => r.zcta).sort(), [...n.zips!].sort());
    assert.match(n.action!.en, /Boiling doesn't/); assert.match(n.action!.es, /Hervir/);
    assert.match(n.action!.en, /This advice is ours/); assert.match(n.action!.es, /Este consejo es nuestro/);
    for (const id of ids) assert.ok(notes.some((m) => m.systems?.includes(id) && /in the box above/.test(m.en)), id);
  }
  const water = JSON.parse(readFileSync("public/data/DE/water-systems.json", "utf8")).rows as { pwsid: string; lead_copper?: { lead_90th_ppb?: number | null } }[];
  assert.deepEqual(water.filter((s) => (s.lead_copper?.lead_90th_ppb ?? 0) > 15).map((s) => s.pwsid), ["DE0000602"]);
  // Newark and Artesian: their own newer reports read far lower than EPA's tests, and each line gives both. Veolia: the tests are older than the filter.
  assert.ok(notes.some((n) => n.systems?.includes("DE0000630") && /in 2024 and 2025 found no PFAS/.test(n.en) && /en 2024 y 2025 no encontraron PFAS/.test(n.es)));
  // The levels behind EPA's violations stand on the violation lines (tests/levels.test.ts), so no note repeats them.
  assert.ok(!notes.some((n) => /levels? behind/.test(n.en)));
  assert.ok(notes.some((n) => n.systems?.includes("DE0000552") && /22\.2.*2\.28/.test(n.en) && /22\.2.*2\.28/.test(n.es)));
  for (const id of ["DE0000564"]) assert.ok(notes.some((n) => n.systems?.includes(id) && /the tests are older than the filter/.test(n.en) && /las pruebas son de antes del filtro/.test(n.es)), id);
  const words = JSON.parse(readFileSync("content/states/DE/words.json", "utf8")) as { en: Record<string, string>; es: Record<string, string> };
  assert.match(words.en.pfas_state, /yearly average.*until 2029.*One sample over 4 isn't a violation/); assert.match(words.es.pfas_state, /promedio del año.*hasta 2029.*no es una infracción/);
  for (const n of notes) if (/PFAS|PFOA|PFOS/.test(n.en)) { assert.doesNotMatch(n.en, /violat/i); assert.doesNotMatch(n.es, /infracci/i); }
  // The city of New Castle's number for August 2026 was never read at its source.
  assert.doesNotMatch(JSON.stringify([notes, words]), /\b78 (parts|partes|ppt)/);
  // The state's page of notices stops in 2020 and may never read as "no notices".
  assert.match(words.en.boil_notices_note, /both from August 2020.*can't tell you if there is a notice/); assert.match(words.es.boil_notices_note, /agosto de 2020.*no puede decirle si hay un aviso/);
  for (const n of notes) assert.doesNotMatch(n.en, /no (active )?(boil|do-not-drink|water) (water )?(orders|notices|advisories)/i);
  assert.ok(notes.some((n) => /returned to compliance/.test(n.en) && /That doesn't show if the water got better/.test(n.en)));
  // Fish: no row tells every adult to eat none, so nothing goes in the green box. Three groups of rows tell some people to eat none.
  assert.equal(S.fish_list.read, "2026-12-30");
  assert.equal(notes.filter((n) => n.fish).length, 0);
  assert.equal(notes.filter((n) => n.some_none).length, 3);
  assert.equal(notes.filter((n) => n.section === "fish" && /one meal a year/.test(n.en)).length, 5);
  for (const n of notes.filter((x) => x.section === "fish" && x.zips)) assert.match(n.en, /dated August 27, 2025/);
});
t("New Hampshire: the system with the most people in the towns with city water comes first", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/NH/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "NH", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  const sys = rows("water-systems") as { pwsid: string; name: string }[];
  for (const [z, name] of [["03101", /^MANCHESTER/], ["03801", /^PORTSMOUTH/], ["03301", /^CONCORD/], ["03051", /^HUDSON/], ["03748", /^ENFIELD/], ["03820", /^DOVER/], ["03060", /^PENNICHUCK/], ["03431", /^KEENE/], ["03079", /^SALEM/], ["03038", /^DERRY/], ["03246", /^LACONIA/], ["03570", /^BERLIN/], ["03833", /^EXETER/], ["03561", /^LITTLETON/], ["03743", /^CLAREMONT/]] as const) {
    const first = at(b, z).water[0].system.pwsid;
    assert.match(sys.find((s) => s.pwsid === first)!.name.toUpperCase(), name, z);
  }
});
t("New Hampshire: advice on what to drink leads only where that system is, and the state's notices never read as none", () => {
  type N = { en: string; es: string; section: string; heading?: object; counties?: string[]; systems?: string[]; zips?: string[]; some_none?: true; fish?: { none?: { zips?: string[] }[] }; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const S = JSON.parse(readFileSync("content/states/NH/state.json", "utf8")) as { notes: N[]; fish_list: { url: string; read?: string } };
  const { notes } = S;
  const ties = JSON.parse(readFileSync("public/data/NH/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading && n.action?.systems);
  // Two of the state's orders are for places that aren't in EPA's list here, so each has a box by ZIP code.
  assert.deepEqual(notes.filter((n) => n.heading && !n.action?.systems).map((n) => (n as { about?: string[] }).about), [["NH0493030"], ["NH1048120"]]);
  // Four for uranium, one for arsenic, 25 for lead. A system over a limit in its newest quarter gets the shared advice box.
  assert.equal(boxes.length, 30);
  assert.deepEqual(boxes.slice(0, 5).flatMap((n) => n.action!.systems!), ["NH0751010", "NH0862030", "NH1461010", "NH0594010", "NH1932240"]);
  for (const n of boxes) {
    const ids = n.action!.systems!;
    assert.ok(n.zips!.length, ids.join());
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => ids.includes(s.pwsid))).map((r) => r.zcta).sort(), [...n.zips!].sort());
    assert.match(n.action!.en, /Boiling (the tap water )?doesn't/); assert.match(n.action!.es, /Hervir/);
    assert.match(n.action!.en, /This advice is ours/); assert.match(n.action!.es, /Este consejo es nuestro/);
    for (const id of ids) assert.ok(notes.some((m) => m.systems?.includes(id) && /in the box above/.test(m.en)), id);
  }
  // Every system with a lead test over 15 from 2021 or later has a box. An older one has a line that says not to read it as today's number.
  const water = JSON.parse(readFileSync("public/data/NH/water-systems.json", "utf8")).rows as { pwsid: string; lead_copper?: { lead_90th_ppb?: number | null; period_end?: string } }[];
  const over = water.filter((s) => (s.lead_copper?.lead_90th_ppb ?? 0) > 15), boxed = boxes.slice(5).flatMap((n) => n.action!.systems!);
  assert.deepEqual(over.filter((s) => s.lead_copper!.period_end! >= "2021").map((s) => s.pwsid).sort(), [...boxed].sort());
  for (const s of over.filter((x) => x.lead_copper!.period_end! < "2021")) assert.ok(notes.some((n) => n.systems?.includes(s.pwsid) && /Don't read it as today's number/.test(n.en)), s.pwsid);
  // The state's four notices, read by hand. They aren't in EPA's file of places where people live, so each shows by ZIP code.
  for (const [zip, name] of [["03576", /T and T Mobile Home Park/], ["03590", /T and T Mobile Home Park/], ["03844", /153 Lafayette Road/], ["03820", /Miss Pattys/], ["03087", /CET Tech/]] as const)
    assert.ok(notes.some((n) => n.zips?.includes(zip) && name.test(n.en) && /We read the list on December 30, 2026/.test(n.en) && /Leímos la lista el 30 de diciembre de 2026/.test(n.es)), zip);
  for (const n of notes) assert.doesNotMatch(n.en, /no (active )?(boil|do-not-drink|water) (water )?(orders|notices|advisories)/i);
  // Lead results are mostly the high ones here, so nothing may count them for the whole state.
  for (const n of notes) assert.doesNotMatch(n.en, /\d+ (of \d+ )?(water )?systems.*lead/i);
  assert.ok(notes.some((n) => /returned to compliance/.test(n.en) && /That doesn't show if the water got better/.test(n.en)));
  // The state's four PFAS limits were never read on a state page, so the numbers aren't given.
  const words = JSON.parse(readFileSync("content/states/NH/words.json", "utf8")) as { en: Record<string, string>; es: Record<string, string> };
  for (const l of ["en", "es"] as const) assert.doesNotMatch(words[l].pfas_state, /\b(11|12|15|18)\b/);
  // Fish: the sheet is from 2021 and one part of the page wasn't read, so the page may not say the whole list was.
  assert.equal(S.fish_list.read, undefined);
  const none = notes.filter((n) => n.fish?.none);
  assert.deepEqual(none.map((n) => [...n.zips!].sort()), [["03570", "03581"], ["03055"], ["03801", "03842", "03854", "03862", "03870", "03874"]]);
  assert.equal(notes.filter((n) => n.some_none).length, 9);
  for (const n of notes.filter((x) => x.section === "fish" && x.zips)) assert.match(n.en, /dated 2021/);
  assert.ok(notes.some((n) => n.section === "fish" && !n.zips && /PFAS in Fish/.test(n.en) && /haven't checked/.test(n.en)));
});
t("Utah: the system with the most people in the towns with city water comes first", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/UT/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "UT", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  const sys = rows("water-systems") as { pwsid: string; name: string }[];
  for (const [z, name] of [["84101", /^SALT LAKE CITY/], ["84720", /^CEDAR CITY/], ["84321", /^LOGAN/], ["84060", /^PARK CITY/], ["84784", /^HILDALE/], ["84770", /^ST\. GEORGE/], ["84604", /^PROVO/], ["84057", /^OREM/], ["84532", /^MOAB/], ["84078", /VERNAL|ASHLEY|MAESER/], ["84501", /^PRICE/], ["84302", /^BRIGHAM/], ["84107", /^MURRAY/], ["84640", /^LYNNDYL/]] as const) {
    const first = at(b, z).water[0].system.pwsid;
    assert.match(sys.find((s) => s.pwsid === first)!.name.toUpperCase(), name, z);
  }
});
t("Utah: advice on what to drink leads only where that system is, and the state isn't credited with more than it says", () => {
  type N = { en: string; es: string; section: string; heading?: object; counties?: string[]; systems?: string[]; zips?: string[]; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const S = JSON.parse(readFileSync("content/states/UT/state.json", "utf8")) as { notes: N[]; fish_list: { url: string; read?: string } };
  const { notes } = S;
  const ties = JSON.parse(readFileSync("public/data/UT/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  // Two for lead, one for PFAS, one for arsenic. A system over a limit in its newest quarter gets the shared advice box.
  assert.deepEqual(boxes.flatMap((n) => n.action!.systems!), ["UTAH14008", "UTAH29124", "UTAH27006", "UTAH26043"]);
  for (const n of boxes) {
    const ids = n.action!.systems!;
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => ids.includes(s.pwsid))).map((r) => r.zcta).sort(), [...n.zips!].sort());
    assert.match(n.action!.en, /Boiling doesn't/); assert.match(n.action!.es, /Hervir/);
    assert.match(n.action!.en, /This advice is ours/); assert.match(n.action!.es, /Este consejo es nuestro/);
    for (const id of ids) assert.equal(notes.filter((m) => m.systems?.includes(id) && /in the box above/.test(m.en)).length, 1, id);
  }
  // Every system with lead over 15 in its newest test has a box, and none is over for copper.
  const water = JSON.parse(readFileSync("public/data/UT/water-systems.json", "utf8")).rows as { pwsid: string; lead_copper?: { lead_90th_ppb?: number | null; copper_above_action?: boolean } }[];
  assert.deepEqual(water.filter((s) => (s.lead_copper?.lead_90th_ppb ?? 0) > 15).map((s) => s.pwsid).sort(), ["UTAH14008", "UTAH29124"]);
  assert.equal(water.filter((s) => s.lead_copper?.copper_above_action).length, 0);
  // Systems on tribal land are checked by EPA or the Navajo Nation, and each one's record says so.
  for (const s of water.filter((x) => /^(NN|08)/.test(x.pwsid))) assert.ok(notes.some((n) => n.systems?.includes(s.pwsid) && /EPA/.test(n.en)), s.pwsid);
  // No list of boil orders was found, so no line may read as "there are none".
  for (const n of notes) assert.doesNotMatch(n.en, /no boil (water )?(orders|notices)/i);
  assert.equal(ties.filter((r) => r.systems.length).length, 290);
  const zones = JSON.parse(readFileSync("public/data/UT/zcta.json", "utf8")).rows as { county_name: string }[];
  assert.equal(zones.length, 298);
  assert.ok(notes.some((n) => /returned to compliance/.test(n.en) && /That doesn't show if the water got better/.test(n.en)));
  // Each county gets one line on the air list and one on burning.
  for (const c of new Set(zones.map((r) => r.county_name))) assert.equal(notes.filter((n) => n.section === "air" && n.counties?.includes(c)).length, 2, c);
  // No row of the state's fish table tells every adult to eat none, so no line may say nobody should. The strictest rows still show where they apply.
  assert.equal(S.fish_list.read, "2026-12-30");
  const fish = notes.filter((n) => n.section === "fish");
  for (const n of fish) assert.doesNotMatch(n.en, /nobody should eat/);
  assert.ok(fish.some((n) => n.zips?.includes("84035") && /covers all fish and ducks/.test(n.en)));
  assert.ok(fish.some((n) => /doesn't mean it is safe/.test(n.en)));
  // Where women and children are told to eat none, the closed section says so and never "no match".
  assert.equal(fish.filter((n) => n.zips).length, 4);
  for (const n of fish) assert.equal(!!(n as { some_none?: true }).some_none, !!n.zips);
  assert.match(readFileSync("src/components/ReportView.tsx", "utf8"), /fish\.partly \? "sum_fish_partly" : fish\.how === "read" \? "sum_fish_none"/);
  for (const l of ["en", "es"] as const) assert.match(translate(l, "sum_fish_partly"), l === "en" ? /some people, like children, to eat none/ : /algunas personas, como los niños/);
});
t("Kansas: the system with the most people in the towns with city water comes first", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/KS/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "KS", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Wichita, Lawrence, Topeka, Great Bend, Fort Riley, Junction City, Manhattan, Olathe, Overland Park, Kansas City, Salina, Hays, Dodge City, Garden City, Liberal, Emporia, Hutchinson, Baxter Springs, De Soto, Colby.
  for (const [z, id] of [["67202", "KS2017308"], ["66044", "KS2004503"], ["66603", "KS2017701"], ["67530", "KS2000911"], ["66442", "KS2006114"], ["66441", "KS2006108"], ["66502", "KS2016112"], ["66061", "KS2009115"], ["66204", "KS2009110"], ["66101", "KS2020906"], ["67401", "KS2016914"], ["67601", "KS2005111"], ["67801", "KS2005710"], ["67846", "KS2005511"], ["67901", "KS2017504"], ["66801", "KS2011105"], ["67501", "KS2015509"], ["66713", "KS2002109"], ["66018", "KS2009102"], ["67701", "KS2019302"]] as const) assert.equal(at(b, z).water[0].system.pwsid, id, z);
});
t("Kansas: advice on what to drink leads only where that system is, and the state isn't credited with more than it says", () => {
  type N = { en: string; es: string; section: string; heading?: object; counties?: string[]; systems?: string[]; zips?: string[]; fish?: { none: { zips: string[] }[] }; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const S = JSON.parse(readFileSync("content/states/KS/state.json", "utf8")) as { notes: N[]; fish_list: { url: string; read?: string } };
  const { notes } = S;
  const ties = JSON.parse(readFileSync("public/data/KS/zcta-water.json", "utf8")).rows as ZctaWater[];
  const zones = JSON.parse(readFileSync("public/data/KS/zcta.json", "utf8")).rows.length;
  const boxes = notes.filter((n) => n.heading);
  // Three for lead, then Fort Riley for PFAS. Nitrate over the limit gets the shared advice box.
  assert.deepEqual(boxes.flatMap((n) => n.action!.systems!), ["KS2008712", "KS2012516", "KS2020504", "KS2006114"]);
  for (const n of boxes) {
    const ids = n.action!.systems!;
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => ids.includes(s.pwsid))).map((r) => r.zcta).sort(), [...n.zips!].sort());
    assert.match(n.action!.en, /Boiling doesn't/); assert.match(n.action!.es, /Hervir/);
    assert.match(n.action!.en, /This advice is ours/); assert.match(n.action!.es, /Este consejo es nuestro/);
    for (const id of ids) assert.equal(notes.filter((m) => m.systems?.includes(id) && /in the box above/.test(m.en)).length, 1, id);
  }
  // Every system with lead over 15 has a box, and every one with copper over 1.3 has a line.
  const water = JSON.parse(readFileSync("public/data/KS/water-systems.json", "utf8")).rows as { pwsid: string; lead_copper?: { lead_90th_ppb?: number | null; copper_above_action?: boolean } }[];
  assert.deepEqual(water.filter((s) => (s.lead_copper?.lead_90th_ppb ?? 0) > 15).map((s) => s.pwsid).sort(), ["KS2008712", "KS2012516", "KS2020504"]);
  for (const s of water.filter((x) => x.lead_copper?.copper_above_action)) assert.ok(notes.some((n) => n.systems?.includes(s.pwsid) && /Copper was high/.test(n.en)), s.pwsid);
  // No list of boil notices was found, so no line may read as "there are none".
  for (const n of notes) assert.doesNotMatch(n.en, /no boil (water )?(orders|notices)/i);
  const tied = ties.filter((r) => r.systems.length).length;
  assert.deepEqual([tied, zones], [679, 704]);
  assert.ok(notes.some((n) => /returned to compliance/.test(n.en) && /doesn't show that the water got better/.test(n.en)));
  // Each county gets one line on the air list and one on burning. Salina came off the list in December 2025.
  const names = new Set((JSON.parse(readFileSync("public/data/KS/zcta.json", "utf8")).rows as { county_name: string }[]).map((r) => r.county_name));
  for (const c of names) assert.equal(notes.filter((n) => n.section === "air" && n.counties?.includes(c)).length, 2, c);
  assert.match(notes.find((n) => n.counties?.join() === "Saline")!.en, /took it off on December 18, 2025/);
  assert.equal(S.fish_list.read, "2026-12-30");
  const fish = notes.filter((m) => m.fish);
  assert.equal(fish.length, 7);
  for (const n of fish) assert.match(n.en, /nobody should eat/);
  assert.ok(fish.some((n) => n.fish!.none.some((x) => x.zips.includes("67901")))); // Arkalon Park
  assert.ok(notes.some((n) => /Little Arkansas River twice/.test(n.en)));
});
t("Washington: the system with the most people in the towns with city water comes first", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/WA/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "WA", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Seattle, Tacoma, Vancouver, Spokane, Bellevue, Everett, Olympia, Yakima, Moses Lake, Bellingham, Pasco, Walla Walla, Richland, Kennewick, Fort Lewis, Fairchild, Veradale, Pullman, Ellensburg.
  for (const [z, id] of [["98101", "WA5377050"], ["98402", "WA5386800"], ["98661", "WA5391200"], ["99201", "WA5383100"], ["98004", "WA5305575"], ["98201", "WA5324050"], ["98501", "WA5363450"], ["98901", "WA5399150"], ["98837", "WA5356300"], ["98225", "WA5305600"], ["99301", "WA5366400"], ["99362", "WA5392500"], ["99352", "WA5372250"], ["99336", "WA5338100"], ["98433", "WA5326050"], ["99011", "WA5324350"], ["99037", "WA5391450"], ["99163", "WA5369880"], ["98926", "WA5322950"]]) assert.equal(at(b, z).water[0].system.pwsid, id, z);
});
t("Washington: advice on what to drink leads only where that system is, and the state isn't credited with more than it says", () => {
  type N = { en: string; es: string; section: string; heading?: object; counties?: string[]; about?: string[]; systems?: string[]; zips?: string[]; fish?: { none: { zips: string[] }[] }; action?: { en: string; es: string; priority: number; systems?: string[] } | null };
  const S = JSON.parse(readFileSync("content/states/WA/state.json", "utf8")) as { notes: N[]; fish_list: { url: string; read?: string } };
  const { notes } = S;
  const ties = JSON.parse(readFileSync("public/data/WA/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading), tied = boxes.filter((n) => n.action), loose = boxes.filter((n) => !n.action);
  assert.deepEqual([tied.length, loose.length], [70, 6]);
  // No ZIP code can show these six, so each stands by county and asks people to check the name on the bill.
  assert.deepEqual(loose.flatMap((n) => n.about!).sort(), ["WA5301819", "WA5324165", "WA5326091", "WA5329746", "WA5368060", "WA5386140"]);
  for (const n of loose) { assert.equal(n.counties!.length, 1); assert.match(n.en, /check the name on your bill/); assert.ok(!ties.some((r) => r.systems.some((s) => s.pwsid === n.about![0]))); }
  for (const n of tied) {
    const ids = n.action!.systems!;
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => ids.includes(s.pwsid))).map((r) => r.zcta).sort(), [...n.zips!].sort());
    for (const id of ids) assert.equal(notes.filter((m) => m.systems?.includes(id) && /in the box above/.test(m.en)).length, 1, id);
    // Boiling is only for the state's boil notices. Every other box says it doesn't help.
    if (/boil water advisory/.test(n.action!.en)) assert.match(n.en, /We read the list on December 30, 2026, and it can change any day/);
    else assert.match(n.en + n.action!.en, /[Bb]oiling (doesn't|makes|it)|Don't boil|Use bottled water/);
    if (/PFAS/.test(n.action!.en) && !/still lists/.test(n.action!.en)) { assert.match(n.action!.en, /This advice is ours, not an order from the state/); assert.match(n.action!.es, /Este consejo es nuestro, no una orden del estado/); }
  }
  // Every system with lead over 15 has a box, or, for a test from before 2021, a line that says not to read it as today's.
  const water = JSON.parse(readFileSync("public/data/WA/water-systems.json", "utf8")).rows as { pwsid: string; lead_copper?: { period_end: string; lead_90th_ppb?: number | null; copper_above_action?: boolean } }[];
  const high = water.filter((s) => (s.lead_copper?.lead_90th_ppb ?? 0) > 15);
  const boxed = new Set(tied.flatMap((n) => n.action!.systems!));
  assert.equal(high.filter((s) => s.lead_copper!.period_end >= "2021").length, 17);
  for (const s of high) {
    if (s.lead_copper!.period_end >= "2021") assert.ok(boxed.has(s.pwsid), s.pwsid);
    else assert.ok(!boxed.has(s.pwsid) && notes.some((n) => n.systems?.includes(s.pwsid) && /Don't read it as today's number/.test(n.en)), s.pwsid);
  }
  for (const s of water.filter((x) => x.lead_copper?.copper_above_action)) assert.ok(notes.some((n) => n.systems?.includes(s.pwsid) && /Copper was high/.test(n.en)), s.pwsid);
  // The state still lists Delta, though EPA's file calls it fixed. Sumner's city lifted its notice, though the state still lists it.
  assert.match(tied.find((n) => n.action!.systems![0] === "WA5318750")!.en, /only the last day of the period.*still says Do Not Drink/);
  assert.ok(notes.some((n) => n.systems?.join() === "WA5385120" && /lifted the boil water notice/.test(n.en)));
  assert.equal(ties.filter((r) => r.systems.length).length, 567); assert.equal(JSON.parse(readFileSync("public/data/WA/zcta.json", "utf8")).rows.length, 605);
  assert.ok(notes.some((n) => /We found no advice from the state on what to drink when uranium/.test(n.en)));
  // The state's full fish table was not copied, so the page may not say it was read.
  assert.equal(S.fish_list.read, undefined);
  const fish = notes.filter((m) => m.fish);
  assert.equal(fish.length, 10);
  for (const n of fish) assert.match(n.en, /nobody should eat/);
  assert.ok(notes.some((n) => n.section === "fish" && /we haven't checked the rest/.test(n.en)));
  for (const n of notes) assert.doesNotMatch(n.en + n.es, /D\.C\.|District of Columbia/);
});
t("Maryland: the system with the most people in the towns with city water comes first", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/MD/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "MD", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Baltimore, Silver Spring, College Park, Annapolis, Hagerstown, Frederick, Salisbury, Easton, Cumberland, Bel Air, Westminster, Columbia, Waldorf, Prince Frederick, Cambridge, Chestertown, Elkton, Denton, Aberdeen, Eldersburg, St. Michaels, Thurmont.
  for (const [z, id] of [["21201", "MD0300002"], ["20910", "MD0150005"], ["20740", "MD0150005"], ["21401", "MD0020001"], ["21740", "MD0210010"], ["21701", "MD0100015"], ["21801", "MD0220004"], ["21601", "MD0200003"], ["21502", "MD0010008"], ["21014", "MD0120016"], ["21157", "MD0060015"], ["21045", "MD0130002"], ["20601", "MD0080049"], ["20678", "MD0040011"], ["21613", "MD0090002"], ["21620", "MD0140002"], ["21921", "MD0070011"], ["21629", "MD0050001"], ["21001", "MD0120001"], ["21784", "MD0060002"], ["21663", "MD0200006"], ["21788", "MD0100023"]] as const) assert.equal(at(b, z).water[0].system.pwsid, id, z);
});
t("Maryland: advice on what to drink leads only where that system is, and the state isn't credited with more than it says", () => {
  type N = { en: string; es: string; section: string; heading?: object; systems?: string[]; zips?: string[]; fish?: { none: { zips: string[] }[] }; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const S = JSON.parse(readFileSync("content/states/MD/state.json", "utf8")) as { notes: N[]; fish_list: { url: string; read?: string } };
  const { notes } = S;
  const ties = JSON.parse(readFileSync("public/data/MD/zcta-water.json", "utf8")).rows as ZctaWater[];
  const zones = JSON.parse(readFileSync("public/data/MD/zcta.json", "utf8")).rows.length;
  const boxes = notes.filter((n) => n.heading);
  // Arsenic, radium, three for lead, then 14 for PFAS.
  assert.deepEqual(boxes.flatMap((n) => n.action!.systems!), ["MD0200006", "MD0070202", "MD0220010", "MD0070004", "MD0210018", "MD0100023", "MD0070011", "MD0060007", "MD0100019", "MD0070204", "MD0220221", "MD0220218", "MD0060218", "MD0120213", "MD0060203", "MD0120214", "MD0120014", "MD0120215", "MD1021462"]);
  for (const n of boxes) {
    const ids = n.action!.systems!;
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => ids.includes(s.pwsid))).map((r) => r.zcta).sort(), [...n.zips!].sort());
    assert.match(n.action!.en, /Boiling doesn't/); assert.match(n.action!.es, /Hervir/);
    assert.match(n.action!.en, /This advice is ours/); assert.match(n.action!.es, /Este consejo es nuestro/);
    for (const id of ids) assert.equal(notes.filter((m) => m.systems?.includes(id) && /in the box above/.test(m.en)).length, 1, id);
  }
  // Every system with lead over 15 has a box, and Smithsburg's says its test is from 1993.
  const water = JSON.parse(readFileSync("public/data/MD/water-systems.json", "utf8")).rows as { pwsid: string; lead_copper?: { lead_90th_ppb?: number | null } }[];
  assert.deepEqual(water.filter((s) => (s.lead_copper?.lead_90th_ppb ?? 0) > 15).map((s) => s.pwsid).sort(), ["MD0070004", "MD0210018", "MD0220010"]);
  const smith = boxes.find((n) => n.action!.systems![0] === "MD0210018")!;
  assert.match(smith.en, /from 1993.*says nothing about your water today/); assert.match(smith.action!.en, /from 1993/); assert.match(smith.action!.es, /de 1993/);
  // Two plants with high PFAS were shut, so those systems have a line and no box.
  for (const id of ["MD0070015", "MD0100020"]) { assert.ok(!boxes.some((n) => n.action!.systems!.includes(id)), id); assert.ok(notes.some((n) => n.systems?.includes(id) && /closed in 2025|out of service/.test(n.en)), id); }
  // No list of boil notices was found, so no line may read as "there are none".
  for (const n of notes) assert.doesNotMatch(n.en, /no boil (water )?(orders|notices)/i);
  const tied = ties.filter((r) => r.systems.length).length;
  assert.deepEqual([tied, zones], [371, 477]);
  assert.ok(notes.some((n) => /returned to compliance/.test(n.en) && /doesn't show that the water got better/.test(n.en)));
  assert.equal(S.fish_list.read, "2026-12-30");
  for (const n of notes.filter((m) => m.fish)) assert.match(n.en, /everyone should avoid eating/);
  assert.ok(notes.some((n) => n.fish?.none.some((x) => x.zips.includes("21801")))); // Johnson Pond
});
t("Vermont: the system with the most people in the towns with city water comes first", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/VT/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "VT", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Burlington, South Burlington, Rutland, Bennington, North Bennington, Brattleboro, Colchester, St. Albans, Springfield, Essex, Middlebury, Montpelier, Winooski, Milton, Hartford, St. Johnsbury, Newport, Stowe, Bellows Falls.
  for (const [z, id] of [["05401", "VT0005053"], ["05403", "VT0005091"], ["05701", "VT0005229"], ["05201", "VT0005016"], ["05257", "VT0005017"], ["05301", "VT0005290"], ["05446", "VT0005059"], ["05478", "VT0005130"], ["05156", "VT0005333"], ["05452", "VT0005065"], ["05753", "VT0005004"], ["05602", "VT0005272"], ["05404", "VT0005102"], ["05468", "VT0005079"], ["05001", "VT0005319"], ["05819", "VT0005045"], ["05855", "VT0005202"], ["05672", "VT0005163"], ["05101", "VT0005298"]] as const) assert.equal(at(b, z).water[0].system.pwsid, id, z);
});
t("Vermont: advice on what to drink leads only where that system is, and the state isn't credited with more than it says", () => {
  type N = { en: string; es: string; section: string; heading?: object; systems?: string[]; zips?: string[]; fish?: object; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const S = JSON.parse(readFileSync("content/states/VT/state.json", "utf8")) as { notes: N[]; fish_list: { url: string; read?: string } };
  const { notes } = S;
  const ties = JSON.parse(readFileSync("public/data/VT/zcta-water.json", "utf8")).rows as ZctaWater[];
  const zones = JSON.parse(readFileSync("public/data/VT/zcta.json", "utf8")).rows.length;
  const boxes = notes.filter((n) => n.heading);
  assert.deepEqual(boxes.flatMap((n) => n.action!.systems!), ["VT0005165"]); // PFAS at Mountainside Resort. Lead boxes come from EPA's file.
  for (const n of boxes) {
    const ids = n.action!.systems!;
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => ids.includes(s.pwsid))).map((r) => r.zcta).sort(), [...n.zips!].sort());
    assert.match(n.action!.en, /Boiling doesn't/); assert.match(n.action!.es, /Hervir/);
    for (const id of ids) assert.equal(notes.filter((m) => m.systems?.includes(id) && /in the box above/.test(m.en)).length, 1, id);
  }
  // Every system with lead over 15 is in some ZIP code's list, and has a line from the state's search.
  const water = JSON.parse(readFileSync("public/data/VT/water-systems.json", "utf8")).rows as { pwsid: string; lead_copper?: { lead_90th_ppb?: number | null } }[];
  const lead = water.filter((s) => (s.lead_copper?.lead_90th_ppb ?? 0) > 15).map((s) => s.pwsid).sort();
  assert.deepEqual(lead, ["VT0005404", "VT0005540", "VT0005542", "VT0005557", "VT0005589", "VT0021207"]);
  for (const id of lead) { assert.ok(ties.some((r) => r.systems.some((s) => s.pwsid === id)), id); assert.ok(notes.some((n) => n.systems?.includes(id) && /state's (water )?search/.test(n.en)), id); }
  // A state test newer than the violations stands above them, with the date. One low test is never called the end of the problem.
  type F = N & { first?: true; advice?: true };
  const first = (notes as F[]).filter((n) => n.first);
  assert.deepEqual([...new Set(first.flatMap((n) => n.systems!))].sort(), ["VT0005304", "VT0005331", "VT0005384", "VT0005397", "VT0005493", "VT0005532", "VT0005589", "VT0020031"]);
  for (const n of first) { assert.match(n.en, /2026/); assert.ok(!n.advice && !n.heading); }
  const bat = first.filter((n) => n.systems!.includes("VT0005397"));
  assert.match(bat[0].en, /0\.4 .*October 7, 2026.*doesn't prove the problem is over/); assert.match(bat[0].es, /0\.4 .*7 de octubre de 2026.*no demuestra que el problema terminó/);
  assert.ok(!first.some((n) => /levels? behind/.test(n.en)));      // on the violation lines instead (tests/levels.test.ts)
  assert.match(bat[1].en, /134 parts per billion/); assert.match(bat[1].es, /134 partes por mil millones/);
  const green = first.find((n) => n.systems!.includes("VT0005532"))!;
  assert.match(green.en, /17\.51 .*16\.68 .*18\.81 .*11\.3 .*Ground Truth worked out.*16\.1.*our math, not a finding by the state/); assert.match(green.es, /17\.51 .*16\.68 .*18\.81 .*11\.3 .*Ground Truth calculó.*16\.1.*nuestro cálculo, no una conclusión del estado/);
  // 20 parts per trillion was the old PFAS limit: it is never said to be today's.
  for (const n of notes.filter((m) => /PFAS/.test(m.en))) assert.doesNotMatch(n.en, /\b20 parts per trillion/);
  // No list of boil notices was found, so no line may read as "there are none".
  for (const n of notes) assert.doesNotMatch(n.en, /no boil (water )?(orders|notices)/i);
  const tied = ties.filter((r) => r.systems.length).length;
  assert.ok(notes.some((n) => n.en.includes(`for ${tied} of the ${zones} ZIP code areas, and none for the other ${zones - tied}`)));
  assert.ok(notes.some((n) => /returned to compliance/.test(n.en) && /doesn't show that the water got better/.test(n.en)));
  // The state says "stop drinking" for arsenic and only "treat" for uranium, radium and gross alpha. Both were written for home wells.
  const ars = notes.find((n) => n.section === "well" && /arsenic over/.test(n.en))!, ura = notes.find((n) => n.section === "well" && /uranium over/.test(n.en))!;
  assert.match(ars.en, /stop drinking the water.*home wells/); assert.match(ura.en, /says to treat the water\. It doesn't say you must stop drinking it.*home wells/);
  assert.equal(S.fish_list.read, "2026-12-30");
  // One water where nobody should eat any fish.
  assert.deepEqual(notes.filter((m) => m.fish).map((n) => n.zips), [["05260", "05261"]]);
  assert.match(notes.find((m) => m.fish)!.en, /no one should eat any fish/);
});
t("Florida: the system with the most people in the big towns comes first", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/FL/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "FL", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Miami, North Miami, Hialeah, Miami Beach, Fort Lauderdale, Pompano Beach, Hollywood, Boca Raton, West Palm Beach, Fort Pierce, Vero Beach, Melbourne, Orlando, Kissimmee, Daytona Beach, Ocala, Gainesville, Jacksonville, St. Augustine, Palatka, Tallahassee, Panama City, Pensacola, Fort Walton Beach, Lake City, Tampa, St. Petersburg, Clearwater, Bradenton, Sarasota, Fort Myers, Cape Coral, Naples, Punta Gorda, Lakeland, Winter Haven, Live Oak, Marianna, Brooksville.
  for (const [z, id] of [["33130", "FL4130871"], ["33161", "FL4130977"], ["33012", "FL4130604"], ["33139", "FL4130901"], ["33304", "FL4060486"], ["33060", "FL4061129"], ["33020", "FL4060642"], ["33432", "FL4500130"], ["33401", "FL4501559"], ["34950", "FL4560490"], ["32960", "FL3310206"], ["32901", "FL3051447"], ["32801", "FL3480962"], ["34741", "FL3490751"], ["32114", "FL3640275"], ["34471", "FL3420922"], ["32601", "FL2010946"], ["32202", "FL2161328"], ["32084", "FL2550210"], ["32177", "FL2544260"], ["32301", "FL1370655"], ["32401", "FL1030517"], ["32501", "FL1170525"], ["32548", "FL1460144"], ["32055", "FL2120630"], ["33602", "FL6290327"], ["33701", "FL6521715"], ["33755", "FL6520336"], ["34205", "FL6410182"], ["34236", "FL6580326"], ["33901", "FL5360102"], ["33904", "FL5360325"], ["34102", "FL5110198"], ["33950", "FL6080051"], ["33801", "FL6531014"], ["33880", "FL6531992"], ["32064", "FL2610203"], ["32446", "FL1320449"], ["34601", "FL6272180"]] as const) assert.equal(at(b, z).water[0].system.pwsid, id, z);
});
t("Florida: advice on what to drink leads only where that system is, and says whose advice it is", () => {
  type N = { en: string; es: string; section: string; heading?: object; systems?: string[]; about?: string[]; counties?: string[]; zips?: string[]; fish?: object; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const S = JSON.parse(readFileSync("content/states/FL/state.json", "utf8")) as { notes: N[]; fish_list: { url: string; read?: string } };
  const { notes } = S;
  const ties = JSON.parse(readFileSync("public/data/FL/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  // PFAS: 62. Lead: four. Uranium and gross alpha: Oak Park. Nitrate: Malone.
  assert.equal(boxes.length, 68);
  assert.equal(boxes.filter((n) => /a PFAS \(forever chemical\)/.test(n.en)).length, 62);
  for (const n of boxes) {
    assert.match(n.en, /Boiling doesn't|boiling doesn't help/); assert.match(n.en, /our careful choice, not an order|[Tt]his advice is ours|That (part )?is our advice/);
    const ids = n.action?.systems ?? n.about!;
    const zips = new Set(ties.filter((r) => r.systems.some((s) => ids.includes(s.pwsid))).map((r) => r.zcta));
    assert.deepEqual([...zips].sort(), [...n.zips!].sort());
    for (const id of ids) {
      const own = notes.filter((m) => m.systems?.includes(id));
      assert.equal(own.filter((m) => /in the box above/.test(m.en)).length, 1, id);
      for (const m of own) assert.doesNotMatch(m.en, /bottled/, id);
    }
    // A single test is called that, and every PFAS test has its month.
    if (/PFAS \(forever/.test(n.en)) assert.match(n.en, /That is one test, so it doesn't show a whole year|We worked out the average/);
    if (/PFAS \(forever/.test(n.en)) assert.match(n.en, /[A-Z][a-z]+ 202[3-6]/);
  }
  // We couldn't read the list of boil notices, so no line may read as "there are none".
  for (const n of notes) assert.doesNotMatch(n.en, /no boil (water )?(orders|notices)/i);
  // Gator Wilderness Camp School is in no ZIP code's list: a line for its county.
  assert.ok(!ties.some((r) => r.systems.some((s) => s.pwsid === "FL5084117")));
  assert.ok(notes.some((n) => /Gator Wilderness/.test(n.en) && n.counties?.join() === "Charlotte" && !n.heading));
  assert.ok(notes.some((n) => /returned to compliance/.test(n.en) && /doesn't show that the water got better/.test(n.en)));
  // The state's words on nitrate were written for home wells.
  for (const n of boxes.filter((m) => /state's fact sheet says/.test(m.en))) assert.match(n.en, /for home wells/);
  assert.equal(S.fish_list.read, "2026-12-30");
  for (const n of notes.filter((m) => m.fish)) { assert.match(n.en, /no one should eat/); assert.match(n.en, /June 2021 fish guide/); }
  for (const n of notes.filter((m) => m.section === "fish" && /pregnant/.test(m.en))) assert.ok(!n.fish);
});
t("Maine: the system with the most people in the towns with city water comes first", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/ME/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "ME", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Portland, South Portland, Sanford, Bangor, Brewer, Lewiston, Auburn, Biddeford, Brunswick, Augusta, Waterville, Rockland, Presque Isle, Caribou, Millinocket, Rumford, Bar Harbor, Belfast.
  for (const [z, id] of [["04101", "ME0091300"], ["04106", "ME0091300"], ["04073", "ME0091410"], ["04401", "ME0090110"], ["04412", "ME0090220"], ["04240", "ME0090830"], ["04210", "ME0090070"], ["04005", "ME0090170"], ["04011", "ME0090260"], ["04330", "ME0090080"], ["04901", "ME0090750"], ["04841", "ME0090300"], ["04769", "ME0091310"], ["04736", "ME0090320"], ["04462", "ME0090990"], ["04276", "ME0091380"], ["04609", "ME0090120"], ["04915", "ME0090140"]] as const) assert.equal(at(b, z).water[0].system.pwsid, id, z);
});
t("Maine: advice on what to drink leads only where that system is, and orders say they can change", () => {
  type N = { en: string; es: string; section: string; heading?: object; systems?: string[]; zips?: string[]; fish?: object; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const S = JSON.parse(readFileSync("content/states/ME/state.json", "utf8")) as { notes: N[]; fish_list: { url: string; read?: string } };
  const { notes } = S;
  const ties = JSON.parse(readFileSync("public/data/ME/zcta-water.json", "utf8")).rows as ZctaWater[];
  const zones = JSON.parse(readFileSync("public/data/ME/zcta.json", "utf8")).rows.length;
  const boxes = notes.filter((n) => n.heading);
  // Boil orders: five. Do not drink: two. PFAS: four. Lead and PFAS: one.
  assert.deepEqual(boxes.flatMap((n) => n.action!.systems!).sort(), ["ME0004228", "ME0005693", "ME0006735", "ME0007086", "ME0008251", "ME0090205", "ME0090650", "ME0092175", "ME0092853", "ME0092875", "ME0095010", "ME0095658"]);
  for (const n of boxes) {
    const ids = n.action!.systems!;
    const zips = ties.filter((r) => r.systems.some((s) => ids.includes(s.pwsid))).map((r) => r.zcta);
    assert.deepEqual(zips.sort(), [...n.zips!].sort());
    if (/state's list of (boil|do-not-drink)/.test(n.en)) { assert.match(n.en, /can change any day/); assert.match(n.en, /207-287-2070/); }
    else { assert.match(n.action!.en, /Boiling doesn't/); assert.match(n.action!.es, /Hervir/); assert.match(n.action!.en, /This advice is ours/); }
    for (const id of ids) {
      const own = notes.filter((m) => m.systems?.includes(id));
      assert.equal(own.filter((m) => /in the box above/.test(m.en)).length, 1, id);
      for (const m of own) assert.doesNotMatch(m.en, /bottled/, id);
    }
  }
  // Every order on the state's list has the date the list gives.
  for (const n of notes.filter((m) => /state's list has a (boil|do-not-drink)/.test(m.en) && m.zips)) assert.match(n.en, /since [A-Z][a-z]+ \d+, 20\d\d/);
  // Most of the state may be on a well, and the count of ZIP codes with no system is the data's own.
  const tied = ties.filter((r) => r.systems.length).length;
  assert.ok(notes.some((n) => n.en.includes(`for ${tied} of its ${zones} ZIP code areas. For the other ${zones - tied}, we found none`)));
  // The state's advice on arsenic and uranium was written for home wells.
  for (const n of notes.filter((m) => m.section === "well" && /arsenic over 10|uranium at 30/.test(m.en))) assert.match(n.en, /home wells/);
  assert.equal(S.fish_list.read, "2026-12-30");
  for (const n of notes.filter((m) => m.fish)) assert.match(n.en, /no one should eat/);
  for (const n of notes.filter((m) => m.section === "fish" && /[Pp]regnant/.test(m.en))) assert.ok(!n.fish);
});
t("Georgia: the system with the most people in the big towns comes first", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/GA/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "GA", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Atlanta, Alpharetta, Marietta, Gwinnett, Jonesboro, McDonough, Gainesville, Athens, Lexington, LaFayette, Calhoun, Dalton, Rome, LaGrange, Griffin, Augusta, Macon, Savannah, Brunswick, Hazlehurst, Valdosta, Albany, Moultrie, Thomasville, Tifton, Columbus, Statesboro, Dublin, Milledgeville, Warner Robins, Vidalia, Bainbridge, Kings Bay, Waycross.
  for (const [z, id] of [["30303", "GA1210001"], ["30022", "GA1210005"], ["30062", "GA0670003"], ["30024", "GA1350004"], ["30236", "GA0630000"], ["30281", "GA1510001"], ["30501", "GA1390001"], ["30601", "GA0590000"], ["30648", "GA2210001"], ["30728", "GA2950002"], ["30701", "GA1290000"], ["30721", "GA3130000"], ["30161", "GA1150002"], ["30240", "GA2850001"], ["30223", "GA2550036"], ["30901", "GA2450000"], ["31201", "GA0210001"], ["31401", "GA0510003"], ["31520", "GA1270000"], ["31539", "GA1610001"], ["31602", "GA1850002"], ["31701", "GA0950000"], ["31788", "GA0710004"], ["31792", "GA2750005"], ["31794", "GA2770001"], ["31901", "GA2150000"], ["30458", "GA0310004"], ["31021", "GA1750002"], ["31061", "GA0090001"], ["31088", "GA1530007"], ["30474", "GA2790002"], ["39817", "GA0870001"], ["31547", "GA0390013"], ["31501", "GA2990002"]] as const) assert.equal(at(b, z).water[0].system.pwsid, id, z);
});
t("Georgia: advice on what to drink leads only where that system is, and a system no ZIP code shows has a county note", () => {
  type N = { en: string; es: string; section: string; heading?: object; systems?: string[]; about?: string[]; counties?: string[]; zips?: string[]; fish?: object; newer_under?: string[]; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const S = JSON.parse(readFileSync("content/states/GA/state.json", "utf8")) as { notes: N[]; fish_list: { url: string; read?: string } };
  const { notes } = S;
  const ties = JSON.parse(readFileSync("public/data/GA/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  // Radium and uranium: Lexington, Petross. Arsenic: Little River Estates, Pine Grove. Lead: seven, and five where the records differ or no ZIP code shows it. PFAS: six.
  assert.deepEqual(boxes.flatMap((n) => n.action?.systems ?? n.about!).sort(), ["GA0510275", "GA0550000", "GA0590007", "GA0870061", "GA1010001", "GA1030011", "GA1130033", "GA1290000", "GA1470008", "GA1470054", "GA1630003", "GA2150000", "GA2210001", "GA2210065", "GA2210066", "GA2450000", "GA2550009", "GA2750069", "GA2790015", "GA2950000", "GA2950002", "GA3190001"]);
  for (const n of boxes) {
    if (n.action) { assert.match(n.en, /Boiling doesn't/); assert.match(n.es, /Hervir/); assert.match(n.en, /[Tt]his advice is ours|our careful choice, not an order|our advice/); }
    if (n.counties) { for (const id of n.about!) assert.ok(!ties.some((r) => r.systems.some((s) => s.pwsid === id)), id); assert.match(n.en, /No ZIP code list can show this system/); continue; }
    const ids = n.action?.systems ?? n.about!;
    const zips = new Set(ties.filter((r) => r.systems.some((s) => ids.includes(s.pwsid))).map((r) => r.zcta));
    assert.deepEqual([...zips].sort(), [...n.zips!].sort());
    for (const id of n.action?.systems ?? []) {
      const own = notes.filter((m) => m.systems?.includes(id));
      assert.equal(own.filter((m) => /in the box above/.test(m.en)).length, 1, id);
      for (const m of own) assert.doesNotMatch(m.en, /bottled/, id);
    }
  }
  // The shared box goes away only where the newest tests are under the limit and the note gives them.
  assert.deepEqual(notes.filter((n) => n.newer_under).flatMap((n) => n.systems!).sort(), ["GA1970000", "GA2090003", "GA2710005"]);
  // We found no list of boil notices, so no line may read as "there are none".
  for (const n of notes) assert.doesNotMatch(n.en, /no boil (water )?(orders|notices)/i);
  // Great Waters is in no ZIP code's list and its newest test is under the limit: a line for its county.
  assert.ok(notes.some((n) => /Great Waters/.test(n.en) && n.counties?.join() === "Putnam" && !n.heading));
  // What "returned to compliance" means in EPA's file is said.
  assert.ok(notes.some((n) => /returned to compliance/.test(n.en) && /doesn't show that the water got better/.test(n.en)));
  assert.equal(S.fish_list.read, "2026-12-30");
  for (const n of notes.filter((m) => m.fish)) { assert.match(n.en, /no one should eat/); assert.match(n.en, /2023 fish booklet/); }
  for (const n of notes.filter((m) => m.section === "fish" && /pregnant/.test(m.en) && !/king mackerel/.test(m.en))) assert.ok(!n.fish);
});
t("Missouri: the system with the most people in the big towns comes first", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/MO/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "MO", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // St. Louis (city and county), St. Charles, St. Peters, Arnold, Hannibal, Kirksville, Park Hills, Farmington, Cape Girardeau, Sikeston, Poplar Bluff, Independence, Liberty, Kansas City, Grandview, Lee's Summit, Maryville, Plattsburg, St. Joseph, Joplin, Jefferson City, St. Thomas, Columbia, Sedalia, Rolla, Lebanon, Waynesville, Fort Leonard Wood, Whiteman, Ozark, West Plains, Springfield, Canton, Vienna.
  for (const [z, id] of [["63101", "MO6010715"], ["63017", "MO6010716"], ["63301", "MO6010707"], ["63376", "MO6010719"], ["63010", "MO6024292"], ["63401", "MO2010344"], ["63501", "MO2010429"], ["63601", "MO4010279"], ["63640", "MO4010270"], ["63701", "MO4010136"], ["63801", "MO4010743"], ["63901", "MO4010656"], ["64055", "MO1010399"], ["64068", "MO1010466"], ["64108", "MO1010415"], ["64030", "MO1024275"], ["64064", "MO1010459"], ["64468", "MO1010508"], ["64477", "MO1010648"], ["64506", "MO1010714"], ["64801", "MO5010413"], ["65101", "MO3010409"], ["65076", "MO3024164"], ["65201", "MO3010181"], ["65301", "MO3010728"], ["65401", "MO3010700"], ["65536", "MO5010458"], ["65583", "MO3010841"], ["65473", "MO3079500"], ["65305", "MO1079501"], ["65721", "MO5010619"], ["65775", "MO4010853"], ["65802", "MO5010754"], ["63435", "MO2010134"], ["65582", "MO3010822"]] as const) assert.equal(at(b, z).water[0].system.pwsid, id, z);
});
t("Missouri: the state's statement is word for word, and advice on what to drink leads only where that system is", () => {
  type N = { en: string; es: string; section: string; url: string; heading?: object; systems?: string[]; about?: string[]; counties?: string[]; zips?: string[]; fish?: object; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const S = JSON.parse(readFileSync("content/states/MO/state.json", "utf8")) as { notes: N[]; fish_list: { url: string; read?: string } };
  const { notes } = S;
  // https://mo.gov/data-policy, read December 30, 2026. The words are the state's: don't change them, and don't translate them.
  const words = "The data made available here has been modified for use from its original source, which is the State of Missouri. THE STATE OF MISSOURI MAKES NO REPRESENTATIONS OR WARRANTY AS TO THE COMPLETENESS, ACCURACY, TIMELINESS, OR CONTENT OF ANY DATA MADE AVAILABLE THROUGH THIS SITE. THE STATE OF MISSOURI EXPRESSLY DISCLAIMS ALL WARRANTIES, WHETHER EXPRESS OR IMPLIED, INCLUDING ANY IMPLIED WARRANTIES OF MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE. The data is subject to change as modifications and updates are complete. It is understood that the information contained in the Web feed is being used at one's own risk.";
  const said = notes.filter((n) => n.en.includes(words) && n.es.includes(words));
  assert.equal(said.length, 1);
  assert.ok(!said[0].zips && !said[0].counties && !said[0].systems); // every Missouri report has it
  for (const f of ["local-facts", "local-sites"]) assert.ok(readFileSync(`public/data/MO/${f}.json`, "utf8").includes(words), f);
  const ties = JSON.parse(readFileSync("public/data/MO/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  // Boil orders: Flemington, Sunset. Lead: Plattsburg, Cole County 5, Leonards. PFAS: Canton, Vienna. Radium at Clubb Villa has the shared box.
  assert.deepEqual(boxes.flatMap((n) => n.action?.systems ?? n.about!).sort(), ["MO1010648", "MO2010134", "MO3010822", "MO3024164", "MO5010903", "MO5048021", "MO6048100"]);
  for (const n of boxes) {
    if (/boil water orders/.test(n.en)) { assert.match(n.en, /three to five minutes/); assert.match(n.es, /tres a cinco minutos/); assert.match(n.en, /last changed on December 1, 2026/); }
    else { assert.match(n.en, /Boiling doesn't help/); assert.match(n.es, /Hervirla no ayuda/); assert.match(n.en, /This advice is ours|our careful choice, not an order|we'd use/); }
    if (!n.action) { for (const id of n.about!) assert.ok(!ties.some((r) => r.systems.some((s) => s.pwsid === id)), id); continue; } // no ZIP code can be tied to these
    const zips = new Set(ties.filter((r) => r.systems.some((s) => n.action!.systems!.includes(s.pwsid))).map((r) => r.zcta));
    assert.deepEqual([...zips].sort(), n.zips);
    for (const id of n.action.systems!) {
      const own = notes.filter((m) => m.systems?.includes(id));
      assert.equal(own.filter((m) => /in the box above/.test(m.en)).length, 1, id);
      for (const m of own) assert.doesNotMatch(m.en, /bottled/, id);
    }
  }
  // The boil order list leaves some out, so no line may read as "there are none".
  for (const n of notes) assert.doesNotMatch(n.en, /no boil (water )?(orders|notices)/i);
  // PFAS in water before treatment is never called tap water.
  assert.ok(notes.some((n) => /before treatment, so your tap may differ/.test(n.en)));
  assert.equal(S.fish_list.read, "2026-12-30");
  for (const n of notes.filter((m) => m.section === "fish")) { assert.match(n.en + (n.fish ? "" : " March 2024"), /March 2024/); }
  // Each limit for the air is named with its year.
  for (const n of notes.filter((m) => m.section === "air" && /EPA (lists|rates)/.test(m.en))) assert.match(n.en, /1978|2008|2010|2015/);
});
t("Colorado: the system with the most people in the big towns comes first", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/CO/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "CO", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Denver (two), Aurora, Thornton, Westminster, Arvada, Boulder, Longmont, Fort Collins, Loveland, Greeley, Brighton, Commerce City, Castle Rock, Colorado Springs, Security, Fountain, Pueblo, Pueblo West, Alamosa, Durango, Cortez, Grand Junction, Clifton, Walsenburg, Holly, Manzanola, Hasty, Towaoc.
  for (const [z, id] of [["80202", "CO0116001"], ["80219", "CO0116001"], ["80012", "CO0103005"], ["80229", "CO0101150"], ["80031", "CO0101170"], ["80003", "CO0130001"], ["80301", "CO0107152"], ["80501", "CO0107485"], ["80521", "CO0135291"], ["80537", "CO0135485"], ["80631", "CO0162321"], ["80601", "CO0101025"], ["80022", "CO0101140"], ["80104", "CO0118010"], ["80903", "CO0121150"], ["80911", "CO0121775"], ["80817", "CO0121275"], ["81001", "CO0151500"], ["81007", "CO0151650"], ["81101", "CO0102100"], ["81301", "CO0134150"], ["81321", "CO0142200"], ["81501", "CO0139321"], ["81504", "CO0139791"], ["81089", "CO0128900"], ["81047", "CO0150600"], ["81058", "CO0145450"], ["81044", "CO0106200"], ["81334", "080890010"]] as const) assert.equal(at(b, z).water[0].system.pwsid, id, z);
});
t("Colorado: advice on what to drink leads only where that system is, and gives EPA's numbers", () => {
  type N = { en: string; es: string; section: string; url: string; heading?: object; systems?: string[]; about?: string[]; counties?: string[]; zips?: string[]; fish?: object; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const S = JSON.parse(readFileSync("content/states/CO/state.json", "utf8")) as { notes: N[]; fish_list: { url: string; read?: string } };
  const { notes } = S;
  const ties = JSON.parse(readFileSync("public/data/CO/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  // Lead: Walsenburg, Fruitland. PFAS: Snake River. Uranium: Manzanola. Radium: the others, open now or over in the newest quarter EPA has. Walsh has nitrate too.
  assert.deepEqual(boxes.flatMap((n) => n.action?.systems ?? n.about!).sort(), ["CO0105300", "CO0105900", "CO0106200", "CO0115288", "CO0128900", "CO0135315", "CO0145030", "CO0145090", "CO0145120", "CO0145150", "CO0145180", "CO0145330", "CO0145450", "CO0145480", "CO0145540", "CO0145570", "CO0145630", "CO0145660", "CO0145690", "CO0145750", "CO0145780", "CO0145810", "CO0150100", "CO0150600", "CO0150800", "CO0159105"]);
  // Nobody with radium, uranium or nitrate over the limit in the newest quarter is left without the advice.
  const boxed = new Set(boxes.flatMap((n) => n.action?.systems ?? n.about!));
  for (const w of JSON.parse(readFileSync("public/data/CO/water-systems.json", "utf8")).rows as { pwsid: string; violations_5y: { contaminant: string; begin: string; end: string }[] }[])
    if (w.violations_5y.some((v) => /^(Radium|Uranium|Nitrate)/.test(v.contaminant) && v.begin >= "2026-04-01")) assert.ok(boxed.has(w.pwsid), w.pwsid);
  const overs = new Map((JSON.parse(readFileSync("public/data/CO/water-systems.json", "utf8")).rows as { pwsid: string; name: string; over?: { what: string; v?: number }[] }[]).map((w) => [w.pwsid, w]));
  for (const n of boxes) {
    assert.match(n.en, /(bottled water)[^]*Boiling|Boiling[^]*bottled water/); assert.match(n.es, /agua embotellada/); assert.match(n.es, /[Hh]ervir/);
    // Every number EPA's file has for them is in the box, next to the system's name where it names more than one.
    if (/radium|uranium/.test(n.en)) for (const id of n.action?.systems ?? n.about!) {
      const w = overs.get(id)!, many = (n.action?.systems ?? n.about!).length > 1;
      assert.ok(w.over?.length, id);
      for (const o of w.over!) for (const x of [n.en, n.es]) {
        const first = w.name.replace(/^TOWN OF /, "").split(" ")[0];
        assert.match(x, !many ? new RegExp(`\\b${o.v}\\b`) : o.what === "alpha" ? new RegExp(`\\b${o.v} (at|en)[^.]*`) : new RegExp(`${id === "CO0145660" ? "South Side" : id === "CO0145690" ? "South Swink" : id === "CO0145810" ? "West Grand Valley" : id === "CO0150100" ? "A and B" : first}[A-Za-z ]* ${o.v}\\b`, "i"), `${id} ${o.what}`);
      }
    }
    if (!n.action) { assert.equal(n.counties!.length, 1); for (const id of n.about!) assert.ok(!ties.some((r) => r.systems.some((s) => s.pwsid === id)), id); continue; } // no ZIP code can be tied to these
    assert.equal(n.action.priority, -1);
    const zips = new Set(ties.filter((r) => r.systems.some((s) => n.action!.systems!.includes(s.pwsid))).map((r) => r.zcta));
    assert.deepEqual([...zips].sort(), n.zips);
    for (const id of n.action.systems!) {
      const own = notes.filter((m) => m.systems?.includes(id));
      assert.equal(own.filter((m) => /in the box above/.test(m.en)).length, 1, id);
      for (const m of own) assert.doesNotMatch(m.en, /bottled/, id);
    }
  }
  // Fish: 41 sheets weren't read, and nothing may read as if they were.
  assert.equal(S.fish_list.read, undefined);
  assert.equal(notes.filter((n) => n.section === "fish" && /We have not read those 41 sheets/.test(n.en) && /No hemos leído esas 41 hojas/.test(n.es)).length, 1);
  assert.ok(!notes.some((n) => n.fish));
  // Two ozone limits, each named with its year.
  for (const n of notes.filter((m) => m.section === "air" && /ozone \(smog\)/.test(m.en))) { assert.match(n.en, /"severe" under the 2008 limit, and "serious" under the stricter 2015 limit/); assert.match(n.es, /2008[^]*2015/); }
});
t("Rhode Island: the system with the most people in the big towns comes first, and none is there by its office's address", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/RI/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "RI", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Providence (four), Pawtucket (two), Warwick (two), West Warwick, Newport, Westerly, Woonsocket, East Providence, Cumberland, Lincoln, Barrington, Bristol, North Kingstown, Portsmouth, Jamestown, Kingston.
  for (const [z, id] of [["02903", "RI1592024"], ["02906", "RI1592024"], ["02908", "RI1592024"], ["02909", "RI1592024"], ["02860", "RI1592021"], ["02861", "RI1592021"], ["02886", "RI1615627"], ["02889", "RI1615627"], ["02893", "RI1559511"], ["02840", "RI1592010"], ["02891", "RI1559512"], ["02895", "RI1559518"], ["02914", "RI1615610"], ["02864", "RI1647530"], ["02865", "RI1858423"], ["02806", "RI1647515"], ["02809", "RI1647515"], ["02852", "RI1559517"], ["02871", "RI1592022"], ["02835", "RI1858419"], ["02881", "RI1858422"]] as const) assert.equal(at(b, z).water[0].system.pwsid, id, z);
});
t("Rhode Island: advice on what to drink leads only where that system is, and every PFAS number says whose limit it is", () => {
  type N = { en: string; es: string; section: string; url: string; heading?: object; systems?: string[]; about?: string[]; counties?: string[]; zips?: string[]; fish?: { none: { zips: string[] }[] }; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const { notes } = JSON.parse(readFileSync("content/states/RI/state.json", "utf8")) as { notes: N[] };
  const ties = JSON.parse(readFileSync("public/data/RI/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  assert.deepEqual(boxes.flatMap((n) => n.action?.systems ?? n.about!).sort(), ["RI1592012", "RI1647516", "RI2000083", "RI2980323", "RI2980414", "RI2980475"]);
  for (const n of boxes) {
    assert.match(n.en, /EPA's file[^]*20\d\d[^]*parts per billion[^]*The action level is 15[^]*(filter certified for|bottled water)[^]*Boiling doesn't help/);
    assert.match(n.es, /archivo de la EPA[^]*20\d\d[^]*partes por mil millones[^]*El nivel de acción es 15[^]*agua embotellada[^]*Hervirla no ayuda/);
    if (!n.action) { assert.deepEqual(n.counties, ["Washington"]); continue; } // Ladd Center: no ZIP code can be tied to it
    const [id] = n.action.systems!;
    assert.equal(n.action.priority, -1);
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => s.pwsid === id)).map((r) => r.zcta).sort(), n.zips, id);
    const own = notes.filter((m) => m.systems?.includes(id));
    assert.equal(own.filter((m) => /in the box above/.test(m.en)).length, 1, id);
    for (const m of own) assert.doesNotMatch(m.en, /bottled/, id);
  }
  // PFAS advice is ours, and says so in both languages.
  for (const n of boxes.filter((m) => /PFAS/.test(m.en))) { assert.match(n.en, /The state's limit/); if (n.action) { assert.match(n.action.en, /This advice is ours/); assert.match(n.action.es, /Este consejo es nuestro/); } }
  // The state's old table is always dated, with the state's limit beside every number.
  const table = notes.filter((m) => m.systems && /In the state's table/.test(m.en));
  assert.ok(table.length > 25);
  for (const n of table) { assert.match(n.en, /October (17, )?2023/); assert.match(n.es, /octubre de 2023/); if (/\d+ parts per trillion/.test(n.en) && !/can't see less/.test(n.en)) assert.match(n.en, /The state's limit for the six is 20/); }
  // Newport never shows one of EPA's two lead results without the other.
  for (const n of notes.filter((m) => /27\.7/.test(m.en))) { assert.match(n.en, /4\.4/); assert.match(n.es, /4\.4/); }
  // The state's list of notices: every open one is a place this report doesn't list, and it says so.
  assert.equal(notes.filter((m) => /seven open/.test(m.en) && /None is a system in our list/.test(m.en)).length, 1);
  // The stricter fish advice for some people stays out of the box at the top.
  for (const n of notes.filter((m) => m.section === "fish" && /[Pp]regnant/.test(m.en))) assert.ok(!n.fish);
  for (const n of notes.filter((m) => m.fish)) assert.match(n.en, /no one should eat/);
});
t("Tennessee: the system with the most people in the big towns comes first, and none is there by its office's address", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/TN/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "TN", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Nashville, Memphis (two), Chattanooga, Knoxville (two), Clarksville, Murfreesboro (two), Johnson City, Kingsport, Jackson, Franklin, Cleveland, Cookeville, Gallatin, Portland, Lebanon, Morristown, Maryville, Columbia, Dyersburg, Germantown, Smyrna, Springfield, Birchwood.
  for (const [z, id] of [["37203", "TN0000494"], ["38103", "TN0000450"], ["38109", "TN0000450"], ["37402", "TN0000107"], ["37902", "TN0000366"], ["37920", "TN0000366"], ["37040", "TN0000116"], ["37130", "TN0000491"], ["37129", "TN0000791"], ["37601", "TN0000331"], ["37660", "TN0000349"], ["38301", "TN0000299"], ["37064", "TN0000246"], ["37311", "TN0000117"], ["38501", "TN0000133"], ["37066", "TN0000253"], ["37148", "TN0000559"], ["37087", "TN0000393"], ["37814", "TN0000474"], ["37804", "TN0000438"], ["38401", "TN0000128"], ["38024", "TN0000211"], ["38138", "TN0000262"], ["37167", "TN0000639"], ["37172", "TN0000666"], ["37336", "TN0000613"]] as const) assert.equal(at(b, z).water[0].system.pwsid, id, z);
});
t("Tennessee: advice on what to drink leads only where that system is, and tests of water before treatment never read as tap water", () => {
  type N = { en: string; es: string; section: string; url: string; heading?: object; systems?: string[]; zips?: string[]; fish?: { none: { zips: string[] }[] }; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const { notes } = JSON.parse(readFileSync("content/states/TN/state.json", "utf8")) as { notes: N[] };
  const ties = JSON.parse(readFileSync("public/data/TN/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  const pfas = ["TN0000613", "TN0000820", "TN0000707", "TN0000546", "TN0000090", "TN0000299", "TN0000883", "TN0000119", "TN0000614"];
  assert.deepEqual(boxes.flatMap((n) => n.action!.systems!).sort(), [...pfas].sort());
  for (const n of boxes) {
    const ids = n.action!.systems!;
    assert.equal(n.action!.priority, -1);
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => ids.includes(s.pwsid))).map((r) => r.zcta).sort(), n.zips, ids[0]);
    assert.match(n.en, /EPA's (four )?tests[^]*20\d\d[^]*forever chemical[^]*The federal limit is 4[^]*bottled water, or a filter certified to reduce PFAS[^]*Boiling doesn't help/, ids[0]);
    assert.match(n.es, /pruebas de la EPA[^]*20\d\d[^]*químicos? eternos?[^]*El límite federal es 4[^]*agua embotellada, o un filtro certificado para reducir PFAS[^]*Hervir[^]*no ayuda/, ids[0]);
    // A box never rests on the state's tests of water before treatment.
    assert.doesNotMatch(n.en, /before treatment/, ids[0]); assert.doesNotMatch(n.es, /antes del tratamiento/, ids[0]);
    assert.match(n.action!.en, /not an order from the state/, ids[0]); assert.match(n.action!.es, /no una orden del estado/, ids[0]);
    for (const id of ids) {
      const own = notes.filter((m) => m.systems?.includes(id));
      assert.equal(own.filter((m) => /in the box above/.test(m.en)).length, 1, id);
      for (const m of own) assert.doesNotMatch(m.en, /bottled/, id);
    }
  }
  // Every line about the state's own samples says that they were taken before treatment, in both languages.
  const raw = notes.filter((m) => m.systems && /The state tested/.test(m.en));
  assert.ok(raw.length > 50);
  for (const n of raw) { assert.match(n.en, /before treatment|before it was treated/); assert.match(n.es, /antes del tratamiento|antes de tratarla/); }
  // A count of lead pipes never stands without the count of unknown ones.
  for (const n of notes.filter((m) => m.systems && /lead (service )?(lines?|pipes?)/i.test(m.en))) assert.match(n.en, /unknown|know what every/, n.en);
  // The stricter advice for some people stays out of the box at the top.
  for (const n of notes.filter((m) => m.section === "fish" && /pregnant/.test(m.en))) assert.ok(!n.fish);
  for (const n of notes.filter((m) => m.fish)) assert.match(n.en, /no one should eat/);
});
t("Wisconsin: the system with the most people in the big towns comes first, and none is there by its office's address", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/WI/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "WI", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Madison (two), Milwaukee (two), Kenosha, Racine, Appleton, Waukesha, Eau Claire, Oshkosh, Janesville, La Crosse, Sheboygan, Stevens Point, Wausau, Beloit, Manitowoc, Rhinelander, Prairie du Chien, Saukville, Tomahawk, Williams Bay.
  for (const [z, id] of [["53703", "WI1130224"], ["53704", "WI1130224"], ["53204", "WI2410100"], ["53202", "WI2410100"], ["53140", "WI2300046"], ["53403", "WI2520062"], ["54911", "WI4450333"], ["53186", "WI2680238"], ["54701", "WI6180230"], ["54901", "WI4710457"], ["53545", "WI1540127"], ["54601", "WI6320309"], ["53081", "WI4600354"], ["54481", "WI7500141"], ["54403", "WI7370102"], ["53511", "WI1540112"], ["54220", "WI4360364"], ["54501", "WI7440126"], ["53821", "WI6120250"], ["53080", "WI2460134"], ["54487", "WI7350127"], ["53191", "WI2650060"]] as const) assert.equal(at(b, z).water[0].system.pwsid, id, z);
});
t("Wisconsin: advice on what to drink leads only where that system is, and the system's own record points up to it in one short line", () => {
  type N = { en: string; es: string; section: string; url: string; heading?: object; systems?: string[]; zips?: string[]; fish?: { none: { zips: string[] }[] }; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const { notes } = JSON.parse(readFileSync("content/states/WI/state.json", "utf8")) as { notes: N[] };
  const ties = JSON.parse(readFileSync("public/data/WI/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  const kinds: [string[], RegExp, RegExp][] = [
    [["WI2460134", "WI6120250", "WI6120331", "WI7350127"], /202\d[^]*forever chemical[^]*Since July 1, 2026, the state's limits? (is|are) 4[^]*bottled water, or a filter certified to reduce PFAS[^]*Boiling doesn't help/, /202\d[^]*químicos? eternos?[^]*Desde el 1 de julio de 2026[^]*agua embotellada, o un filtro certificado para reducir PFAS[^]*Hervir[^]*no ayuda/],
    [["WI2650060", "WI1250084", "WI6620165", "WI1110100"], /1 in 10[^]*The action level is 15[^]*filter certified for lead, or bottled water[^]*Boiling doesn't help/, /1 de cada 10[^]*El nivel de acción es 15[^]*filtro certificado para plomo, o agua embotellada[^]*Hervir[^]*no ayuda/],
  ];
  assert.deepEqual(boxes.flatMap((n) => n.action!.systems!).sort(), kinds.flatMap((k) => k[0]).sort());
  for (const n of boxes) {
    const ids = n.action!.systems!, [, en, es] = kinds.find((k) => k[0].includes(ids[0]))!;
    assert.equal(n.action!.priority, -1);
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => ids.includes(s.pwsid))).map((r) => r.zcta).sort(), n.zips, ids[0]);
    assert.match(n.en, en, ids[0]); assert.match(n.es, es, ids[0]);
    if (kinds[0][0].includes(ids[0])) { assert.match(n.action!.en, /not an order from the state/, ids[0]); assert.match(n.action!.es, /no una orden del estado/, ids[0]); }
    for (const id of ids) {
      const own = notes.filter((m) => m.systems?.includes(id));
      assert.equal(own.filter((m) => /in the box above/.test(m.en)).length, 1, id);
      for (const m of own) assert.doesNotMatch(m.en, /bottled/, id);
    }
  }
  // The state's list gives a group and no number: 38 systems carry its own words, and so does Bridgeport, which buys Prairie du Chien's water.
  const group = notes.filter((m) => /above the health advisory level in one or more samples/.test(m.en) && m.systems);
  assert.equal(new Set(group.flatMap((m) => m.systems!).filter((s) => s !== "WI6120331")).size, 38);
  // A system the state puts in that group is never shown as "Nothing flagged".
  const said = advisedSystems(notes as Parameters<typeof advisedSystems>[0]);
  for (const id of group.flatMap((m) => m.systems!)) assert.ok(said[id], id);
  // The stricter advice for some people stays out of the box at the top.
  for (const n of notes.filter((m) => m.section === "fish" && /pregnant/.test(m.en))) assert.ok(!n.fish);
  for (const n of notes.filter((m) => m.fish)) assert.match(n.en, /no one should eat/);
});
t("Illinois: the system with the most people in the big towns comes first, and none is there by its office's address", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/IL/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "IL", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Chicago, Aurora, Springfield, Peoria, Rockford, Joliet, Champaign, Decatur, Waukegan, Rock Island, Carbondale, Bloomington, Quincy, Kankakee, Collinsville, Crest Hill.
  for (const [z, id] of [["60601", "IL0316000"], ["60505", "IL0894070"], ["62701", "IL1671200"], ["61602", "IL1435030"], ["61101", "IL2010300"], ["60435", "IL1970450"], ["61820", "IL0195300"], ["62521", "IL1150150"], ["60085", "IL0971900"], ["61201", "IL1610650"], ["62901", "IL0770150"], ["61701", "IL1130200"], ["62301", "IL0010650"], ["60901", "IL0915030"], ["62234", "IL1194280"], ["60403", "IL1970250"]]) assert.equal(at(b, z).water[0].system.pwsid, id, z);
  // A person put three of them in a ZIP code by hand, from the town or prison they serve (pipeline-us/places/by_hand.csv).
  for (const r of rows("zcta-water") as ZctaWater[]) for (const s of r.systems) assert.ok(s.match === "overlap" || (s.places?.length && (s.match === "community" || ["IL0570050", "IL1355100", "IL1977070"].includes(s.pwsid))), `${s.pwsid} in ${r.zcta}`);
  // Stray pieces of Elizabeth's and Tampico's outlines no longer put them in these ZIP codes (pipeline-il/stray.py).
  for (const [z, name] of [["61074", /elizabeth/i], ["61346", /tampico/i]] as const) assert.ok(!at(b, z).water.some((w) => name.test(w.system.name)), z);
});
t("Illinois: advice on what to drink leads only where that system is, and the system's own record points up to it in one short line", () => {
  type N = { en: string; es: string; section: string; url: string; heading?: object; systems?: string[]; zips?: string[]; fish?: { none: { zips: string[] }[] }; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const { notes } = JSON.parse(readFileSync("content/states/IL/state.json", "utf8")) as { notes: N[] };
  const ties = JSON.parse(readFileSync("public/data/IL/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  const kinds: [string[], RegExp, RegExp][] = [
    [["IL1190200", "IL1790400", "IL1970250"], /bottled water, or a filter certified to reduce PFAS[^]*Boiling doesn't help/, /agua embotellada, o un filtro certificado para reducir PFAS[^]*Hervir no ayuda/],
    [["IL0110500", "IL0111150", "IL0311620", "IL0311950", "IL0312100", "IL0890250", "IL0894070", "IL0894380", "IL0970550", "IL0970800", "IL1610250"], /1 in 10 taps had[^]*bottled water, or a filter certified for lead[^]*Boiling doesn't take lead out/, /1 de cada 10 llaves[^]*agua embotellada, o un filtro certificado para plomo[^]*Hervir el agua no quita el plomo/],
    [["IL0375125", "IL0890500", "IL0995050", "IL0995425"], /radium[^]*Use bottled water[^]*Boiling doesn't take radium out/, /radio[^]*Use agua embotellada[^]*Hervir el agua no quita el radio/],
    [["IL0750050"], /arsenic[^]*Use bottled water[^]*Don't boil it/, /arsénico[^]*Use agua embotellada[^]*No la hierva/],
  ];
  assert.deepEqual(boxes.map((n) => n.action!.systems![0]).sort(), kinds.flatMap((k) => k[0]).sort());
  for (const n of boxes) {
    const [id] = n.action!.systems!;
    const [, en, es] = kinds.find((k) => k[0].includes(id))!;
    assert.equal(n.action!.priority, -1);
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => s.pwsid === id)).map((r) => r.zcta).sort(), n.zips, id);
    assert.match(n.en, en, id); assert.match(n.es, es, id);
    if (kinds[0][0].includes(id)) { assert.match(n.action!.en, /not an order from the state/, id); assert.match(n.action!.es, /no una orden del estado/, id); }
    const own = notes.filter((m) => m.systems?.includes(id));
    assert.equal(own.filter((m) => /in the box above/.test(m.en)).length, 1, id);
    for (const m of own) assert.doesNotMatch(m.en, /bottled/, id);
  }
  // A newer round on the state's site comes before EPA's older number, with both dates. The state's search hides rounds older than two years unless it is given dates.
  const acorn = notes.filter((n) => n.systems?.includes("IL1590220") && /152/.test(n.en));
  assert.match(acorn[0].en, /152\.8 .*January to June 2019.*two newer rounds.*came back 0/); assert.match(acorn[0].es, /152\.8 .*enero a junio de 2019.*dos rondas más nuevas.*dieron 0/);
  const grove = boxes.find((n) => n.action!.systems![0] === "IL0311950")!;
  assert.match(grove.en, /13\.9 .*just under.*17\.4 from January to June 2026/); assert.match(grove.es, /13\.9 .*apenas por debajo.*17\.4 de enero a junio de 2026/);
  // The notes about eating no fish hold the ZIP codes worked out from the map.
  const made = JSON.parse(readFileSync("pipeline-il/fish-zips.json", "utf8")) as Record<string, string[]>;
  assert.deepEqual(notes.flatMap((n) => n.fish?.none.map((f) => [...f.zips].sort()) ?? []).sort(), Object.values(made).map((z) => [...z].sort()).sort());
  // How often to eat a fish isn't "nobody should eat it", and advice for some people stays out of the line at the top.
  for (const n of notes.filter((m) => m.section === "fish" && /pregnant/.test(m.en))) assert.ok(!n.fish);
  for (const n of notes.filter((m) => m.fish)) assert.match(n.en, /no one should eat/);
});
t("Ohio: the system with the most people in the big towns comes first, and none is there by its office's address", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/OH/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "OH", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Columbus, Toledo, Cleveland, Akron, Cincinnati, Dayton, Youngstown, Canton, Steubenville, McDonald, Mansfield, Lima.
  for (const [z, id] of [["43215", "OH2504412"], ["43604", "OH4801411"], ["44114", "OH1801212"], ["44304", "OH7700011"], ["45202", "OH3102612"], ["45402", "OH5703512"], ["44503", "OH5002303"], ["44702", "OH7608112"], ["43952", "OH4102411"], ["44437", "OH7802003"], ["44902", "OH7002914"], ["45801", "OH0200811"]]) assert.equal(at(b, z).water[0].system.pwsid, id, z);
  for (const r of rows("zcta-water") as ZctaWater[]) for (const s of r.systems) assert.ok(s.match === "overlap" || (s.match === "community" && s.places?.length), `${s.pwsid} in ${r.zcta}`);
  // A stray piece of Swanton's outline, 15 miles from the rest, no longer puts it in this ZIP code (pipeline-oh/stray.py).
  assert.ok(!at(b, "43553").water.some((w) => w.system.pwsid === "OH2601212"));
});
t("Ohio: advice on what to drink leads only where that system is, and the system's own record points up to it in one short line", () => {
  type N = { en: string; es: string; section: string; url: string; heading?: object; systems?: string[]; zips?: string[]; fish?: { none: { zips: string[] }[] }; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const { notes } = JSON.parse(readFileSync("content/states/OH/state.json", "utf8")) as { notes: N[] };
  const ties = JSON.parse(readFileSync("public/data/OH/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  assert.deepEqual(boxes.map((n) => n.action!.systems![0]).sort(), ["OH1300812", "OH2903312", "OH5002303", "OH7801103", "OH7802003", "OH8400712"]);
  for (const n of boxes) {
    const [id] = n.action!.systems!;
    assert.equal(n.action!.priority, -1);
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => s.pwsid === id)).map((r) => r.zcta).sort(), n.zips, id);
    // A filter or bottled water, who worked out the average, and that boiling doesn't help.
    assert.match(n.en, /Ground Truth worked out the average[^]*bottled water, or a filter certified to reduce PFAS[^]*Boiling doesn't help/, id);
    assert.match(n.es, /Ground Truth calculó el promedio[^]*agua embotellada, o un filtro certificado para reducir PFAS[^]*Hervir no ayuda/, id);
    assert.match(n.action!.en, /not an order from the state/, id); assert.match(n.action!.es, /no una orden del estado/, id);
    const own = notes.filter((m) => m.systems?.includes(id));
    assert.equal(own.filter((m) => /in the box above/.test(m.en)).length, 1, id);
    for (const m of own) assert.doesNotMatch(m.en, /bottled/, id);
  }
  // The notes about eating no fish hold the ZIP codes worked out from the map. Two waters are there only because of the mud: they stay out of the line at the top.
  const { mahoning, dicks, ...made } = JSON.parse(readFileSync("pipeline-oh/fish-zips.json", "utf8")) as Record<string, string[]>;
  assert.deepEqual(notes.flatMap((n) => n.fish?.none.map((f) => [...f.zips].sort()) ?? []).sort(), Object.values(made).map((z) => [...z].sort()).sort());
  for (const z of [mahoning, dicks]) assert.ok(notes.some((n) => !n.fish && /not to wade or swim/.test(n.en) && JSON.stringify(n.zips) === JSON.stringify([...z].sort())));
  // How often to eat a fish isn't "nobody should eat it".
  for (const n of notes.filter((m) => m.section === "fish" && /one meal a (week|month)/.test(m.en))) assert.ok(!n.fish);
});
t("Montana: the system with the most people in the big towns comes first, and none is there by its office's address", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/MT/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "MT", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Billings, Missoula, Great Falls, Bozeman, Helena, Butte, Kalispell, Havre, Miles City, Glendive, Anaconda, Libby.
  for (const [z, id] of [["59102", "MT0000153"], ["59801", "MT0000294"], ["59401", "MT0000525"], ["59718", "MT0000161"], ["59601", "MT0000241"], ["59701", "MT0000170"], ["59901", "MT0000259"], ["59501", "MT0000524"], ["59301", "MT0000291"], ["59330", "MT0000229"], ["59711", "MT0000016"], ["59923", "MT0000274"]]) assert.equal(at(b, z).water[0].system.pwsid, id, z);
  for (const r of rows("zcta-water") as ZctaWater[]) for (const s of r.systems) assert.ok(s.match === "overlap" || (s.match === "community" && s.places?.length), `${s.pwsid} in ${r.zcta}`);
  // Stray pieces of an outline, miles from the rest, no longer put these in a ZIP code (pipeline-mt/stray.py).
  for (const [z, id] of [["59463", "MT0000138"], ["59025", "MT0000277"], ["59225", "MT0000415"]]) assert.ok(!at(b, z).water.some((w) => w.system.pwsid === id), z);
});
t("Montana: advice on what to drink leads only where that system is, and the system's own record points up to it in one short line", () => {
  type N = { en: string; es: string; section: string; heading?: object; systems?: string[]; zips?: string[]; fish?: { none: { zips: string[] }[] }; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const { notes } = JSON.parse(readFileSync("content/states/MT/state.json", "utf8")) as { notes: N[] };
  const ties = JSON.parse(readFileSync("public/data/MT/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  assert.deepEqual(boxes.map((n) => n.action!.systems![0]).sort(), ["083090041", "083090044", "MT0000432"]);
  for (const n of boxes) {
    const [id] = n.action!.systems!, germs = id !== "MT0000432";
    assert.equal(n.action!.priority, -1);
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => s.pwsid === id)).map((r) => r.zcta).sort(), n.zips, id);
    // Germs are the one thing that boiling fixes. Nitrate gets stronger.
    for (const x of [n.en, n.action!.en]) assert.match(x, germs ? /boil (it|the water) hard for 1 minute/ : /bottled water[^]*(Don't boil|Boiling makes)/, id);
    for (const x of [n.es, n.action!.es]) assert.match(x, germs ? /hierva el agua a borbotones por 1 minuto/ : /agua embotellada[^]*(No la hierva|Hervir el agua hace)/, id);
    const own = notes.filter((m) => m.systems?.includes(id));
    assert.equal(own.filter((m) => /in the box above/.test(m.en)).length, 1, id);
    for (const m of own) assert.doesNotMatch(m.en, /bottled/, id);
  }
  // The notes about eating no fish hold the ZIP codes that were worked out from the map or read by a person.
  const made = JSON.parse(readFileSync("pipeline-mt/fish-zips.json", "utf8")) as Record<string, string[]>;
  assert.deepEqual(notes.flatMap((n) => n.fish?.none.map((f) => [...f.zips].sort()) ?? []).sort(), Object.values(made).map((z) => [...z].sort()).sort());
  // The general size rules don't say who they are for, and advice for women and children isn't advice for everyone. Neither is in the line at the top.
  for (const n of notes.filter((m) => m.section === "fish" && /over 15 inches|stricter column/.test(m.en))) assert.ok(!n.fish);
});
t("New Jersey: the system that serves the most people in the big towns comes first, and none is there by its office's address", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/NJ/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "NJ", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Newark, Jersey City, Paterson, Elizabeth, Trenton, Camden, Atlantic City, Hoboken, Toms River, Vineland, Cherry Hill, Morristown, New Brunswick, Verona.
  for (const [z, id] of [["07105", "NJ0714001"], ["07302", "NJ0906001"], ["07501", "NJ1605002"], ["07201", "NJ2004001"], ["08608", "NJ1111001"], ["08102", "NJ0408001"], ["08401", "NJ0102001"], ["07030", "NJ0905001"], ["08753", "NJ1507005"], ["08360", "NJ0614003"], ["08002", "NJ0327001"], ["07960", "NJ1424001"], ["08901", "NJ1214001"], ["07044", "NJ0720001"]]) assert.equal(at(b, z).water[0].system.pwsid, id, z);
  for (const r of rows("zcta-water") as ZctaWater[]) for (const s of r.systems) assert.ok(s.match === "overlap" || (s.match === "community" && s.places?.length), `${s.pwsid} in ${r.zcta}`);
});
t("New Jersey: advice on what to drink leads only where that system is, and the system's own record points up to it in one short line", () => {
  type N = { en: string; es: string; section: string; heading?: object; systems?: string[]; zips?: string[]; advice?: true; fish?: { none: { zips: string[] }[] }; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const { notes } = JSON.parse(readFileSync("content/states/NJ/state.json", "utf8")) as { notes: N[] };
  const ties = JSON.parse(readFileSync("public/data/NJ/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  assert.deepEqual(boxes.map((n) => n.action!.systems![0]).sort(), ["NJ0108004", "NJ0251001", "NJ0315001", "NJ0320002", "NJ0710001", "NJ1436004", "NJ1508001", "NJ1615017", "NJ1710006", "NJ1903001", "NJ1911002"]);
  for (const n of boxes) {
    const [id] = n.action!.systems!;
    assert.equal(n.action!.priority, -1);
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => s.pwsid === id)).map((r) => r.zcta).sort(), n.zips, id);
    for (const x of [n.en, n.action!.en]) assert.match(x, /bottled water[^]*Boiling doesn't/i, id);
    for (const x of [n.es, n.action!.es]) assert.match(x, /agua embotellada[^]*Hervir el agua no/i, id);
    const own = notes.filter((m) => m.systems?.includes(id));
    assert.equal(own.filter((m) => /in the box above/.test(m.en)).length, 1, id);
    for (const m of own) assert.doesNotMatch(m.en, /bottled/, id);
  }
  // One new test over a New Jersey limit, where the state lists no violation.
  assert.deepEqual(notes.filter((n) => n.advice).flatMap((n) => n.systems!), ["NJ1411001", "NJ1216001", "NJ1427010", "NJ2112001"]);
  // The notes about eating no fish hold the ZIP codes that were worked out from the map.
  const made = JSON.parse(readFileSync("pipeline-nj/fish-zips.json", "utf8")) as Record<string, string[]>;
  assert.deepEqual(notes.flatMap((n) => n.fish?.none.map((f) => [...f.zips].sort()) ?? []).sort(), Object.values(made).map((z) => [...z].sort()).sort());
});
t("Idaho: the system that serves the most people in the big towns comes first, and none is there by its office's address", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/ID/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "ID", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Boise, Meridian, Nampa, Caldwell, Kuna, Idaho Falls, Pocatello, Twin Falls, Coeur d'Alene, Moscow, Rexburg, Mountain Home.
  for (const [z, id] of [["83703", "ID4010016"], ["83646", "ID4010097"], ["83686", "ID3140080"], ["83605", "ID3140013"], ["83634", "ID4010085"], ["83402", "ID7100039"], ["83201", "ID6030043"], ["83301", "ID5420058"], ["83814", "ID1280053"], ["83843", "ID2290023"], ["83440", "ID7330022"], ["83647", "ID4200032"]]) assert.equal(at(b, z).water[0].system.pwsid, id, z);
  for (const r of rows("zcta-water") as ZctaWater[]) for (const s of r.systems) assert.ok(s.match === "overlap" || (s.match === "community" && s.places?.length), `${s.pwsid} in ${r.zcta}`);
  // Stray pieces of an outline, miles from the rest, no longer put these in a ZIP code (pipeline-id/stray.py).
  for (const [z, id] of [["83821", "ID1090107"], ["83611", "ID4080031"], ["83425", "ID7260035"]]) assert.ok(!at(b, z).water.some((w) => w.system.pwsid === id), z);
});
t("Idaho: advice on what to drink leads only where that system is, and the system's own record points up to it in one short line", () => {
  type N = { en: string; es: string; section: string; heading?: object; systems?: string[]; zips?: string[]; counties?: string[]; about?: string[]; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const { notes } = JSON.parse(readFileSync("content/states/ID/state.json", "utf8")) as { notes: N[] };
  const ties = JSON.parse(readFileSync("public/data/ID/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading), id = (n: N) => n.about?.[0] ?? n.action!.systems![0];
  assert.deepEqual(boxes.map(id).sort(), ["ID1090101", "ID1110019", "ID1280322", "ID3140193", "ID4010066", "ID4200023", "ID4200026"]);
  const cedar = boxes.find((n) => id(n) === "ID1090101")!;
  assert.match(cedar.en, /E\. coli.*June 29, 2026 and again on September 18, 2026.*December 14, 2026 were clean/); assert.match(cedar.es, /E\. coli.*29 de junio de 2026 y otra vez el 18 de septiembre de 2026.*14 de diciembre de 2026 salieron limpias/);
  for (const n of boxes) {
    const p = id(n), where = ties.filter((r) => r.systems.some((s) => s.pwsid === p)).map((r) => r.zcta).sort();
    if (n.about) { assert.deepEqual(where, [], p); assert.equal(n.counties!.length, 1, p); } else { assert.deepEqual(where, n.zips, p); assert.equal(n.action!.priority, -1); }
    // Germs are the one thing that boiling fixes.
    for (const x of [n.en, n.action?.en ?? n.en]) assert.match(x, p === "ID1090101" ? /boil (it|the water) hard for 1 minute/ : /bottled water[^]*(Don't boil|Boiling (doesn't|makes))/i, p);
    for (const x of [n.es, n.action?.es ?? n.es]) assert.match(x, p === "ID1090101" ? /hierva (antes )?el agua a borbotones por 1 minuto/ : /agua embotellada[^]*(No la hierva|Hervir el agua)/i, p);
    const own = notes.filter((m) => m.systems?.includes(p));
    assert.equal(own.filter((m) => /in the box above/.test(m.en)).length, 1, p);
    for (const m of own) assert.doesNotMatch(m.en, /bottled/, p);
  }
  // No water in Idaho has do-not-eat advice for everyone, so no fish note claims one.
  assert.ok(notes.filter((n) => n.section === "fish").every((n) => !("fish" in n)));
});
t("Connecticut: the system that serves the most people in each ZIP code comes first, and none is there by its office's address", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/CT/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "CT", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Bridgeport, Hartford, New Haven, Waterbury, Danbury, New Britain, Bristol, Meriden, Manchester, New London, Norwich, Torrington.
  for (const [z, id] of [["06604", "CT0150011"], ["06103", "CT0640011"], ["06511", "CT0930011"], ["06702", "CT1510011"], ["06810", "CT0340011"], ["06051", "CT0890011"], ["06010", "CT0170011"], ["06450", "CT0800011"], ["06040", "CT0770021"], ["06320", "CT0950011"], ["06360", "CT1040011"], ["06790", "CT1430011"],
    // Greenwich, Stamford, Darien, New Canaan and Newtown were one outline with Bridgeport's on EPA's map (pipeline-ct/ct_lines.py).
    ["06830", "CT0570011"], ["06902", "CT1350011"], ["06820", "CT0350011"], ["06840", "CT0900011"], ["06470", "CT0970011"]]) assert.equal(at(b, z).water[0].system.pwsid, id, z);
  // EPA's map draws these eight in the wrong place or not at all. The state's own list names their town (pipeline-us/places/by_hand.csv).
  const byList = new Set(["CT0361011", "CT0709133", "CT0731021", "CT0798013", "CT0859071", "CT1085061", "CT1190021", "CT1341303"]), seen = new Set<string>();
  for (const r of rows("zcta-water") as ZctaWater[]) for (const s of r.systems) {
    if (s.match === "zip_listed") { seen.add(s.pwsid); assert.ok(s.places?.length, s.pwsid); }
    else assert.ok(s.match === "overlap" || (s.match === "community" && s.places?.length), `${s.pwsid} in ${r.zcta}`);
  }
  assert.deepEqual(seen, byList);
});
t("Connecticut: advice on what to drink leads only where that system is, and the system's own record points up to it in one short line", () => {
  type N = { en: string; es: string; heading?: object; systems?: string[]; zips?: string[]; advice?: true; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const { notes } = JSON.parse(readFileSync("content/states/CT/state.json", "utf8")) as { notes: N[] };
  const ties = JSON.parse(readFileSync("public/data/CT/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  assert.deepEqual(boxes.map((n) => n.action!.systems![0]).sort(), ["CT0419211", "CT0770021", "CT0970011", "CT1121131", "CT1698041"]);
  for (const n of boxes) {
    const [id] = n.action!.systems!;
    assert.equal(n.action!.priority, -1);
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => s.pwsid === id)).map((r) => r.zcta).sort(), n.zips, id);
    for (const x of [n.en, n.action!.en]) { assert.match(x, /bottled water/i, id); assert.match(x, /Boiling doesn't|Don't boil/, id); }
    for (const x of [n.es, n.action!.es]) { assert.match(x, /agua embotellada/i, id); assert.match(x, /Hervir(la| el agua)? no|No la hierva/, id); }
    const own = notes.filter((m) => m.systems?.includes(id));
    assert.equal(own.filter((m) => /in the box above/.test(m.en)).length, 1, id);
    for (const m of own) assert.doesNotMatch(m.en, /bottled/, id);
  }
  assert.deepEqual(notes.filter((n) => n.advice).flatMap((n) => n.systems!), ["CT0580031"]);
});
t("North Carolina: the system that serves the most people in each ZIP code comes first, and none is there by its office's address", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/NC/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "NC", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Charlotte, Raleigh, Greensboro, Durham, Winston-Salem, Fayetteville, Wilmington, Asheville, Greenville, Gastonia, Rocky Mount, Goldsboro, Hickory, Boone.
  for (const [z, id] of [["28202", "NC0160010"], ["27601", "NC0392010"], ["27401", "NC0241010"], ["27701", "NC0332010"], ["27101", "NC0234010"], ["28301", "NC0326010"], ["28401", "NC0465010"], ["28801", "NC0111010"], ["27834", "NC0474010"], ["28052", "NC0136010"], ["27801", "NC0464010"], ["27530", "NC0496010"], ["28601", "NC0118010"], ["28607", "NC0195010"]]) assert.equal(at(b, z).water[0].system.pwsid, id, z);
  for (const r of rows("zcta-water") as ZctaWater[]) for (const s of r.systems) assert.ok(s.match === "overlap" || (s.match === "community" && s.places?.length), `${s.pwsid} in ${r.zcta}`);
});
t("North Carolina: advice on what to drink leads only where that system is, and the system's own record points up to it in one short line", () => {
  type N = { en: string; es: string; heading?: { en: string; es: string }; systems?: string[]; zips?: string[]; advice?: true; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const { notes } = JSON.parse(readFileSync("content/states/NC/state.json", "utf8")) as { notes: N[] };
  const ties = JSON.parse(readFileSync("public/data/NC/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  assert.equal(boxes.length, 46); // 35 for PFAS and 11 for radium, uranium, alpha radiation or beryllium
  for (const n of boxes) {
    const [id] = n.action!.systems!;
    assert.equal(n.action!.priority, -1);
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => s.pwsid === id)).map((r) => r.zcta).sort(), n.zips, id);
    for (const x of [n.en, n.action!.en]) assert.match(x, /bottled water|filter certified/, id);
    for (const x of [n.es, n.action!.es]) assert.match(x, /agua embotellada|filtro certificado/, id);
    const own = notes.filter((m) => m.systems?.includes(id));
    assert.equal(own.filter((m) => /in the box above/.test(m.en)).length, 1, id);
    for (const m of own) assert.doesNotMatch(m.en, /bottled/, id);
    if (/still stands/.test(n.en)) assert.match(n.es, /sigue vigente/, id);
    else { assert.match(n.en, /(Ground Truth worked out the average|The state tested it once|PWC says).*Boiling doesn't help/, id); assert.match(n.es, /Hervir el agua no ayuda/, id); }
  }
  // In no ZIP code's list, or with advice that stands only in the record.
  assert.deepEqual(notes.filter((n) => n.advice).flatMap((n) => n.systems!).sort(), ["NC0326140", "NC0368108", "NC3041128", "NC4092199"]);
});
t("Pennsylvania: the system that serves the most people in each ZIP code comes first, by the people counted inside each outline", () => {
  const zctas = [{ zcta: "17000", lat: 40.3, lon: -76.9, county_name: "X County" }] as unknown as Zcta[];
  const b0 = bundle({ zctas, water: [sys("PA0000001"), sys("PA0000002")], zctaWater: [{ zcta: "17000", systems: [{ pwsid: "PA0000001", share: 0.9, match: "overlap", inside: 0.1 }, { pwsid: "PA0000002", share: 0.05, match: "overlap", inside: 0.6, open: true }] }] as unknown as ZctaWater[] });
  assert.deepEqual(at(b0, "17000").water.map((w) => [w.system.pwsid, w.inside, !!w.open]), [["PA0000002", 0.6, true], ["PA0000001", 0.1, false]]);
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/PA/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "PA", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Philadelphia, Pittsburgh, Allentown, Erie, Reading, Scranton, Lancaster, Harrisburg, York, Altoona, Easton, State College, Emmaus, Berwick.
  for (const [z, id] of [["19103", "PA1510001"], ["15222", "PA5020038"], ["18102", "PA3390024"], ["16501", "PA6250028"], ["19601", "PA3060059"], ["18503", "PA2359008"], ["17601", "PA7360058"], ["17101", "PA7220049"], ["17401", "PA7670100"], ["16601", "PA4070023"], ["18042", "PA3480050"], ["16801", "PA4140096"], ["18049", "PA3390032"], ["18603", "PA4190013"]]) assert.equal(at(b, z).water[0].system.pwsid, id, z);
  const ties = rows("zcta-water") as ZctaWater[];
  // No system is in a ZIP code by its office address. Three are there by a town's name, and say which.
  for (const r of ties) for (const s of r.systems) assert.ok(s.match === "overlap" || (s.match === "community" && s.places?.length), `${s.pwsid} in ${r.zcta}`);
  assert.deepEqual(ties.filter((r) => r.systems.some((s) => s.match === "community")).map((r) => r.zcta).sort(), ["15522", "15655", "17844"]);
  // A lead result of 3 percent lead can't be real.
  assert.ok(!(b.water.find((s) => s.pwsid === "PA4110043") as { lead_copper?: unknown }).lead_copper);
});
t("Pennsylvania: advice on what to drink leads only where that system is, and the system's own record points up to it in one short line", () => {
  type N = { en: string; es: string; heading?: { en: string; es: string }; systems?: string[]; zips?: string[]; action?: { en: string; es: string; priority: number; systems?: string[] } };
  const { notes } = JSON.parse(readFileSync("content/states/PA/state.json", "utf8")) as { notes: N[] };
  const ties = JSON.parse(readFileSync("public/data/PA/zcta-water.json", "utf8")).rows as ZctaWater[];
  const boxes = notes.filter((n) => n.heading);
  assert.equal(boxes.length, 32); // 22 for PFAS, 5 for nitrate, 3 for arsenic, 1 for gross alpha and 1 for carbon tetrachloride
  for (const n of boxes) {
    const [id] = n.action!.systems!;
    assert.equal(n.action!.priority, -1);
    assert.deepEqual(ties.filter((r) => r.systems.some((s) => s.pwsid === id)).map((r) => r.zcta).sort(), n.zips, id);
    for (const x of [n.en, n.action!.en]) assert.match(x, /bottled water/, id);
    for (const x of [n.es, n.action!.es]) assert.match(x, /agua embotellada/, id);
    // The record's own line is short and doesn't say it all a third time.
    const own = notes.filter((m) => m.systems?.includes(id));
    assert.equal(own.length, 1, id);
    assert.match(own[0].en, /in the box above/); assert.match(own[0].es, /en el recuadro de arriba/);
    assert.doesNotMatch(own[0].en, /bottled/); assert.ok(own[0].en.length < 260, id);
    if (/PFOA|PFOS/.test(n.en)) { assert.match(n.en, /Ground Truth worked out the average.*Boiling doesn't help/); assert.match(n.es, /Ground Truth calculó.*Hervir el agua no ayuda/); }
    else { assert.match(n.en, /don't show if.*still stands/); assert.match(n.es, /No muestran si.*sigue vigente/); }
    if (/nitrate|arsenic/.test(n.en)) { assert.match(n.en, /Boiling makes/); assert.match(n.es, /Hervir el agua hace/); }
  }
  // Blue Heron Village is in no ZIP code's list, so its own record says it all.
  const alone = notes.filter((m) => m.systems?.includes("PA3060141"));
  assert.equal(alone.length, 1); assert.match(alone[0].en, /bottled water/);
  assert.ok(!ties.some((r) => r.systems.some((s) => s.pwsid === "PA3060141")));
});
t("Mississippi's cities have their own water system in their own ZIP code", () => {
  const f = "public/data/MS/zcta-water.json";
  if (!existsSync(f) || !readFileSync(f, "utf8").includes("MS0240003")) return console.log("   (no Mississippi data here, so this check was skipped)");
  const ties = new Map((JSON.parse(readFileSync(f, "utf8")).rows as ZctaWater[]).map((r) => [r.zcta, r.systems.map((x) => x.pwsid)]));
  // Gulfport, Hattiesburg, Meridian, Laurel, Waynesboro, Waveland, Ocean Springs, Jackson: EPA's map leaves out all or most of the first seven.
  for (const [z, id] of [["39501", "MS0240003"], ["39401", "MS0180008"], ["39301", "MS0380005"], ["39440", "MS0340021"], ["39367", "MS0770003"], ["39576", "MS0230002"], ["39564", "MS0300005"], ["39204", "MS0250008"]]) assert.ok(ties.get(z)?.includes(id), `${id} isn't in ${z}`);
  // The computer's outlines had put Tradition, DeSoto Trails, West Harrison and Tuxachanie in downtown Gulfport, and Bayside of Hancock County too.
  // Two systems of the same name-part: Hinds County's isn't in Philadelphia. And Jackson's well system isn't in Clinton.
  for (const z of ["39350", "39365", "39325", "39051", "39346", "39337"]) assert.ok(!ties.get(z)?.includes("MS0250022"), `MS0250022 is in ${z}`);
  assert.ok(ties.get("39350")?.includes("MS0500008") && ties.get("39212")?.includes("MS0250012") && !ties.get("39056")?.includes("MS0250012"));
  for (const id of ["MS0240266", "MS0240274", "MS0240277", "MS0240089", "MS0230071"]) for (const z of ["39501", "39507"]) assert.ok(!ties.get(z)?.includes(id), `${id} is in ${z}`);
  // Keesler Air Force Base has wells of its own. The computer had drawn its system in Gulfport.
  for (const z of ["39534", "39531"]) assert.ok(ties.get(z)?.includes("MS0240049"), `MS0240049 isn't in ${z}`);
  assert.ok(!ties.get("39507")?.includes("MS0240049"), "MS0240049 is in 39507");
  // EPA gave Pearlington the land of Diamondhead, and The Oaks the land of Ancient Oaks, by the names.
  assert.ok(!ties.get("39525")?.includes("MS0230067") && ties.get("39572")?.includes("MS0230067"), "Pearlington's system is in Diamondhead, or not in its own ZIP code");
  assert.ok(!ties.get("39532")?.includes("MS0240256") && ties.get("39571")?.includes("MS0240256"), "The Oaks is in 39532, or not in its own ZIP code");
  // On the list isn't enough: the one that serves the most people there has to come FIRST in the report.
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/MS/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "MS", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  for (const [z, id] of [["39534", "MS0240049"], ["39531", "MS0240001"], ["39507", "MS0240003"], ["39525", "MS0230005"], ["39532", "MS0240001"], ["39560", "MS0240005"]]) assert.equal(at(b, z).water[0].system.pwsid, id, z);
});
t("Jackson: the plant news goes with the main system, Maddox Road has its own note, and the state's lead advice has a heading", () => {
  const f = "public/data/local/MS.json";
  if (!existsSync(f)) return console.log("   (no Mississippi here, so this check was skipped)");
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/MS/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "MS", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water"), local: JSON.parse(readFileSync(f, "utf8")) });
  const [MAIN, WELLS] = ["MS0250008", "MS0250012"];
  let plant = 0;
  for (const z of b.zctas!) {
    const r = at(b, z.zcta), on = new Set([...r.water.map((w) => w.system.pwsid), ...[...r.waterOthers, ...r.unplaced, ...r.nowhere].map((x) => x.pwsid)]);
    const about = (id: string) => r.notes.filter((n) => n.systems?.includes(id)).length;
    assert.deepEqual([about(MAIN), about(WELLS)], [on.has(MAIN) ? 1 : 0, on.has(WELLS) ? 1 : 0], z.zcta);
    plant += about(MAIN);
    // The advice is in every ZIP code of the three counties, once, with its heading, and never inside a record.
    const advice = r.notes.filter((n) => /certified for lead/.test(n.en));
    assert.equal(advice.length, ["Hinds", "Madison", "Rankin"].includes(z.county_name) ? 1 : 0, z.zcta);
    assert.ok(advice.every((n) => /City of Jackson/.test(n.heading!.en) && /Ciudad de Jackson/.test(n.heading!.es) && !n.systems), z.zcta);
    // Nowhere else is a word on the two plants.
    assert.ok(r.notes.every((n) => !/Fewell|Curtis/.test(n.en + n.es) || n.systems?.length === 1), z.zcta);
  }
  assert.ok(plant >= 18, `${plant} ZIP codes have the plant news`);
  // The advice leads the things to do where a Jackson system is listed, and only there.
  const leads = (zip: string) => /JXN Water/.test(pickActions(at(b, zip))[0].text?.en ?? "");
  for (const zip of ["39209", "39212", "39056"]) assert.ok(leads(zip), zip);
  for (const zip of ["39110", "39042", "39145"]) assert.ok(!pickActions(at(b, zip)).some((x) => /JXN/.test(x.text?.en ?? "")), zip);
  assert.deepEqual(at(b, "39209").notes.filter((n) => n.systems).map((n) => n.systems![0]), [MAIN, WELLS]);
});
t("Alabama: a town's or a base's own system comes first at home, and where the records don't settle the order the report says so", () => {
  const rows = (n: string) => JSON.parse(readFileSync(`public/data/AL/${n}.json`, "utf8")).rows;
  const b = bundle({ state: "AL", zctas: rows("zcta"), water: rows("water-systems"), zctaWater: rows("zcta-water") });
  // Laceys Spring, Redstone Arsenal, Madison, Mulga.
  for (const [z, id] of [["35754", "AL0001088"], ["35808", "AL0000899"], ["35758", "AL0000885"], ["35118", "AL0000755"]]) assert.equal(at(b, z).water[0].system.pwsid, id, z);
  // EPA's computer drew the Army post's system in Laceys Spring too, across the river.
  const ties = rows("zcta-water") as ZctaWater[];
  assert.deepEqual(ties.filter((r) => r.systems.some((s) => s.pwsid === "AL0000899")).map((r) => r.zcta), ["35808"]);
  for (const r of ties) for (const s of r.systems) assert.ok(s.match !== "zip_listed" || (s.places?.length && s.places_es?.length), `${s.pwsid} is in ${r.zcta} by its address alone`);
  const open = ties.filter((r) => r.systems.some((s) => s.places?.[0].includes("may also serve homes"))).map((r) => r.zcta);
  assert.equal(open.length, 22);
  for (const z of ["35077", "35752", "35130"]) {
    const first = at(b, z).water[0];
    assert.ok(open.includes(z) && first.how === "zip_listed", z);
    assert.match(translate("en", "water_by_hand", { places: first.places!.join(", ") }), /other systems may also serve homes.*don't show which one serves the most\. It may not reach your home/);
    assert.match(translate("es", "water_by_hand", { places: first.places_es!.join(", ") }), /es posible que otros sistemas también den servicio.*no muestran cuál da servicio a más casas\. Puede que no llegue a su casa/);
  }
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

// The same for the lines a person wrote: advice on what to drink has a heading, which puts it above the list of systems.
for (const st of STATES) {
  const f = `public/data/local/${st}.json`;
  if (!existsSync(f)) continue;
  for (const x of (JSON.parse(readFileSync(f, "utf8")) as StateLocal).notes ?? []) {
    if (x.section !== "water" || x.systems) continue;
    const drink = /bottled water|boil it (hard )?for|filter certified for lead/.test(x.en);
    assert.equal(!!x.heading, drink, `${st}: ${x.en.slice(0, 60)}`);
    if (x.heading) assert.ok(x.heading.en && x.heading.es && !/\babove\b/.test(x.en) && !/arriba/.test(x.es), `${st}: ${x.heading.en}`);
  }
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

t("what Vermont's own reports list and EPA's file doesn't have is shown, with the state as the source, and never as open or fixed", () => {
  const rows = JSON.parse(readFileSync("public/data/VT/water-systems.json", "utf8")).rows as WaterSystem[];
  const has = rows.filter((r) => r.state_reports);
  assert.equal(has.length, 38);
  assert.equal(has.reduce((n, r) => n + r.state_reports!.violations.length, 0), 89);
  const at = (id: string) => stateLines(rows.find((r) => r.pwsid === id)!);
  assert.deepEqual(at("VT0005254").map((l) => [l.contaminant, l.begin, l.end, l.now]), [["Total trihalomethanes (disinfection byproduct)", "2025-07-01", "2025-09-30", false]]); // Barre City
  assert.deepEqual(at("VT0005189").map((l) => [l.quarters, l.now]), [[5, true]]); // Barton, over through the newest report
  assert.deepEqual(at("VT0005539").map((l) => l.end), [null]); // no end date in the report
  assert.deepEqual(at("VT0005268").map((l) => [l.contaminant.slice(0, 7), l.end]), [["E. coli", "2023-08-10"]]);
  assert.ok(needsLook(rows.find((r) => r.pwsid === "VT0005189")!, "2026-09-30") && !needsLook(rows.find((r) => r.pwsid === "VT0005254")!, "2026-09-30"));
  for (const r of has) {
    assert.ok(r.state_reports!.reports.length && r.state_reports!.reports.every((x) => x.url.startsWith("https://dec.vermont.gov/")), r.pwsid);
    for (const v of r.state_reports!.violations) {
      assert.ok(!r.violations_5y.some((e) => e.contaminant === v.contaminant && e.begin === v.begin), `${r.pwsid} ${v.contaminant} ${v.begin} is in EPA's file too`);
      assert.ok(hasSpanish(v.contaminant), v.contaminant);
    }
  }
  const nv = (JSON.parse(readFileSync("public/data/NV/water-systems.json", "utf8")).rows as WaterSystem[]).filter((r) => r.state_reports);
  assert.deepEqual(nv.map((r) => [r.pwsid, r.state_reports!.other_kind, needsLook(r, "2026-09-30")]), [["NV0005066", true, false]]); // Sunset MHP: EPA has it as a missed test
  for (const lang of ["en", "es"] as const) for (const k of ["state_vio_head", "state_vio_head_kind", "state_vio_no_end", "state_vio_note", "sys_state_only", "act_water_state"]) assert.notEqual(translate(lang, k), k);
});
t("a line that says there are no violations says whose record that is, and that it can miss some", () => {
  assert.equal(whoseCopy(["VT0005254"]), "violations_copy");
  for (const id of ["WY5600020", "NN0403000", "083090009"]) assert.equal(whoseCopy([id]), "violations_copy_epa", id); // no state reports these
  assert.equal(whoseCopy(["MT0000001", "083090009"]), "violations_copy_epa");
  for (const lang of ["en", "es"] as const) {
    for (const k of ["violations_none", "violations_none_since", "sys_nothing_flagged", "sys_nothing_flagged_older", "water_missing_clean", "water_missing_clean_since"]) assert.match(translate(lang, k, { since: "2021", n: 2 }), /EPA/, `${lang} ${k}`);
    assert.match(translate(lang, "violations_copy"), lang === "en" ? /EPA's copy.*state reported.*months behind.*can miss/ : /copia.*EPA.*estado.*meses de atraso.*no incluir/);
    assert.doesNotMatch(translate(lang, "violations_copy_epa"), /state|estado/);
  }
  const view = readFileSync("src/components/ReportView.tsx", "utf8");
  assert.equal(view.split('t("violations_none")').length, 2, "the line is said in one place, and that place adds whose copy it is");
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
  for (const st of ["AL", "LA", "MS", "SD", "WY", "PA", "NC", "CT", "ID", "NJ", "MT", "OH", "IL", "MA", "SC", "WI", "TN", "RI", "CO", "MO", "GA", "ME", "FL", "VT", "MD", "KS", "WA", "UT", "NH", "DE", "MN", "ND", "IA", "AK", "NM"]) addWords(st, JSON.parse(readFileSync(`content/states/${st}/words.json`, "utf8")));
  for (const [lang, may, not] of [["en", /may also serve/, /may not reach your home/], ["es", /Es posible que/, /Puede que no llegue a su casa/]] as const) {
    for (const st of ["AL", "LA", "MS", "SD", "WY", "PA", "NC", "CT", "ID", "NJ", "MT", "OH", "IL", "MA", "SC", "WI", "TN", "RI", "CO", "MO", "GA", "ME", "FL", "VT", "MD", "KS", "WA", "UT", "NH", "DE", "MN", "ND", "IA"]) for (const k of ["water_missing_zip", "water_missing_zip_1"]) assert.match(translate(lang, k, {}, st), may);
    assert.match(translate(lang, "water_community_town", { places: "X" }, "AK"), not);
    for (const k of ["who_town_match", "who_tribal_match"]) assert.doesNotMatch(translate(lang, k, {}, "NM"), /chapter/);
  }
  const tie = (JSON.parse(readFileSync("public/data/AZ/zcta-water.json", "utf8")).rows as ZctaWater[]).find((z) => z.zcta === "86028")!.systems.find((x) => x.pwsid === "AZ0401704")!;
  assert.match(translate("es", "water_community_town", { places: tie.places_es!.join(", ") }, "AZ"), /(al|el) Parque Nacional del Bosque Petrificado/);
});

// Brookside Village stood under a box that said its water was far over the limits, as "Nothing flagged. Open for its record."
const DRINK = /bottled water|\bboil(ing)?\b|unboiled|filter certified/i;
const OPEN = /^(boil|failing|over|pfas)_([A-Z]{2}\d{7}|\d{9})$/;
const fileOf = (st: string, f: string) => { const p = `public/data/${st}/${f}`; return existsSync(p) ? JSON.parse(readFileSync(p, "utf8")) : {}; };
const localOf = (st: string) => JSON.parse(readFileSync(`public/data/local/${st}.json`, "utf8")) as StateLocal;
t("only Vermont's notes and Acorn Acres' newer lead tests are marked to stand first in a record, so every other record stands as it did", () => {
  assert.ok(localOf("VT").notes.some((n) => n.first));
  for (const st of STATES) if (st !== "VT") assert.deepEqual(localOf(st).notes.filter((n) => n.first && !n.systems!.every((p) => p.startsWith("VT") || p === "IL1590220")), [], st);
});
// Named in any state's advice or notices: a system next door is listed over the line too.
const advisedAnywhere = new Set(STATES.flatMap((st) => [
  ...Object.keys(advisedSystems(localOf(st).notes)),
  ...((fileOf(st, "local-facts.json").facts ?? []) as LocalFact[]).flatMap((f) => OPEN.exec(f.key)?.[2] ?? []),
]));
for (const st of STATES) {
  t(`${st}: no system that an advice box or an open notice names is shown as if nothing were flagged`, () => {
    const local = localOf(st), near = fileOf(st, "neighbors.json"), rows = (f: string) => fileOf(st, f).rows ?? [];
    for (const x of local.notes) {
      if (x.heading) assert.ok(namedIn(x).length, `${st}: the box "${x.heading.en}" doesn't say which systems it names`);
      // The ones that only say what EPA's file doesn't show about an old notice give no advice.
      if (x.systems && DRINK.test(x.en) && !/They don't show if people were told/.test(x.en)) assert.ok(x.advice || pointsUp(x), `${st}: a note on ${x.systems} says what to drink and isn't marked as advice`);
    }
    const b = bundle({ state: st, local, zctas: rows("zcta.json"), water: rows("water-systems.json"), zctaWater: rows("zcta-water.json"), limits: rows("water-limits.json"), pfas: [...rows("pfas.json"), ...(near.pfas ?? [])], facts: fileOf(st, "local-facts.json").facts ?? [],
      lands: rows("lands.json"), ...(near.systems ? { neighbors: { water: near.systems, zctaWater: near.zctas } } : {}) });
    const wrong: string[] = [];
    for (const z of b.zctas) {
      const r = at(b, z.zcta), boxes = r.notes.filter((x) => x.heading);
      for (const { system: s } of r.water) if (advisedAnywhere.has(s.pwsid) && !needsLook(s, r.newestQuarter, r.limits[s.pwsid], r.pfas[s.pwsid], r.notices[s.pwsid], r.advice[s.pwsid])) wrong.push(`${z.zcta} ${s.pwsid} ${s.name}`);
      // Only named, at the end of the section: the mark there comes from the notice or the advice.
      for (const s of [...r.waterOthers, ...r.unplaced, ...r.nowhere]) if (advisedAnywhere.has(s.pwsid) && !r.notices[s.pwsid] && !r.advice[s.pwsid]) wrong.push(`${z.zcta} ${s.pwsid} ${s.name} (only named)`);
      for (const s of [...r.water.map((w) => w.system), ...r.waterOthers, ...r.unplaced, ...r.nowhere]) {
        const a = r.advice[s.pwsid];
        if (a?.where === "box") assert.ok(boxes.some((x) => namedIn(x).includes(s.pwsid)), `${z.zcta}: ${s.name} sends the reader to a box that isn't there`);
        if (a && !s.violations_5y.length && !r.notices[s.pwsid]) assert.ok(a.basis, `${z.zcta}: ${s.name} has advice and no violations on record, and nothing says where the advice comes from`);
      }
    }
    assert.deepEqual(wrong, []);
  });
}

t("one EPA file says resolved, the other open: it is shown as open and says so, and nothing else changes", () => {
  const v = (contaminant: string, begin: string, end = "2024-02-22") => ({ contaminant, rule: "R", begin, end, returned_to_compliance: true, status: "Resolved", fixed: end });
  const d = (kind: "real" | "status", contaminant: string, begin: string, letter = "O") => ({ kind, contaminant, begin, end: "2024-02-22", says: "Resolved", letter, read: "2026-12-29", pulled: "2026-12-22" });
  const list = [v("Lead and copper (rule requirements)", "2022-12-10"), v("Lead and copper (rule requirements)", "2023-06-01"), v("Arsenic", "2022-12-10")];
  const out = asOpen(list, [d("real", "Lead and copper (rule requirements)", "2022-12-10")]);
  assert.deepEqual(out.map(isOpen), [true, false, false]);
  assert.equal(list[0].end, "2024-02-22");      // the record itself keeps what the big download says
  assert.deepEqual(violationLines(out, "2026-09-30").map((l) => [l.kind, !!l.disputed]), [["open", true], ["past", false], ["past", false]]);
  assert.deepEqual(asOpen(list, [{ ...d("status", "Arsenic", "2022-12-10", "K"), says: "Addressed" }]), list);
  // "Known" means still in noncompliance (EPA's dictionary), so it can't stand beside "Resolved" without being shown as open (Illinois' IL0050100).
  assert.deepEqual(asOpen(list, [d("status", "Arsenic", "2022-12-10", "K")]).map(isOpen), [false, false, true]);
  assert.equal(asOpen(list), list);
  for (const l of ["en", "es"] as const) for (const k of ["violation_disputed", "act_water_disputed", "act_water_disputed_if", "differs_real", "differs_resolved"]) assert.ok(!/not fixed|isn't fixed|sin corregir|no se corrige|\bundefined\b/.test(translate(l, k, { what: "x", system: "y" })), k);
});

t("New York: no system reads as clean while EPA's file misses the state's violations", () => {
  assert.equal(recordsGap("NY4100050"), "NY");
  for (const id of ["020000001", "NJ0238001", "CT0150011", "PA2450136"]) assert.equal(recordsGap(id), null, id); // EPA oversees tribal systems, and the file has their records
  const local = JSON.parse(readFileSync("public/data/local/NY.json", "utf8")) as StateLocal;
  const g = local.records_gap!;
  for (const l of ["en", "es"] as const) {
    assert.ok(g.heading[l] && g[l].includes(l === "en" ? "December 31, 2026" : "31 de diciembre de 2026") && g.links.every((x) => x[l] && /^https:/.test(x.url)));
    assert.doesNotMatch(g[l], /permission|permiso/i); // the records are missing; that is what we wait for
    for (const k of ["gap_none", "gap_closed", "gap_names"]) {
      const line = translate(l, k, { n: 3, state: l === "en" ? "New York" : "Nueva York", since: translate(l, "gap_none_5y") });
      assert.match(line, l === "en" ? /can't tell/ : /podemos saber/);
      assert.doesNotMatch(line, /Nothing flagged|\{/);
    }
  }
  // The State Health Department lets people reuse what it publishes if they name it, give the dates and say it gives no warranty.
  const credit = local.notes!.filter((n) => n.url === "https://www.health.ny.gov/about/data_use.htm");
  assert.equal(credit.length, 1);
  assert.ok(!credit[0].zips && !credit[0].counties && !credit[0].systems);
  // The sentence is the Department's own, word for word (its data use policy, saved December 31, 2026).
  for (const l of ["en", "es"] as const) assert.ok(credit[0][l].includes("\"The New York State Department of Health makes no representation, warranty or guarantee relating to the data or analyses derived from these data.\""), l);
  assert.match(credit[0].en, /December 30, 2026.*December 31, 2026/);
  assert.match(credit[0].es, /30 de diciembre de 2026.*31 de diciembre de 2026/);
  // No other state says it.
  for (const st of STATES.filter((x) => x !== "NY")) assert.ok(!(JSON.parse(readFileSync(`public/data/local/${st}.json`, "utf8")) as StateLocal).records_gap, st);
  // The page chooses these lines by the system's own number, wherever a "nothing on record" line can stand.
  const view = readFileSync("src/components/ReportView.tsx", "utf8");
  for (const k of ["sys_nothing_flagged_older", "sys_nothing_flagged", "violations_none", "water_missing_clean"]) for (const m of view.matchAll(new RegExp(`"${k}"`, "g"))) assert.match(view.slice(Math.max(0, m.index - 330), m.index), /gap/, k);
});

t("New York: the city's own number, and its state list isn't called test results", () => {
  const local = JSON.parse(readFileSync("public/data/local/NY.json", "utf8")) as StateLocal;
  const city = local.contacts!.find((x) => x.system === "NY7003493")!;
  assert.deepEqual(city.call.map((x) => x.tel), ["311", "2126399675"]);
  const gen = JSON.parse(readFileSync("src/lib/states.gen.json", "utf8")).states as Record<string, { waterLookupWords?: Record<string, { before: string; after: string }> }>;
  for (const l of ["en", "es"] as const) {
    const w = gen.NY.waterLookupWords![l];
    assert.doesNotMatch(w.before, /test results|resultados/i);
    assert.match(w.after, l === "en" ? /no test results.*yearly water quality report/ : /no trae resultados de pruebas.*informe anual/);
    assert.ok(w.after.includes("{id}"));
  }
});

t("Arizona's and Nevada's lookups come with the steps to use them", () => {
  const gen = JSON.parse(readFileSync("src/lib/states.gen.json", "utf8")).states as Record<string, { waterLookupWords?: Record<string, { after: string }> }>;
  for (const d of ["AZ", "NV"]) for (const l of ["en", "es"] as const) assert.match(gen[d].waterLookupWords![l].after, /\{id\}.*Water System No\..*Search For Water Systems/, `${d} ${l}`);
  // The names of the menus and links, as on Phoenix's and Truckee Meadows' pages on December 31, 2026.
  for (const l of ["en", "es"] as const) {
    assert.match(gen.AZ.waterLookupWords![l].after, /Sample Results.*TCR Sample Results/);
    assert.match(gen.NV.waterLookupWords![l].after, /Coliform\/Microbial Sample Results.*Lead And Copper Sample Summary Results.*Chem\/Rad Samples\/Results/);
  }
  // What the letters mean: the slides by Texas's water agency on the same kind of lookup (dww-bacteriological.pdf), and the Arizona page as seen on December 31, 2026.
  assert.match(gen.AZ.waterLookupWords!.en.after, /A means absent \(not found\) and P means present \(found\)/);
  assert.match(gen.AZ.waterLookupWords!.es.after, /A significa ausente .* P significa presente/);
});

t("a lookup that isn't a list of test results isn't called one", () => {
  // Utah's numbers start UTAH and some of Delaware's and Washington's have letters in the middle. Their records need the line too.
  assert.match(readFileSync("src/components/ReportView.tsx", "utf8"), /\{s\.pwsid\.startsWith\(report\.state\) && waterLookup && \(/);
  const gen = JSON.parse(readFileSync("src/lib/states.gen.json", "utf8")).states as Record<string, { waterLookup: string | null; waterLookupWords?: Record<string, { before: string; link: string; after: string }> }>;
  // EPA's ECHO has violations and lead and copper only. The others were looked at on December 31, 2026, or come from the research notes.
  const other = ["AR", "CT", "MN", "NY", "PA", "SD"].filter((d) => gen[d]);
  const echo = Object.keys(gen).filter((d) => gen[d].waterLookup?.startsWith("https://echo.epa.gov"));
  assert.ok(echo.length >= 10);
  // Alabama's own lookup only says it moved, to an address that didn't answer on December 31, 2026, so its systems get EPA's site.
  assert.ok(echo.includes("AL"));
  for (const d of [...echo, ...other]) for (const l of ["en", "es"] as const) {
    const w = gen[d].waterLookupWords?.[l];
    assert.ok(w, `${d} ${l}`);
    assert.doesNotMatch(w.before, /latest|más recientes/i, d);
    assert.match(w.after, l === "en" ? /yearly water quality report|past year/ : /informe anual|año pasado/, d);
    if (echo.includes(d)) assert.match(w.after, l === "en" ? /lead and copper tests.*doesn't show other test results/ : /plomo y cobre.*No muestra otros resultados/, d);
  }
});

(async () => {
  // Each real difference in a state's log is open in the report the app builds, and its system is marked.
  const { loadState } = await import("../src/lib/data");
  globalThis.fetch = (async (u: string) => { const p = `public${new URL(String(u), "http://x").pathname}`; return existsSync(p) ? new Response(readFileSync(p)) : new Response("", { status: 404 }); }) as unknown as typeof fetch;
  const log = JSON.parse(readFileSync("pipeline/status-differences.json", "utf8")) as Record<string, { differs: { kind: string; says: string; letter: string; pwsid: string; contaminant: string; begin: string }[] }>;
  for (const [st, x] of Object.entries(log)) {
    const real = x.differs.filter((d) => (d.kind === "real" && d.letter === "O") || (d.says === "Resolved" && d.letter === "K"));
    if (!real.length) continue;
    const b = await loadState(st as (typeof STATES)[number]);
    for (const d of real) {
      const s = b.water.find((w) => w.pwsid === d.pwsid)!;
      assert.ok(s.violations_5y.some((v) => v.contaminant === d.contaminant && v.begin === d.begin && v.disputed && isOpen(v)), `${st} ${d.pwsid} ${d.contaminant} ${d.begin}`);
      assert.ok(currentViolations(s.violations_5y, "2026-09-30").some((l) => l.disputed) && needsLook(s, "2026-09-30", undefined), d.pwsid);
    }
    t(`${st}: ${real.length} that one EPA file has resolved and the other open are shown as open`, () => {});
  }
  console.log(`${n} headline tests passed`);
})().catch((e) => { console.error(e); process.exit(1); });
