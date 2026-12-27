// Run: npx jiti tests/nearby.test.ts  (npm test does). Checks the real files: what stands inside a ZIP code area is in its report.
import { existsSync, readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { feature } from "topojson-client";
import { buildReport, MILES_NEARBY } from "../src/lib/lookup";
import { featureContains } from "../src/lib/inside";
import { STATES } from "../src/lib/states";
import { BASES } from "../src/lib/bases";
import { translate, type Lang } from "../src/lib/i18n";
import { higherPart, highShare, namedPart } from "../src/lib/ratings";
import { pickActions } from "../src/lib/actions";
import { chance, dataCenterName, pounds } from "../src/lib/say";
import type { PartRating, StateBundle, StateLocal, Zcta } from "../src/lib/types";
import type { Feature, FeatureCollection, Geometry } from "geojson";

let checked = 0;
for (const st of STATES) {
  const dir = `public/data/${st}/`;
  if (!existsSync(`${dir}facilities.json`)) continue;
  const read = (f: string) => JSON.parse(readFileSync(dir + f, "utf8"));
  const local = JSON.parse(readFileSync(`public/data/local/${st}.json`, "utf8")) as StateLocal;
  const f = read("facilities.json");
  const zctas = read("zcta.json").rows as Zcta[];
  const raw = read("zcta-shapes.json");
  const areas = (raw.type === "Topology" ? Object.values(raw.objects).flatMap((o) => (feature(raw, o as never) as unknown as FeatureCollection).features) : raw.features) as Feature<Geometry, { zcta: string }>[];
  const bundle = { state: st, zctas, water: [], zctaWater: [], wells: [], tri: f.tri ?? [], superfund: f.superfund ?? [], mines: f.uranium_mines ?? [], dataCenters: f.data_centers ?? [], hazards: [], limits: [], pfas: [], flood: [], meta: {}, missing: [], local, sample: false } as unknown as StateBundle;
  const reports = new Map<string, Set<string>>();
  let found = 0, far = 0;
  const lost: string[] = [];
  for (const [kind, rows] of [["tri", bundle.tri], ["superfund", bundle.superfund], ["mines", bundle.mines ?? []]] as const) {
    for (const x of rows as { id: string; lat: number; lon: number }[]) {
      const zip = areas.find((a) => featureContains(a as Feature, x.lon, x.lat))?.properties.zcta;
      const z = zctas.find((y) => y.zcta === zip);
      if (!z) continue;
      if (!reports.has(z.zcta)) {
        const r = buildReport(bundle, { kind: "zip", zip: z.zcta, lat: z.lat, lon: z.lon });
        reports.set(z.zcta, new Set([...r.tri.map((y) => `tri ${y.id}`), ...r.superfund.map((y) => `superfund ${y.id}`), ...r.mines.map((y) => `mines ${y.id}`)]));
        far += [...r.tri, ...r.superfund, ...r.mines].filter((y) => y.miles > MILES_NEARBY).length;
      }
      if (reports.get(z.zcta)!.has(`${kind} ${x.id}`)) found++;
      else lost.push(`${z.zcta} ${kind} ${x.id}`);
    }
  }
  assert.deepEqual(lost, [], `${st}: sites inside a ZIP code area that its report leaves out`);
  // A site on land that is in no ZIP code area is in the reports of the areas near it, so no factory is in none.
  const every = new Set(zctas.flatMap((y) => { const r = buildReport(bundle, { kind: "zip", zip: y.zcta, lat: y.lat, lon: y.lon }); return [...r.tri, ...r.superfund, ...r.mines].map((q) => q.id); }));
  const none = [...bundle.tri, ...bundle.superfund, ...(bundle.mines ?? [])].filter((x) => x.id && !every.has(x.id));
  console.log(`${st}: ${new Set(Object.values(local.near_zip ?? {}).flat()).size} sites on land in no ZIP code area are in ${Object.keys(local.near_zip ?? {}).length} reports${none.length ? `. LOOK, in no report, over 15 miles from any area: ${none.map((x) => `${x.id} ${"name" in x ? x.name : ""}`).join("; ")}` : ""}`);
  // A pin looks around itself only.
  const z = zctas.find((y) => local.in_zip?.[y.zcta]?.length);
  if (z) {
    const pin = buildReport(bundle, { kind: "pin", lat: z.lat, lon: z.lon });
    assert.ok([...pin.tri, ...pin.superfund, ...pin.mines].every((y) => y.miles <= MILES_NEARBY));
  }
  // A base or range gets its own words, without "miles away" for the releases. One that isn't in the list yet is only named here, for a person to judge.
  const said = bundle.tri.filter((x) => x.total_onsite_lbs > 0 && BASES.has(x.id)).length;
  const unlisted = bundle.tri.filter((x) => x.total_onsite_lbs > 0 && !BASES.has(x.id) && /\b(ARMY|AIR FORCE|USAF|AFB|NAVY|NAVAL|MARINE CORPS|NATIONAL GUARD|PROVING GROUND)\b/.test(x.name)).map((x) => `${x.id} ${x.name}`);
  console.log(`${st}: ${said} bases and ranges${unlisted.length ? `. LOOK, not in src/lib/bases.ts: ${unlisted.join("; ")}` : ""}`);
  checked++;
  console.log(`ok ${st}: all ${found} sites inside a ZIP code area are in its report, ${far} of them more than ${MILES_NEARBY} miles from its middle`);
}
assert.ok(checked > 0, "no state's data was found");
console.log(`${checked} states checked`);

// Small numbers in words, and data centers with no name on the map.
assert.deepEqual([0.2, 1, 1.4, 2, 1234.5].map((x) => pounds(x, "en")), ["less than 1 pound", "1 pound", "1 pound", "2 pounds", "1,235 pounds"]);
assert.deepEqual([0.2, 1, 2].map((x) => pounds(x, "es")), ["menos de 1 libra", "1 libra", "2 libras"]);
assert.deepEqual([0.004, 0.08, 0.8].map((x) => chance(x, "en")), ["less than 1%", "about 8%", "about 80%"]);
assert.deepEqual([0.004, 0.8].map((x) => chance(x, "es")), ["menos del 1%", "más o menos el 80%"]);
assert.equal(dataCenterName({ name: "Oso Grande", operator: "X" }, "en"), "Oso Grande");
assert.equal(dataCenterName({ operator: "CenturyLink" }, "en"), "Unnamed data center (run by CenturyLink)");
assert.equal(dataCenterName({ operator: "CenturyLink" }, "es"), "Centro de datos sin nombre (lo opera CenturyLink)");
assert.equal(dataCenterName({}, "es"), "Centro de datos sin nombre");
const line = (lang: Lang, k: string) => translate(lang, k, { p: chance(0.8, lang), name: "X", miles: "1.0", lbs: pounds(1, lang), year: 2024 });
assert.equal(line("en", "well_model"), "A U.S. Geological Survey model puts the chance that a private well here is above the arsenic limit at about 80%.");
assert.equal(line("es", "well_model"), "Un modelo del Servicio Geológico de EE. UU. calcula una probabilidad de más o menos el 80% de que un pozo privado aquí supere el límite de arsénico.");
assert.equal(line("en", "nearby_tri_item"), "X, 1.0 miles away, reported releasing 1 pound at the site in 2024");
assert.equal(line("es", "nearby_tri_item"), "X, a 1.0 millas, reportó 1 libra de químicos soltados en la misma planta en 2024");
assert.equal(line("en", "nearby_base_item"), "X, a military base or range, reported releasing 1 pound somewhere on its land in 2024");
assert.equal(line("es", "nearby_base_item"), "X, una base o un campo de tiro militar, reportó 1 libra de químicos soltados en alguna parte de su terreno en 2024");
console.log("ok small amounts, chances and data centers with no name read right in both languages");

// FEMA's ratings: a part of the ZIP code that is rated higher is named, and a high part asks people to look at the flood map.
const moderate: PartRating = { rating: "Relatively Moderate", score: 55, people: [0, 0.17, 0.41, 0.28, 0.14] };
assert.deepEqual([higherPart(moderate)!.share.toFixed(2), higherPart(moderate)!.to], ["0.42", "Very High"]);
assert.equal(higherPart({ rating: "Relatively Low", score: 30, people: [0.1, 0.89, 0.01, 0, 0] }), null, "1 in 100 is within the error");
assert.equal(higherPart({ rating: "Relatively Low", score: 30, people: [0.1, 0.88, 0.02, 0, 0] })?.to, "Relatively Moderate");
assert.equal(higherPart({ rating: "Relatively Low", score: 30 }), null);
// The folded line gives no share, so 1 or 2 in 100 under the top rating don't put its name there: it names the next one down, or none.
assert.equal(higherPart({ rating: "Very Low", score: 9, people: [0.64, 0.35, 0, 0, 0.01] })?.to, "Very High");
assert.equal(namedPart({ rating: "Very Low", score: 9, people: [0.64, 0.35, 0, 0, 0.01] }), "Relatively Low");
assert.equal(namedPart({ rating: "Very Low", score: 9, people: [0.62, 0.35, 0, 0.02, 0.01] }), "Relatively High");
assert.equal(namedPart({ rating: "Relatively Low", score: 9, people: [0.1, 0.88, 0, 0, 0.02] }), null);
assert.equal(namedPart(moderate), "Very High");
assert.equal(namedPart({ rating: "Relatively Low", score: 30 }), null);
assert.deepEqual(higherPart({ rating: "No Rating", score: 0, people: [0, 0, 0, 0.05, 0] }), { share: 0.05, to: "Relatively High" });
const flood = (x: PartRating) => pickActions({ place: { kind: "zip" }, hazards: { zcta: "1", nri: { riverine_flooding: x } }, water: [], waterMore: 0, waterScope: "zip", tri: [], superfund: [], mines: [], dataCenters: [], limits: {}, pfas: {}, notices: {} } as unknown as Parameters<typeof pickActions>[0]).some((a) => a.key === "act_flood");
assert.deepEqual([flood(moderate), flood({ rating: "Relatively Low", score: 1, people: [0, 0.91, 0, 0.09, 0] }), flood({ rating: "Relatively High", score: 1 })], [true, false, true]);
assert.equal(highShare(moderate).toFixed(2), "0.42");
const part = (lang: Lang) => translate(lang, "climate_part", { p: "42%", rating: lang === "en" ? "Very High" : "muy alto" });
assert.equal(part("en"), "About 42% of its people live where FEMA rates it higher, up to Very High.");
assert.equal(part("es"), "Cerca del 42% de su gente vive donde el riesgo es más alto según FEMA, hasta muy alto.");
console.log("ok a part of a ZIP code that FEMA rates higher is named in both languages");
