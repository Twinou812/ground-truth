// What the report says about one water system's lead tests, in order. The numbers come from pipeline/lead.py, which picks the newest.
import { monthYear, parseMonth, period } from "./dates";
import type { WaterSystem } from "./types";

type T = (key: string, params?: Record<string, string | number>) => string;
type Lead = NonNullable<WaterSystem["lead_copper"]>;

/** Is the result on the other side of 15 the reason the lead advice stays? */
export function leadKept(lc: Lead | null | undefined, level: number) {
  return !!lc?.keep && !!lc.other && lc.other.ppb > level;
}

/** The other result, in one sentence with its dates and which side of the action level it is on. */
export function leadOther(lc: Lead, level: number, t: T, lang: "en" | "es") {
  const o = lc.other;
  if (!o) return null;
  const key = o.when === "same" ? "lead_other_same" : o.when === "unsure" ? "lead_other_unsure" : o.sent ? "lead_other_sent" : "lead_other_before";
  return t(key, { ppb: o.ppb, period: period(o.period_start, o.period_end, lang), sent: monthYear(o.sent, lang), side: t(o.ppb > level ? "lead_side_over" : "lead_side_under", { level }) });
}

export function leadResult(lc: Lead, t: T, lang: "en" | "es") {
  const p = { period: period(lc.period_start, lc.period_end, lang), ppb: lc.lead_90th_ppb ?? "—" };
  return t(lc.lead_90th_ppb === 0 ? "lead_result_zero" : "lead_result", p);
}

/** The lines after the result itself: is it final, does it look right, and what another result says. */
export function leadMore(lc: Lead, level: number, t: T, lang: "en" | "es", today = new Date()) {
  const out: string[] = [];
  const doubt = (ppb: number, max: number) => t("lead_doubt", { ppb, max });
  if (lc.open) {
    const end = parseMonth(lc.period_end);
    const over = !!end && today >= new Date(end[0], end[1] + 1, 1);
    out.push(t(over ? "lead_open_past" : "lead_open", { end: monthYear(lc.period_end, lang) }));
  }
  if (typeof lc.doubt === "number" && typeof lc.lead_90th_ppb === "number") out.push(doubt(lc.lead_90th_ppb, lc.doubt));
  const other = leadOther(lc, level, t, lang);
  if (lc.other && other) {
    out.push(other);
    if (typeof lc.other.doubt === "number") out.push(doubt(lc.other.ppb, lc.other.doubt));
    else if (lc.other.ppb > level && (lc.lead_90th_ppb ?? 0) <= level) out.push(t("lead_not_clear"));
  }
  return out;
}
