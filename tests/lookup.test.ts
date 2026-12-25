// Run: npx jiti tests/lookup.test.ts  (uses the made-up sample data)
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { buildReport, leadActionLevel, milesBetween, zipsInCounty } from "../src/lib/lookup";
import { niceName } from "../src/lib/names";
import { numberCounty, stateForZip, tribalOverseer } from "../src/lib/states";
import { translate } from "../src/lib/i18n";
import { speechPieces, voiceMatches } from "../src/lib/speech";
import { fullDate, monthYear, parseMonth } from "../src/lib/dates";
import { urgency } from "../src/lib/actions";
import { isOutage, leadAbove, mostUrgentOpen, pickActions, violationOrder } from "../src/lib/actions";
import { geometryContains, featureContains } from "../src/lib/inside";
import { asFeatures, loadState } from "../src/lib/data";
import type { StateBundle } from "../src/lib/types";
import type { FeatureCollection, Geometry } from "geojson";

const r = (f: string) => JSON.parse(readFileSync(`sample-data/TX/${f}`, "utf8"));
const fac = r("facilities.json");
const bundle: StateBundle = {
  zctas: r("zcta.json").rows, water: r("water-systems.json").rows, zctaWater: r("zcta-water.json").rows,
  wells: r("wells-grid.json").rows, tri: fac.tri, superfund: fac.superfund, dataCenters: fac.data_centers,
  hazards: r("zcta-hazards.json").rows, limits: r("water-limits.json").rows, pfas: r("pfas.json").rows, flood: r("flood-claims.json").rows,
  meta: {}, missing: [], sample: true,
};

const shapes = r("zcta-shapes.json") as FeatureCollection<Geometry, { zcta: string }>;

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
  assert.equal(niceName("CITY OF DEL RIO"), "City of Del Rio");
  assert.equal(niceName("TOWN OF LOS YBANEZ"), "Town of Los Ybanez");
  assert.equal(niceName("COLONIA DE LA PAZ WSC"), "Colonia de la Paz WSC");
  assert.equal(niceName("ST JAMES WATER DISTRICT 1"), "St. James Water District 1");
  assert.equal(niceName("TOWN OF ST GABRIEL"), "Town of St. Gabriel");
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
  assert.equal(mostUrgentOpen([v("Coliform (TCR)", "2026-01-01"), v("E. coli", "2025-01-01")])?.contaminant, "E. coli");
  assert.equal(mostUrgentOpen([v("Arsenic", "2026-06-01"), v("Nitrate", "2025-01-01")])?.contaminant, "Nitrate");
  // A fixed germ violation doesn't raise the germ alert.
  assert.equal(mostUrgentOpen([v("E. coli", "2026-01-01", false), v("Arsenic", "2025-01-01")])?.contaminant, "Arsenic");
  // The list shows open ones first, then newest fixed ones.
  const ordered = violationOrder([v("TTHM", "2026-04-01", false), v("Arsenic", "2024-01-01"), v("E. coli", "2023-01-01")]).map((x) => x.contaminant);
  assert.deepEqual(ordered, ["E. coli", "Arsenic", "TTHM"]);
  // Both languages have the new wording, and none of it claims a boil notice was issued.
  for (const lang of ["en", "es"] as const)
    for (const k of ["act_germs_ecoli", "act_germs_ecoli_if", "act_germs_coliform", "act_germs_coliform_if"]) {
      const text = translate(lang, k, { system: "X", date: "May 2026" });
      assert.ok(!text.includes("{"), `${lang} ${k}`);
      assert.ok(!/follow any boil|siga cualquier aviso/i.test(text));
    }
});

t("slivers under 1% of a ZIP are dropped when a bigger system serves it", () => {
  const b2 = { ...bundle, zctaWater: bundle.zctaWater.map((r) => (r.zcta === "76537" ? { ...r, systems: [...r.systems, { pwsid: "TX0000002", share: 0.004, match: "overlap" as const }] } : r)) };
  const rep = buildReport(b2, { kind: "zip", zip: "76537", lat: 30.82, lon: -97.6 });
  assert.deepEqual(rep.water.map((w) => w.system.pwsid), ["TX0000001"]);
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
  assert.equal(stateForZip("10001"), null);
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
    ...bundle, state: "TX", water: [...mapped, sys("061870043", "Tribe #1"), sys("061870124", "Tribe #2")],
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
  assert.equal(tribalOverseer("061620001"), "epa6");
  assert.equal(tribalOverseer("TX1620001"), null);
  assert.equal(tribalOverseer("LA1009011"), null);
  assert.ok(translate("es", "overseer_epa6") !== translate("en", "overseer_epa6"));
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
    return buildReport({ ...bundle, state: st, zctas, water: read(st, "water-systems.json"), zctaWater: read(st, "zcta-water.json"), grades: [], studies: [] } as StateBundle, { kind: "zip", zip, lat: z.lat, lon: z.lon });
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

t("EPA's E. coli code under the coliform rule counts as E. coli, the most urgent", () => {
  const name = "E. coli bacteria (total coliform rule)";
  assert.equal(urgency({ contaminant: name, begin: "2026-01-01", end: "open", returned_to_compliance: false }), 0);
  assert.equal(mostUrgentOpen([
    { contaminant: "Coliform (TCR)", begin: "2026-05-01", end: "open", returned_to_compliance: false },
    { contaminant: name, begin: "2025-01-01", end: "open", returned_to_compliance: false },
  ])?.contaminant, name);
  const sys = { ...bundle.water[0], violations_5y: [{ contaminant: name, begin: "2026-02-01", end: "open" as const, returned_to_compliance: false }] };
  const rep = buildReport({ ...bundle, water: [sys, ...bundle.water.slice(1)] }, { kind: "zip", zip: "76537", lat: 30.82, lon: -97.6 });
  assert.ok(pickActions(rep)[0].key.startsWith("act_germs_ecoli"));
});

async function asyncTests() {
  // A layer that fails is retried on the next load, and odd rows are tidied.
  const real = globalThis.fetch;
  let failWater = true;
  globalThis.fetch = (async (u: string) => {
    const f = String(u).split("/").pop()!;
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
