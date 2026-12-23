// Picks the three most useful things a person can do, from the facts in a report.
// Fixed rules, no AI at run time, so the same place always gets the same advice.
import { niceName } from "./names";
import { leadActionLevel, MIN_HOUSING_UNITS, type Report } from "./lookup";
import type { Violation, WaterSystem } from "./types";

export interface Action {
  key: string; // i18n key
  params?: Record<string, string>;
  card: string | null; // science card id, if we have one
  priority: number; // lower = more urgent
}

const NRI_HIGH = ["very high", "relatively high"];

export function pickActions(r: Report): Action[] {
  const out: Action[] = [];
  const add = (a: Action) => {
    if (!out.some((x) => x.key === a.key)) out.push(a);
  };

  // With more than one system listed, the person is on only one, so name it.
  // "If your water bill says ..." whenever we can't be sure which system is theirs.
  // A map pick is never certain either: service-area maps are rough at the edges.
  const many = r.water.length > 1 || r.place.kind === "pin" || r.waterScope === "zip_near" || r.waterScope === "county";
  for (const { system: raw } of r.water) {
    // Names read in ordinary case in the actions too.
    const system = { ...raw, name: niceName(raw.name) };
    const lim = r.limits?.[system.pwsid];
    if (isOutage(lim)) {
      add({ key: many ? "act_outage_if" : "act_outage", params: { system: system.name }, card: null, priority: 0 });
    }
    const pf = r.pfas?.[system.pwsid];
    if (pf && Math.max(pf.pfoa_max_ppt ?? 0, pf.pfos_max_ppt ?? 0) > 4) {
      add({ key: many ? "act_pfas_if" : "act_pfas", params: { system: system.name }, card: null, priority: 7 });
    }
    if (leadAbove(system)) {
      add(many
        ? { key: "act_lead_water_if", params: { system: system.name }, card: "lead", priority: 1 }
        : { key: "act_lead_water", card: "lead", priority: 1 });
    }
    // Every open violation counts, the most urgent to health first (not the newest).
    const open = mostUrgentOpen(system.violations_5y);
    if (open && isGerms(open.contaminant)) {
      const kind = isEcoli(open.contaminant) ? "ecoli" : "coliform";
      add({
        key: `act_germs_${kind}${many ? "_if" : ""}`,
        params: { system: system.name, date: open.begin.slice(0, 7) },
        card: "coliform-and-e-coli",
        priority: 0,
      });
    } else if (open) {
      add({
        key: many ? "act_water_violation_if" : "act_water_violation",
        params: { what: open.contaminant, system: system.name },
        card: cardFor(open.contaminant),
        priority: 2,
      });
    }
  }

  const w = r.well;
  const risky = wellRisky(r);
  if (w) {
    add({ key: risky ? "act_well_test" : "act_default_well", card: pickWellCard(w), priority: risky ? 3 : 8 });
  } else if (risky) {
    add({ key: "act_well_test", card: "arsenic", priority: 3 });
  } else if (r.water.length === 0) {
    add({ key: "act_default_well", card: "coliform-and-e-coli", priority: 6 });
  }

  const housing = r.hazards?.housing;
  const pre80 = housingShown(housing) ? (housing?.built_before_1980 ?? null) : null;
  if (pre80 !== null && pre80 >= 0.3) add({ key: "act_lead_paint", card: "lead-paint-old-homes", priority: 4 });

  // Facilities that report only off-site transfers (0 lb released on site) don't trigger this.
  if (r.tri.some((f) => (f.total_onsite_lbs ?? 0) > 0)) add({ key: "act_tri", card: "toxic-release-facilities", priority: 5 });

  const latestPm = r.hazards?.pm25?.slice().sort((a, b) => b.year - a.year)[0];
  if (latestPm && latestPm.value > 9) add({ key: "act_pm", card: "fine-particles-pm25", priority: 5 });

  const heat = r.hazards?.nri?.heat_wave?.rating?.toLowerCase() ?? "";
  if (NRI_HIGH.some((h) => heat.includes(h))) add({ key: "act_heat", card: "extreme-heat", priority: 6 });
  const flood = [r.hazards?.nri?.riverine_flooding?.rating, r.hazards?.nri?.coastal_flooding?.rating]
    .map((x) => x?.toLowerCase() ?? "")
    .some((x) => NRI_HIGH.some((h) => x.includes(h)));
  if (flood) add({ key: "act_flood", card: "flooding-and-mold", priority: 6 });

  // Anyone on public water can read their water system's yearly report.
  if (r.water.length > 0) add({ key: "act_ccr", card: null, priority: 9 });

  return out.sort((a, b) => a.priority - b.priority).slice(0, 3);
}

function pickWellCard(w: NonNullable<Report["well"]>) {
  const scores: [string, number][] = [
    ["arsenic", w.arsenic?.share_over?.arsenic_10 ?? 0],
    ["fluoride", w.fluoride?.share_over?.fluoride_2 ?? 0],
    ["nitrate", w.nitrate?.share_over?.nitrate_10 ?? 0],
  ];
  scores.sort((a, b) => b[1] - a[1]);
  return scores[0][1] > 0 ? scores[0][0] : "coliform-and-e-coli";
}

/** A violation that isn't fixed yet. */
/** TCEQ marks outages in its priority or stage text in a few ways; any of them counts. */
export function isOutage(l?: { priority?: string | null; stage?: string | null } | null) {
  if (!l) return false;
  return /\boutage|out of water|without water|no water (available|service)|water service (interrupted|interruption)/i.test(`${l.priority ?? ""} ${l.stage ?? ""}`);
}

export function isOpen(v: Violation) {
  return v.end === "open" || !v.returned_to_compliance;
}

/** Above today's lead action level, from the number itself (the level drops in 2027). */
export function leadAbove(s: WaterSystem, today = new Date()) {
  const ppb = s.lead_copper?.lead_90th_ppb;
  if (typeof ppb === "number" && Number.isFinite(ppb)) return ppb > leadActionLevel(today);
  return !!s.lead_copper?.lead_above_action;
}

function isGerms(contaminant: string) {
  const c = contaminant.toLowerCase();
  return c.includes("coliform") || isEcoli(c);
}

function isEcoli(contaminant: string) {
  return /\be\.? ?coli\b/i.test(contaminant);
}

/** How urgent an open violation is to health: lower is more urgent. E. coli
 * can make people sick within days; nitrate harms babies fast; then the rest. */
export function urgency(v: Violation) {
  const c = `${v.contaminant} ${v.rule ?? ""}`.toLowerCase();
  if (isEcoli(c)) return 0;
  if (c.includes("coliform")) return 1;
  if (c.includes("nitrate") || c.includes("nitrite")) return 2;
  if (c.includes("lead") || c.includes("copper")) return 3;
  if (c.includes("turbidity") || c.includes("surface water treatment") || c.includes("disinfect")) return 3;
  if (c.includes("arsenic")) return 4;
  return 5;
}

/** Violations in the order to show them: open ones first, most urgent first,
 * then newest; fixed ones after, newest first. */
export function violationOrder(list: Violation[]) {
  return list.slice().sort((a, b) => {
    const oa = isOpen(a) ? 0 : 1;
    const ob = isOpen(b) ? 0 : 1;
    if (oa !== ob) return oa - ob;
    if (oa === 0 && urgency(a) !== urgency(b)) return urgency(a) - urgency(b);
    return (b.begin ?? "").localeCompare(a.begin ?? "");
  });
}

/** The most urgent violation that isn't fixed yet, of all of them. */
export function mostUrgentOpen(list: Violation[]) {
  return violationOrder(list).find(isOpen) ?? null;
}

/** Nearby well tests or the USGS model say a well test is worth it. */
export function wellRisky(r: Report) {
  const w = r.well;
  return (
    (w?.arsenic?.share_over?.arsenic_10 ?? 0) >= 0.1 ||
    (w?.fluoride?.share_over?.fluoride_2 ?? 0) >= 0.2 ||
    (w?.nitrate?.share_over?.nitrate_10 ?? 0) >= 0.1 ||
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
  if (c.includes("sulfate")) return "sulfate-and-sulfur-smell";
  return null;
}

/** Housing-age shares are shown only when enough homes were counted. Old data
 * without a unit count is shown as before. */
export function housingShown(h: NonNullable<Report["hazards"]>["housing"] | undefined) {
  if (!h || h.built_before_1980 == null) return false;
  return h.units == null || h.units >= MIN_HOUSING_UNITS;
}
