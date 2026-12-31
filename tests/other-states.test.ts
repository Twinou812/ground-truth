// A card copied from one state to another must not keep the first state's facts. Run: npx jiti tests/other-states.test.ts
// Georgia's cards once had South Carolina's 211 line and well counts, and Missouri's germs card named two Tennessee water systems.
// 1. A sentence about "here", a count, a place, a price or a state law that is word for word the same in two states must be on the list of ones a person read (tests/shared-sentences.json).
// 2. The same goes for a phone number or a state's web page.
// 3. The counts that are said the same way in every state are counted again from that state's own data.
// To add to the list: read the sentence, check it against BOTH states' own records, then run with --list and copy in only the lines you checked.
import { readdirSync, readFileSync, existsSync } from "node:fs";
import assert from "node:assert/strict";

type Said = { st: string; lang: string; file: string; text: string };
type Row = { violations_5y: { contaminant: string }[]; lead_copper?: { lead_90th_ppb: number | null } };
const json = (p: string) => JSON.parse(readFileSync(p, "utf8"));
const STATES = readdirSync("content").filter((d) => /^cards-[A-Z]{2}$/.test(d)).map((d) => d.slice(6)).sort();

function* walk(x: unknown, key = ""): Generator<[string, string]> {
  if (typeof x === "string") yield [key, x];
  else if (Array.isArray(x)) for (const v of x) yield* walk(v, key);
  else if (x && typeof x === "object") for (const [k, v] of Object.entries(x)) if (k !== "reviewer_notes") yield* walk(v, key ? `${key}.${k}` : k);
}
function read(st: string): Said[] {
  const out: Said[] = [];
  for (const [dir, lang] of [[`content/cards-${st}`, "en"], [`content/cards-${st}/es`, "es"]])
    for (const f of readdirSync(dir).filter((n) => n.endsWith(".json")))
      for (const [, text] of walk(json(`${dir}/${f}`))) out.push({ st, lang, file: f.slice(0, -5), text });
  for (const f of ["words", "state"]) {
    const p = `content/states/${st}/${f}.json`;
    if (existsSync(p)) for (const [k, text] of walk(json(p))) out.push({ st, lang: /(^|\.)es(\.|$)/.test(k) ? "es" : "en", file: f, text });
  }
  return out;
}

const ABOUT_A_PLACE = [
  /Ground Truth (counted|added|worked|lo|la|sum)/i, /\bhere (has|have|had|were|was|are|is)\b|\bwells here\b/, /\bde aquí\b/,
  /\b[Ss]tate law\b|\bseller's form\b|\b[Ss]tate's (test|lab|form|list|page|handbook)\b/, /\bley (estatal|del estado)\b|\bformulario del vendedor\b/,
  /\bhighest share\b|\bparte más alta\b/, /\$\d|\bfree for some\b|\bgratis para algunos\b|\bfree (kits|test)\b|\b(pruebas|prueba) gratis\b/,
  /\bin (19|20)\d\d\b|\ben (19|20)\d\d\b/, /\b\d[\d,]* (of|de) \d[\d,]*\b/,
];
export const sentences = (t: string) => t.split(/(?<=[.!?]) (?=[A-Z¿¡"'])/);
/** What a text says that belongs to one place: whole sentences, phone numbers, and the state sites it links to. */
export function marks(text: string): string[] {
  if (/^https?:/.test(text)) {
    const host = new URL(text).hostname.replace(/^www\./, "");
    return /\.gov$|\.us$|\.edu$/.test(host) ? [`site ${host}`] : [];
  }
  const phones = [...text.matchAll(/(?:1-)?(\d{3}-\d{3}-\d{4})/g)].map((m) => `phone ${m[1]}`);
  return [...phones, ...sentences(text).filter((s) => ABOUT_A_PLACE.some((r) => r.test(s)))];
}
/** Marks said in two states or more, with the states. */
export function shared(said: Said[]): Map<string, Set<string>> {
  const by = new Map<string, Set<string>>();
  for (const s of said) for (const m of marks(s.text)) (by.get(m) ?? by.set(m, new Set()).get(m)!).add(s.st);
  return new Map([...by].filter(([, v]) => v.size > 1));
}
export function unread(said: Said[], list: Record<string, string>): string[] {
  return [...shared(said)].flatMap(([m, sts]) => {
    const ok = (list[m] ?? "").split(" ");
    const extra = ok[0] === "all" ? [] : [...sts].filter((s) => !ok.includes(s));
    return extra.length ? [`${[...sts].sort().join("/")}: ${m}`] : [];
  });
}

const said = STATES.flatMap(read);
if (process.argv.includes("--list")) {
  const out: Record<string, string> = {};
  for (const [m, s] of [...shared(said)].sort(([a], [b]) => (a < b ? -1 : 1))) out[m] = s.size > 8 ? "all" : [...s].sort().join(" ");
  console.log(JSON.stringify(out, null, 1));
  process.exit(0);
}

let n = 0;
function t(name: string, fn: () => void) { fn(); n++; console.log("ok", name); }
const LIST = json("tests/shared-sentences.json") as Record<string, string>;
const HOW = "is said word for word in two states. Check it against each state's own records, then add it to tests/shared-sentences.json";

t("every sentence, price, phone and state site that two states share was read by a person", () => {
  const bad = unread(said, LIST);
  assert.equal(bad.length, 0, `${bad.length} ${HOW}:\n${bad.join("\n")}`);
});
t("it would have caught Missouri's Tennessee towns, Georgia's 211 number, and the lines found with them", () => {
  const as = (st: string, text: string): Said => ({ st, lang: "en", file: "x", text });
  for (const old of [
    "In the last five years, two community systems had an E. coli violation: Murfreesboro, in 2023, and South Blount, in 2025 (Ground Truth counted them in EPA's file on December 30, 2026).",
    "Call 1-866-892-9211 to ask.",
    "In the older well tests we have, 16 of 705 wells here were over 10 mg/L, the limit for public water.",
    "The highest share was around Orangeburg.",
    "In the newest tests in EPA's file, 3 of 559 community water systems here were over the action level of 15 ppb.",
    "The seller's form in state law asks about flooding and drainage, but some sales don't need it, and it only covers what the seller knows.",
    "$20, or free for some",
    "Renting, or no free kits left?",
  ]) assert.ok(unread([as("TN", old), as("GA", old)], {}).length > 0, old);
  // a line read for two states is read again when a third state gets it
  assert.equal(unread([as("NC", "Free kits: $5."), as("SC", "Free kits: $5."), as("GA", "Free kits: $5.")], { "Free kits: $5.": "NC SC" }).length, 1);
});

const WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"];
const num = (s: string) => (WORDS.includes(s.toLowerCase()) ? WORDS.indexOf(s.toLowerCase()) : Number(s.replaceAll(",", "")));
const rows = (st: string) => json(`public/data/${st}/water-systems.json`).rows as Row[];
const card = (st: string, c: string, es = false) => { const p = `content/cards-${st}/${es ? "es/" : ""}${c}.json`; return existsSync(p) ? [...walk(json(p))].map(([, v]) => v) : []; };
// Looked at by hand: this count takes in squares with one or two tested wells, which the public file leaves out (922 wells there, 773 here)
const BY_HAND = ["MD arsenic: 44 of 922"];
const LEVEL: Record<string, string> = { arsenic: "arsenic_10", nitrate: "nitrate_10", uranium: "uranium_30", "sulfate-and-sulfur-smell": "sulfate_250", fluoride: "fluoride_2" };

t("the counts on the cards are that state's own, in English and Spanish", () => {
  let seen = 0;
  const wrong: string[] = [];
  for (const st of STATES) {
    if (!existsSync(`public/data/${st}/water-systems.json`)) continue;
    const both = (c: string, m: RegExpExecArray) => { if (!card(st, c, true).some((x) => x.includes(`${m[1]} de ${m[2]}`))) wrong.push(`${st} ${c}: the Spanish card doesn't say ${m[1]} de ${m[2]}`); };
    for (const s of card(st, "lead").flatMap(sentences)) {
      const m = /newest tests in EPA's file, ([\d,]+) of ([\d,]+) /.exec(s);
      if (!m) continue;
      seen++; both("lead", m);
      const lead = rows(st).map((r) => r.lead_copper?.lead_90th_ppb).filter((x) => x != null);
      if (num(m[1]) !== lead.filter((x) => x > 15).length || num(m[2]) !== lead.length) wrong.push(`${st} lead: the data has ${lead.filter((x) => x > 15).length} of ${lead.length}. ${s}`);
    }
    for (const [c, name] of [["coliform-and-e-coli", "E. coli"], ["nitrate", "Nitrate"]])
      for (const s of card(st, c).flatMap(sentences)) {
        const m = /([\w,]+) (?:[A-Z][a-z]+ ){0,2}(?:community |public )?(?:water )?systems? (?:here )?(?:has |have )?had an? (?:E\. coli|nitrate) violation/.exec(s);
        if (!m || !/five years|December 2021/.test(s)) continue;
        seen++;
        const have = rows(st).filter((r) => r.violations_5y.some((v) => v.contaminant.startsWith(name))).length;
        if (num(m[1]) !== have) wrong.push(`${st} ${c}: the data has ${have}. ${s}`);
      }
    for (const [c, key] of Object.entries(LEVEL))
      for (const s of card(st, c).flatMap(sentences)) {
        const m = /^(?:In the public records we use|In the older well tests we have|In federal and state well tests).*?([\d,]+) of ([\d,]+) (?:[A-Z][a-z]+ ){0,2}wells/.exec(s);
        if (!m) continue;
        seen++; both(c, m);
        if (BY_HAND.includes(`${st} ${c}: ${m[1]} of ${m[2]}`)) continue;
        const k = /more than 4 mg|over 4 mg\/L \(/.test(s) ? "fluoride_4" : key, what = key.split("_")[0];
        const sq = (json(`public/data/${st}/wells-grid.json`).rows as Record<string, { wells: number; share_over: Record<string, number> }>[]).map((r) => r[what]).filter(Boolean);
        const all = sq.reduce((a, x) => a + x.wells, 0), over = sq.reduce((a, x) => a + x.wells * (x.share_over[k] ?? 0), 0);
        // the file keeps shares rounded, and some cards round to tens
        if (Math.abs(num(m[2]) - all) > all * 0.02 || Math.abs(num(m[1]) - over) > Math.max(3, all * 0.01)) wrong.push(`${st} ${c}: the data has about ${Math.round(over)} of ${all}. ${s}`);
      }
  }
  assert.equal(wrong.length, 0, wrong.join("\n"));
  assert.ok(seen > 60, `only ${seen} counts were found, so the wording changed and this no longer looks at them`);
  console.log(`   ${seen} counts`);
});
console.log(`${n} passed`);
