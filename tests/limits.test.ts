// Over a federal limit for nitrate, arsenic, uranium, radium or gross alpha: every report that lists such a system says what to drink. Run: npx jiti tests/limits.test.ts (after npm run prep)
// How the systems are picked is tried in pipeline/test_limits.py, and scripts/check-data.mjs compares them with the violations themselves.
import { existsSync, readdirSync, readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { needsLook, topActions } from "../src/lib/actions";
import { loadState } from "../src/lib/data";
import { adviceLines } from "../src/lib/headlines";
import { orList, translate } from "../src/lib/i18n";
import { ADVICE_URL, boxedFor, isAbout, LIMITED, limitGroups, noteCovers } from "../src/lib/limits";
import { buildReport } from "../src/lib/lookup";
import { STATES } from "../src/lib/states";
import { ONE_CARD } from "../src/lib/terms";

let n = 0;
async function t(name: string, fn: () => void | Promise<void>) { await fn(); n++; console.log("ok", name); }

(async () => {
  globalThis.fetch = (async (u: string) => { const p = `public${new URL(String(u), "http://x").pathname}`; return existsSync(p) ? new Response(readFileSync(p)) : new Response("", { status: 404 }); }) as typeof fetch;
  for (const st of STATES) {
    if (!existsSync(`public/data/${st}/zcta.json`)) continue;
    await t(`${st}: every system over a limit has its advice, in every ZIP code that lists it`, async () => {
      const b = await loadState(st);
      const over = new Map([...b.water, ...(b.neighbors?.water ?? [])].filter((s) => s.over?.length).map((s) => [s.pwsid, s]));
      const told = new Set<string>();
      let reports = 0;
      const crowded: string[] = [];
      for (const z of b.zctas) {
        const r = buildReport(b, { kind: "zip", zip: z.zcta, lat: z.lat, lon: z.lon });
        const listed = [...r.water.map((w) => w.system.pwsid), ...r.waterOthers.map((s) => s.pwsid), ...r.unplaced.map((s) => s.pwsid), ...r.nowhere.map((s) => s.pwsid)].filter((id) => over.has(id));
        if (!listed.length) continue;
        reports++;
        const boxes = adviceLines(r);
        for (const id of listed) for (const o of over.get(id)!.over!) {
          const state = boxes.some((f) => f.key.endsWith(`_${id}`) && isAbout(o.what, f.en.one)) || noteCovers(r, id, o.what);
          const ours = boxedFor(r, id).includes(o.what);
          assert.ok(state || ours, `${st} ${z.zcta}: ${id} is over the limit for ${o.what}, and nothing says what to drink`);
          assert.ok(!(state && ours), `${st} ${z.zcta}: ${id} ${o.what} is said twice`);
          told.add(id);
        }
        for (const w of r.water) if (w.system.over?.length) assert.ok(needsLook(w.system, null), `${z.zcta} ${w.system.pwsid} isn't marked`);
        // One entry for each of the five at most, and nitrate first.
        const groups = limitGroups(r).map((g) => g.what);
        assert.deepEqual(groups, LIMITED.filter((x) => groups.includes(x)));
        const acts = topActions(r).box.map((a) => a.key);
        const near = (what: string) => limitGroups(r).some((g) => g.what === what && g.items.some((x) => !x.far));
        if (near("nitrate")) assert.ok(acts.includes("act_limit_baby"), `${z.zcta}: nitrate isn't in the green box`);
        if (LIMITED.slice(1).some(near) && !acts.includes("act_limit_years")) crowded.push(`${z.zcta} (${acts.join(", ")})`);
        // Drinking water before fish.
        const fish = acts.findIndex((k) => /fish/.test(k)), water = acts.findIndex((k) => /^act_limit/.test(k));
        if (fish >= 0 && water >= 0) assert.ok(water < fish, `${z.zcta}: fish comes before drinking water`);
      }
      if (crowded.length) console.log(`   the green box has no room for the slow ones in ${crowded.length}: ${crowded.join("; ")}`);
      const lost = [...over.keys()].filter((id) => !told.has(id));
      console.log(`   ${over.size} systems, ${reports} ZIP codes${lost.length ? `; in no ZIP code's report: ${lost.join(", ")}` : ""}`);
    });
  }
  await t("a state's own advice is said once, and its newer tests win over EPA's older ones", async () => {
    const r = async (st: string, id: string) => {
      const b = await loadState(st);
      for (const z of b.zctas) {
        const x = buildReport(b, { kind: "zip", zip: z.zcta, lat: z.lat, lon: z.lon });
        if ([...x.water.map((w) => w.system), ...x.waterOthers, ...x.unplaced, ...x.nowhere].some((s) => s.pwsid === id)) return boxedFor(x, id).join();
      }
      return "not listed";
    };
    for (const [st, id, want] of [["IA", "IA7930008", "radium"], ["IA", "IA5200802", "radium"], ["IA", "IA5282311", "arsenic"], ["IA", "IA5502319", "alpha"], ["IA", "IA2525010", ""], ["IA", "IA1222044", ""], ["IA", "IA8156028", ""], ["ND", "ND4800152", ""], ["ND", "ND4101452", ""], ["ND", "083890026", ""], ["MN", "MN1190014", ""], ["MN", "MN1190019", "alpha"], ["MN", "MN1190012", ""], ["MN", "MN1730039", ""], ["MN", "MN1660002", ""], ["MN", "MN1820025", ""], ["DE", "DE0000260", "nitrate"], ["DE", "DE0000592", ""], ["DE", "DE0000552", ""], ["DE", "DE0000602", ""], ["DE", "DE0000841", ""], ["NH", "NH0974010", "arsenic"], ["NH", "NH0353010", "radium"], ["NH", "NH0023010", "alpha"], ["NH", "NH0751010", ""], ["NH", "NH1932240", ""], ["NH", "NH1191010", ""], ["UT", "UTAH18051", "arsenic"], ["UT", "UTAH11070", "alpha"], ["UT", "UTAH26043", ""], ["UT", "UTAH18026", ""], ["WA", "WA5308520", "nitrate"], ["WA", "WA5333489", "uranium"], ["WA", "WA5322030", "arsenic"], ["WA", "WA5318750", ""], ["WA", "WA5377050", ""], ["KS", "KS2011711", "nitrate"], ["KS", "KS2015103", "nitrate"], ["KS", "KS2016506", ""], ["KS", "KS2006114", ""], ["MD", "MD0200006", ""], ["MD", "MD0070202", ""], ["VT", "VT0005589", ""], ["VT", "VT0005532", ""], ["VT", "VT0005331", ""], ["FL", "FL6084074", "radium"], ["FL", "FL5360204", ""], ["FL", "FL1320440", ""], ["FL", "FL2544260", ""], ["FL", "FL4130977", ""], ["ME", "ME0091510", "alpha"], ["ME", "ME0095570", "arsenic"], ["ME", "ME0008716", "uranium"], ["GA", "GA1610001", "alpha"], ["GA", "GA2210001", ""], ["GA", "GA2790015", ""], ["GA", "GA2090003", ""], ["GA", "GA2710005", ""], ["GA", "GA1970000", ""], ["GA", "GA1250001", "radium"], ["GA", "GA2750073", "arsenic"], ["MO", "MO4061660", "radium"], ["MO", "MO4010270", ""], ["CO", "CO0145150", ""], ["CO", "CO0130100", "alpha"], ["CO", "CO0145690", ""], ["NC", "NC4092073", ""], ["IL", "IL0370150", ""], ["IL", "IL0850450", "radium"], ["WY", "WY5600187", ""], ["WI", "WI1140151", "radium,alpha"], ["WI", "WI2680214", "alpha"], ["SC", "SC3220001", "radium"]]) {
      if (existsSync(`public/data/${st}/zcta.json`)) assert.equal(await r(st, id), want, `${st} ${id}`);
    }
  });
  await t("the states with one card for uranium, radium and gross alpha are the ones the links know", () => {
    const one = readdirSync("content").filter((d) => /^cards-[A-Z]{2}$/.test(d) && existsSync(`content/${d}/uranium.json`) && /radium/i.test(JSON.parse(readFileSync(`content/${d}/uranium.json`, "utf8")).name)).map((d) => d.slice(6));
    assert.deepEqual(one.sort(), [...ONE_CARD].sort());
  });
  await t("each says boiling doesn't help, whose advice it is and that it isn't an order, in both languages", () => {
    for (const lang of ["en", "es"] as const) {
      for (const x of LIMITED) {
        assert.match(translate(lang, `limit_do_${x}` as never), lang === "en" ? /Boiling/ : /Hervir/);
        assert.match(translate(lang, `limit_from_${x}` as never, { date: "D" }), /EPA|ATSDR/);
        assert.match(ADVICE_URL[x], /^https:\/\/[a-z.]+\.(epa|cdc)\.gov\//);
      }
      assert.match(translate(lang, "limit_do_nitrate" as never), lang === "en" ? /baby under 6 months/ : /menos de 6 meses/);
      for (const k of ["limit_who", "limit_who_one"]) assert.match(translate(lang, k as never), lang === "en" ? /not an order from the state/ : /no una orden del estado/);
    }
  });
  await t("a list of names with or", () => {
    assert.equal(orList("en", ["Eola", "Smyer", "Wilson"]), "Eola, Smyer or Wilson");
    assert.equal(orList("es", ["Eola", "Odem"]), "Eola u Odem");
    assert.equal(orList("es", ["Odem"]), "Odem");
  });
  console.log(`${n} passed`);
})().catch((e) => { console.error(e); process.exit(1); });
