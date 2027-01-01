// The newest lead test, and what the report says about it. Run: npx jiti tests/lead.test.ts (after npm run prep)
// How it is picked is tried in pipeline/test_lead.py. These check that the app's data has it, and the words.
import { existsSync, readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { leadAbove } from "../src/lib/actions";
import { period } from "../src/lib/dates";
import { translate } from "../src/lib/i18n";
import { leadKept, leadMore, leadOther, leadResult } from "../src/lib/lead";
import type { WaterSystem } from "../src/lib/types";

let n = 0;
function t(name: string, fn: () => void) { fn(); n++; console.log("ok", name); }
type Lead = NonNullable<WaterSystem["lead_copper"]>;
const say = (lang: "en" | "es") => (key: string, p?: Record<string, string | number>) => translate(lang, key as never, p as never);
const rows = (st: string) => JSON.parse(readFileSync(`public/data/${st}/water-systems.json`, "utf8")).rows as WaterSystem[];
const NOW = new Date(2026, 11, 30);

t("the seven Texas systems whose newest result was skipped show it, with the older one", () => {
  const tx = new Map(rows("TX").map((r) => [r.pwsid, r]));
  for (const [id, now, was] of [["TX1680004", 23.8, 5.6], ["TX0610099", 39, 12.8], ["TX1010923", 34.6, 1], ["TX1750013", 18.2, 2.7], ["TX0850014", 18.3, 0], ["TX1660011", 15.6, 0], ["TX1330126", 15.1, 2.6]] as const) {
    const s = tx.get(id)!;
    assert.deepEqual([s.lead_copper?.lead_90th_ppb, s.lead_copper?.period_end, s.lead_copper?.open, s.lead_copper?.other?.ppb], [now, "2026-12-31", true, was], id);
    assert.ok(leadAbove(s, NOW), id);
  }
});
t("in every state, a result for a period that isn't over is in, and says so", () => {
  for (const st of ["AK", "AL", "AR", "AZ", "CA", "CO", "CT", "DE", "FL", "GA", "IA", "ID", "IL", "KS", "KY", "LA", "MA", "MD", "ME", "MN", "MO", "MS", "MT", "NC", "ND", "NH", "NJ", "NM", "NV", "NY", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "WA", "WI", "WV", "WY"]) {
    if (!existsSync(`public/data/${st}/water-systems.json`)) continue;
    const lead = rows(st).map((r) => r.lead_copper).filter((l): l is Lead => !!l);
    const inFile = JSON.parse(readFileSync(`public/data/${st}/water-systems.json`, "utf8")).meta.lead.systems_with_open; // as pipeline/lead.py counts them in EPA's own rows
    assert.equal(lead.some((l) => l.open), inFile > 0, st);
    assert.ok(inFile > 0 || st === "PA" || st === "FL" || st === "NH", `${st} has none in EPA's file: look before you believe it`); // Pennsylvania reports half years and years that are over. Florida's newest rows in EPA's file end December 2025 (looked December 30, 2026), and the page says so. New Hampshire's newest rows end in 2025 (looked December 30, 2026)
    for (const l of lead) {
      assert.equal(!!l.open, l.period_end! > "2026-10-13", st);
      if (l.other) assert.notEqual(l.other.ppb > 15, l.lead_90th_ppb! > 15, st);
    }
  }
});
t("the period is said in full", () => {
  assert.equal(period("2026-01-01", "2026-12-31", "en"), "January to December 2026");
  assert.equal(period("2024-01-01", "2026-12-31", "en"), "January 2024 to December 2026");
  assert.equal(period("2026-01-01", "2026-12-31", "es"), "enero a diciembre de 2026");
  assert.equal(period(null, "2026-12-31", "en"), "December 2026");
});
const base = { copper_90th_mgl: null, copper_above_action: false };
const high: Lead = { ...base, lead_90th_ppb: 23.8, period_start: "2026-01-01", period_end: "2026-12-31", open: true, lead_above_action: true, other: { ppb: 5.6, period_start: "2023-01-01", period_end: "2025-12-31", when: "before" } };
const low: Lead = { ...base, lead_90th_ppb: 7, period_start: "2025-01-01", period_end: "2027-12-31", open: true, lead_above_action: false, keep: true, other: { ppb: 36, period_start: "2022-01-01", period_end: "2024-12-31", when: "before" } };
t("a period that isn't over says so, and after its end says the final number may differ", () => {
  assert.match(leadMore(high, 15, say("en"), "en", NOW)[0], /^This test period runs through December 2026\./);
  assert.match(leadMore(high, 15, say("en"), "en", new Date(2027, 0, 1))[0], /^This test period ended in December 2026, after EPA made this file/);
});
t("a low number after a high one keeps the advice and is no all-clear", () => {
  const s = { lead_copper: low } as WaterSystem;
  assert.ok(leadKept(low, 15) && leadAbove(s, NOW));
  assert.ok(!leadAbove({ lead_copper: { ...low, keep: undefined } } as WaterSystem, NOW));
  const en = leadMore(low, 15, say("en"), "en", NOW);
  assert.equal(en[1], "An earlier result (January 2022 to December 2024) was 36 ppb, above the action level of 15.");
  assert.equal(en[2], "One lower number doesn't prove that the lead is gone.");
  assert.match(leadOther(low, 15, say("es"), "es")!, /^Un resultado anterior \(enero de 2022 a diciembre de 2024\) fue de 36 ppb, por encima/);
});
t("a number that may be a mistake says so, and no line is left with a blank to fill", () => {
  const dayton: Lead = { ...base, lead_90th_ppb: 0, period_start: "2024-01-01", period_end: "2026-12-31", open: true, lead_above_action: false, other: { ppb: 470, period_start: "2024-01-01", period_end: "2026-12-31", open: true, when: "same", sent: "2025-11-17", doubt: 4 } };
  assert.ok(!leadAbove({ lead_copper: dayton } as WaterSystem, NOW));
  assert.match(leadMore(dayton, 15, say("en"), "en", NOW).join(" "), /sent in November 2025: 470 ppb, above .* It could be a real jump or a mistake in the record\./);
  for (const lang of ["en", "es"] as const) for (const l of [high, low, dayton, { ...high, doubt: 3 }, ...(["unsure", "same", "before"] as const).map((when) => ({ ...low, other: { ...low.other!, when, sent: "2025-08-15" } }))])
    for (const line of [leadResult(l, say(lang), lang), ...leadMore(l, 15, say(lang), lang, NOW)]) assert.ok(line && !/[{}—]|undefined|^lead_/.test(line), line);
});
console.log(`${n} passed`);
