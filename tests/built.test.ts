// The day at the bottom of a report, and when it says that something is newer.
import assert from "node:assert";
import { readdirSync, readFileSync, existsSync } from "node:fs";
import { dataDays, mostDay } from "../src/lib/built";
import type { LocalFact, Meta, StateLocal } from "../src/lib/types";

assert.equal(mostDay(["2026-12-26", "2026-12-26", "2026-12-27", null, "soon"]), "2026-12-26");
assert.equal(mostDay(["2026-12-27", "2026-12-26"]), "2026-12-26"); // a tie: the older one
assert.equal(mostDay([null]), null);

const two: Record<string, Meta> = { a: { built: "2026-12-26" }, b: { date_built: "2026-12-26" } };
const fact = (key: string) => ({ key }) as LocalFact;
const local = (x: unknown) => x as StateLocal;
assert.equal(dataDays({}), null);
assert.deepEqual(dataDays(two), { most: "2026-12-26", newer: null });
assert.deepEqual(dataDays({ ...two, c: { built: "2026-12-25" } }), { most: "2026-12-26", newer: null }); // older isn't newer
assert.equal(dataDays({ ...two, facts: { built: "2026-12-27" } }, undefined, [fact("tsunami")])!.newer, "some");
assert.equal(dataDays({ ...two, facts: { built: "2026-12-26", sources: [{ name: "x", pulled: "2027-01-01" }] } }, undefined, [fact("boil_OR1")])!.newer, "notices");
assert.equal(dataDays({ ...two, facts: { built: "2026-12-26" } }, undefined, [fact("boil_OR1")])!.newer, null); // a notice as old as the rest
assert.equal(dataDays(two, local({ notes: [{ fish: { as_of: "2026-12-29" } }] }))!.newer, "some");
assert.equal(dataDays(two, local({ other_dc: { checked: "2026-12-31" } }))!.newer, "some");
assert.equal(dataDays(two, local({ notes: [{ en: "due by June 1, 2027" }] }))!.newer, null); // a day in the text doesn't count

// The real files: what each state's report will say.
const out: string[] = [];
for (const st of readdirSync("public/data").filter((x) => /^[A-Z]{2}$/.test(x))) {
  const meta: Record<string, Meta> = {};
  let facts: LocalFact[] = [];
  for (const f of ["zcta", "water-systems", "zcta-water", "wells-grid", "facilities", "zcta-hazards", "water-limits", "pfas", "flood-claims", "water-grades", "fires", "oil-gas", "lands", "local-sites", "local-facts"]) {
    const p = `public/data/${st}/${f}.json`;
    if (!existsSync(p)) continue;
    const j = JSON.parse(readFileSync(p, "utf8"));
    meta[f === "local-facts" ? "facts" : f] = j.meta ?? {};
    if (f === "local-facts") facts = j.facts;
  }
  const d = dataDays(meta, JSON.parse(readFileSync(`public/data/local/${st}.json`, "utf8")), facts);
  assert.ok(d, `${st} has no day`);
  out.push(`${st} ${d.most} ${d.newer ?? "-"}`);
}
console.log(out.join("\n"));
console.log("PASS built.test.ts");
