// The level on a violation line: what the data says, and how it reads. Run: npx jiti tests/levels.test.ts
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { translate } from "../src/lib/i18n";
import { joinLevels, levelOf, levelWords, unitKeys, withLevel } from "../src/lib/levels";
import { violationLines } from "../src/lib/violations";
import type { Level, WaterSystem } from "../src/lib/types";

const words = (lang: "en" | "es") => (what: string, l: Level | undefined, n = 1) => levelWords(what, l, n, (k, p) => translate(lang, k, p), lang);
const [en, es] = [words("en"), words("es")];
/** Every step that pipeline/levels.py can give. */
const STEPS = ["plan", "install", "readings", "source", "pipes", "tell", "check", "fix", "startup", "report", "change", "treat", "filter", "cloudy", "defect", "carbon", "cover", "germs", "chemicals", "germ", "none", "unknown"];
const RA = "Radium-226 and -228 (radioactive)";
const TTHM = "Total trihalomethanes (disinfection byproduct)";
const row = (id: string) => (JSON.parse(readFileSync(`public/data/${id.slice(0, 2)}/water-systems.json`, "utf8")).rows as WaterSystem[]).find((r) => r.pwsid === id)!;

// How it reads
assert.equal(en(RA, { lv: [6, 7] }), "6 to 7 pCi/L, limit 5"); assert.equal(es(RA, { lv: [6, 7] }), "6 a 7 pCi/L, límite 5");
assert.equal(en("Arsenic", { lv: [54, 60], era: "old" }), "54 to 60 ppb, limit then 50");
assert.equal(en("Arsenic", { lv: [11, 58], era: "mix" }), "11 to 58 ppb, limit 50 until 2006, then 10");
assert.equal(es(TTHM, { lv: [90, 120], era: "mix" }), "90 a 120 ppb, límite 100 hasta 2002 o 2004, después 80");
assert.equal(en("Nitrate", { lv: [10.5, 36], miss: 14 }, 38), "10.5 to 36 mg/L, limit 10, no usable level for 14 of 38");
assert.match(en("Uranium", { lv: 34, lu: "pCi/L" })!, /^34 pCi\/L, a different unit from the limit, which is 30 ppb$/);
assert.equal(en("Manganese", { lv: 135, lu: "ppb", lm: 50 }), "135 ppb, state limit 50");
assert.equal(en("pH", { lv: 5.85, lu: "", lm: null }), "5.85, a pH limit is a range from low to high, and EPA's file doesn't give it");
assert.match(en("Arsenic", { no: "l" })!, /isn't over the federal limit of 10 ppb/);
for (const no of ["n", "u", "w", "h", "l", "c", "m"] as const) for (const f of [en, es]) assert.doesNotMatch(f("Color", { no })!, /lv_|\{/);
assert.equal(en("Coliform bacteria", undefined), null);
assert.equal(withLevel("over the limit at times from 2001 to 2019 (36 violations)", "x"), "over the limit at times from 2001 to 2019 (36 violations; x)");
assert.equal(withLevel("over the limit", null), "over the limit");
assert.deepEqual(unitKeys([{ contaminant: "Uranium", level: { lv: 34, lu: "pCi/L" } }]), ["lv_unit_ppb", "lv_unit_pci"]);

// Several violations in one line
assert.deepEqual(joinLevels([{ level: { lv: 6 }, count: 1 }, { level: { lv: 7 }, count: 1 }, { level: { no: "u" }, count: 1 }]), { lv: [6, 7], miss: 1 });
assert.deepEqual(joinLevels([{ level: { no: "n" }, count: 1 }, { level: { no: "u" }, count: 1 }]), { no: "m" });
assert.equal(joinLevels([{ level: { lv: 6 }, count: 1 }, { count: 1 }]), undefined);
assert.deepEqual(joinLevels([{ level: { lv: 31 }, count: 1 }, { level: { lv: 40 }, count: 1 }, { level: { lv: 25, lu: "pCi/L" }, count: 1 }]), { lv: [31, 40], miss: 1 });

// What the data says, against EPA's own numbers
const older = (id: string, what: string) => { const e = row(id).older!.past!.find((v) => v.contaminant === what)!; return en(what, levelOf(e), e.n); };
assert.equal(older("DE0000552", RA), "5.9 to 6.4 pCi/L, limit 5");      // Artesian, ZIP code 19801: the question this came from
assert.equal(older("DE0000438", RA), "5.7 to 5.9 pCi/L, limit 5");
assert.equal(older("DE0000246", RA), "5.6 pCi/L, limit 5");
assert.match(older("DE0000442", RA)!, /in a unit that can't be right/);  // 4.87 mg/L: never shown
const battleground = violationLines(row("VT0005397").violations_5y, "2026-06-30").filter((l) => l.contaminant === RA);
assert.ok(battleground.length && battleground.every((l) => l.level?.lv));
assert.deepEqual([Math.min(...battleground.flatMap((l) => l.level!.lv!)), Math.max(...battleground.flatMap((l) => l.level!.lv!))], [6, 7]);
// California: nitrate counted another way before 2016 (59 one quarter, 14 the next) never shows as a level.
const ca = JSON.parse(readFileSync("public/data/CA/water-systems.json", "utf8")).rows as WaterSystem[];
assert.ok(ca.flatMap((r) => r.older?.past ?? []).some((v) => v.no === "c"));
for (const r of ca.filter((x) => x.pwsid.startsWith("CA"))) for (const v of r.older?.past ?? []) if (/^Nitrate/.test(v.contaminant) && (v.to ?? "") < "2015-12-31") assert.equal(v.lv, undefined, r.pwsid);
// A violation that isn't of a measured limit says which step of the rule it was, and never reads as a test over a limit.
for (const lang of ["en", "es"] as const) {
  const say = (s: string[]) => levelWords("Lead and copper (rule requirements)", { s }, 1, (k, p) => translate(lang, k, p), lang)!;
  for (const k of STEPS) assert.ok(!/st_|\{|\}/.test(say([k])) && say([k]).length > 20, `${lang} ${k}`);
  assert.match(say(["install"]), lang === "en" ? /^a missed step, not a test result: / : /^un paso que faltó, no el resultado de una prueba: /);
  assert.match(say(["install", "tell"]), lang === "en" ? /^missed steps, not test results: .*; / : /^pasos que faltaron, no resultados de pruebas: .*; /);
}
assert.deepEqual(joinLevels([{ level: { s: ["cloudy"] }, count: 1 }, { level: { s: ["cloudy", "treat"] }, count: 2 }]), { s: ["cloudy", "treat"] });
// Monroe County, New York (14564): a step under the lead rule, which stood without a word above a lead test of 5 ppb.
assert.deepEqual(violationLines(row("NY2701047").violations_5y, null).map((l) => l.level), [{ s: ["install"] }]);
console.log("levels: passed");
