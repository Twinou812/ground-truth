// Run: npx jiti tests/nearby.test.ts  (npm test does). Checks the real files: what stands inside a ZIP code area is in its report.
import { existsSync, readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { feature } from "topojson-client";
import { buildReport, MILES_NEARBY } from "../src/lib/lookup";
import { featureContains } from "../src/lib/inside";
import { STATES } from "../src/lib/states";
import { BASES } from "../src/lib/bases";
import type { StateBundle, StateLocal, Zcta } from "../src/lib/types";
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
