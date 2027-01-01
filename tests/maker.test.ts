// Claude writes the cards, and Anthropic makes Claude. So every state's data center card says which sites there are tied to Anthropic, with a source and a date,
// or that we looked and found none. Every other company's sites follow the same rules. Run: npx jiti tests/maker.test.ts (after npm run prep)
import { readdirSync, readFileSync, existsSync } from "node:fs";
import assert from "node:assert/strict";
import { translate } from "../src/lib/i18n";
import { buildReport, milesBetween } from "../src/lib/lookup";
import type { DataCenter, StateBundle, StateLocal, Zcta } from "../src/lib/types";

const json = (p: string) => JSON.parse(readFileSync(p, "utf8"));
const all = json("content/anthropic-data-centers.json");
const { offered } = json("src/lib/states.gen.json") as { offered: string[] };
let n = 0;
function t(name: string, fn: () => void) { fn(); n++; console.log("ok", name); }

t("every state's data center card says who wrote it, in both languages", () => {
  const files = readdirSync("public/data/cards").filter((f) => /^all\.[A-Z]{2}\.(en|es)\.json$/.test(f));
  assert.ok(files.length >= 90, `${files.length} files`);
  for (const f of files) {
    const st = f.slice(4, 6), lang = f.slice(7, 9);
    const c = json(`public/data/cards/${f}`).cards.find((x: { id: string }) => x.id === "data-centers");
    assert.equal(c.maker?.state, st, f);
    assert.match(c.maker.checked, /^\d{4}-\d\d-\d\d$/, f);
    assert.deepEqual(c.maker.sites.map((s: { text: string }) => s.text), (all.states[st] ?? []).map((s: { text: Record<string, string> }) => s.text[lang]), f);
  }
});
type Two = { en: string; es: string };
type Site = { kind: string; status?: string; place: Two; text: Two; by?: Two; now?: Two; mapped?: boolean | null; near?: { counties: string[]; towns: [string, string, number, number][] }; sources: { who: Two; date: string; url: string }[] };
const rest = json("content/data-centers.json");
const flat = (x: { states: Record<string, Site[]> }) => Object.entries(x.states).flatMap(([st, l]) => l.map((s) => ({ st, s, who: `${st} ${s.place.en}` })));
/** Those tied to Anthropic, and every other company's. The rules are the same for both. */
const tied = flat(all), others = flat(rest), sites = [...tied, ...others];
const years = (x: string) => [...new Set([...x.matchAll(/20\d\d/g)].map((m) => m[0]))].sort();

// The rules are in content/DATA-CENTER-RULES.md.
t("rules 1 and 8: each site names who published it, the day, and a link", () => {
  for (const { s, who } of sites) {
    assert.ok(s.sources.length > 0, `${who}: no source`);
    for (const x of s.sources) {
      assert.ok(x.who?.en?.trim() && x.who?.es?.trim(), `${who}: a source with no publisher`);
      assert.match(x.date ?? "", /^20\d\d-\d\d-\d\d$/, `${who}: a source with no date`);
      assert.ok(x.date <= (others.some((o) => o.s === s) ? rest : all).checked, `${who}: a source newer than the day we looked`);
      assert.match(x.url ?? "", /^https:\/\/[^/]+\/./, `${who}: a source with no link`);
    }
    assert.ok(s.place.en && s.place.es, who);
  }
  for (const { s, who } of tied) {
    assert.ok(s.text.en && s.text.es, who);
    assert.ok(years(s.text.en).length > 0, who);
    assert.deepEqual(years(s.text.en), years(s.text.es), who);
  }
  for (const { s, who } of others) {
    assert.ok(["confirmed", "reported"].includes(s.kind), who);
    assert.match(s.by!.en, s.kind === "reported" ? /(reported|lists) it on/ : /(said so on|says so)/, who);
    assert.ok(years(s.by!.en).length > 0, `${who}: who says so has no date`);
    assert.ok(s.near, `${who}: nothing to match it by`);
  }
});
t("rules 2 and 3: each site is confirmed or not, and says if it is running", () => {
  for (const { s, who } of sites) {
    assert.ok(["confirmed", "reported", "guess", "talks"].includes(s.kind), who);
    if (!s.near) { assert.match(s.place.en, /No town named/, `${who}: a place, but nothing to match it by`); continue; }
    assert.ok(["running", "building", "planned", "paused", "unknown"].includes(s.status ?? ""), who);
    assert.ok(s.by?.en && s.by.es && s.now?.en && s.now.es, who);
    assert.deepEqual(years(s.by.en), years(s.by.es), who);
    assert.deepEqual(years(s.now.en), years(s.now.es), who);
    assert.ok(s.mapped === null || typeof s.mapped === "boolean", who);
    assert.ok(s.near.counties.length + s.near.towns.length > 0, who);
  }
  for (const [l, no] of [["en", /not confirmed/i], ["es", /sin confirmar/i]] as const) {
    for (const k of ["dcn_not", "maker_reported", "maker_guess", "maker_talks"] as const) assert.match(translate(l, k, { state: "X" }, "TX"), no, `${l} ${k}`);
    assert.doesNotMatch(translate(l, "dcn_confirmed", {}, "TX"), no);
  }
});
t("rule 4: every ZIP code area near a site we name has it in the open part, and none far away does", () => {
  const key = (x: string | null) => (x ?? "").toLowerCase().replace(/ county$/, "").trim();
  const met = new Map<string, number>();
  for (const st of offered) {
    const local = json(`public/data/local/${st}.json`) as StateLocal;
    const zctas = json(`public/data/${st}/zcta.json`).rows as Zcta[];
    const dataCenters = json(`public/data/${st}/facilities.json`).data_centers as DataCenter[];
    const bundle = { state: st, local, zctas, dataCenters, water: [], zctaWater: [], wells: [], tri: [], superfund: [], hazards: [], limits: [], pfas: [], flood: [], grades: [], studies: [], missing: [], meta: {} } as unknown as StateBundle;
    for (const z of zctas) {
      const near = (list: typeof sites) => list.filter(({ s }) => s.near && (s.near.counties.some((c) => c.slice(0, 2) === st && key(c.slice(3)) === key(z.county_name)) || s.near.towns.some((x) => milesBetween(z.lat, z.lon, x[2], x[3]) <= 10)));
      const want = near(tied), more = near(others);
      if (!want.length && !more.length && !local.named_dc && !local.other_dc) continue;
      const got = buildReport(bundle, { kind: "zip", zip: z.zcta, lat: z.lat, lon: z.lon });
      assert.deepEqual(got.otherDataCenters.map((g) => g.place.en).sort(), more.map(({ s }) => s.place.en).sort(), `${st} ${z.zcta}`);
      assert.deepEqual(got.namedDataCenters.map((g) => g.place.en).sort(), want.map(({ s }) => s.place.en).sort(), `${st} ${z.zcta}`);
      for (const w of [...want, ...more]) met.set(w.who, (met.get(w.who) ?? 0) + 1);
    }
  }
  for (const { st, s, who } of sites) if (s.near && offered.includes(st)) assert.ok(met.get(who), `${who}: no ZIP code area matches it`);
  console.log([...met].map(([w, k]) => `   ${w}: ${k} ZIP code areas`).join("\n"));
});
t("the map still doesn't show the sites we say it doesn't", () => {
  for (const { s, who } of sites) for (const [st, town, lat, lon] of s.mapped === false ? s.near!.towns : [])
    for (const c of json(`public/data/${st}/facilities.json`).data_centers as DataCenter[])
      assert.ok(milesBetween(lat, lon, c.lat, c.lon) > 5, `${who}: the map has ${c.name ?? "a data center"} near ${town}. Look, and set mapped to true if that is it`);
});
t("rule 4: the two places that showed the hole", () => {
  for (const [st, zip, name] of [["TX", "75110", /Corsicana/], ["LA", "70775", /River Bend/]] as const) {
    const zctas = json(`public/data/${st}/zcta.json`).rows as Zcta[], z = zctas.find((x) => x.zcta === zip)!;
    const r = buildReport({ state: st, local: json(`public/data/local/${st}.json`), zctas, dataCenters: [], water: [], zctaWater: [], wells: [], tri: [], superfund: [], hazards: [], missing: [], meta: {} } as unknown as StateBundle, { kind: "zip", zip, lat: z.lat, lon: z.lon });
    assert.equal(r.namedDataCenters.length, 1, zip);
    assert.match(r.namedDataCenters[0].place.en, name);
  }
});
t("every other company's sites are on their state's card, in both languages, with their sources", () => {
  for (const st of offered) for (const l of ["en", "es"] as const) {
    const c = json(`public/data/cards/all.${st}.${l}.json`).cards.find((x: { id: string }) => x.id === "data-centers");
    const want = (rest.states[st] ?? []) as Site[];
    assert.deepEqual((c.sites?.sites ?? []).map((s: { place: string; text: string; sources: { who: string; url: string }[] }) => [s.place, s.text, s.sources.map((x) => [x.who, x.url])]),
      want.map((s) => [s.place[l], `${s.by![l]}. ${s.now![l]}`, s.sources.map((x) => [x.who[l], x.url])]), `${st} ${l}`);
    // A sentence that says a list follows needs the list.
    assert.equal(/listed next|lista que sigue|one listed next/.test(c.where_it_comes_from), want.length > 0, `${st} ${l}`);
  }
});
t("what was wrong or is over doesn't come back", () => {
  for (const [st, no] of [["KY", /Oldham/], ["MT", /planned in Butte|se planea en Butte/], ["AL", /Huntsville and Montgomery|Huntsville y Montgomery/]] as const) for (const l of ["en", "es"])
    assert.doesNotMatch(json(`public/data/cards/all.${st}.${l}.json`).cards.find((x: { id: string }) => x.id === "data-centers").where_it_comes_from, no, st);
});
t("rule 5: 'none found' has the map's date and says it isn't proof, in every state", () => {
  assert.match(translate("en", "nearby_dc_none", { mi: 10, date: "DAY" }, "TX"), /DAY.*isn't proof/);
  assert.match(translate("es", "nearby_dc_none", { mi: 10, date: "DAY" }, "TX"), /DAY.*no prueba/);
  for (const l of ["en", "es"] as const) assert.match(translate(l, "nearby_dc_none_but", { mi: 10, date: "DAY" }, "TX"), /DAY/);
  for (const st of offered) {
    const src = (json(`public/data/${st}/facilities.json`).meta.sources as { pulled?: string }[]).find((x) => /openstreetmap/i.test(JSON.stringify(x)));
    assert.match(src?.pulled ?? "", /^20\d\d-\d\d-\d\d$/, `${st}: no date for its map`);
  }
});
t("no card still says we didn't look, or tells the same thing a second way", () => {
  for (const d of readdirSync("content").filter((x) => x.startsWith("cards-")))
    for (const l of ["", "es/"]) {
      const p = `content/${d}/${l}data-centers.json`;
      if (existsSync(p)) assert.doesNotMatch(json(p).honest_limits, /Anthropic|Claude|We didn't (check|look)|No (revisamos|investigamos)/, p);
    }
});
t("the words around it are there in both languages", () => {
  for (const l of ["en", "es"] as const)
    for (const k of ["maker_top", "maker_h", "maker_us", "maker_intro", "maker_filing", "maker_confirmed", "maker_reported", "maker_guess", "maker_talks", "maker_none", "maker_more", "sum_dc_named", "nearby_dc_none_but", "dcn_h", "dcn_unmapped", "dcn_county", "dcn_town", "dcn_far", "dcn_checked", "odc_h", "odc_h_more", "src_read", "sites_h", "sites_intro", "sites_confirmed", "sites_reported"] as const)
      assert.notEqual(translate(l, k, { state: "X", date: "X" }, "TX"), k);
});
console.log(n, "passed");
