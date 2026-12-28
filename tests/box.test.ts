// ZIP codes with no area of their own, or one far from their town. Run: npx jiti tests/box.test.ts (after npm run prep)
import { existsSync, readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { typedZip } from "../src/lib/box";
import { translate } from "../src/lib/i18n";
import { STATES, stateForZip } from "../src/lib/states";
import type { StateBundle, StateLocal } from "../src/lib/types";

let n = 0;
function t(name: string, fn: () => void) { fn(); n++; console.log("ok", name); }
const b = {
  zctas: ["99611", "99635", "78626", "78628"].map((zcta, i) => ({ zcta, lat: 30 + i, lon: -100, county_name: "X" })),
  local: { box_zips: { "99635": { town: "Nikiski", to: "99611" }, "78627": { town: "Georgetown", zips: ["78626", "78628", "78633"] }, "77210": { town: "Houston" }, "99999": { town: "Gone", to: "11111" }, "78628": { town: "Far", zips: ["78626"], far: true } } },
} as unknown as StateBundle;

t("a ZIP code the list doesn't have opens its own area", () => assert.deepEqual(typedZip(b, "99611"), { place: { kind: "zip", zip: "99611", lat: 30, lon: -100 } }));
t("one whose area is elsewhere opens its town's, and the report knows what was typed", () =>
  assert.deepEqual(typedZip(b, "99635"), { place: { kind: "zip", zip: "99611", lat: 30, lon: -100, asked: { zip: "99635", town: "Nikiski", elsewhere: true } } }));
t("one with no area names the town and only areas we have", () => {
  assert.deepEqual(typedZip(b, "78627"), { town: "Georgetown", zips: ["78626", "78628"] });
  assert.deepEqual(typedZip(b, "77210"), { town: "Houston", zips: [] });
  assert.deepEqual(typedZip(b, "99999"), { town: "Gone", zips: [] });
});
t("one whose area is elsewhere, of a town with several, doesn't open that area", () => assert.deepEqual(typedZip(b, "78628"), { town: "Far", zips: ["78626"], far: true }));
t("picked from its county's list, it opens its own area", () => { for (const z of ["78628", "99635"]) { const r = typedZip(b, z, true); assert.ok(r && "place" in r && r.place.zip === z); } });
t("an unknown one, and a state without the list, say nothing is known", () => {
  assert.equal(typedZip(b, "78000"), null);
  assert.equal(typedZip({ ...b, local: null } as unknown as StateBundle, "78627"), null);
  assert.ok("place" in typedZip({ ...b, local: null } as unknown as StateBundle, "99635")!);
});
t("the lines are whole in both languages", () => {
  for (const l of ["en", "es"] as const) for (const k of ["zip_no_area", "box_none", "box_pick", "box_far_none", "box_far_pick", "box_report", "box_report_far"]) {
    const s = translate(l, k, { zip: "78627", town: "Georgetown", to: "78626" });
    assert.ok(s !== k && !/[{}]/.test(s), `${l} ${k}: ${s}`);
    if (k !== "zip_no_area") assert.ok(s.includes("78627") && s.includes("Georgetown"));
  }
  assert.notEqual(translate("es", "box_pick"), translate("en", "box_pick"));
});
for (const st of STATES) {
  const f = `public/data/${st}/zcta.json`;
  if (!existsSync(f)) continue;
  const has = new Set((JSON.parse(readFileSync(f, "utf8")).rows as { zcta: string }[]).map((r) => r.zcta));
  const box = (JSON.parse(readFileSync(`public/data/local/${st}.json`, "utf8")) as StateLocal).box_zips ?? {};
  t(`${st}: ${Object.keys(box).length} such ZIP codes, ${Object.values(box).filter((x) => x.to).length} open their town's area, and each area is one we have`, () => {
    for (const [z, x] of Object.entries(box)) {
      assert.equal(stateForZip(z), st, z);
      assert.ok(x.town && x.to !== z && (!x.to || has.has(x.to)) && (x.zips ?? []).every((q) => has.has(q)), z);
      if (has.has(z)) assert.ok(x.to || x.far, `${z} has an area, so it must open one or say that it's far`);
    }
  });
}
console.log(`${n} box ZIP code tests passed`);
