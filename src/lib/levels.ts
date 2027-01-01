// The level behind a violation of a measured limit, for the end of its line: "(6 to 7 pCi/L, limit 5)". pipeline/levels.py puts the numbers in the data
// and leaves out any it can't be sure of, with a letter for why. Nothing here guesses or converts.
import table from "../../content/violation-limits.json";
import type { Level } from "./types";

type T = (k: string, p?: Record<string, string | number>) => string;
type Limit = { limit: number; unit: string; was?: number; year?: string; year_es?: string };
const LIMITS = table.limits as Record<string, Limit>;
const KEYS = ["lv", "no", "miss", "lu", "lm", "era", "s"] as const;

/** Only the level's own fields, or the step of the rule; undefined for a violation that has neither: a late pipe list or an operator's license, whose names say it all. */
export function levelOf(v: Level): Level | undefined {
  if (v.lv === undefined && !v.no && !v.s) return undefined;
  return Object.fromEntries(KEYS.filter((k) => v[k] !== undefined).map((k) => [k, v[k]])) as Level;
}

/** One level for a line that stands for several violations, each given with how many it stands for. Undefined unless every one has a level or a reason for none. */
export function joinLevels(list: { level?: Level; count: number }[]): Level | undefined {
  if (!list.length || list.some((x) => !x.level)) return undefined;
  const all = list as { level: Level; count: number }[];
  if (all.some((x) => x.level.s)) return { s: [...new Set(all.flatMap((x) => x.level.s ?? []))] };
  const kind = (l: Level) => JSON.stringify([l.lu, l.lm]);
  const having = all.filter((x) => x.level.lv !== undefined);
  // Two units or two limits in one line: the ones there are most of. The rest count as not usable.
  const many = (k: string) => having.filter((x) => kind(x.level) === k).length;
  const top = [...new Set(having.map((x) => kind(x.level)))].sort((a, b) => many(b) - many(a))[0];
  const have = having.filter((x) => kind(x.level) === top);
  if (!have.length) return { no: all.every((x) => x.level.no === all[0].level.no) ? all[0].level.no : "m" };
  const nums = have.flatMap((x) => x.level.lv!);
  const [lo, hi] = [Math.min(...nums), Math.max(...nums)];
  const miss = all.reduce((n, x) => n + (have.includes(x) ? x.level.miss ?? 0 : x.count), 0);
  const eras = new Set(have.map((x) => x.level.era));
  const { lu, lm } = have[0].level;
  return { lv: lo === hi ? lo : [lo, hi], ...(miss ? { miss } : {}), ...(lu !== undefined ? { lu } : {}), ...(lm !== undefined ? { lm } : {}), ...(eras.size > 1 ? { era: "mix" } : have[0].level.era ? { era: have[0].level.era } : {}) };
}

const show = (n: number) => n.toLocaleString("en-US", { maximumFractionDigits: 7 });

/** Steps that a system has to take, apart from what its tests find. */
const MISSED = ["plan", "install", "pipes", "tell", "check", "fix", "startup", "report", "change", "filter", "defect", "cover"];

/** Why a line has no level: which step of the rule it was. The missed steps come together, after "a missed step, not a test result". */
function stepWords(steps: string[], t: T): string {
  const missed = steps.filter((s) => MISSED.includes(s)).map((s) => t(`st_${s}`));
  const rest = steps.filter((s) => !MISSED.includes(s)).map((s) => t(`st_${s}`));
  return [...(missed.length ? [t(missed.length > 1 ? "st_missed_many" : "st_missed", { what: missed.join("; ") })] : []), ...rest].join("; ");
}

/** The words for a level, without the parentheses. n: how many violations the line stands for. Null where a level doesn't apply. */
export function levelWords(contaminant: string, l: Level | undefined, n: number, t: T, lang: "en" | "es"): string | null {
  if (!l) return null;
  if (l.s) return stepWords(l.s, t);
  const limit = LIMITS[contaminant];
  if (l.lv === undefined) return l.no === "l" && limit ? t("lv_no_l_limit", { l: show(limit.limit), u: limit.unit }) : t(`lv_no_${l.no}`);
  const unit = l.lu ?? limit?.unit ?? "";
  const v = `${Array.isArray(l.lv) ? t("lv_range", { a: show(l.lv[0]), b: show(l.lv[1]) }) : show(l.lv)}${unit && ` ${unit}`}`;
  const year = (lang === "es" ? limit?.year_es : undefined) ?? limit?.year ?? "";
  const said =
    contaminant === "pH" ? t("lv_ph", { v })
      : l.lm === null ? t("lv_unknown", { v })
      : l.lm !== undefined ? t("lv_limit_state", { v, l: show(l.lm) })
        : !limit ? t("lv_unknown", { v })
          : unit !== limit.unit ? t("lv_other_unit", { v, l: show(limit.limit), u: limit.unit })
            : l.era && limit.was ? t(l.era === "old" ? "lv_limit_then" : "lv_limit_both", { v, l: show(limit.limit), was: show(limit.was), year })
              : t("lv_limit", { v, l: show(limit.limit) });
  return l.miss ? `${said}, ${t("lv_miss", { m: l.miss, n })}` : said;
}

/** The keys that say what the units on these lines stand for. */
export function unitKeys(lines: { contaminant: string; level?: Level }[]): string[] {
  const used = new Set(lines.flatMap(({ contaminant, level: l }) => (l && (l.lv !== undefined || l.no === "l") ? [l.lu ?? LIMITS[contaminant]?.unit, l.lu && l.lm === undefined ? LIMITS[contaminant]?.unit : undefined] : [])));
  return [["ppb", "lv_unit_ppb"], ["ppt", "lv_unit_ppt"], ["mg/L", "lv_unit_mgl"], ["pCi/L", "lv_unit_pci"], ["MFL", "lv_unit_mfl"]].filter(([u]) => used.has(u)).map(([, k]) => k);
}

/** A line with its level at the end, inside the parentheses the line already ends with, if it does. */
export function withLevel(line: string, words: string | null): string {
  if (!words) return line;
  return line.endsWith(")") ? `${line.slice(0, -1)}; ${words})` : `${line} (${words})`;
}
