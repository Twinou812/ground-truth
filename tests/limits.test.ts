// Over a federal limit for nitrate, arsenic, uranium, radium or gross alpha: every report that lists such a system says what to drink. Run: npx jiti tests/limits.test.ts (after npm run prep)
// How the systems are picked is tried in pipeline/test_limits.py, and scripts/check-data.mjs compares them with the violations themselves.
import { existsSync, readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { needsLook, topActions } from "../src/lib/actions";
import { loadState } from "../src/lib/data";
import { adviceLines } from "../src/lib/headlines";
import { orList, translate } from "../src/lib/i18n";
import { ADVICE_URL, boxedFor, isAbout, LIMITED, limitGroups } from "../src/lib/limits";
import { buildReport } from "../src/lib/lookup";
import { STATES } from "../src/lib/states";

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
          const state = boxes.some((f) => f.key.endsWith(`_${id}`) && isAbout(o.what, f.en.one));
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
