// Turns EPA's violation records into the lines a report shows.
//
// EPA files a limit that is checked every quarter as one violation per quarter, each ending on that quarter's last day.
// The end date only closes that quarter. EPA's own words: "Archived" means "not Resolved", and a violation with an end date
// can still be one "not returned to compliance" (ECHO's SDWA data dictionary; SDWIS Federal Reports data dictionary).
// So nothing here is ever called fixed, and quarters in a row read as one run.
import { joinLevels, levelOf } from "./levels";
import type { FilesDiffer, Level, OlderViolation, Violation, WaterSystem } from "./types";

export interface VioLine {
  contaminant: string;
  rule?: string;
  /** open: EPA has no end for it. now: whole quarters up to the newest quarter on record. past: it ended before that, or isn't kept by quarter. */
  kind: "open" | "now" | "past";
  begin: string;
  /** Last day covered, YYYY-MM-DD; null while open. */
  end: string | null;
  /** Quarters in a row, when the record is kept by quarter; 0 when it isn't. */
  quarters: number;
  /** The run starts with the first quarter our records cover, so it may be older. */
  fromStart: boolean;
  /** A measured limit, not a treatment or paperwork rule. */
  limit: boolean;
  /** EPA files it for a year or more that runs past the newest quarter on record. */
  ahead?: boolean;
  /** EPA marks every record in the line Resolved. */
  resolved: boolean;
  /** One of EPA's two files has it resolved, the other open. */
  disputed?: true;
  /** How many of EPA's violations the line stands for. */
  count: number;
  /** An open line that stands for several records: the newest one's start. */
  lastBegin?: string;
  /** How many lines would read exactly like this one, such as one rule broken in two ways in the same months. They are one line. */
  same: number;
  /** The level behind it, from EPA's file. */
  level?: Level;
}

/** The careful side: a violation that EPA's big download has resolved and its Envirofacts database still has open, or as "Known"
 * (EPA's dictionary: still in noncompliance, for a period with an end date), is shown as open.
 * The data file keeps what the big download says; this is only how the report reads it. */
export function asOpen(list: Violation[], differs?: FilesDiffer[]): Violation[] {
  const both = (differs ?? []).filter((d) => (d.kind === "real" && d.letter === "O") || (d.kind === "status" && d.says === "Resolved" && d.letter === "K"));
  return both.length ? list.map((v) => (!isOpen(v) && both.some((d) => d.contaminant === v.contaminant && d.begin === v.begin) ? { ...v, end: "open", returned_to_compliance: false, status: null, fixed: null, disputed: true as const } : v)) : list;
}

/** A violation EPA hasn't closed. */
export function isOpen(v: Violation) {
  return v.end === "open" || !v.returned_to_compliance;
}

/** Months since year 0 for a period that starts on the 1st and ends on a month's last day; null for any other dates. */
function wholeMonths(v: Violation): [number, number] | null {
  const b = /^(\d{4})-(\d{2})-01$/.exec(v.begin ?? "");
  const e = /^(\d{4})-(\d{2})-(\d{2})$/.exec(v.end ?? "");
  if (!b || !e || Number(e[3]) !== new Date(Date.UTC(Number(e[1]), Number(e[2]), 0)).getUTCDate()) return null;
  const from = Number(b[1]) * 12 + Number(b[2]) - 1;
  const to = Number(e[1]) * 12 + Number(e[2]) - 1;
  return to >= from ? [from, to] : null;
}

/** The quarter number (year x 4 + 0 to 3) of a violation that covers exactly one calendar quarter. */
function quarterOf(v: Violation): number | null {
  const m = isOpen(v) ? null : wholeMonths(v);
  return m && m[0] % 3 === 0 && m[1] === m[0] + 2 ? m[0] / 3 : null;
}

const lastDay = (q: number) => {
  const month = (q % 4) * 3 + 3;
  return `${Math.floor(q / 4)}-${String(month).padStart(2, "0")}-${month === 3 || month === 12 ? 31 : 30}`;
};

/** The last day of the newest quarter a state's records cover. A quarter that only a few systems have reported yet doesn't count,
 * or one early report would make everyone else's newest quarter look like the past. */
export function newestQuarterEnd(systems: Pick<WaterSystem, "violations_5y">[]): string | null {
  const n = new Map<number, number>();
  for (const s of systems) for (const v of s.violations_5y) {
    const q = quarterOf(v);
    if (q !== null) n.set(q, (n.get(q) ?? 0) + 1);
  }
  const most = Math.max(0, ...n.values());
  const newest = [...n].filter(([, c]) => c * 5 >= most).map(([q]) => q);
  return newest.length ? lastDay(Math.max(...newest)) : null;
}

/** The last day that the records behind the lines marked "now" go through. A few systems' records reach a quarter that most of the state's don't yet,
 * and then the note under a line must not name an older month than the line does. Null when the lines don't all end together: the note then names none. */
export function recordsReach(lines: Pick<VioLine, "kind" | "end" | "ahead">[], newest: string): string | null {
  const ends = new Set(lines.filter((l) => l.kind === "now").map((l) => (l.ahead || !l.end ? newest : l.end)));
  return ends.size === 1 ? [...ends][0] : null;
}

/** How urgent a violation is to health: lower is more urgent. E. coli
 * can make people sick within days; nitrate harms babies fast; then the rest. */
export function urgency(v: Pick<Violation, "contaminant" | "rule">) {
  if (isPipeList(v.contaminant) || isStaffing(v.contaminant)) return 6;   // not about anything found in the water
  const c = `${v.contaminant} ${v.rule ?? ""}`.toLowerCase();
  if (isEcoli(c)) return 0;
  if (c.includes("coliform")) return 1;
  if (c.includes("nitrate") || c.includes("nitrite")) return 2;
  if (c.includes("lead") || c.includes("copper")) return 3;
  if (c.includes("turbidity") || c.includes("surface water treatment") || c.includes("disinfect")) return 3;
  if (c.includes("arsenic")) return 4;
  if (c.includes("limit, set for ")) return 5.5;   // a state's limit for taste or color: after everything set for health
  return 5;
}

/** The list of pipes every system owed by October 16, 2024: late, or not made public (EPA's contaminant code 5200 with violation code 2E).
 * EPA files it under its lead rule as a health violation, but nobody tested any water for it. The pipeline gives it this name. */
export function isPipeList(contaminant: string) {
  return /^pipe list\b/i.test(contaminant);
}

/** The rule that a system's operator holds the state's license (EPA's contaminant code 0400 with violation code 12). EPA's file marks it as a
 * health violation, a treatment technique, but it is about staff: nobody tested any water for it. The pipeline gives it this name. */
export function isStaffing(contaminant: string) {
  return /^operator license\b/i.test(contaminant);
}

/** EPA names some violations by a rule or a word few people know. Which plain line goes with this one: "swt" for the surface water
 * treatment rules, "toc" for total organic carbon ("Carbon, total" in EPA's file), "gwr" for the groundwater rule, "lcr" for the lead and copper rule. Null for the rest. */
export function plainWords(contaminant: string): "swt" | "toc" | "gwr" | "lcr" | null {
  if (/^lead and copper \(rule/i.test(contaminant)) return "lcr";
  if (/^groundwater rule\b/i.test(contaminant)) return "gwr";
  if (/^surface water treatment\b/i.test(contaminant)) return "swt";
  return /^carbon, total$/i.test(contaminant.trim()) ? "toc" : null;
}

export function isEcoli(contaminant: string) {
  return /\be\.? ?coli\b/i.test(contaminant);
}

export function isGerms(contaminant: string) {
  return contaminant.toLowerCase().includes("coliform") || isEcoli(contaminant);
}

/** Rules about treatment, pipes or germs, where "over the limit" would be the wrong words. */
const NOT_A_LIMIT = /pipe list|rule|treatment|coliform|e\.? ?coli|carbon|lead|copper|acrylamide|epichlorohydrin|turbidity/i;

/** The lines for one system, in the order to show them: what is open or runs to the newest quarter first, the most urgent first;
 * then what ended, newest first. `newest` is the state's newest quarter end, `start` the first day its records cover. */
export function violationLines(list: Violation[], newest: string | null, start?: string | null): VioLine[] {
  const lines: VioLine[] = [];
  const groups = new Map<string, { v: Violation; from: number; to: number }[]>();
  const one = (v: Violation, kind: "open" | "past"): VioLine => ({
    contaminant: v.contaminant, rule: v.rule, kind, begin: v.begin, end: kind === "open" ? null : v.end, quarters: 0, fromStart: false,
    limit: !NOT_A_LIMIT.test(v.contaminant), resolved: v.status === "Resolved", count: 1, same: 1, ...(levelOf(v) ? { level: levelOf(v) } : {}), ...(v.disputed ? { disputed: true as const } : {}),
  });
  // A state can file a missing license as one record for each month, and leave every one of them open. "Not fixed yet, 14 months so far"
  // on each would read as ten troubles, so they are one line with the first and the newest month.
  const staff = list.filter((v) => isOpen(v) && isStaffing(v.contaminant)).sort((a, b) => a.begin.localeCompare(b.begin));
  if (staff.length) lines.push({ ...one(staff[0], "open"), count: staff.length, lastBegin: staff[staff.length - 1].begin });
  for (const v of list) {
    const m = isOpen(v) ? null : wholeMonths(v);
    if (isOpen(v) && isStaffing(v.contaminant)) continue;
    if (isOpen(v)) lines.push(one(v, "open"));
    else if (!m) lines.push(one(v, "past"));
    else {
      const byQuarter = quarterOf(v) !== null;
      const k = `${v.contaminant}|${v.rule ?? ""}|${byQuarter}`;
      groups.set(k, [...(groups.get(k) ?? []), { v, from: m[0], to: m[1] }]);
    }
  }
  // Whole months or quarters that touch become one line, so a system over a limit all year doesn't read as four things that ended.
  for (const g of groups.values()) {
    g.sort((a, b) => a.from - b.from);
    let run: typeof g = [];
    const close = () => {
      if (!run.length) return;
      const first = run[0].v;
      const last = run.reduce((a, b) => (b.to > a.to ? b : a)).v;
      const quarters = quarterOf(first) === null ? 0 : (Math.max(...run.map((r) => r.to)) - run[0].from + 1) / 3;
      const ahead = quarters === 0 && !!newest && last.end > newest && wholeMonths(last)![1] - wholeMonths(last)![0] >= 11;      // one month in a newer quarter is over
      lines.push({
        ...one(first, "past"), end: last.end, quarters, count: run.length, level: joinLevels(run.map((r) => ({ level: levelOf(r.v), count: 1 }))),
        kind: quarters > 0 && !!newest && last.end >= newest || ahead ? "now" : "past",
        ...(ahead ? { ahead } : {}),
        fromStart: quarters > 1 && !!start && run[0].from <= monthsOf(start) + 3,
        resolved: run.every((r) => r.v.status === "Resolved"),
      });
      run = [];
    };
    for (const x of g) {
      if (run.length && x.from > Math.max(...run.map((r) => r.to)) + 1) close();
      run.push(x);
    }
    close();
  }
  const rank = { open: 0, now: 0, past: 1 };
  return foldSame(lines).sort((a, b) =>
    rank[a.kind] - rank[b.kind] ||
    (a.kind === "past" ? 0 : urgency(a) - urgency(b) || Number(a.kind === "now") - Number(b.kind === "now")) ||
    (b.end ?? b.begin ?? "").localeCompare(a.end ?? a.begin ?? ""));
}

/** What the state's own reports list and EPA's file doesn't have, one line per run of quarters. A line with no end is one the report gives no end date for, which
 * doesn't mean it is still open. `now` is for one over a limit through the last quarter the newest report covers. */
export function stateLines(s: Pick<WaterSystem, "state_reports">): (VioLine & { now: boolean })[] {
  const r = s.state_reports;
  if (!r) return [];
  const none = r.violations.filter((v) => !v.end);
  const lines = violationLines(r.violations.map((v) => ({ contaminant: v.contaminant, begin: v.begin, end: v.end ?? v.begin, returned_to_compliance: true, ...levelOf(v) })), null);
  return lines
    .map((l) => ({ ...l, end: none.some((v) => v.contaminant === l.contaminant && v.begin === l.begin) ? null : l.end }))
    .map((l) => ({ ...l, now: l.limit && l.quarters > 0 && l.end === r.through }))
    .sort((a, b) => Number(b.now) - Number(a.now) || b.begin.localeCompare(a.begin));
}

/** Violations from before the five years a report lists that EPA's file still has open, the most urgent to health first. */
export function olderOpen(s: Pick<WaterSystem, "older">): OlderViolation[] {
  return [...(s.older?.open ?? [])].sort((a, b) => urgency(a) - urgency(b));
}

/** The order for the one line that names only a few of a system's closed older violations: aluminum, iron and the like come last, so they don't push out
 * uranium or fluoride. Everything else stays as it was, the one that ended last first. */
export function weightiestFirst(list: OlderViolation[]): OlderViolation[] {
  const minor = (v: OlderViolation) => /^(aluminum|chloride|color|copper|iron|manganese|odor|zinc)\b/i.test(v.contaminant.trim());
  return [...list.filter((v) => !minor(v)), ...list.filter(minor)];
}

/** The older violations of a system, for its record. EPA's file can hold one violation twice, once open and once ended: same rule, same first month.
 * Those are one line, on the open side, with the month the other record ended. */
export function olderRecord(s: Pick<WaterSystem, "older">): { open: (OlderViolation & { ended?: string })[]; past: OlderViolation[] } {
  const past = [...(s.older?.past ?? [])];
  const open = olderOpen(s).map((o) => {
    const i = past.findIndex((p) => o.n === 1 && p.n === 1 && !!o.from && !!p.to && p.contaminant === o.contaminant && p.from?.slice(0, 7) === o.from.slice(0, 7));
    return i < 0 ? o : { ...o, ended: past.splice(i, 1)[0].to ?? undefined };
  });
  return { open, past };
}

/** Lines that would read the same become one that says how many times EPA's file has it. The count of violations stays whole. */
function foldSame(lines: VioLine[]) {
  const out = new Map<string, VioLine>();
  for (const l of lines) {
    // What the reader sees: the name, the months, the run and whether it's marked resolved. Not the rule or the exact day.
    const odd = l.end !== null && l.end < l.begin;
    const k = [l.contaminant, l.kind, l.begin.slice(0, 7), odd ? "odd" : (l.end ?? "").slice(0, 7), l.quarters, l.fromStart, l.limit, l.kind === "past" && l.resolved, !!l.disputed].join("|");
    const seen = out.get(k);
    if (!seen) out.set(k, { ...l });
    else {
      seen.level = joinLevels([seen, l]);
      seen.count += l.count;
      seen.same += l.same;
      if (l.begin < seen.begin) seen.begin = l.begin;
    }
  }
  return [...out.values()];
}

const monthsOf = (day: string) => Number(day.slice(0, 4)) * 12 + Number(day.slice(5, 7)) - 1;

/** Open, or running to the newest quarter on record: what a person should ask about today, the most urgent first. */
export function currentViolations(list: Violation[], newest: string | null) {
  return violationLines(list, newest).filter((l) => l.kind !== "past");
}
