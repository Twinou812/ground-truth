// Run: npx jiti tests/lookup.test.ts  (uses the made-up sample data)
import { existsSync, readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { buildReport, countWells, leadActionLevel, milesBetween, wellsOver, withoutRepeats, zipsInCounty, type Report } from "../src/lib/lookup";
import { niceName } from "../src/lib/names";
import { numberCounty, STATES, stateForZip, stateFromFips, stateName, tribalOverseer } from "../src/lib/states";
import { addWords, joinList, stateList, translate } from "../src/lib/i18n";
import { speechPieces, voiceMatches } from "../src/lib/speech";
import { fullDate, monthSpan, monthYear, parseMonth } from "../src/lib/dates";
import { isOutage, leadAbove, needsLook, pickActions, wellAsks } from "../src/lib/actions";
import { currentViolations, isOpen, isPipeList, isStaffing, newestQuarterEnd, olderRecord, urgency, violationLines } from "../src/lib/violations";
import { geometryContains, featureContains } from "../src/lib/inside";
import { asFeatures, loadState } from "../src/lib/data";
import type { StateBundle, StateLocal, Violation, WaterSystem } from "../src/lib/types";
import type { FeatureCollection, Geometry } from "geojson";

const r = (f: string) => JSON.parse(readFileSync(`sample-data/TX/${f}`, "utf8"));
const fac = r("facilities.json");
const bundle: StateBundle = {
  zctas: r("zcta.json").rows, water: r("water-systems.json").rows, zctaWater: r("zcta-water.json").rows,
  wells: r("wells-grid.json").rows, tri: fac.tri, superfund: fac.superfund, dataCenters: fac.data_centers,
  hazards: r("zcta-hazards.json").rows, limits: r("water-limits.json").rows, pfas: r("pfas.json").rows, flood: r("flood-claims.json").rows,
  meta: {}, missing: [], sample: true,
};

// Each state's own wording, links and notes, as scripts/states.mjs made them (npm test runs it first).
const locals = Object.fromEntries(STATES.map((st) => [st, JSON.parse(readFileSync(`public/data/local/${st}.json`, "utf8")) as StateLocal]));
for (const st of STATES) addWords(st, locals[st].words);

const shapes = r("zcta-shapes.json") as FeatureCollection<Geometry, { zcta: string }>;

const firstCurrent = (list: Violation[]) => currentViolations(list, null)[0];

// The shapes below are copied from EPA's file: a limit checked every quarter is one closed violation per quarter.
const quarter = (contaminant: string, y: number, q: number, status = "Archived"): Violation => {
  const end = `${y}-${["03-31", "06-30", "09-30", "12-31"][q - 1]}`;
  return { contaminant, rule: `${contaminant} Rule`, begin: `${y}-${["01", "04", "07", "10"][q - 1]}-01`, end, returned_to_compliance: true, status, fixed: end };
};
const quarters = (contaminant: string, from: number, to: number, status?: string) =>
  Array.from({ length: to - from + 1 }, (_, i) => quarter(contaminant, Math.floor((from + i) / 4), ((from + i) % 4) + 1, status));
const Q = (y: number, q: number) => y * 4 + q - 1;

let n = 0;
function t(name: string, fn: () => void) { fn(); n++; console.log("ok", name); }

t("distance Austin to Houston about 146 miles", () => {
  const d = milesBetween(30.27, -97.74, 29.76, -95.37);
  assert.ok(d > 140 && d < 150, String(d));
});

t("ZIP 76537 finds system A, nearby well cell, data center within 10 mi", () => {
  const rep = buildReport(bundle, { kind: "zip", zip: "76537", lat: 30.82, lon: -97.6 });
  assert.equal(rep.water[0].system.pwsid, "TX0000001");
  assert.equal(rep.well?.id, "c1");
  assert.equal(rep.dataCenters.length, 1);
  assert.equal(rep.tri.length, 0);
  const acts = pickActions(rep);
  assert.ok(acts.length <= 3 && acts.length > 0, JSON.stringify(acts));
  console.log("   actions:", acts.map((a) => a.key ?? a).join(", "));
});

t("ZIP 79936 with lead above action level puts lead first", () => {
  const rep = buildReport(bundle, { kind: "zip", zip: "79936", lat: 31.77, lon: -106.3 });
  const acts = pickActions(rep);
  assert.equal((acts[0] as { key?: string }).key ?? acts[0], "act_lead_water");
});

t("ZIP 77029 finds factory and Superfund within 3 miles", () => {
  const rep = buildReport(bundle, { kind: "zip", zip: "77029", lat: 29.76, lon: -95.26 });
  assert.equal(rep.tri.length, 1);
  assert.equal(rep.superfund.length, 1);
});

t("pin in far West Texas with no data gives empty sections, no crash", () => {
  const rep = buildReport(bundle, { kind: "pin", lat: 30.0, lon: -104.0 });
  assert.equal(rep.well, null);
  assert.equal(rep.tri.length, 0);
});

t("point in polygon works whichever way the rings wind, and holes are outside", () => {
  const cw = { type: "Polygon" as const, coordinates: [[[0, 0], [0, 2], [2, 2], [2, 0], [0, 0]]] };
  const ccw = { type: "Polygon" as const, coordinates: [[[0, 0], [2, 0], [2, 2], [0, 2], [0, 0]]] };
  const holed = { type: "Polygon" as const, coordinates: [cw.coordinates[0], [[0.5, 0.5], [1.5, 0.5], [1.5, 1.5], [0.5, 1.5], [0.5, 0.5]]] };
  assert.ok(geometryContains(cw, 1, 1) && geometryContains(ccw, 1, 1));
  assert.ok(!geometryContains(cw, 3, 1) && !geometryContains(ccw, 3, 1));
  assert.ok(!geometryContains(holed, 1, 1) && geometryContains(holed, 0.2, 0.2));
});

t("a pin uses the ZIP area it is inside, not the nearest ZIP center", () => {
  // Inside 78626's square, but closer to... itself; move to the edge nearer 76537's center.
  const rep = buildReport(bundle, { kind: "pin", lat: 30.739, lon: -97.6 }, { zctaShapes: shapes });
  assert.equal(rep.zcta?.zcta, "78626");
  assert.equal(rep.zctaHow, "inside");
  // Outside every ZIP area: no borrowed ZIP data, only a note naming the closest ZIP.
  const out = buildReport(bundle, { kind: "pin", lat: 30.75, lon: -97.75 }, { zctaShapes: shapes });
  assert.equal(out.zcta, null);
  assert.equal(out.hazards, null);
  assert.equal(out.water.length, 0);
  assert.ok(["76537", "78626"].includes(out.outsideZipNear ?? ""));
  // Outlines couldn't load: fall back to the nearest ZIP and say so.
  const near = buildReport(bundle, { kind: "pin", lat: 30.75, lon: -97.75 });
  assert.equal(near.zctaHow, "nearest");
});

t("real well tests win over a closer model-only cell", () => {
  const rep = buildReport(bundle, { kind: "zip", zip: "76537", lat: 30.82, lon: -97.6 });
  assert.equal(rep.well?.id, "c1");
  assert.equal(rep.arsenicModelP, 0.05);
});

t("a factory with 0 lb released on site does not trigger the factory action", () => {
  const rep = buildReport(bundle, { kind: "zip", zip: "79936", lat: 31.77, lon: -106.3 });
  assert.equal(rep.tri.length, 1);
  assert.ok(!pickActions(rep).some((a) => a.key === "act_tri"));
});

t("housing shares from very few homes don't trigger the lead paint action", () => {
  const rep = buildReport(bundle, { kind: "zip", zip: "79101", lat: 35.2, lon: -101.84 });
  assert.equal(rep.hazards?.housing?.units, 14);
  assert.ok(!pickActions(rep).some((a) => a.key === "act_lead_paint"));
});

t("people on public water get the yearly water report action when there's room", () => {
  const rep = buildReport(bundle, { kind: "zip", zip: "76537", lat: 30.82, lon: -97.6 });
  assert.ok(pickActions(rep).some((a) => a.key === "act_ccr"));
});

t("TopoJSON shape files load, and a point lands in the right county", () => {
  const topo = JSON.parse(readFileSync("node_modules/us-atlas/counties-10m.json", "utf8"));
  const fc = asFeatures<{ name: string }>(topo, "counties");
  assert.ok(fc && fc.features.length > 3000);
  const hit = fc!.features.filter((f) => String(f.id).startsWith("48")).find((f) => featureContains(f, -97.6, 30.82));
  assert.equal(hit?.properties.name, "Williamson");
  assert.equal(asFeatures(topo, "nope"), null);
  assert.equal(asFeatures(null, "x"), null);
});

t("water system names read in ordinary case, keeping district letters", () => {
  assert.equal(niceName("CITY OF GEORGETOWN"), "City of Georgetown");
  assert.equal(niceName("JARRELL SCHWERTNER WSC"), "Jarrell Schwertner WSC");
  assert.equal(niceName("HARRIS COUNTY MUD 106"), "Harris County MUD 106");
  assert.equal(niceName("CITY OF O'DONNELL"), "City of O'Donnell");
  assert.equal(niceName("CITY OF LA JOYA"), "City of La Joya");
  assert.equal(niceName("MAYER DWID"), "Mayer DWID");
  assert.equal(niceName("EPCOR - TUBAC"), "EPCOR - Tubac");
  assert.equal(niceName("CITY OF DEL RIO"), "City of Del Rio");
  assert.equal(niceName("TOWN OF LOS YBANEZ"), "Town of Los Ybanez");
  assert.equal(niceName("COLONIA DE LA PAZ WSC"), "Colonia de la Paz WSC");
  assert.equal(niceName("ST JAMES WATER DISTRICT 1"), "St. James Water District 1");
  assert.equal(niceName("TOWN OF ST GABRIEL"), "Town of St. Gabriel");
  // EPA files some back to front.
  assert.equal(niceName("WILDERNESS THE"), "The Wilderness");
  assert.equal(niceName("HILLS OF OLIVER CREEK THE"), "The Hills of Oliver Creek");
  assert.equal(niceName("HURLEY, TOWN OF"), "Town of Hurley");
  assert.equal(niceName("ROY (VILLAGE OF)"), "Village of Roy");
  assert.equal(niceName("LAS VEGAS (CITY OF)"), "City of Las Vegas");
  assert.equal(niceName("MAGDALENA VILLAGE OF"), "Village of Magdalena");
});

t("outage, PFAS and flood claims reach the report and the actions", () => {
  const rep = buildReport(bundle, { kind: "zip", zip: "78626", lat: 30.66, lon: -97.66 });
  assert.equal(rep.limits["TX0000002"]?.priority, "Outage");
  assert.equal(pickActions(rep)[0].key, "act_outage");
  const ep = buildReport(bundle, { kind: "zip", zip: "79936", lat: 31.77, lon: -106.3 });
  assert.equal(ep.pfas["TX0000003"]?.pfoa_max_ppt, 6.1);
  assert.ok(pickActions(ep).some((a) => a.key === "act_pfas") || pickActions(ep).length === 3);
  assert.equal(isOutage({ priority: "Outage", stage: null }), true);
  assert.equal(isOutage({ priority: null, stage: "System is out of water" }), true);
  assert.equal(isOutage({ priority: "180-day supply", stage: "Mandatory, no outside watering (M3)" }), false);
  const hou = buildReport(bundle, { kind: "zip", zip: "77029", lat: 29.76, lon: -95.26 });
  assert.equal(hou.floodClaims?.claims, 412);
});

t("a pin outside every mapped service area still lists the ZIP's systems, and says the spot didn't match", () => {
  const sq = (lat: number, lon: number, d: number) => ({ type: "Polygon" as const, coordinates: [[[lon - d, lat - d], [lon + d, lat - d], [lon + d, lat + d], [lon - d, lat + d], [lon - d, lat - d]]] });
  const boundaries = { type: "FeatureCollection" as const, features: [{ type: "Feature" as const, properties: { pwsid: "TX0000001" }, geometry: sq(30.82, -97.6, 0.01) }] };
  const inside = buildReport(bundle, { kind: "pin", lat: 30.82, lon: -97.6 }, { zctaShapes: shapes, boundaries });
  assert.equal(inside.water[0]?.atSpot, true);
  const rural = buildReport(bundle, { kind: "pin", lat: 30.86, lon: -97.55 }, { zctaShapes: shapes, boundaries });
  assert.equal(rural.zcta?.zcta, "76537");
  assert.equal(rural.outsideWaterAreas, true);
  // Never "no public water system here": the ZIP's systems, marked as not matched to the spot.
  assert.equal(rural.waterScope, "zip_near");
  assert.equal(rural.water[0]?.system.pwsid, "TX0000001");
  // And the actions say "if your water bill says", since it may not be theirs.
  assert.ok(pickActions(rural).every((a) => !a.key.startsWith("act_water") || a.key.endsWith("_if")));
});

t("with no system on record for the ZIP, the county's systems are listed", () => {
  const z = bundle.zctas.find((r) => r.zcta === "76537")!;
  const b2 = { ...bundle, zctaWater: bundle.zctaWater.map((r) => (r.zcta === "76537" ? { ...r, systems: [] } : r)) };
  const rep = buildReport(b2, { kind: "zip", zip: "76537", lat: z.lat, lon: z.lon });
  const sameCounty = bundle.zctas.filter((r) => r.county_name === z.county_name).map((r) => r.zcta);
  const hasOthers = b2.zctaWater.some((r) => sameCounty.includes(r.zcta) && r.systems.length);
  if (hasOthers) {
    assert.equal(rep.waterScope, "county");
    assert.ok(rep.water.length > 0);
  } else {
    assert.equal(rep.waterScope, null);
  }
});

t("the lead action level drops from 15 to 10 ppb on Nov 1, 2027", () => {
  const sys = { ...bundle.water[0], lead_copper: { lead_90th_ppb: 12, copper_90th_mgl: 0.1, period_end: "2027-06-30", lead_above_action: false, copper_above_action: false } };
  assert.equal(leadActionLevel(new Date(2027, 9, 31)), 15);
  assert.equal(leadActionLevel(new Date(2027, 10, 1)), 10);
  assert.equal(leadAbove(sys, new Date(2027, 9, 31)), false);
  assert.equal(leadAbove(sys, new Date(2027, 10, 1)), true);
});

t("an open E. coli violation comes first, and many systems get 'if your bill says'", () => {
  const germs = { ...bundle.water[0], pwsid: "TXG", name: "Germ Water Co", violations_5y: [{ contaminant: "E. coli", begin: "2026-01-01", end: "open" as const, returned_to_compliance: false }] };
  const b2 = { ...bundle, water: [...bundle.water, germs], zctaWater: bundle.zctaWater.map((r) => (r.zcta === "76537" ? { ...r, systems: [...r.systems, { pwsid: "TXG", share: 0.2, match: "overlap" as const }] } : r)) };
  const rep = buildReport(b2, { kind: "zip", zip: "76537", lat: 30.82, lon: -97.6 });
  const acts = pickActions(rep);
  assert.equal(acts[0].key, "act_germs_ecoli_if");
  assert.equal(acts[0].params?.system, "Germ Water Co");
});

t("every open violation counts: a germ problem wins over a newer open one of another kind, in any order", () => {
  const v = (contaminant: string, begin: string, open = true) => ({ contaminant, begin, end: open ? ("open" as const) : "2025-06-30", returned_to_compliance: !open });
  const orders = [
    [v("Coliform (TCR)", "2025-03-01"), v("Total Trihalomethanes (TTHM)", "2026-04-01")],
    [v("Total Trihalomethanes (TTHM)", "2026-04-01"), v("Coliform (TCR)", "2025-03-01")],
    [v("Nitrate", "2026-05-01"), v("Arsenic", "2026-06-01"), v("Coliform (TCR)", "2024-01-01"), v("E. coli", "2024-02-01", false)],
  ];
  for (const list of orders) {
    const sys = { ...bundle.water[0], violations_5y: list };
    const b2 = { ...bundle, water: [sys, ...bundle.water.slice(1)] };
    const rep = buildReport(b2, { kind: "zip", zip: "76537", lat: 30.82, lon: -97.6 });
    const acts = pickActions(rep);
    assert.equal(acts[0].key, rep.water.length > 1 ? "act_germs_coliform_if" : "act_germs_coliform", JSON.stringify(list.map((x) => x.contaminant)));
    assert.equal(acts[0].params?.date?.slice(0, 4), list.find((x) => x.contaminant.startsWith("Coliform"))!.begin.slice(0, 4));
  }
  // E. coli outranks coliform, and nitrate outranks a newer arsenic one.
  assert.equal(firstCurrent([v("Coliform (TCR)", "2026-01-01"), v("E. coli", "2025-01-01")])?.contaminant, "E. coli");
  assert.equal(firstCurrent([v("Arsenic", "2026-06-01"), v("Nitrate", "2025-01-01")])?.contaminant, "Nitrate");
  // A fixed germ violation doesn't raise the germ alert.
  assert.equal(firstCurrent([v("E. coli", "2026-01-01", false), v("Arsenic", "2025-01-01")])?.contaminant, "Arsenic");
  // The list shows open ones first, then the ones that ended.
  const ordered = violationLines([v("TTHM", "2026-04-01", false), v("Arsenic", "2024-01-01"), v("E. coli", "2023-01-01")], null).map((x) => x.contaminant);
  assert.deepEqual(ordered, ["E. coli", "Arsenic", "TTHM"]);
  // Both languages have the new wording, and none of it claims a boil notice was issued.
  for (const lang of ["en", "es"] as const)
    for (const k of ["act_germs_ecoli", "act_germs_ecoli_if", "act_germs_coliform", "act_germs_coliform_if"]) {
      const text = translate(lang, k, { system: "X", date: "May 2026" });
      assert.ok(!text.includes("{"), `${lang} ${k}`);
      assert.ok(!/follow any boil|siga cualquier aviso/i.test(text));
    }
});

t("slivers under 1% of a ZIP are dropped when a bigger system serves it, unless they have something to look at", () => {
  const clean = bundle.water.map((w) => (w.pwsid === "TX0000002" ? { ...w, violations_5y: [], lead_copper: undefined, history: undefined } : w));
  const sliver = bundle.zctaWater.map((r) => (r.zcta === "76537" ? { ...r, systems: [...r.systems, { pwsid: "TX0000002", share: 0.004, match: "overlap" as const }] } : r));
  const at = { kind: "zip" as const, zip: "76537", lat: 30.82, lon: -97.6 };
  const rep = buildReport({ ...bundle, water: clean, limits: [], pfas: [], zctaWater: sliver }, at);
  assert.deepEqual(rep.water.map((w) => w.system.pwsid), ["TX0000001"]);
  assert.deepEqual(rep.waterOthers.map((w) => w.pwsid), ["TX0000002"]);
  // The same sliver, over a limit up to the newest quarter on record, is shown in full.
  const over = clean.map((w) => (w.pwsid === "TX0000002" ? { ...w, violations_5y: quarters("Uranium", Q(2022, 1), Q(2026, 2)) } : w));
  assert.deepEqual(buildReport({ ...bundle, water: over, limits: [], pfas: [], zctaWater: sliver }, at).water.map((w) => w.system.pwsid), ["TX0000001", "TX0000002"]);
});

t("a layer that didn't load is reported as missing, not as 'nothing found'", () => {
  const rep = buildReport({ ...bundle, tri: [], superfund: [], missing: ["facilities"] }, { kind: "zip", zip: "77029", lat: 29.76, lon: -95.26 });
  assert.deepEqual(rep.missing, ["facilities"]);
});

t("a pin inside a service area we have no record for isn't called 'likely on a well'", () => {
  const sq = (lat: number, lon: number, d: number) => ({ type: "Polygon" as const, coordinates: [[[lon - d, lat - d], [lon + d, lat - d], [lon + d, lat + d], [lon - d, lat + d], [lon - d, lat - d]]] });
  const boundaries = { type: "FeatureCollection" as const, features: [{ type: "Feature" as const, properties: { pwsid: "TX_NOT_IN_RECORDS" }, geometry: sq(30.82, -97.6, 0.01) }] };
  const rep = buildReport(bundle, { kind: "pin", lat: 30.82, lon: -97.6 }, { zctaShapes: shapes, boundaries });
  assert.equal(rep.outsideWaterAreas, false);
  // Falls back to the systems that overlap the ZIP, as a ZIP lookup would.
  assert.equal(rep.water[0]?.system.pwsid, "TX0000001");
  assert.notEqual(rep.water[0]?.how, "pin");
});

t("the county list leaves out a big system next door that only touches the edge of one ZIP", () => {
  const z = bundle.zctas.find((r) => r.zcta === "76537")!;
  const big = { ...bundle.water[0], pwsid: "TXBIG", name: "Big City Next Door", population: 900000, counties: ["Other County"] };
  const local = { ...bundle.water[0], pwsid: "TXLOCAL", name: "Local Water Co", population: 3000, counties: [z.county_name] };
  const edgeOnly = { ...bundle.water[0], pwsid: "TXEDGE", name: "Edge Only", population: 500000, counties: null };
  const b2 = {
    ...bundle,
    water: [...bundle.water, big, local, edgeOnly],
    zctaWater: bundle.zctaWater.map((r) =>
      r.zcta === "76537" ? { ...r, systems: [] } : r.zcta === "78626" ? { ...r, systems: [{ pwsid: "TXBIG", share: 0.3, match: "overlap" as const }, { pwsid: "TXLOCAL", share: 0.05, match: "overlap" as const }, { pwsid: "TXEDGE", share: 0.02, match: "overlap" as const }] } : r,
    ),
  };
  const rep = buildReport(b2, { kind: "zip", zip: "76537", lat: z.lat, lon: z.lon });
  const ids = rep.water.map((w) => w.system.pwsid);
  assert.equal(rep.waterScope, "county");
  assert.ok(ids.includes("TXLOCAL"));
  assert.ok(!ids.includes("TXBIG"), "listed for another county");
  assert.ok(!ids.includes("TXEDGE"), "only a sliver, no county list");
});

t("a map pick and a ZIP lookup in the same ZIP list the same systems, with the spot's system first", () => {
  const sq = (lat: number, lon: number, d: number) => ({ type: "Polygon" as const, coordinates: [[[lon - d, lat - d], [lon + d, lat - d], [lon + d, lat + d], [lon - d, lat + d], [lon - d, lat - d]]] });
  const other = { ...bundle.water[0], pwsid: "TXOTHER", name: "Other Water Co", population: 800 };
  const b2 = { ...bundle, water: [...bundle.water, other], zctaWater: bundle.zctaWater.map((r) => (r.zcta === "76537" ? { ...r, systems: [{ pwsid: "TXOTHER", share: 0.6, match: "overlap" as const }, ...r.systems] } : r)) };
  const boundaries = { type: "FeatureCollection" as const, features: [{ type: "Feature" as const, properties: { pwsid: "TX0000001" }, geometry: sq(30.82, -97.6, 0.01) }] };
  const pin = buildReport(b2, { kind: "pin", lat: 30.82, lon: -97.6 }, { zctaShapes: shapes, boundaries });
  const zip = buildReport(b2, { kind: "zip", zip: "76537", lat: 30.82, lon: -97.6 });
  assert.equal(pin.zcta?.zcta, "76537");
  assert.deepEqual(pin.water.map((w) => w.system.pwsid).sort(), zip.water.map((w) => w.system.pwsid).sort());
  assert.equal(pin.water[0].system.pwsid, "TX0000001");
  assert.equal(pin.water[0].atSpot, true);
  assert.equal(pin.waterScope, "spot");
  // Actions for a map pick always say "if your water bill says".
  assert.ok(pickActions(pin).every((a) => !/^act_(water|lead_water|germs|pfas|outage)/.test(a.key) || a.key.endsWith("_if")));
});

t("a county pick lists the ZIP codes in that county, in order", () => {
  const b = { zctas: [
    { zcta: "76513", lat: 0, lon: 0, county_fips: "48027", county_name: "Bell" },
    { zcta: "76502", lat: 0, lon: 0, county_fips: "48027", county_name: "Bell County" },
    { zcta: "78626", lat: 0, lon: 0, county_fips: "48491", county_name: "Williamson" },
  ] };
  assert.deepEqual(zipsInCounty(b, "Bell"), ["76502", "76513"]);
  assert.deepEqual(zipsInCounty(b, "Bell County"), ["76502", "76513"]);
  assert.deepEqual(zipsInCounty(b, ""), []);
});

t("the county list puts the systems that cover the most of the county first, not the biggest city next door", () => {
  const z = bundle.zctas.find((r) => r.zcta === "76537")!;
  const nextDoor = { ...bundle.water[0], pwsid: "TXNEXT", name: "Big City Next Door", population: 190000, counties: null };
  const home = { ...bundle.water[0], pwsid: "TXHOME", name: "Home Town Water", population: 40000, counties: null };
  const b2 = {
    ...bundle,
    water: [...bundle.water, nextDoor, home],
    zctas: [...bundle.zctas, { ...z, zcta: "76599" }],
    zctaWater: [
      ...bundle.zctaWater.map((r) =>
        r.zcta === "76537" ? { ...r, systems: [] } : r.zcta === "78626" ? { ...r, systems: [{ pwsid: "TXNEXT", share: 0.42, match: "overlap" as const }, { pwsid: "TXHOME", share: 0.5, match: "overlap" as const }] } : r,
      ),
      { zcta: "76599", systems: [{ pwsid: "TXHOME", share: 0.9, match: "overlap" as const }] },
    ],
  };
  const rep = buildReport(b2, { kind: "zip", zip: "76537", lat: z.lat, lon: z.lon });
  const ids = rep.water.map((w) => w.system.pwsid);
  assert.equal(rep.waterScope, "county");
  assert.ok(ids.indexOf("TXHOME") < ids.indexOf("TXNEXT"), ids.join(","));
});

t("a ZIP picks its state, and Louisiana says parish", () => {
  assert.equal(stateForZip("70086"), "LA");
  assert.equal(stateForZip("71101"), "LA");
  assert.equal(stateForZip("76537"), "TX");
  assert.equal(stateForZip("88510"), "TX");
  // A ZIP code of a state that is not on yet still says which one it is in.
  assert.equal(stateForZip("10001"), "NY");
  assert.equal(stateForZip("00901"), "PR");
  assert.equal(stateForZip("73960"), "TX");
  assert.equal(translate("en", "county", { county: "St. James" }, "LA"), "St. James Parish");
  assert.equal(translate("es", "county", { county: "St. James" }, "LA"), "Parroquia de St. James");
  assert.equal(translate("en", "county", { county: "Bell" }, "TX"), "Bell County");
  // A key Louisiana doesn't change falls back to the main wording.
  assert.equal(translate("en", "go", {}, "LA"), translate("en", "go", {}, "TX"));
});

t("a Louisiana report carries its state and the system's letter grade", () => {
  const z = { zcta: "70086", lat: 30.03, lon: -90.82, county_fips: "22093", county_name: "St. James" };
  const sysLA = { ...bundle.water[0], pwsid: "LA1093001", name: "Sample Parish Water" };
  const la = {
    ...bundle,
    state: "LA",
    zctas: [z],
    water: [sysLA],
    zctaWater: [{ zcta: "70086", systems: [{ pwsid: "LA1093001", share: 0.9, match: "overlap" as const }] }],
    limits: [],
    grades: [
      { pwsid: "LA1093001", year: 2024, grade: "C", score: 75 },
      { pwsid: "LA1093001", year: 2025, grade: "B", score: 84 },
    ],
  };
  const rep = buildReport(la, { kind: "zip", zip: "70086", lat: z.lat, lon: z.lon });
  assert.equal(rep.state, "LA");
  assert.equal(rep.grades["LA1093001"]?.grade, "B");
  assert.equal(rep.countyName, "St. James");
});

t("a study shows only near the places it sampled, and only in its own state", () => {
  const study = {
    id: "s1", state: "TX", who: "Sample University", who_kind: "university" as const,
    places: [{ name: "Sample monitor", lat: 30.82, lon: -97.6, radius_miles: 2 }],
    en: { title: "Sample study", when: "2023", found: "x", cant_tell: "y" },
    es: { title: "Estudio", when: "2023", found: "x", cant_tell: "y" },
    url: "https://example.org/study", checked: "2026-12-23",
  };
  const b2 = { ...bundle, studies: [study] };
  const near = buildReport(b2, { kind: "pin", lat: 30.83, lon: -97.6 }, { zctaShapes: shapes });
  const far = buildReport(b2, { kind: "pin", lat: 30.66, lon: -97.66 }, { zctaShapes: shapes });
  assert.equal(near.studies.length, 1);
  assert.equal(far.studies.length, 0);
  // A study can also be shown for a named ZIP a little farther away (with its distance said).
  const b3 = { ...bundle, studies: [{ ...study, places: [{ name: "Quarry monitor", lat: 30.82, lon: -97.68, radius_miles: 3 }], also_zips: ["76537"] }] };
  assert.equal(buildReport(b3, { kind: "zip", zip: "76537", lat: 30.82, lon: -97.6 }).studies.length, 1);
  assert.equal(buildReport(b3, { kind: "zip", zip: "78626", lat: 30.66, lon: -97.66 }).studies.length, 0);
});

t("read aloud finds Spanish voices under any tag and reads in sentence-sized pieces", () => {
  for (const tag of ["es", "es-MX", "es_US", "ES-es", "spa", "spa-USA"]) assert.ok(voiceMatches(tag, "es"), tag);
  assert.ok(!voiceMatches("en-US", "es"));
  assert.ok(!voiceMatches("est", "es"));
  assert.ok(voiceMatches("en_GB", "en"));
  const long = "One short sentence. " + "word ".repeat(120).trim() + ". Last one!";
  const p = speechPieces(long);
  assert.ok(p.every((x) => x.length <= 220), "no piece too long");
  assert.equal(p[0], "One short sentence.");
  assert.equal(p[p.length - 1], "Last one!");
  assert.equal(p.join(" ").replace(/\s+/g, " "), long.replace(/\s+/g, " "));
});

t("a system on tribal land is always listed for its ZIP, after the mapped ones, and goes to EPA, not the state", () => {
  const sys = (pwsid: string, name: string) => ({ pwsid, name, population: 900, source: "ground", violations_5y: [] });
  const mapped = [1, 2, 3, 4, 5, 6].map((k) => sys(`TX187000${k}`, `WSC ${k}`));
  const b: StateBundle = {
    ...bundle, state: "TX", local: locals.TX, water: [...mapped, sys("061870043", "Tribe #1"), sys("061870124", "Tribe #2")],
    zctaWater: [{ zcta: "76537", systems: [...mapped.map((m, k) => ({ pwsid: m.pwsid, share: 0.2 - k / 50, match: "overlap" as const })), { pwsid: "061870043", match: "community", places: ["the Tribe, east side"], places_es: ["la tribu, lado este"] }, { pwsid: "061870124", match: "community", places: ["the Tribe, west side"] }] }],
  };
  for (const place of [{ kind: "zip" as const, zip: "76537", lat: 30.82, lon: -97.6 }, { kind: "pin" as const, lat: 30.82, lon: -97.6 }]) {
    const rep = buildReport(b, place, { boundaries: { type: "FeatureCollection", features: [] }, countyName: "Williamson" });
    assert.deepEqual(rep.water.map((w) => w.system.pwsid), ["TX1870001", "TX1870002", "TX1870003", "TX1870004", "061870043", "061870124"]);
    assert.equal(rep.waterMore, 2);
    assert.deepEqual(rep.water[4].places, ["the Tribe, east side"]);
    assert.equal(rep.water[4].share, undefined);
  }
  // Without one, the list is as before: 4 shown, the rest counted.
  const plain = buildReport({ ...b, zctaWater: [{ zcta: "76537", systems: b.zctaWater[0].systems.slice(0, 6) }] }, { kind: "zip", zip: "76537", lat: 30.82, lon: -97.6 });
  assert.equal(plain.water.length, 4);
  assert.equal(plain.waterMore, 2);
  // A ZIP with no system of its own shows the county's: the tribal one is there, but never first.
  const near = buildReport({ ...b, zctas: [...b.zctas, { zcta: "76999", lat: 30.9, lon: -97.7, county_name: "Williamson" }] as StateBundle["zctas"] }, { kind: "zip", zip: "76999", lat: 30.9, lon: -97.7 }, { countyName: "Williamson" });
  assert.equal(near.waterScope, "county");
  assert.equal(near.water[0].system.pwsid, "TX1870001");
  assert.deepEqual(tribalOverseer("061620001"), { by: "epa", region: 6 });
  assert.equal(tribalOverseer("TX1620001"), null);
  assert.equal(tribalOverseer("LA1009011"), null);
  for (const st of [...STATES, null]) assert.match(translate("en", "overseer_epa", { region: 6 }, st), /EPA's Region 6/);
});

t("systems the list can't show are named once, and a county's systems with no ZIP are named too", () => {
  const sys = (pwsid: string, name: string, population = 900) => ({ pwsid, name, population, source: "ground", violations_5y: [] });
  const mapped = [1, 2, 3, 4, 5, 6].map((k) => sys(`TX246000${k}`, `WSC ${k}`));
  const b: StateBundle = {
    ...bundle, state: "TX",
    zctas: [{ zcta: "76537", lat: 30.82, lon: -97.6, county_fips: "48491", county_name: "Williamson" }] as StateBundle["zctas"],
    water: [...mapped, sys("TX2460020", "SLIVER MHP"), sys("TX2460030", "NOWHERE MUD"), sys("TX2460031", "WHOLESALE", 0), sys("TX1010001", "OTHER COUNTY MUD")],
    zctaWater: [{ zcta: "76537", systems: [...mapped.map((m, k) => ({ pwsid: m.pwsid, share: 0.2 - k / 50, match: "overlap" as const })), { pwsid: "TX2460020", share: 0, match: "overlap" }] }],
  };
  const rep = buildReport(b, { kind: "zip", zip: "76537", lat: 30.82, lon: -97.6 });
  assert.equal(rep.water.length, 4);
  assert.deepEqual(rep.waterOthers.map((x) => x.name), ["SLIVER MHP", "WSC 5", "WSC 6"]);
  assert.equal(rep.waterMore, 3);
  assert.deepEqual(rep.unplaced.map((x) => x.name), ["NOWHERE MUD"]);
  // Nothing left out: nothing said.
  const small = buildReport({ ...b, water: mapped.slice(0, 2), zctaWater: [{ zcta: "76537", systems: b.zctaWater[0].systems.slice(0, 2) }] }, { kind: "zip", zip: "76537", lat: 30.82, lon: -97.6 });
  assert.equal(small.waterOthers.length + small.unplaced.length, 0);
  assert.equal(numberCounty("TX2460001"), "48491");
  assert.equal(numberCounty("LA1033030"), "22033");
  assert.equal(numberCounty("061620001"), null);
});

t("cities EPA's map leaves out are listed in their own ZIP, and lead when no mapped system covers much of it", () => {
  const read = (st: string, f: string) => JSON.parse(readFileSync(`public/data/${st}/${f}`, "utf8")).rows;
  const of = (st: string, zip: string) => {
    const zctas = read(st, "zcta.json"), z = zctas.find((x: { zcta: string }) => x.zcta === zip);
    return buildReport({ ...bundle, state: st, local: locals[st], zctas, water: read(st, "water-systems.json"), zctaWater: read(st, "zcta-water.json"), grades: [], studies: [] } as StateBundle, { kind: "zip", zip, lat: z.lat, lon: z.lon });
  };
  for (const [st, id, zip, first] of [["LA", "LA1033030", "70791", true], ["LA", "LA1055193", "70518", false], ["LA", "LA1055035", "70592", false], ["TX", "TX0200832", "77583", true], ["TX", "TX0710163", "79821", null], ["TX", "TX1050187", "78620", false]] as const) {
    const rep = of(st, zip), i = rep.water.findIndex((w) => w.system.pwsid === id);
    assert.ok(i >= 0 && rep.water[i].how === "community" && rep.water[i].places?.length === 1, `${id} isn't in ${zip}`);
    if (first !== null) assert.equal(i === 0, first, `${id} in ${zip}`);
    assert.ok(!rep.unplaced.some((u) => u.pwsid === id));
  }
  // The other systems of the same city stay listed as systems of their own.
  assert.ok(of("LA", "70518").water.some((w) => w.system.pwsid === "LA1055003"));
  assert.ok(of("LA", "70592").water.some((w) => w.system.pwsid === "LA1055195"));
  // A town's own system is never left off its ZIP because rural systems cover more land.
  for (const [st, name, zip] of [["TX", "CITY OF LIVINGSTON", "77351"], ["TX", "CITY OF KAUFMAN", "75142"], ["TX", "CITY OF SULPHUR SPRINGS", "75482"], ["LA", "CITY OF MONROE WATER SYSTEM", "71203"], ["LA", "TOWN OF NEW LLANO WATER SYSTEM", "71446"]])
    assert.ok(of(st, zip).water.some((w) => w.system.name === name), `${name} isn't in ${zip}`);
});

t("the four tribal systems are in the published Texas and Louisiana data, tied to their own ZIPs", () => {
  const read = (st: string, f: string) => JSON.parse(readFileSync(`public/data/${st}/${f}`, "utf8")).rows;
  for (const [st, id, zip] of [["TX", "061620001", "78852"], ["TX", "061870043", "77351"], ["TX", "061870124", "77351"], ["LA", "061800001", "71351"]]) {
    const row = read(st, "water-systems.json").find((x: { pwsid: string }) => x.pwsid === id);
    assert.ok(row, `${id} is missing from ${st}`);
    assert.ok(row.population > 500 && row.boundary_type === undefined, id);
    const zctas = read(st, "zcta.json"), z = zctas.find((x: { zcta: string }) => x.zcta === zip);
    const live: StateBundle = { ...bundle, state: st, zctas, water: read(st, "water-systems.json"), zctaWater: read(st, "zcta-water.json"), grades: st === "LA" ? read(st, "water-grades.json") : [], studies: [] };
    const rep = buildReport(live, { kind: "zip", zip, lat: z.lat, lon: z.lon });
    assert.ok(rep.water.some((w) => w.system.pwsid === id && w.how === "community" && w.places?.length && w.places_es?.length), `${id} isn't in the report for ${zip}`);
    assert.equal(rep.grades[id], undefined);
  }
});

// ---- New Mexico
const sq = (x: number, y: number, d = 0.2): Geometry => ({ type: "Polygon", coordinates: [[[x, y], [x, y + d], [x + d, y + d], [x + d, y], [x, y]]] });
const nmSys = (pwsid: string, name: string, population: number) => ({ pwsid, name, population, source: "ground", violations_5y: [] });
const nm: StateBundle = {
  ...bundle,
  state: "NM", local: locals.NM, tri: [], superfund: [], dataCenters: [], limits: [], pfas: [], flood: [], grades: [], studies: [],
  zctas: [{ zcta: "87420", lat: 36.8, lon: -108.7, county_fips: "35045", county_name: "San Juan" }, { zcta: "87401", lat: 36.7, lon: -108.2, county_fips: "35045", county_name: "San Juan" }],
  water: [nmSys("NM3510001", "TOWN OF FARMVILLE", 40000), nmSys("NN3500245", "NTUA SHIPROCK", 15000), nmSys("NN3500200", "NTUA SANOSTEE", 900), nmSys("063500011", "PUEBLO UTILITY", 8000)] as StateBundle["water"],
  zctaWater: [
    { zcta: "87420", systems: [{ pwsid: "NM3510001", share: 0.03, match: "overlap" }, { pwsid: "NN3500245", match: "community", places: ["Shiprock"], chapters: ["2430001"] }, { pwsid: "NN3500200", match: "community", places: ["Sanostee"], chapters: ["2430002"] }] },
    { zcta: "87401", systems: [{ pwsid: "NM3510001", share: 0.6, match: "overlap" }, { pwsid: "NN3500245", match: "community", places: ["Shiprock"], chapters: ["2430001"] }] },
  ],
  wells: [{ id: "n1", lat: 36.8, lon: -108.7, aquifers: [], uranium: { wells: 5, samples: 6, median: 40, share_over: { uranium_30: 0.4 }, newest_year: 2015 } }],
  hazards: [{ zcta: "87420", pm25: [{ year: 2022, value: 6 }], pm25_days_over_35: [{ year: 2022, days: 3 }], nri: { wildfire: { rating: "Relatively High", score: 80 } } }],
  mines: [{ id: "m1", name: "Old Mine", kind: "mine", land: "Navajo Nation", last_year: 1967, lat: 36.805, lon: -108.7 }],
  fires: { fires: [{ id: 0, name: "Big Fire", year: 2024, acres: 17000, rings: [[[-108.6, 36.7], [-108.6, 36.9], [-108.5, 36.9], [-108.5, 36.7], [-108.6, 36.7]]] }], byZip: [{ zcta: "87401", fires: [0] }] },
  oilGas: [{ zcta: "87401", wells: 250 }],
  lands: [{ zcta: "87420", lands: [{ name: "Navajo Nation", share: 0.95 }] }, { zcta: "87401", lands: [{ name: "Navajo Nation", share: 0.1 }] }],
};
const nmFc = <P,>(rows: { p: P; g: Geometry }[]) => ({ type: "FeatureCollection" as const, features: rows.map((r) => ({ type: "Feature" as const, properties: r.p, geometry: r.g })) });
const nmPin = (lat: number, lon: number) =>
  buildReport(nm, { kind: "pin", lat, lon }, {
    countyName: "San Juan", boundaries: nmFc([]) as FeatureCollection<Geometry, { pwsid: string }>,
    zctaShapes: nmFc([{ p: { zcta: "87420" }, g: sq(-108.8, 36.7) }]),
    landShapes: { land: nmFc([{ p: { name: "Navajo Nation" }, g: sq(-108.8, 36.7) }]), chapter: nmFc([{ p: { cid: "2430002", name: "Sanostee" }, g: sq(-108.8, 36.7, 0.05) }, { p: { cid: "2430001", name: "Shiprock" }, g: sq(-108.72, 36.76, 0.1) }]) },
    oilGasPoints: { lat: [367000, 368000, 368010, 369000], lon: [-1087000, -1087000, -1087500, -1087000] },
  });

t("New Mexico ZIPs, county wording and state names in both languages", () => {
  assert.equal(stateForZip("87420"), "NM");
  assert.equal(stateForZip("88445"), "NM");
  assert.equal(stateForZip("88510"), "TX");
  assert.equal(translate("en", "county", { county: "San Juan" }, "NM"), "San Juan County");
  assert.match(translate("es", "act_well_test", {}, "NM"), /uranio.*877-654-8720/);
  assert.ok(!/Texas|TCEQ|AgriLife/.test(["act_well_test", "act_tri", "act_lead_paint", "moving_flood", "boil_notices_note", "loading", "map_label", "about_private_3"].map((k) => translate("en", k, {}, "NM") + translate("es", k, {}, "NM")).join(" ")));
  assert.equal(stateList("en", ["TX", "LA", "NM"]), "Texas, Louisiana and New Mexico");
  assert.equal(stateList("en", ["TX", "LA", "NM", "OK", "AK", "AZ"]), "Texas, Louisiana, New Mexico, Oklahoma, Alaska and Arizona");
  assert.equal(stateList("en", ["TX", "LA", "NM", "OK", "AK", "AZ", "AR"]), "7 states");
  assert.equal(stateList("es", ["TX", "LA", "NM", "OK", "AK", "AZ", "AR"]), "7 estados");
  assert.equal(stateList("en", ["TX", "LA", "NM", "OK", "AK", "AZ", "PR"]), "7 states and territories");
  assert.equal(stateList("es", ["TX", "LA", "NM", "OK", "AK", "AZ", "PR"]), "7 estados y territorios");
  assert.equal(stateList("es", ["TX", "LA", "NM"]), "Texas, Luisiana y Nuevo México");
});

t("states built from their own files: ZIP codes, boroughs, and steps that name no other state's office", () => {
  assert.equal(stateForZip("99559"), "AK");
  assert.equal(stateForZip("85034"), "AZ");
  assert.equal(stateForZip("86045"), "AZ");
  assert.equal(stateForZip("72201"), "AR");
  assert.equal(stateForZip("25661"), "WV");
  // Window Rock, the Navajo Nation's capital: most of the land with its ZIP code is in New Mexico, its people are in Arizona.
  assert.equal(stateForZip("86515"), "AZ");
  assert.equal(stateForZip("87328"), "NM"); // Navajo, New Mexico
  assert.equal(translate("en", "county", { county: "Fairbanks North Star Borough" }, "AK"), "Fairbanks North Star Borough");
  assert.equal(translate("en", "county", { county: "Bethel Census Area" }, "AK"), "Bethel Census Area");
  assert.equal(translate("en", "county", { county: "Apache" }, "AZ"), "Apache County");
  for (const [st, phone] of [["AK", /907-269-7656/], ["AZ", /602-364-0720/], ["AR", /479-502-9843/], ["WV", /304-965-2694/]] as const) for (const l of ["en", "es"] as const) {
    assert.match(translate(l, "act_well_test", {}, st), phone);
    const all = ["act_well_test", "act_tri", "act_lead_paint", "moving_flood", "boil_notices_note", "air_none", "radon_intro", "act_radon", "well_hauled"].map((k) => translate(l, k, {}, st)).join(" ");
    assert.ok(!/Texas|TCEQ|AgriLife|Louisiana|New Mexico|Oklahoma/.test(all), all);
  }
});

t("systems on tribal land are never sent to the state's lookup, and each goes to its own overseer", () => {
  assert.deepEqual(tribalOverseer("NN3500245"), { by: "nnepa" });
  assert.deepEqual(tribalOverseer("063500011"), { by: "epa", region: 6 });
  assert.deepEqual(tribalOverseer("093534020"), { by: "epa", region: 9 });
  assert.deepEqual(tribalOverseer("102000001"), { by: "epa", region: 10 });
  assert.equal(tribalOverseer("NM3510001"), null);
  assert.equal(tribalOverseer("TX0350001"), null);
});

t("on Navajo land, systems EPA's map leaves out come first, and say which community", () => {
  const rep = buildReport(nm, { kind: "zip", zip: "87420", lat: 36.8, lon: -108.7 });
  assert.deepEqual(rep.water.map((w) => w.system.pwsid), ["NN3500245", "NN3500200", "NM3510001"]);
  assert.equal(rep.waterScope, "community");
  assert.deepEqual(rep.water[0].places, ["Shiprock"]);
  assert.deepEqual(rep.lands, [{ name: "Navajo Nation", kind: "land" }]);
  // Where the ZIP is mostly not Navajo land, the mapped system stays first.
  assert.equal(buildReport(nm, { kind: "zip", zip: "87401", lat: 36.7, lon: -108.2 }).water[0].system.pwsid, "NM3510001");
});

t("a pin puts its own chapter's system first and names the chapter", () => {
  const rep = nmPin(36.72, -108.78);
  assert.equal(rep.chapter, "Sanostee");
  assert.equal(rep.water[0].system.pwsid, "NN3500200");
  assert.equal(nmPin(36.8, -108.7).water[0].system.pwsid, "NN3500245");
});

t("uranium in nearby wells and an old mine close by lead to actions", () => {
  const rep = buildReport(nm, { kind: "zip", zip: "87420", lat: 36.8, lon: -108.7 });
  assert.equal(rep.well?.id, "n1");
  assert.equal(rep.mines.length, 1);
  const keys = pickActions(rep).map((a) => a.key);
  assert.ok(keys.includes("act_well_test") && keys.includes("act_uranium_mine"), keys.join());
  assert.equal(pickActions(rep).find((a) => a.key === "act_well_test")?.card, "uranium");
});

t("each well test line has its own number of wells", () => {
  const w = (wells: number, share?: number) => ({ wells, samples: wells, median: null, newest_year: 2003, share_over: (share === undefined ? {} : { a: share }) as Record<string, number> });
  assert.equal(wellsOver(w(9, 0.11), "a"), 1);
  assert.equal(wellsOver(w(9, 0), "a"), 0);
  // Exact for every count below 100, though the files round the share.
  for (let n = 1; n < 100; n++) for (let k = 0; k <= n; k++) assert.equal(wellsOver(w(n, Math.round((k / n) * 100) / 100), "a"), k, `${k} of ${n}`);
  assert.deepEqual(wellsOver(w(120, 0.12), "a"), { share: 0.12 });
  assert.equal(wellsOver(w(125, 0), "a"), 0);
  assert.deepEqual(wellsOver(w(250, 0), "a"), { share: 0 });
  // A level the file doesn't have is never told as "none".
  assert.deepEqual(wellsOver(w(9), "a"), { share: null });
  for (const l of ["en", "es"] as const) for (const k of ["arsenic", "uranium", "fluoride", "nitrate", "sulfate"]) assert.match(translate(l, `well_${k}`, { wells: 9, n: 1, n2: 2 }), /9 (nearby wells|pozos cercanos): 1 /);
});

t("fires and oil and gas wells: by ZIP area, or within a mile of a pin", () => {
  const zip = buildReport(nm, { kind: "zip", zip: "87401", lat: 36.7, lon: -108.2 });
  assert.deepEqual(zip.oilGas, { wells: 250, around: "zip" });
  assert.equal(zip.fires[0].name, "Big Fire");
  assert.deepEqual(buildReport(nm, { kind: "zip", zip: "87420", lat: 36.8, lon: -108.7 }).oilGas, { wells: 0, around: "zip" });
  const pin = nmPin(36.8, -108.7);
  assert.deepEqual(pin.oilGas, { wells: 1, around: "pin" });
  assert.equal(pin.fires.length, 0);
  assert.equal(nmPin(36.8, -108.61).fires.length, 1); // about half a mile west of the burned area
  assert.equal(countWells({ lat: [368000], lon: [-1087000] }, 36.8, -108.75, 1), 0);
  // A layer that didn't load is never read as "none".
  assert.equal(buildReport({ ...nm, oilGasUnknown: ["San Juan"] }, { kind: "zip", zip: "87420", lat: 36.8, lon: -108.7 }).oilGas, null);
  // A ZIP code area mostly in a county with no records, that reaches past its line, still gets the count for the other side.
  assert.deepEqual(buildReport({ ...nm, oilGasUnknown: ["San Juan"] }, { kind: "zip", zip: "87401", lat: 36.7, lon: -108.2 }).oilGas, { wells: 250, around: "zip", outside: "San Juan" });
  // It goes by land: a ZIP code area named for the next county says so too when a part of it is in that one. A spot goes by its own county.
  const part = { ...nm, oilGasUnknown: ["Osage"], oilGasPart: { "87401": "Osage", "87420": "Osage" } };
  assert.deepEqual(buildReport(part, { kind: "zip", zip: "87401", lat: 36.7, lon: -108.2 }).oilGas, { wells: 250, around: "zip", outside: "Osage" });
  assert.equal(buildReport(part, { kind: "zip", zip: "87420", lat: 36.8, lon: -108.7 }).oilGas, null);
  // A pin goes by the county it's in, not by the ZIP code area's.
  const pts = { lat: [368000], lon: [-1087000] };
  const pinIn = (countyName: string) => buildReport({ ...nm, oilGasUnknown: ["Osage"] }, { kind: "pin", lat: 36.8, lon: -108.7 }, { countyName, oilGasPoints: pts }).oilGas;
  assert.equal(pinIn("Osage"), null);
  assert.equal(pinIn("San Juan")?.wells, 1);
  assert.equal(buildReport({ ...nm, missing: ["oilgas"] }, { kind: "zip", zip: "87420", lat: 36.8, lon: -108.7 }).oilGas, null);
});

t("a New Mexico system that nothing ties to a ZIP is named, and the nearest old mill is given", () => {
  const b: StateBundle = { ...nm, water: [...nm.water, nmSys("NN3510002", "BOARDMAN LOOP", 48), nmSys("NM3501124", "WHOLESALE", 0)] as StateBundle["water"], mines: [...(nm.mines ?? []), { id: "x", name: "Old Mill", kind: "mill", land: null, last_year: 1980, lat: 36.9, lon: -108.7 }] };
  const rep = buildReport(b, { kind: "zip", zip: "87420", lat: 36.8, lon: -108.7 });
  assert.deepEqual(rep.unplaced.map((u) => u.pwsid), ["NN3510002"]);
  // No record ties this one to any county, so every report in the state names it.
  assert.deepEqual(rep.nowhere.map((u) => u.pwsid), ["063500011"]);
  // With a county in EPA's record, it's named in that county only; without one, a Navajo system is named only near Navajo land.
  const placed = (c: string) => buildReport({ ...b, water: b.water.map((w) => (w.pwsid === "NN3510002" ? { ...w, counties_served: [c] } : w)) }, { kind: "zip", zip: "87420", lat: 36.8, lon: -108.7 }).unplaced.map((u) => u.pwsid);
  assert.ok(placed(rep.zcta!.county_name).includes("NN3510002"));
  assert.ok(!placed("Doña Ana").includes("NN3510002"));
  assert.ok(!buildReport({ ...b, lands: [] }, { kind: "zip", zip: "87420", lat: 36.8, lon: -108.7 }).unplaced.some((u) => u.pwsid === "NN3510002"));
  assert.equal(rep.nearestMill?.name, "Old Mill");
  assert.equal(buildReport({ ...b, missing: ["water"] }, { kind: "zip", zip: "87420", lat: 36.8, lon: -108.7 }).unplaced.length, 0);
  for (const l of ["en", "es"] as const) for (const k of ["well_uranium_where", "water_missing_unplaced", "water_community_town", "water_intro_community_town"]) assert.notEqual(translate(l, k, {}, "NM"), k);
});

t("a system that serves nobody straight from it is in the list and leads nothing, unless its own home tap tests found too much lead", () => {
  const plant = nmSys("NM3500901", "REGIONAL WATER PLANT", 0);
  const pipes = [{ contaminant: "Pipe list, late or not made public (not a lead test)", begin: "2024-10-17", end: "open", returned_to_compliance: false }];
  const at = (ids: string[], more: object = {}) =>
    buildReport({ ...nm, water: [{ ...plant, violations_5y: pipes, ...more }, nmSys("NM3500902", "SOME TOWN", 900)], zctaWater: [{ zcta: "87420", systems: ids.map((pwsid, i) => ({ pwsid, share: 0.4 - i / 10, match: "overlap" })) }] } as unknown as StateBundle, { kind: "zip", zip: "87420", lat: 36.8, lon: -108.7 });
  const rep = at(["NM3500902", "NM3500901"]);
  assert.deepEqual(rep.water.map((w) => w.system.pwsid), ["NM3500902", "NM3500901"]);
  assert.ok(!pickActions(rep).some((a) => a.key.startsWith("act_pipe_list")));
  // The only one there: nobody is told to ask it for a yearly report, and a well test stays in.
  const only = at(["NM3500901"]);
  assert.deepEqual(only.water.map((w) => w.system.pwsid), ["NM3500901"]);
  assert.ok(!pickActions(only).some((a) => /pipe_list|ccr/.test(a.key)));
  assert.equal(pickActions(at(["NM3500902", "NM3500901"], { lead_copper: { lead_90th_ppb: 100, period_end: "2024-12-31" } }))[0].key, "act_lead_water_if");
});

t("one system is said to be one, in both languages and in each state's own words", () => {
  for (const st of [null, ...STATES])
    for (const l of ["en", "es"] as const)
      for (const k of ["water_intro_zip", "water_intro_near", "water_intro_county", "water_intro_community", "water_intro_community_land", "water_intro_community_town", "water_missing_zip", "water_missing_countywide", "water_missing_unplaced", "water_missing_nowhere"]) {
        const said = translate(l, `${k}_1`, {}, st);
        assert.ok(said !== `${k}_1` && !/\b(these|them|systems serve|estos sistemas|los relacionamos por el (pueblo|lugar))\b/i.test(said), `${st} ${l} ${k}: ${said}`);
        // A state that says the line in its own words has its own for one system, too.
        const own = st && locals[st].words?.[l];
        if (own && k in own) assert.ok(`${k}_1` in own, `${st} ${l} ${k}_1`);
      }
});

t("nothing says that EPA's service map leaves out a system that it may only draw in the wrong place", () => {
  // A system with no ZIP code can be one that the map draws miles away (pipeline-us/places/by_hand.csv: unmap and county), or where no ZIP code area lies.
  for (const st of [null, ...STATES])
    for (const l of ["en", "es"] as const)
      for (const k of ["water_missing_unplaced", "water_missing_unplaced_1", "water_community_town", "water_intro_community_town", "water_intro_community_town_1", "water_intro_community_land", "water_intro_community_land_1"]) {
        const said = translate(l, k, {}, st);
        assert.ok(said !== k && (!/leaves|no incluye|no lo incluye/.test(said) || /in the wrong place|en el lugar equivocado/.test(said)), `${st} ${l} ${k}: ${said}`);
      }
});

t("in the published Oklahoma data, a ZIP code area with land in Osage County says its well count leaves that part out", () => {
  const dir = "public/data/OK";
  if (!existsSync(`${dir}/oil-gas.json`)) return console.log("   (no Oklahoma data here yet, so this check was skipped)");
  const read = (f: string) => JSON.parse(readFileSync(`${dir}/${f}`, "utf8"));
  const part = read("oil-gas.json").meta.unknown_zips ?? {};
  const orphans = read("local-facts.json").facts.find((f: { key: string }) => f.key === "orphan_wells");
  // Named for Washington, Washington, Tulsa, Tulsa, Tulsa and Kay County, with 40% or more of their land in Osage County.
  for (const z of ["74003", "74022", "74063", "74073", "74127", "74604"]) assert.ok(part[z] === "Osage" && orphans.part.includes(z), z);
  assert.deepEqual(orphans.part.filter((z: string) => !(z in part)), []);
  for (const z of ["73102", "74103", "74354"]) assert.ok(!(z in part), z);
});

t("in the published New Mexico data, every ZIP's own point lands in that ZIP on the map", () => {
  const dir = "public/data/NM";
  if (!existsSync(`${dir}/zcta-shapes.json`)) return console.log("   (no New Mexico data here yet, so this check was skipped)");
  const zctas = JSON.parse(readFileSync(`${dir}/zcta.json`, "utf8")).rows;
  const shapes = asFeatures<{ zcta: string }>(JSON.parse(readFileSync(`${dir}/zcta-shapes.json`, "utf8")), "zcta");
  const off = zctas.filter((z: { zcta: string; lat: number; lon: number }) => !shapes!.features.some((f) => f.properties.zcta === z.zcta && featureContains(f, z.lon, z.lat))).map((z: { zcta: string }) => z.zcta);
  assert.deepEqual(off, []);
});

t("months without a licensed operator are one line about staff, after anything measured, and never a trouble for each month", () => {
  const name = "Operator license rule (about staffing, not a water test)";
  const month = (y: number, m: number): Violation => ({ contaminant: name, rule: "Stage 1 Disinfectants and Disinfection Byproducts Rule", begin: `${y}-${String(m).padStart(2, "0")}-01`, end: "open", returned_to_compliance: false, status: "Unaddressed" });
  const ten = [7, 8, 9, 10, 11, 12].map((m) => month(2025, m)).concat([1, 2, 3, 4].map((m) => month(2026, m))).reverse();
  const arsenic: Violation = { contaminant: "Arsenic", begin: "2026-01-01", end: "open", returned_to_compliance: false };
  assert.ok(isStaffing(name) && !isStaffing("Groundwater rule (treatment/source problems)") && !isPipeList(name));
  assert.deepEqual(violationLines(ten, "2026-06-30").map((l) => [l.kind, l.count, l.begin, l.lastBegin, l.limit]), [["open", 10, "2025-07-01", "2026-04-01", false]]);
  assert.deepEqual(violationLines([...ten, arsenic], "2026-06-30").map((l) => [l.contaminant.slice(0, 7), l.count]), [["Arsenic", 1], ["Operato", 10]]);
  const rep = (s: Partial<WaterSystem>, more = 0) => ({ ...buildReport(bundle, { kind: "zip", zip: "76537", lat: 30.82, lon: -97.6 }), water: Array.from({ length: 1 + more }, (_, i) => ({ system: { pwsid: `AR${i}`, name: "TOWN", population: 900, source: "ground", violations_5y: [], ...(i ? {} : s) } })) }) as unknown as Report;
  const keys = (r: Report) => pickActions(r).map((a) => a.key).filter((k) => /staff|act_water_v|act_water_older|act_lead_w/.test(k));
  assert.deepEqual(keys(rep({ violations_5y: ten })), ["act_staff"]);
  assert.deepEqual(keys(rep({ violations_5y: ten }, 1)), ["act_staff_if"]);
  assert.deepEqual(keys(rep({ violations_5y: [...ten, arsenic] })), ["act_water_violation"]);
  // One violation that EPA's file holds twice, open and ended, is one line. Two real ones stay two.
  const older = { open: [{ contaminant: name, n: 1, from: "2016-01-01", to: "2016-01-01" }], past: [{ contaminant: name, n: 1, from: "2016-01-01", to: "2026-06-30" }, { contaminant: "Coliform bacteria", n: 2, from: "2004-06-01", to: "2005-08-31", runs: 2 }] };
  assert.deepEqual(olderRecord({ older } as never), { open: [{ ...older.open[0], ended: "2026-06-30" }], past: [older.past[1]] });
  assert.deepEqual(keys(rep({ older } as never)), ["act_staff"]);
  const other = { open: older.open, past: [{ ...older.past[0], from: "2014-03-01" }] };
  assert.deepEqual(olderRecord({ older: other } as never), { open: other.open, past: other.past });
  assert.deepEqual(olderRecord({}), { open: [], past: [] });
  for (const l of ["en", "es"] as const) for (const k of ["staff_open", "staff_open_many", "staff_all", "staff_some", "staff_some_one", "staff_note", "act_staff", "act_staff_if", "older_open_twin", "oilgas_note_0"]) assert.notEqual(translate(l, k, {}, "AR"), k);
  // With no well there, the note never speaks of "these wells".
  for (const st of ["AR", "OK"]) assert.doesNotMatch(translate("en", "oilgas_note_0", {}, st) + translate("es", "oilgas_note_0", {}, st), /these wells|estos pozos/i);
});

t("in the published New Mexico data, every tribal water system is in a ZIP area, except the two no record places", () => {
  const dir = "public/data/NM";
  if (!existsSync(`${dir}/zcta-water.json`)) return console.log("   (no New Mexico data here yet, so this check was skipped)");
  const ids = JSON.parse(readFileSync(`${dir}/water-systems.json`, "utf8")).rows.map((r: { pwsid: string }) => r.pwsid).filter((p: string) => /^(\d{9}|NN\d+)$/.test(p));
  const linked = new Set(JSON.parse(readFileSync(`${dir}/zcta-water.json`, "utf8")).rows.flatMap((r: { systems: { pwsid: string }[] }) => r.systems.map((x) => x.pwsid)));
  assert.ok(ids.includes("063500191"), "Taos Pueblo");
  assert.deepEqual(ids.filter((p: string) => !linked.has(p)).sort(), ["NN3503054", "NN3510002"]);
});

t("New Mexico gets a radon action, a whole radon card in both languages, and none of it names a state where every state could share it", () => {
  const rep = buildReport({ ...nm, wells: [], mines: [] }, { kind: "zip", zip: "87401", lat: 36.7, lon: -108.2 });
  assert.equal(pickActions(rep).find((a) => a.key === "act_radon")?.card, "radon");
  assert.ok(!pickActions(buildReport({ ...bundle, state: "TX", local: locals.TX }, { kind: "zip", zip: "76537", lat: 30.82, lon: -97.6 })).some((a) => a.key === "act_radon"));
  for (const dir of ["content/cards-NM", "content/cards-NM/es"]) {
    const c = JSON.parse(readFileSync(`${dir}/radon.json`, "utf8"));
    assert.ok(!/New Mexico|Nuevo M|Texas|Louisiana|Navajo/.test(JSON.stringify([c.what_it_is, c.health, c.most_at_risk, c.limits, c.honest_limits])), dir);
  }
  for (const l of ["en", "es"] as const) for (const k of ["radon_intro", "radon_kit", "act_radon", "moving_radon", "rad_uranium", "rad_radium", "rad_alpha", "mines_soil"]) assert.notEqual(translate(l, k, {}, "NM"), k);
  assert.doesNotMatch(translate("en", "sec_home", {}, "TX") + translate("en", "sec_home", {}, "LA"), /radon/i);
});

t("soil tests at old uranium mines show for the ZIP codes beside them, with the average or a plain word that there is none", () => {
  const soil = JSON.parse(readFileSync("content/studies.json", "utf8")).rows.filter((r: { id: string }) => r.id.startsWith("epa-soil-"));
  assert.equal(soil.length, 4);
  for (const r of soil) {
    assert.match(r.en.found + r.en.cant_tell, /averaged|no average|find an average/);
    assert.match(r.en.cant_tell, /mine land/);
    const p = r.places[0];
    const at = { ...nm, zctas: [{ zcta: "87999", lat: p.lat, lon: p.lon, county_fips: "35031", county_name: "McKinley" }], studies: soil };
    assert.ok(buildReport(at, { kind: "zip", zip: "87999", lat: p.lat, lon: p.lon }).studies.some((x) => x.id === r.id), r.id);
  }
});

t("an area nations share isn't named twice, and no nation is dropped", () => {
  const names = (...x: string[]) => withoutRepeats(x.map((name) => ({ name }))).map((l) => l.name);
  const [miami, peoria] = ["Miami Tribe of Oklahoma", "Peoria Tribe of Indians of Oklahoma"];
  assert.deepEqual(names("Cherokee Nation", miami, peoria, `${miami} and ${peoria}`, "Eastern Shawnee Tribe of Oklahoma"), ["Cherokee Nation", miami, peoria, "Eastern Shawnee Tribe of Oklahoma"]);
  // Only one of the two has an area of its own here: the shared one says both.
  assert.deepEqual(names("Kaw Nation", "Kaw Nation and Ponca Tribe of Oklahoma"), ["Kaw Nation and Ponca Tribe of Oklahoma"]);
  // A shared area beside another shared area and a nation's own.
  const kca = "Kiowa Tribe, Comanche Nation, Apache Tribe of Oklahoma and Fort Sill Apache Tribe";
  assert.deepEqual(names(kca, "Caddo Nation", `${kca.replace(" and ", ", ")} and Caddo Nation`), [kca, "Caddo Nation"]);
  // Names that only look alike stay, and so does one with "and" in it.
  assert.deepEqual(names("Shawnee Tribe", "Eastern Shawnee Tribe of Oklahoma", "Sac and Fox Nation", "Muscogee (Creek) Nation"), ["Shawnee Tribe", "Eastern Shawnee Tribe of Oklahoma", "Sac and Fox Nation", "Muscogee (Creek) Nation"]);
});

t("Texas and Louisiana reports get none of New Mexico's parts", () => {
  const rep = buildReport({ ...bundle, state: "TX", local: locals.TX }, { kind: "zip", zip: "76537", lat: 30.82, lon: -97.6 });
  assert.equal(rep.oilGas, null);
  assert.equal(rep.mines.length + rep.fires.length + rep.lands.length, 0);
  assert.equal(rep.chapter, null);
});

t("dates from the data read in the reader's language, never as raw English", () => {
  assert.deepEqual(parseMonth("September 2026"), [2026, 8]);
  assert.deepEqual(parseMonth("Sept 2026"), [2026, 8]);
  assert.deepEqual(parseMonth("2026-09-30"), [2026, 8]);
  assert.equal(monthYear("September 2026", "en"), "September 2026");
  const es = monthYear("September 2026", "es").toLowerCase();
  assert.ok(es.includes("septiembre") && es.includes("2026"), es);
  assert.ok(!/september/i.test(es));
  assert.equal(monthYear("not a date", "es"), "—");
  assert.ok(fullDate("2026-12-23", "es").toLowerCase().includes("diciembre"));
  assert.equal(fullDate("2026-12-23", "en"), "December 23, 2026");
});

t("a system over a limit every quarter reads as one run to the newest quarter, needs attention, and is never called fixed", () => {
  const list = quarters("Nitrate", Q(2022, 1), Q(2026, 2));
  const [l, ...rest] = violationLines(list, "2026-06-30", "2021-12-23");
  assert.equal(rest.length, 0);
  assert.deepEqual([l.kind, l.begin, l.end, l.quarters, l.fromStart, l.limit, l.count], ["now", "2022-01-01", "2026-06-30", 18, true, true, 18]);
  assert.ok(!list.some(isOpen), "EPA doesn't call these open, and neither do we");
  // The action asks for the newest test, and the date is the last quarter on record.
  const sys = { ...bundle.water[0], violations_5y: list };
  const rep = buildReport({ ...bundle, water: [sys, ...bundle.water.slice(1)] }, { kind: "zip", zip: "76537", lat: 30.82, lon: -97.6 });
  assert.equal(rep.newestQuarter, "2026-06-30");
  const act = pickActions(rep).find((a) => a.key.startsWith("act_water_over"));
  assert.equal(act?.params?.date, "2026-06-30");
  assert.equal(act?.params?.what, "Nitrate");
  // A run that starts later doesn't claim to go back to the start of the records.
  assert.equal(violationLines(quarters("Arsenic", Q(2023, 1), Q(2026, 2)), "2026-06-30", "2021-12-23")[0].fromStart, false);
});

t("a gap splits a run, an ended run doesn't need attention, and two test sites in one quarter count once", () => {
  const ls = violationLines([...quarters("Arsenic", Q(2025, 4), Q(2026, 2)), ...quarters("Arsenic", Q(2022, 2), Q(2023, 1)), ...quarters("Arsenic", Q(2022, 2), Q(2022, 2))], "2026-06-30", "2021-12-23");
  assert.deepEqual(ls.map((l) => [l.kind, l.begin, l.end, l.quarters, l.count]), [["now", "2025-10-01", "2026-06-30", 3, 3], ["past", "2022-04-01", "2023-03-31", 4, 5]]);
  assert.equal(currentViolations(quarters("Uranium", Q(2025, 4), Q(2026, 1)), "2026-06-30").length, 0);
  // EPA's "Resolved" is passed on only when it covers the whole run.
  assert.equal(violationLines(quarters("Uranium", Q(2024, 1), Q(2024, 2), "Resolved"), "2026-06-30")[0].resolved, true);
  assert.equal(violationLines([...quarters("Uranium", Q(2024, 1), Q(2024, 1), "Resolved"), ...quarters("Uranium", Q(2024, 2), Q(2024, 2))], "2026-06-30")[0].resolved, false);
});

t("records that aren't kept by quarter stay as they are, and the most urgent current one leads", () => {
  const month: Violation = { contaminant: "E. coli bacteria (total coliform rule)", begin: "2026-06-01", end: "2026-06-30", returned_to_compliance: true, status: "Archived" };
  assert.equal(violationLines([month], "2026-06-30")[0].kind, "past");   // one bad month isn't a reason to say call them today
  const two = violationLines([{ ...month, begin: "2025-01-01", end: "2025-01-31" }, { ...month, begin: "2025-02-01", end: "2025-02-28" }], "2026-06-30");
  assert.deepEqual(two.map((l) => [l.begin, l.end, l.quarters, l.limit]), [["2025-01-01", "2025-02-28", 0, false]]);
  const lead = (begin: string, end: string): Violation => ({ contaminant: "Lead and copper (rule requirements)", begin, end, returned_to_compliance: true, status: "Resolved" });
  assert.equal(violationLines([lead("2024-10-17", "2025-01-15"), lead("2024-10-17", "2025-03-02")], "2026-06-30").length, 2);
  const open: Violation = { contaminant: "Arsenic", begin: "2025-03-01", end: "open", returned_to_compliance: false };
  assert.deepEqual(violationLines([open, ...quarters("Nitrate", Q(2026, 1), Q(2026, 2)), lead("2024-10-17", "2025-01-15")], "2026-06-30").map((l) => l.kind), ["now", "open", "past"]);
  assert.equal(violationLines(quarters("Carbon, total", Q(2026, 1), Q(2026, 2)), "2026-06-30")[0].limit, false);
});

t("a late pipe list is its own line, still reads as open, and never goes ahead of something measured", () => {
  const list: Violation = { contaminant: "Pipe list, late or not made public (not a lead test)", rule: "Lead and Copper Rule Revisions", begin: "2024-10-17", end: "open", returned_to_compliance: false };
  const arsenic: Violation = { contaminant: "Arsenic", begin: "2025-03-01", end: "open", returned_to_compliance: false };
  assert.equal(isPipeList(list.contaminant), true);
  assert.equal(isPipeList("Lead and copper (rule requirements)"), false);
  assert.deepEqual(violationLines([list], null).map((l) => [l.kind, l.limit]), [["open", false]]);
  assert.deepEqual(currentViolations([list, arsenic], null).map((l) => l.contaminant.slice(0, 7)), ["Arsenic", "Pipe li"]);
  const rep = (s: Partial<WaterSystem>) => ({
    place: { kind: "zip" }, state: "TX", waterScope: "zip", water: [{ system: { pwsid: "TX1", name: "TOWN", population: 900, source: "ground", violations_5y: [list], ...s } }],
    limits: {}, pfas: {}, newestQuarter: null, well: null, tri: [], hazards: null, arsenicModelP: null,
  }) as unknown as Parameters<typeof pickActions>[0];
  assert.deepEqual(pickActions(rep({})).filter((x) => /pipe|water|lead/.test(x.key)).map((x) => x.key), ["act_pipe_list"]);
  const lead = { lead_90th_ppb: 26, copper_90th_mgl: null, period_end: "2025-12-31", lead_above_action: true, copper_above_action: false };
  assert.deepEqual(pickActions(rep({ lead_copper: lead })).filter((x) => /pipe|water|lead/.test(x.key)).map((x) => x.key), ["act_lead_water", "act_pipe_list"]);
  assert.deepEqual(pickActions(rep({ violations_5y: [list, arsenic] })).filter((x) => /pipe|water/.test(x.key)).map((x) => x.key), ["act_water_violation"]);
});

t("no state's data calls a late pipe list lead and copper", () => {
  for (const st of STATES.filter((x) => existsSync(`public/data/${x}/water-systems.json`))) {
    const rows = JSON.parse(readFileSync(`public/data/${st}/water-systems.json`, "utf-8")).rows as WaterSystem[];
    const revised = rows.flatMap((r) => r.violations_5y).filter((v) => v.rule === "Lead and Copper Rule Revisions");
    const wrong = revised.filter((v) => !isPipeList(v.contaminant));
    assert.equal(wrong.length, 0, `${st}: ${wrong.length} of ${revised.length}. Run pipeline/rule_names.py for it`);
  }
});

t("a few early reports don't move the newest quarter, and an empty record has none", () => {
  const many = Array.from({ length: 20 }, () => ({ violations_5y: quarters("Arsenic", Q(2026, 1), Q(2026, 2)) }));
  assert.equal(newestQuarterEnd([...many, { violations_5y: quarters("Arsenic", Q(2026, 3), Q(2026, 3)) }]), "2026-06-30");
  assert.equal(newestQuarterEnd([]), null);
});

t("no violation wording in either language says fixed, and dates read naturally", () => {
  for (const lang of ["en", "es"] as const) for (const k of ["vio_over", "vio_over_every", "vio_rule", "vio_rule_every", "vio_newest", "vio_row", "vio_row_start", "vio_resolved", "vio_odd", "vio_note_now", "act_water_over", "act_water_over_if", "act_water_run", "act_water_run_if"]) {
    const text = translate(lang, k, { when: "x", n: 4, date: "x", to: "x", what: "x", system: "x" });
    assert.ok(text !== k && !text.includes("{"), `${lang} ${k}`);
    assert.doesNotMatch(text, /fixed|corregid/i, k);
  }
  // EPA's date for "resolved" is only the quarter's last day, so the word never stands alone.
  assert.match(translate("en", "vio_resolved"), /resolved\. That doesn't show if the water got better\.$/);
  assert.match(translate("es", "vio_resolved"), /resuelta\. Eso no muestra si el agua mejoró\.$/);
  for (const k of ["violation_fixed", "violation_fixed_after", "violation_fixed_odd"]) assert.equal(translate("en", k), k);
  assert.equal(monthSpan("2022-01-01", "2026-06-30", "en"), "from January 2022 to June 2026");
  assert.equal(monthSpan("2026-04-01", "2026-06-30", "en"), "from April to June 2026");
  assert.equal(monthSpan("2026-04-01", "2026-06-30", "es"), "de abril a junio de 2026");
  assert.equal(monthSpan("2026-06-01", "2026-06-30", "en"), "in June 2026");
});

t("in every state's real data, the lines keep every violation, and every quarter up to the newest shows as current", () => {
  for (const st of STATES) {
    const f = `public/data/${st}/water-systems.json`;
    if (!existsSync(f)) { console.log(`   (no ${st} data here, so it was skipped)`); continue; }
    const rows = JSON.parse(readFileSync(f, "utf8")).rows as StateBundle["water"];
    const newest = newestQuarterEnd(rows);
    let current = 0, people = 0, long = 0;
    for (const s of rows) {
      const ls = violationLines(s.violations_5y, newest);
      assert.equal(ls.reduce((a, l) => a + l.count, 0), s.violations_5y.length, s.pwsid);
      const reach = s.violations_5y.filter((v) => !isOpen(v) && v.end === newest && /-(01|04|07|10)-01$/.test(v.begin) && Date.parse(v.end) - Date.parse(v.begin) < 93 * 864e5);
      for (const v of reach) assert.ok(ls.some((l) => l.kind === "now" && l.contaminant === v.contaminant), `${s.pwsid} ${v.contaminant}`);
      if (ls.some((l) => l.kind === "now") && !s.violations_5y.some(isOpen)) { current++; people += s.population; }
      if (ls.some((l) => l.kind === "now" && l.quarters >= 4) && !s.violations_5y.some(isOpen)) long++;
    }
    console.log(`   ${st}: newest quarter ends ${newest}; ${current} systems (${people.toLocaleString("en-US")} people) have a run to it and nothing open, ${long} of them for 4 or more quarters`);
  }
});

t("in every state's real data, no system with something to look at is left as a bare name, and every study reaches a ZIP code", () => {
  for (const st of STATES) {
    const dir = `public/data/${st}`;
    if (!existsSync(`${dir}/water-systems.json`)) { console.log(`   (no ${st} data here, so it was skipped)`); continue; }
    const rows = (f: string) => (existsSync(`${dir}/${f}`) ? JSON.parse(readFileSync(`${dir}/${f}`, "utf8")).rows : []);
    const b: StateBundle = { ...bundle, state: st, zctas: rows("zcta.json"), water: rows("water-systems.json"), zctaWater: rows("zcta-water.json"), limits: rows("water-limits.json"), pfas: rows("pfas.json"), lands: rows("lands.json"),
      wells: [], tri: [], superfund: [], dataCenters: [], hazards: [], flood: [], local: locals[st], studies: locals[st].studies };
    const newest = newestQuarterEnd(b.water);
    const byId = new Map(b.water.map((w) => [w.pwsid, w]));
    const seen = new Set<string>(), named = new Set<string>(), reached = new Set<string>();
    let most = 0, nowhere = 0;
    for (const z of b.zctas) {
      const rep = buildReport(b, { kind: "zip", zip: z.zcta, lat: z.lat, lon: z.lon });
      rep.water.forEach((w) => seen.add(w.system.pwsid));
      most = Math.max(most, rep.water.length);
      for (const o of rep.waterOthers) { named.add(o.pwsid); assert.ok(!needsLook(byId.get(o.pwsid)!, newest), `${z.zcta} only names ${o.pwsid}`); }
      [...rep.unplaced, ...rep.nowhere].forEach((u) => { named.add(u.pwsid); });
      nowhere = rep.nowhere.length;
      rep.studies.forEach((x) => reached.add(x.id));
    }
    const lost = b.water.filter((w) => w.population > 0 && !seen.has(w.pwsid) && !named.has(w.pwsid)).map((w) => w.pwsid);
    const flagged = b.water.filter((w) => !seen.has(w.pwsid) && named.has(w.pwsid) && needsLook(w, newest));
    console.log(`   ${st}: at most ${most} systems in one report; ${flagged.length} with something to look at are in no ZIP code, so they're named by county with their record (${flagged.reduce((a, w) => a + w.population, 0).toLocaleString("en-US")} people); ${nowhere} named on every report`);
    assert.deepEqual(lost, [], `${st}: systems no report names`);
    assert.deepEqual(b.studies!.filter((x) => !reached.has(x.id)).map((x) => x.id), [], `${st}: studies no ZIP code shows`);
  }
});

t("a PFAS line never shows a dash for the chemical that wasn't found", () => {
  for (const l of ["en", "es"] as const) assert.doesNotMatch(translate(l, "pfas_over_one", { found: "PFOS", ppt: 4.6, none: "PFOA" }), /[{—]/);
});

t("EPA's E. coli code under the coliform rule counts as E. coli, the most urgent", () => {
  const name = "E. coli bacteria (total coliform rule)";
  assert.equal(urgency({ contaminant: name }), 0);
  assert.equal(firstCurrent([
    { contaminant: "Coliform (TCR)", begin: "2026-05-01", end: "open", returned_to_compliance: false },
    { contaminant: name, begin: "2025-01-01", end: "open", returned_to_compliance: false },
  ])?.contaminant, name);
  const sys = { ...bundle.water[0], violations_5y: [{ contaminant: name, begin: "2026-02-01", end: "open" as const, returned_to_compliance: false }] };
  const rep = buildReport({ ...bundle, water: [sys, ...bundle.water.slice(1)] }, { kind: "zip", zip: "76537", lat: 30.82, lon: -97.6 });
  assert.ok(pickActions(rep)[0].key.startsWith("act_germs_ecoli"));
});

t("lines that would read the same are one line that says how many times, and no violation leaves the count", () => {
  const same = (rule: string, year = 2024): Violation => ({ contaminant: "Groundwater rule (treatment/source problems)", rule, begin: `${year}-05-03`, end: `${year}-06-20`, returned_to_compliance: true, status: "Archived" });
  const ls = violationLines([same("a"), same("b"), same("a"), same("a", 2023)], "2026-06-30");
  assert.deepEqual(ls.map((l) => [l.begin, l.count, l.same]), [["2024-05-03", 3, 3], ["2023-05-03", 1, 1]]);
  // One that EPA marks resolved reads differently, so it stays apart.
  assert.equal(violationLines([same("a"), { ...same("b"), status: "Resolved" }], "2026-06-30").length, 2);
});

t("a state's notes, map places and own numbers show only where they belong", () => {
  const zip = { kind: "zip" as const, zip: "76537", lat: 30.82, lon: -97.6 };
  const w = { title: "Within {mi} miles", item: "{name}, {miles} miles", note: "n", source: "s" };
  const f = { zero: "none", one: "one", many: "{n}", source: "s" };
  const b: StateBundle = {
    ...bundle, state: "TX",
    local: { ...locals.TX, notes: [{ section: "water", en: "all", es: "todos" }, { section: "water", counties: ["Williamson"], en: "here", es: "aquí" }, { section: "nearby", zips: ["76537"], en: "zip", es: "zip" }, { section: "nearby", counties: ["Ottawa"], en: "no", es: "no" }, { section: "nearby", not_counties: ["Williamson"], en: "no", es: "no" }, { section: "nearby", not_counties: ["Osage"], en: "else", es: "resto" }] },
    sites: [{ key: "piles", section: "nearby", miles: 3, en: w, es: w, sites: [{ name: "near", lat: 30.83, lon: -97.6 }, { name: "wide", lat: 30.88, lon: -97.6, r: 2 }, { name: "far", lat: 31.5, lon: -97.6 }] }],
    facts: [{ key: "a", section: "nearby", en: f, es: f, zips: { "76537": 0 } }, { key: "b", section: "nearby", en: f, es: f, zips: { "78626": 4 } }],
  };
  const rep = buildReport(b, zip);
  assert.deepEqual(rep.notes.map((x) => x.en), ["all", "here", "zip", "else"]);
  assert.deepEqual(rep.sites[0].near.map((x) => x.name), ["near", "wide"]);
  assert.deepEqual(rep.facts.map((x) => [x.key, x.n]), [["a", 0]]);
  // One inside the ZIP code area is listed however far it is from the middle, and a pin goes by distance alone.
  const far = [{ name: "in it", lat: 31.0, lon: -97.6, zips: ["76537"] }, { name: "next door", lat: 31.0, lon: -97.5, zips: ["78626"] }];
  const g = { ...b, sites: [{ ...b.sites![0], sites: far }] };
  assert.deepEqual(buildReport(g, zip).sites[0].near.map((x) => x.name), ["in it"]);
  assert.equal(buildReport(g, { kind: "pin", lat: 30.82, lon: -97.6 }).sites.length, 0);
  // Two with one name at one distance are one line that says how many.
  const twins = [{ name: "Mill", lat: 30.83, lon: -97.6 }, { name: "Mill", lat: 30.81, lon: -97.6 }, { name: "Mill", lat: 30.84, lon: -97.6 }, { name: "Other", lat: 30.83, lon: -97.6 }];
  assert.deepEqual(buildReport({ ...b, sites: [{ ...b.sites![0], sites: twins }] }, zip).sites[0].near.map((x) => [x.name, x.n]), [["Mill", 2], ["Other", 1], ["Mill", 1]]);
  const many = Array.from({ length: 9 }, (_, i) => ({ name: i < 3 ? "" : `n${i}`, lat: 30.83, lon: -97.6 }));
  const g9 = buildReport({ ...b, sites: [{ ...b.sites![0], sites: many }] }, zip).sites[0];
  assert.deepEqual([g9.near.length, g9.near[0].n, g9.more], [6, 3, 1]);
  // A number that covers only a part of the ZIP code area says so.
  const half = buildReport({ ...b, facts: [{ key: "a", section: "nearby", en: f, es: f, zips: { "76537": 5 }, part: ["76537"] }] }, zip).facts[0];
  assert.deepEqual([half.n, half.partOnly], [5, true]);
  // A note can add something to do, in the state's own words.
  const act = { en: "Get the free test.", es: "Pida la prueba gratis.", priority: 0 };
  const at = (counties: string[]) => pickActions(buildReport({ ...b, local: { ...b.local!, notes: [{ section: "nearby", counties, en: "x", es: "x", action: act }] } }, zip));
  assert.deepEqual(at(["Williamson"])[0].text, act);
  assert.ok(!at(["Ottawa"]).some((x) => x.text));
});

t("a well test names what to look for only where nearby tests, the model or the state's file point to it", () => {
  const r = (x: object) => ({ local: { well_ask: [{ counties: ["Cleveland"], for: ["arsenic", "uranium"] }] }, countyName: "Ottawa", well: null, arsenicModelP: null, ...x }) as unknown as Parameters<typeof wellAsks>[0];
  assert.deepEqual(wellAsks(r({})), []);
  assert.deepEqual(wellAsks(r({ countyName: "Cleveland County" })), ["arsenic", "uranium"]);
  assert.deepEqual(wellAsks(r({ arsenicModelP: 0.3 })), ["arsenic"]);
  assert.deepEqual(wellAsks(r({ countyName: "Cleveland", well: { fluoride: { share_over: { fluoride_2: 0.5 } } } })), ["arsenic", "uranium", "fluoride"]);
  assert.deepEqual(wellAsks(r({ well: { nitrate: { share_over: { nitrate_10: 0.5 } } } })), []);
});

t("a system from across the state line is named with its state, and a touch at the edge doesn't replace the county's own", () => {
  const zip = { kind: "zip" as const, zip: "76537", lat: 30.82, lon: -97.6 };
  const them = (share: number): StateBundle["neighbors"] => ({
    water: [{ pwsid: "WY5600020", name: "EVANSTON, CITY OF", population: 11727, source: "surface", state: "WY", violations_5y: [{ contaminant: "Total trihalomethanes", begin: "2024-01-01", end: "open", returned_to_compliance: false }] }],
    zctaWater: [{ zcta: "76537", systems: [{ pwsid: "WY5600020", share, match: "overlap" }] }],
  });
  const has = (r: ReturnType<typeof buildReport>) => r.water.find((w) => w.system.pwsid === "WY5600020");
  const own = buildReport(bundle, zip).water.map((w) => w.system.pwsid);
  // Beside the ZIP's own systems, which all stay.
  const beside = buildReport({ ...bundle, state: "TX", neighbors: them(0.2) }, zip);
  assert.equal(has(beside)?.system.state, "WY");
  assert.ok(own.every((p) => beside.water.some((w) => w.system.pwsid === p)));
  assert.equal(beside.unplaced.some((x) => x.pwsid === "WY5600020"), false);
  // On the edge of the ZIP and clean, it's named with its state; with something open it's shown in full.
  const clean = them(0.002)!;
  clean.water[0].violations_5y = [];
  assert.deepEqual(buildReport({ ...bundle, neighbors: clean }, zip).waterOthers.filter((x) => x.state).map((x) => [x.pwsid, x.state]), []);
  clean.water[0].name = "EVANSTON RWD";
  assert.deepEqual(buildReport({ ...bundle, neighbors: clean }, zip).waterOthers.filter((x) => x.state).map((x) => [x.pwsid, x.state]), [["WY5600020", "WY"]]);
  assert.ok(has(buildReport({ ...bundle, neighbors: them(0.002) }, zip)));
  // A ZIP with no system of its own: the neighbor's is the list, but when it only touches the edge the county's stay too.
  const bare = bundle.zctaWater.filter((r) => r.zcta !== "76537");
  assert.deepEqual(buildReport({ ...bundle, zctaWater: bare, neighbors: them(0.3) }, zip).water.map((w) => w.system.pwsid), ["WY5600020"]);
  const county = buildReport({ ...bundle, zctaWater: bare }, zip);
  const edge = buildReport({ ...bundle, zctaWater: bare, neighbors: them(0.08) }, zip);
  assert.ok(has(edge));
  assert.equal(edge.water[0].system.pwsid, "WY5600020");
  assert.equal(edge.water.length, county.water.length + 1);
  // The advice doesn't take it for the person's own system.
  const alone = buildReport({ ...bundle, state: "TX", zctaWater: bare, neighbors: them(0.3) }, zip);
  assert.ok(pickActions(alone).some((a) => a.key.startsWith("act_water") && a.key.endsWith("_if")));
  // A pin there isn't called outside every service area: the map has this state's areas only.
  const none = { type: "FeatureCollection" as const, features: [] };
  const pin = { kind: "pin" as const, lat: 30.82, lon: -97.6 };
  assert.equal(buildReport(bundle, pin, { boundaries: none }).outsideWaterAreas, true);
  assert.equal(buildReport({ ...bundle, neighbors: them(0.08) }, pin, { boundaries: none }).outsideWaterAreas, false);
  for (const lang of ["en", "es"] as const) assert.doesNotMatch(translate(lang, "water_across", { other: "Wyoming" }, "UT"), /[{}]/);
});

t("a statistical area keeps its kind, so it is never called a reservation", () => {
  const b: StateBundle = { ...bundle, state: "TX", lands: [{ zcta: "76537", lands: [{ name: "Some Nation", share: 0.9, kind: "statistical area" }] }] };
  assert.deepEqual(buildReport(b, { kind: "zip", zip: "76537", lat: 30.82, lon: -97.6 }).lands, [{ name: "Some Nation", kind: "statistical area" }]);
  assert.match(translate("en", "land_zip_stat", { names: "x" }), /isn't a reservation boundary/);
  assert.match(translate("es", "land_zip_stat", { names: "x" }), /No es el límite de una reservación/);
});

t("every state and territory has a name and a Census number, and the wording about where a file comes from names no state", () => {
  const us = JSON.parse(readFileSync("content/us.json", "utf8"));
  assert.equal(Object.keys(us).length, 56);
  for (const s of Object.keys(us)) {
    assert.equal(stateFromFips(us[s].fips), s);
    assert.ok(stateName(s, "en") && stateName(s, "es"));
  }
  assert.equal(translate("en", "save_done", {}, "DC").slice(0, 24), "The District of Columbia");
  assert.match(translate("es", "loading", {}, "DC"), /datos del Distrito/);
  assert.equal(joinList("en", ["factories", "oil and gas", "data centers"]), "factories, oil and gas, and data centers");
  // The shared wording names no state's agency: those are in content/states/XX.
  const shared = readFileSync("src/lib/i18n.ts", "utf8").split("const dicts")[0].replace(/^\/\/.*$/gm, "").replace(/^  (who_community|water_intro_community|overseer_nnepa|land_pin_chapter|land_\w+_home):.*$/gm, "");
  assert.doesNotMatch(shared, /Texas|TCEQ|Louisiana|Luisiana|New Mexico|Nuevo México|LDEQ|AgriLife/);
});

async function asyncTests() {
  // A layer that fails is retried on the next load, and odd rows are tidied.
  const real = globalThis.fetch;
  let failWater = true;
  globalThis.fetch = (async (u: string) => {
    const f = String(u).split("/").pop()!;
    if (f === "ZZ.json") return new Response(JSON.stringify({ state: "ZZ", words: { en: {}, es: {} }, links: {}, notes: [], layers: [], cards: [], studies: [] }));
    if (f === "water-systems.json" && failWater) return new Response("", { status: 503 });
    if (f === "water-systems.json") return new Response(JSON.stringify({ rows: [{ pwsid: "TXZ", population: "12", violations_5y: [{ contaminant: 7, begin: "2025-01-01", end: "open", returned_to_compliance: false }, { begin: 5 }] }] }));
    if (f === "zcta.json") return new Response(JSON.stringify({ rows: [{ zcta: 1234, lat: 30, lon: -97 }, { zcta: "x" }] }));
    return new Response(JSON.stringify({ rows: [] }));
  }) as typeof fetch;
  try {
    const first = await loadState("ZZ");
    assert.deepEqual(first.missing, ["water"]);
    assert.equal(first.zctas.length, 1);
    assert.equal(first.zctas[0].zcta, "01234");
    await new Promise((r) => setTimeout(r, 0));
    failWater = false;
    const again = await loadState("ZZ");
    assert.deepEqual(again.missing, []);
    assert.equal(again.water[0].name, "TXZ");
    assert.equal(again.water[0].population, 0);
    assert.equal(again.water[0].violations_5y.length, 1);
    assert.equal(again.water[0].violations_5y[0].contaminant, "7");
    assert.ok(Array.isArray(pickActions(buildReport(again, { kind: "zip", zip: "01234", lat: 30, lon: -97 }))));
    n++;
    console.log("ok a layer that failed loads again on the next try, and odd rows are tidied");
  } finally {
    globalThis.fetch = real;
  }
}

asyncTests().then(() => console.log(`${n} tests passed`), (e) => {
  console.error(e);
  process.exit(1);
});
