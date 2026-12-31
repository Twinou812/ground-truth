// Picks the three most useful things a person can do, from the facts in a report.
// Fixed rules, no AI at run time, so the same place always gets the same advice.
import { firstThing } from "./headlines";
import { fishLine } from "./fish";
import { boxedFor, isAbout, limitGroups } from "./limits";
import { niceName } from "./names";
import { leadKept } from "./lead";
import { leadActionLevel, MILES_NEARBY, MIN_HOUSING_UNITS, type Report } from "./lookup";
import { highShare } from "./ratings";
import type { PfasResult, WaterLimit, WaterSystem, WellAsk } from "./types";
import { currentViolations, isEcoli, isGerms, isPipeList, isStaffing, olderOpen, stateLines } from "./violations";

export interface Action {
  key: string; // i18n key
  text?: { en: string; es: string }; // a state's own words, in place of the i18n line
  ask?: WellAsk[]; // what a well test here should also look for, for the {also} of a state's own line
  params?: Record<string, string>;
  card: string | null; // science card id, if we have one
  priority: number; // lower = more urgent
  water?: true; // about drinking water, from a tap or a well: the line on fish never takes its place
}

const NRI_HIGH = ["very high", "relatively high"];

export function pickActions(r: Report): Action[] {
  const out: Action[] = [];
  const add = (a: Action) => {
    if (!out.some((x) => x.key === a.key)) out.push(a);
  };

  // First of all, advice in force on what to drink: a boil water notice, or a limit a system here is over.
  const notice = firstThing(r.facts ?? []);
  if (notice) add({ key: "act_notice", text: notice, card: null, priority: -1 });

  // Over a federal limit in EPA's newest records. Nitrate can harm a baby within days, so it stands with those. A system that only its county
  // is known for is in the box above the list, and here only when little else is.
  const limits = limitGroups(r);
  const named = (list: typeof limits, far: boolean) => [...new Set(list.flatMap((g) => g.items.filter((x) => x.far === far).map((x) => x.name)))].join("\n");
  const baby = limits.filter((g) => g.what === "nitrate"), slow = limits.filter((g) => g.what !== "nitrate");
  const near = named(baby, false), far = named(baby, true);
  if (near || far) add({ key: "act_limit_baby", params: { names: near || far }, card: "nitrate", priority: near ? -1 : 5 });

  // With more than one system listed, the person is on only one, so name it.
  // "If your water bill says ..." whenever we can't be sure which system is theirs.
  // A map pick is never certain either: service-area maps are rough at the edges.
  // One that serves nobody straight from it, like a plant that sells its water to towns, is on nobody's bill, so nothing here leads
  // with it. Its record stays in the list. Too much lead does lead: those tests are taken at home taps, whatever EPA's count says.
  const served = r.water.filter((w) => w.system.population !== 0 || leadAbove(w.system));
  const many = served.length > 1 || r.place.kind === "pin" || r.waterScope === "zip_near" || r.waterScope === "county" || served.some((w) => w.system.state || (w.how === "zip_listed" && w.places?.length));
  for (const { system: raw } of served) {
    // Names read in ordinary case in the actions too.
    const system = { ...raw, name: niceName(raw.name) };
    const lim = r.limits?.[system.pwsid];
    if (isOutage(lim)) {
      add({ key: many ? "act_outage_if" : "act_outage", params: { system: system.name }, card: null, priority: 0 });
    }
    const pf = r.pfas?.[system.pwsid];
    if (pfasOver(pf)) {
      add({ key: many ? "act_pfas_if" : "act_pfas", params: { system: system.name }, card: null, priority: 7 });
    }
    if (leadAbove(system)) {
      add(many
        ? { key: "act_lead_water_if", params: { system: system.name }, card: "lead", priority: 1 }
        : { key: "act_lead_water", card: "lead", priority: 1 });
    }
    // Everything still open or running to the newest quarter on record counts, the most urgent to health first (not the newest).
    // What the box has advice for is said once, in the lines on limits.
    const boxed = boxedFor(r, system.pwsid);
    const now = currentViolations(system.violations_5y, r.newestQuarter).filter((v) => !boxed.some((b) => isAbout(b, v.contaminant)))[0];
    if (now && now.kind === "open" && isGerms(now.contaminant)) {
      const kind = isEcoli(now.contaminant) ? "ecoli" : "coliform";
      add({
        key: `act_germs_${kind}${many ? "_if" : ""}`,
        params: { system: system.name, date: now.begin.slice(0, 7) },
        card: "coliform-and-e-coli",
        priority: 0,
      });
    } else if (now && isPipeList(now.contaminant)) {
      // It is the newest thing on record only when nothing about the water itself is. It ranks after things that were measured.
      add({ key: many ? "act_pipe_list_if" : "act_pipe_list", params: { system: system.name }, card: "lead", priority: 4 });
    } else if (now && isStaffing(now.contaminant)) {
      // About staff, not water: it ranks with the pipe list, after things that were measured.
      add({ key: many ? "act_staff_if" : "act_staff", params: { system: system.name }, card: null, priority: 4 });
    } else if (now) {
      const run = now.kind === "now" ? (now.limit ? "_over" : "_run") : now.disputed ? "_disputed" : "_violation";
      add({
        key: `act_water${run}${many ? "_if" : ""}`,
        params: { what: now.contaminant, system: system.name, ...(now.end ? { date: now.end } : {}) },
        card: cardFor(now.contaminant),
        priority: 2,
      });
    }
    // Over a limit through the newest report of the state's own, and not in EPA's file. A system with advice of its own has it said there.
    const st = stateLines(system).find((l) => l.now);
    if (!now && st?.end && !r.advice?.[system.pwsid]) {
      add({ key: many ? "act_water_state_if" : "act_water_state", params: { what: st.contaminant, system: system.name, date: st.end }, card: cardFor(st.contaminant), priority: 2 });
    }
    // Open in EPA's file since before the five years above: worth asking about, after what is newer or was measured.
    const old = olderOpen(system)[0];
    if (!now && old && isStaffing(old.contaminant)) {
      add({ key: many ? "act_staff_if" : "act_staff", params: { system: system.name }, card: null, priority: 4 });
    } else if (!now && old?.from) {
      add({ key: many ? "act_water_older_if" : "act_water_older", params: { what: old.contaminant, system: system.name, date: old.from }, card: cardFor(old.contaminant), priority: 4 });
    }
  }

  const years = named(slow, false);
  if (years) add({ key: "act_limit_years", params: { names: years, els: slow.filter((g) => g.items.some((x) => !x.far)).map((g) => g.what).join() }, card: null, priority: 1 });

  const w = r.well;
  const risky = wellRisky(r);
  if (w) {
    add({ key: risky ? "act_well_test" : "act_default_well", card: pickWellCard(w), priority: risky ? 3 : 8, ...(risky ? { ask: wellAsks(r) } : {}) });
  } else if (risky) {
    add({ key: "act_well_test", card: "arsenic", priority: 3, ask: wellAsks(r) });
  } else if (served.length === 0) {
    add({ key: "act_default_well", card: "coliform-and-e-coli", priority: 6 });
  }

  // An old uranium mine or mill within a mile, or, for a ZIP code, anywhere in its area.
  if (r.mines?.some((m) => m.miles <= 1)) add({ key: "act_uranium_mine", card: "uranium", priority: 4 });
  else if (r.place.kind === "zip" && r.mines?.length) add({ key: "act_uranium_zip", card: "uranium", priority: 5 });

  // Radon: only a test tells, so testing the home is good advice in every state that has a radon card, after anything found here.
  if (r.local?.cards.includes("radon")) add({ key: "act_radon", card: "radon", priority: 8 });

  // What the state's own files say to do here, like Oklahoma's free yard tests for lead in Ottawa County.
  // With system numbers, only where one of those is listed: Jackson's advice shouldn't lead the report of a town with its own water.
  const listed = new Set([...r.water.map((w) => w.system.pwsid), ...[...(r.waterOthers ?? []), ...(r.unplaced ?? []), ...(r.nowhere ?? [])].map((x) => x.pwsid)]);
  r.notes?.forEach((x, i) => x.action && (!x.action.systems || x.action.systems.some((p) => listed.has(p))) && add({ key: `note_${i}`, text: x.action, card: null, priority: x.action.priority, ...(x.section === "water" || x.section === "well" ? { water: true as const } : {}) }));

  const housing = r.hazards?.housing;
  const pre80 = housingShown(housing) ? (housing?.built_before_1980 ?? null) : null;
  if (pre80 !== null && pre80 >= 0.3) add({ key: "act_lead_paint", card: "lead-paint-old-homes", priority: 4 });

  // Facilities that report only off-site transfers (0 lb released on site) don't trigger this.
  if (r.tri.some((f) => f.miles <= MILES_NEARBY && (f.total_onsite_lbs ?? 0) > 0)) add({ key: "act_tri", card: "toxic-release-facilities", priority: 5 });

  const latestPm = r.hazards?.pm25?.slice().sort((a, b) => b.year - a.year)[0];
  if (latestPm && latestPm.value > 9) add({ key: "act_pm", card: "fine-particles-pm25", priority: 5 });

  const heat = r.hazards?.nri?.heat_wave?.rating?.toLowerCase() ?? "";
  if (NRI_HIGH.some((h) => heat.includes(h))) add({ key: "act_heat", card: "extreme-heat", priority: 6 });
  const flood = [r.hazards?.nri?.riverine_flooding, r.hazards?.nri?.coastal_flooding].some(
    (x) => NRI_HIGH.some((h) => x?.rating?.toLowerCase().includes(h)) || highShare(x) >= 0.1,
  );
  if (flood) add({ key: "act_flood", card: "flooding-and-mold", priority: 6 });

  // Anyone on public water can read their water system's yearly report.
  if (served.length > 0) add({ key: "act_ccr", card: null, priority: 9 });

  return out.sort((a, b) => a.priority - b.priority).slice(0, 3);
}

const ABOUT_WATER = /^act_(notice|limit|outage|pfas|lead_water|germs|pipe_list|staff|water|well_test|default_well|ccr)/;

/** The box at the top: what pickActions chose, with the line on fish nobody should eat right after whatever is about drinking water.
 * It takes the place of other things only. When all three are about drinking water it stands under the box instead. */
export function topActions(r: Report): { box: Action[]; under: Action | null } {
  const box = pickActions(r);
  const line = fishLine(r.fish ?? []);
  if (!line) return { box, under: null };
  const fish: Action = { key: "act_fish", params: { fish_en: line.text.en, fish_es: line.text.es, as_of: line.as_of }, card: null, priority: 0 };
  const isWater = (a: Action) => !!a.water || ABOUT_WATER.test(a.key);
  const water = box.filter(isWater);
  if (water.length >= 3) return { box, under: fish };
  return { box: [...water, fish, ...box.filter((a) => !isWater(a))].slice(0, 3), under: null };
}

function pickWellCard(w: NonNullable<Report["well"]>) {
  const scores: [string, number][] = [
    ["arsenic", w.arsenic?.share_over?.arsenic_10 ?? 0],
    ["fluoride", w.fluoride?.share_over?.fluoride_2 ?? 0],
    ["nitrate", w.nitrate?.share_over?.nitrate_10 ?? 0],
    ["uranium", w.uranium?.share_over?.uranium_30 ?? 0],
  ];
  scores.sort((a, b) => b[1] - a[1]);
  return scores[0][1] > 0 ? scores[0][0] : "coliform-and-e-coli";
}

/** TCEQ marks outages in its priority or stage text in a few ways; any of them counts. */
export function isOutage(l?: { priority?: string | null; stage?: string | null } | null) {
  if (!l) return false;
  return /\boutage|out of water|without water|no water (available|service)|water service (interrupted|interruption)/i.test(`${l.priority ?? ""} ${l.stage ?? ""}`);
}

/** PFOA or PFOS above EPA's coming limit of 4 ppt. */
export function pfasOver(p?: PfasResult | null) {
  return !!p && Math.max(p.pfoa_max_ppt ?? 0, p.pfos_max_ppt ?? 0) > 4;
}

/** What gives a system the "Worth a closer look" mark. A system that has it is always shown, never just named. One that a notice or our own advice names always has it: "nothing flagged" over that would contradict the page. */
export function needsLook(s: WaterSystem, newestQuarter: string | null, limit?: WaterLimit | null, pfas?: PfasResult | null, notice?: unknown, advice?: unknown) {
  return !!notice || !!advice || !!s.over?.length || leadAbove(s) || currentViolations(s.violations_5y, newestQuarter).length > 0 || olderOpen(s).length > 0 || stateLines(s).some((l) => l.now) || !!s.history?.serious_violator || !!limit || pfasOver(pfas);
}

/** Above today's lead action level, from the number itself (the level drops in 2027), or a newer low number that doesn't settle an older high one. */
export function leadAbove(s: WaterSystem, today = new Date()) {
  const ppb = s.lead_copper?.lead_90th_ppb;
  if (typeof ppb === "number" && Number.isFinite(ppb)) return ppb > leadActionLevel(today) || leadKept(s.lead_copper, leadActionLevel(today));
  return !!s.lead_copper?.lead_above_action;
}

/** What to ask a lab for by name here: what nearby tests or the USGS model point to, and what the state's file says about the county. */
export function wellAsks(r: Report): WellAsk[] {
  const w = r.well;
  const plain = (c?: string | null) => (c ?? "").toLowerCase().replace(/\s+county$/, "").trim();
  const local = (r.local?.well_ask ?? []).filter((x) => x.counties.some((c) => plain(c) === plain(r.countyName))).flatMap((x) => x.for);
  const found: Record<WellAsk, boolean> = {
    arsenic: (w?.arsenic?.share_over?.arsenic_10 ?? 0) >= 0.1 || (r.arsenicModelP ?? 0) >= 0.2,
    uranium: (w?.uranium?.share_over?.uranium_30 ?? 0) >= 0.1,
    fluoride: (w?.fluoride?.share_over?.fluoride_2 ?? 0) >= 0.2,
  };
  return (Object.keys(found) as WellAsk[]).filter((k) => found[k] || local.includes(k));
}

/** Nearby well tests or the USGS model say a well test is worth it. */
export function wellRisky(r: Report) {
  const w = r.well;
  return (
    (w?.arsenic?.share_over?.arsenic_10 ?? 0) >= 0.1 ||
    (w?.fluoride?.share_over?.fluoride_2 ?? 0) >= 0.2 ||
    (w?.nitrate?.share_over?.nitrate_10 ?? 0) >= 0.1 ||
    (w?.uranium?.share_over?.uranium_30 ?? 0) >= 0.1 ||
    (r.arsenicModelP ?? 0) >= 0.2
  );
}

export function cardFor(contaminant: string): string | null {
  const c = contaminant.toLowerCase();
  if (c.includes("lead")) return "lead";
  if (c.includes("arsenic")) return "arsenic";
  if (c.includes("fluoride")) return "fluoride";
  if (c.includes("nitrate") || c.includes("nitrite")) return "nitrate";
  if (c.includes("coliform") || c.includes("e. coli") || c.includes("e.coli")) return "coliform-and-e-coli";
  // The next two open only in states that have the card.
  if (c.includes("uranium")) return "uranium";
  if (c.includes("radium")) return "radium";
  if (c.includes("trihalomethane") || c.includes("tthm") || c.includes("haloacetic") || c.includes("haa5")) return "disinfection-byproducts";
  if (c.includes("sulfate")) return "sulfate-and-sulfur-smell";
  return null;
}

/** The science cards that go with a system's record: everything it lists, the older violations under "Show all" too. */
export function cardsFor(s: Pick<WaterSystem, "violations_5y" | "older" | "state_reports">): string[] {
  return [...new Set([...s.violations_5y, ...olderOpen(s), ...(s.older?.past ?? []), ...(s.state_reports?.violations ?? [])].flatMap((v) => cardFor(v.contaminant) ?? []))];
}

/** Housing-age shares are shown only when enough homes were counted. Old data
 * without a unit count is shown as before. */
export function housingShown(h: NonNullable<Report["hazards"]>["housing"] | undefined) {
  if (!h || h.built_before_1980 == null) return false;
  return h.units == null || h.units >= MIN_HOUSING_UNITS;
}
