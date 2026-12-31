// Fish nobody should eat: the short line at the top, and what the section "Fish you catch" may say. Run: npx jiti tests/fish.test.ts (after npm run prep)
import { existsSync, readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { pickActions, topActions } from "../src/lib/actions";
import { loadState } from "../src/lib/data";
import { FISH_CARDS, fishLine, fishState, fishLineKey, type FishHere } from "../src/lib/fish";
import { fullDate } from "../src/lib/dates";
import { translate } from "../src/lib/i18n";
import { buildReport, type Report } from "../src/lib/lookup";
import { STATES } from "../src/lib/states";
import type { StateLocal, StateNote, WaterSystem } from "../src/lib/types";

let n = 0;
function t(name: string, fn: () => void) { fn(); n++; console.log("ok", name); }
const f = (what: string, from: string, as_of = "2026-12-29", url = "https://x.gov/a"): FishHere => ({ what: { en: what, es: `${what}-es` }, from: { en: from, es: `de ${from}` }, as_of, url });

t("several waters make one line, the ones with the same fish together", () => {
  const l = fishLine([f("any fish", "A Creek"), f("carp", "C River", "2026-12-01", "https://x.gov/b"), f("any fish", "B Creek")])!;
  assert.equal(l.text.en, "any fish from A Creek or B Creek, or carp from C River");
  assert.equal(l.text.es, "any fish-es de A Creek ni de B Creek, ni carp-es de C River");
  assert.equal(l.as_of, "2026-12-01"); // the oldest day, never one too new for any of them
  assert.equal(fishLine([]), null);
});

const note = (section: StateNote["section"], priority: number): StateNote => ({ section, en: "x", es: "x", action: { en: `${section} ${priority}`, es: "x", priority } });
const rep = (notes: StateNote[], fish = [f("any fish", "A Creek")], water: WaterSystem[] = []) => ({ place: { kind: "zip" }, state: "PA", waterScope: "zip", water: water.map((system) => ({ system })), waterOthers: [], unplaced: [], nowhere: [], notices: {}, limits: {}, pfas: {}, grades: {}, well: null, tri: [], superfund: [], mines: [], notes, fish, newestQuarter: "2026-06-30", missing: [] }) as unknown as Report;
const words = (r: Report) => { const { box, under } = topActions(r); return { box: box.map((a) => a.text?.en ?? a.key), under: under?.key ?? null }; };
const sys = { pwsid: "PA0000001", name: "A", population: 9, violations_5y: [] } as unknown as WaterSystem;

t("it comes right after what is about drinking water, before anything else, however urgent", () => {
  assert.deepEqual(words(rep([note("nearby", 1), note("water", 5)], undefined, [sys])), { box: ["water 5", "act_ccr", "act_fish"], under: null });
  assert.deepEqual(words(rep([note("nearby", 1), note("home", 1), note("water", 5)], undefined, [sys])), { box: ["water 5", "act_fish", "nearby 1"], under: null });
});
t("three about drinking water keep their places, and it stands right under the box", () => {
  assert.deepEqual(words(rep([note("water", -1), note("water", 2), note("well", 3)], undefined, [sys])), { box: ["water -1", "water 2", "well 3"], under: "act_fish" });
});
t("no such advice changes nothing", () => { const r = rep([note("nearby", 1), note("water", 5)], [], [sys]); assert.deepEqual(topActions(r), { box: pickActions(r), under: null }); });

t("old advice says when it was written, and that nothing newer was found", () => {
  assert.equal(fishLineKey("2026-12-30"), "act_fish"); assert.equal(fishLineKey("2003-07"), "act_fish_dated");
  assert.equal(translate("en", "act_fish_dated" as "act_fish", { fish: "x", date: fullDate("2003-07", "en")! }), "If you fish, the state says not to eat x. That advice is from July 2003, and we found nothing newer.");
  assert.match(translate("es", "act_fish_dated" as "act_fish", { fish: "x", date: fullDate("2003-07", "es")! }), /Ese consejo es de julio de 2003, y no encontramos nada más nuevo/);
});
t("a long list of kinds gets short words at the top, and only there", () => {
  const long = { ...f("flathead catfish, gar, bowfin, drum, pickerel or largemouth bass 16 inches or longer", "the Felsenthal refuge"), short: { en: "some kinds of fish", es: "ciertos peces" } };
  assert.ok(fishLine([long])!.text.en.startsWith("flathead catfish"));
  assert.equal(fishLine([long, { ...long, from: { en: "the Saline River between Highway 79 and Stillions Bridge", es: "del río Saline" } }])!.text.en, "some kinds of fish from the Felsenthal refuge or the Saline River between Highway 79 and Stillions Bridge");
});

const list = { url: "https://x.gov/list", read: "2026-12-29" };
const at = (over: object, fish: FishHere[] = []) => { const s = fishState({ fish, notes: [], sites: [], missing: [], zcta: {}, local: { fish_list: list }, ...over }); return `${s.found ? "found" : "none found"}, ${s.how}`; };
t("three cases, and only a list we read, for a place we could match, may say none matched", () => {
  assert.equal(at({}, [f("any fish", "A Creek")]), "found, read");
  assert.equal(at({}), "none found, read");
  assert.equal(at({ local: { fish_list: { url: list.url } } }), "none found, unread");
  assert.equal(at({ local: { fish_list: { url: list.url } } }, [f("any fish", "A Creek")]), "found, unread");
  assert.equal(at({ zcta: null }), "none found, unread"); // a pin on land in no ZIP code area
  assert.equal(at({ zcta: null, local: { fish_list: { ...list, miles: 15 } } }), "none found, read"); // matched by distance, so the pin is enough
  for (const over of [{ local: null }, { missing: ["local"] }, { missing: ["sites"] }]) assert.equal(at(over), "none found, failed");
  assert.equal(at({ local: {} }), "none found, unread");
  // A limit, or advice for some people only, is shown and never counts as do-not-eat advice for everyone.
  const limits = fishState({ fish: [], notes: [{ section: "fish" }], sites: [], missing: [], zcta: {}, local: { fish_list: { url: list.url } } });
  assert.deepEqual([limits.found, limits.some, limits.how], [false, true, "unread"]);
});
t("the words for each case keep to it, in both languages", () => {
  const say = (l: "en" | "es", k: string) => translate(l, k as "fish_none", { state: "Texas", date: "X", mi: 15 });
  for (const l of ["en", "es"] as const) {
    for (const k of ["fish_unread", "sum_fish_unread", "sum_fish_some", "fish_rest_unread"]) assert.ok((l === "en" ? /haven't checked/ : /No hemos revisado/).test(say(l, k)) && !/found no|No encontramos/.test(say(l, k)), k);
    for (const k of ["fish_none", "fish_none_miles"]) assert.ok((l === "en" ? /doesn't mean every fish here is safe/ : /no quiere decir que todo el pescado de aquí sea seguro/).test(say(l, k)) && say(l, k).includes("X"), k);
    assert.ok((l === "en" ? /isn't an all-clear/ : /no garantiza/).test(say(l, "sum_fish_none")));
  }
});

async function real() {
  globalThis.fetch = (async (u: string) => { const p = `public${new URL(String(u), "http://x").pathname}`; return existsSync(p) ? new Response(readFileSync(p)) : new Response("", { status: 404 }); }) as unknown as typeof fetch;
  // Every ZIP code of every state: the line is there once wherever advice covers it, and nothing about drinking water loses its place to it.
  for (const st of STATES) {
    if (!existsSync(`public/data/${st}/zcta.json`)) continue;
    const b = await loadState(st);
    const said = b.local!.notes.filter((x) => x.fish).length + (b.sites ?? []).filter((g) => g.fish_as_of).length;
    let box = 0, under = 0, long = "";
    const waters = new Set<string>(), cases: Record<string, number> = {};
    // Everything about fish is in one place: the section "Fish you catch".
    const list = (b.local as StateLocal).fish_list;
    assert.ok(list?.url, `${st} has no fish_list`);
    for (const x of b.local!.notes) if (x.fish || /Do you fish|eat (no|any) fish/i.test(x.en)) assert.equal(x.section, "fish", `${st}: ${x.en.slice(0, 60)}`);
    for (const g of b.sites ?? []) assert.equal(g.section === "fish", /fish/.test(g.key), `${st}: ${g.key}`);
    for (const c of b.local!.extra_cards) assert.equal(/fish|pescado/i.test(c.id), FISH_CARDS.includes(c.id), `${st}: ${c.id}`);
    for (const z of b.zctas) {
      const r = buildReport(b, { kind: "zip", zip: z.zcta, lat: z.lat, lon: z.lon });
      const top = topActions(r), before = pickActions(r);
      const fish = top.box.filter((a) => a.key === "act_fish").length + (top.under ? 1 : 0);
      assert.equal(fish, r.fish.length ? 1 : 0, z.zcta);
      assert.ok(top.box.length <= 3, z.zcta);
      const isWater = (a: { key: string; water?: true }) => a.water || /^act_(notice|limit|outage|pfas|lead_water|germs|pipe_list|staff|water|well_test|default_well|ccr)/.test(a.key);
      assert.deepEqual(top.box.filter(isWater).map((a) => a.key), before.filter(isWater).map((a) => a.key), z.zcta);
      const s = fishState(r), k = s.found ? "advice" : s.how === "read" ? "read, none here" : s.how;
      cases[k] = (cases[k] ?? 0) + 1;
      assert.equal(s.how, list!.read ? "read" : "unread", z.zcta);
      const said1 = r.notes.filter((x) => x.fish).map((x) => x.en);
      assert.equal(new Set(said1).size, said1.length, `${z.zcta}: a note twice`);
      if (!r.fish.length) continue;
      if (top.under) { under++; if (process.env.SHOW) console.log("under the box:", z.zcta, r.fish[0].from.en); } else { box++; const i = top.box.findIndex((a) => a.key === "act_fish"); assert.ok(top.box.slice(0, i).every(isWater) && !top.box.slice(i).some(isWater), z.zcta); }
      for (const x of r.fish) waters.add(x.from.en);
      const line = fishLine(r.fish)!;
      for (const l of ["en", "es"] as const) {
        const s = translate(l, fishLineKey(line.as_of) as "act_fish", { fish: line.text[l], date: line.as_of });
        assert.ok(!/[{}]|undefined/.test(s), s);
        if (l === "en" && s.length > long.length) long = `${z.zcta}: ${s}`;
      }
      // The full note is in the section, and names what the line names.
      assert.ok(r.notes.some((x) => x.fish) || r.sites.some((g) => g.fish_as_of && g.near.some((x) => x.fish)), z.zcta);
    }
    console.log(`   ${st}: ${Object.entries(cases).map(([k, v]) => `${v} ${k}`).join(", ")}${list!.read ? `, list read ${list!.read}` : ""}`);
    assert.ok(!said || box + under > 0, `${st} has such advice that no ZIP code shows`);
    if (box + under) t(`${st}: ${box + under} ZIP codes, ${box} in the box and ${under} right under it, for ${waters.size} waters. Longest: ${long}`, () => {});
  }
  // Each ZIP code list in the advice is one the state has.
  for (const st of STATES) {
    if (!existsSync(`public/data/${st}/zcta.json`)) continue;
    const have = new Set((JSON.parse(readFileSync(`public/data/${st}/zcta.json`, "utf8")).rows as { zcta: string }[]).map((r) => r.zcta));
    const b = JSON.parse(readFileSync(`public/data/local/${st}.json`, "utf8")) as { notes: StateNote[] };
    for (const x of b.notes) for (const k of x.fish?.none ?? []) assert.ok((k.zips ?? []).every((z) => have.has(z)), `${st}: ${k.zips?.filter((z) => !have.has(z))}`);
  }
  console.log(`${n} fish tests passed`);
}
real().catch((e) => { console.error(e); process.exit(1); });
