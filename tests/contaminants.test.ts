// Run: npx jiti tests/contaminants.test.ts  (npm test does).
// What a violation is about has a Spanish name in a Spanish report. Prints any name in a state's files that has none yet.
import { existsSync, readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { contaminantName, hasSpanish, violationFor, violationStart } from "../src/lib/contaminants";
import { STATES } from "../src/lib/states";
import { isPipeList } from "../src/lib/violations";
import type { WaterSystem } from "../src/lib/types";

assert.equal(contaminantName("Haloacetic acids (disinfection byproduct)", "es", true), "Ácidos haloacéticos (subproducto de la desinfección)");
assert.equal(contaminantName("Arsenic", "es"), "arsénico");
assert.equal(contaminantName("1,1-Dichloroethylene", "es", true), "1,1-dicloroetileno");
// English stays as the file has it, and a name nobody has put in Spanish yet stays in English, not blank.
assert.equal(contaminantName("Groundwater rule (treatment/source problems)", "en", true), "Groundwater rule (treatment/source problems)");
assert.equal(contaminantName("Something new", "es", true), "Something new");
assert.equal(hasSpanish("Something new"), false);
assert.equal(contaminantName("constructor", "es"), "constructor");
console.log("ok names in both languages");

// A broken rule reads as one, not as something wrong with the water.
const GWR = "Groundwater rule (treatment/source problems)";
assert.equal(violationFor(GWR, "es"), "de la norma de aguas subterráneas (problemas de tratamiento o de la fuente)");
assert.equal(violationFor("Arsenic", "es"), "por arsénico");
assert.equal(violationFor(GWR, "en"), GWR);
assert.equal(violationStart(GWR, "es", true), "Infracción de la norma de aguas subterráneas (problemas de tratamiento o de la fuente)");
assert.equal(violationStart(GWR, "es", false), "Norma de aguas subterráneas (problemas de tratamiento o de la fuente)");
assert.equal(violationStart("Arsenic", "es", true), "Arsénico");
assert.equal(violationStart(GWR, "en", true), GWR);
for (const rule of ["Lead and copper (rule requirements)", "Surface water treatment (Long Term 2 rule)", "Surface water treatment (interim enhanced rule)", "Surface water treatment", "Disinfection byproducts rule (treatment)", "Operator license rule (about staffing, not a water test)"])
  assert.match(violationFor(rule, "es"), /^de la norma /, rule);
console.log("ok a broken rule is said to be one in Spanish");

for (const st of STATES) {
  const read = (f: string) => (existsSync(`public/data/${st}/${f}`) ? JSON.parse(readFileSync(`public/data/${st}/${f}`, "utf8")) : {});
  const water = [...(read("water-systems.json").rows ?? []), ...(read("neighbors.json").systems ?? [])] as WaterSystem[];
  if (!water.length) continue;
  const count = new Map<string, number>();
  for (const w of water) for (const v of w.violations_5y ?? []) if (!isPipeList(v.contaminant)) count.set(v.contaminant, (count.get(v.contaminant) ?? 0) + 1);
  const missing = [...count].filter(([c]) => !hasSpanish(c)).sort((a, b) => b[1] - a[1]);
  if (missing.length) console.log(`LOOK ${st}: still in English in Spanish reports: ${missing.map(([c, x]) => `${c} (${x})`).join(", ")}`);
  else console.log(`ok ${st}: all ${count.size} names have a Spanish one`);
}
