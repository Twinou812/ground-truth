// Test results newer than EPA's file (content/states/XX/tests.json), and the words for them. Run: npx jiti tests/newer.test.ts (after npm run prep)
import { existsSync, readdirSync, readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { translate } from "../src/lib/i18n";
import { epaIsOlder, epaOlder, ownParts, rowsFor, testLimits, testLine, type TestPart } from "../src/lib/tests";
import type { NewerTests, StateNote, WaterSystem } from "../src/lib/types";

let n = 0;
function t(name: string, fn: () => void) { fn(); n++; console.log("ok", name); }
const say = (lang: "en" | "es") => (key: string, p?: Record<string, string | number>) => translate(lang, key as never, p as never);
const read = (f: string) => JSON.parse(readFileSync(f, "utf8"));
const all: [string, string, NewerTests][] = readdirSync("content/states").filter((d) => existsSync(`content/states/${d}/tests.json`))
  .flatMap((d) => Object.entries(read(`content/states/${d}/tests.json`).systems as Record<string, NewerTests>).map(([id, x]) => [d, id, x] as [string, string, NewerTests]));
const system = new Map<string, WaterSystem>(), pfas = new Map<string, { last_sample?: string }>();
for (const d of new Set(all.map((x) => x[0]))) {
  for (const r of read(`public/data/${d}/water-systems.json`).rows) system.set(r.pwsid, r);
  for (const r of read(`public/data/${d}/pfas.json`).rows) pfas.set(r.pwsid, r);
}
const PARTS: TestPart[] = ["lead", "pfas", "rad", "arsenic", "nitrate", "dbp", "barium", "lindane"];
const end = (r: NewerTests["rows"][number]) => (Array.isArray(r.when) ? r.when[1] : r.when);

t("every system is in the app, and has the part its results go in", () => {
  for (const [, id, x] of all) {
    const s = system.get(id);
    assert.ok(s, id);
    if (rowsFor(x, "lead").length) assert.equal(typeof s.lead_copper?.lead_90th_ppb, "number", `${id} lead`);
    if (rowsFor(x, "pfas").length) assert.ok(pfas.has(id), `${id} PFAS`);
    for (const p of ownParts(x)) assert.ok(rowsFor(x, p).some((r) => epaOlder(s, r.what, say("en"), "en")), `${id} ${p}: nothing of EPA's to be newer than`);
    for (const p of ownParts(x)) assert.equal(epaIsOlder(s, rowsFor(x, p)), id !== "MN1190014", `${id} ${p}: EPA's word covers the same months`);
  }
});
t("each part is newer than EPA's file, and newest first", () => {
  for (const [, id, x] of all) for (const p of PARTS) {
    const rows = rowsFor(x, p);
    if (!rows.length) continue;
    const single = rows.filter((r) => r.avg !== "gt");
    for (let i = 1; i < single.length; i++) assert.ok(end(single[i]).slice(0, 7) <= end(single[i - 1]) || end(single[i]).slice(0, 4) === end(single[i - 1]), `${id} ${p}: order`);
    const newest = rows.map((r) => (end(r) + "-99-99").slice(0, 10)).sort().at(-1)!;
    const epa = p === "pfas" ? pfas.get(id)!.last_sample! : p === "lead" ? system.get(id)!.lead_copper!.period_end! : null;
    if (epa) assert.ok(newest > epa || (id === "GA0870061" && p === "lead"), `${id} ${p}: ${newest} isn't after ${epa}`);
  }
});
t("every number is one that our notes on the system give, in both languages", () => {
  const notes = new Map<string, StateNote[]>();
  for (const d of new Set(all.map((x) => x[0]))) notes.set(d, read(`content/states/${d}/state.json`).notes);
  for (const [d, id, x] of all) for (const lang of ["en", "es"] as const) {
    const text = notes.get(d)!.filter((y) => JSON.stringify([y.systems, y.about, y.action?.systems]).includes(id)).map((y) => y[lang]).join(" ").replace(/,(?=\d{3})/g, "");
    for (const r of x.rows) for (const v of [r.v ?? []].flat()) if (v) assert.match(text, new RegExp(`(?<![\\d.])${String(v).replace(".", "\\.")}0?(?!\\d|\\.\\d)`), `${id} ${r.what} ${v} ${lang}`);
  }
});
t("the words have no gaps, in both languages", () => {
  for (const [, id, x] of all) for (const lang of ["en", "es"] as const) for (const p of PARTS) {
    const rows = rowsFor(x, p);
    if (!rows.length) continue;
    const s = system.get(id)!;
    const out = [...rows.map((r) => { const y = testLine(r, say(lang), lang); return `${y.when}: ${y.said}`; }), ...(p === "lead" || p === "pfas" ? [] : [testLimits(rows, id, say(lang), lang), ...[...new Set(rows.map((r) => r.what))].map((w) => epaOlder(s, w, say(lang), lang) ?? "")])];
    for (const y of out) assert.doesNotMatch(y, /nt_|\{|undefined|null|NaN/, `${id}: ${y}`);
    if (process.argv.includes("--print")) console.log(id, p, lang, "\n   " + out.join("\n   "));
  }
});
t("the two that Jonathan asked about", () => {
  const acorn = all.find((x) => x[1] === "IL1590220")![2], green = all.find((x) => x[1] === "VT0005532")![2];
  assert.deepEqual(rowsFor(acorn, "lead").map((r) => testLine(r, say("en"), "en").when), ["January to June 2020", "July to December 2019"]);
  const u = rowsFor(green, "rad").filter((r) => r.what === "uranium").map((r) => testLine(r, say("en"), "en"));
  assert.deepEqual(u[0], { when: "October 27, 2026", said: "uranium, 17 parts per billion" });
});
console.log(`${n} passed, ${all.length} systems`);
