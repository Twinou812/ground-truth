"use client";
import { Fragment, useEffect, useRef, useState } from "react";
import { niceName } from "@/lib/names";
import { contaminantName, hasSpanish, violationFor, violationStart } from "@/lib/contaminants";
import { adviceLines, noticeAbove, pointsUp, yearlyAir } from "@/lib/headlines";
import { type Action, cardsFor, housingShown, isOutage, leadAbove, needsLook, pfasOver, topActions, wellRisky } from "@/lib/actions";
import { FISH_CARDS, fishLineKey, fishState } from "@/lib/fish";
import { currentViolations, isPipeList, isStaffing, olderOpen, olderRecord, plainWords, recordsReach, stateLines, violationLines, weightiestFirst, type VioLine } from "@/lib/violations";
import { hasWords, joinList, orList, pct, type Lang } from "@/lib/i18n";
import { ADVICE_URL, boxedFor, limitGroups, type LimitItem, READ } from "@/lib/limits";
import { leadKept, leadMore, leadOther, leadResult } from "@/lib/lead";
import { communityIntro, leadActionLevel, MILES_CLOSE, MILES_DATA_CENTERS, MILES_NEARBY, wellsOver, type NamedSystem, type Report } from "@/lib/lookup";
import { toPart } from "@/lib/steps";
import { epaIsOlder, epaOlder, ownParts, rowsFor, testLimits, testLine, type TestPart } from "@/lib/tests";
import { noPhone, stateInfo, stateName, recordsGap, tribalOverseer, whoseCopy } from "@/lib/states";
import { higherPart, namedPart } from "@/lib/ratings";
import type { FilesDiffer, OlderViolation, Level, PartRating, StateNote, WaterSystem } from "@/lib/types";
import { levelOf, levelWords, unitKeys, withLevel } from "@/lib/levels";
import { fullDate, monthSpan, monthYear } from "@/lib/dates";
import { SourceLink } from "./SourceLink";
import { CardDisclosure } from "./CardDisclosure";
import { useDocTitle, useLang } from "./LangProvider";
import { ReadAloud } from "./ReadAloud";
import { SaveState, SaveTop } from "./SaveState";
import { LooseCards, TermsProvider, Words } from "./Terms";
import { BASES } from "@/lib/bases";
import { sellsOn, WHOLESALERS } from "@/lib/wholesalers";
import { chance, dataCenterName, pounds } from "@/lib/say";
import { asName } from "@/lib/terms";

const NRI_ES: Record<string, string> = {
  "very high": "muy alto",
  "relatively high": "relativamente alto",
  "relatively moderate": "relativamente moderado",
  "relatively low": "relativamente bajo",
  "very low": "muy bajo",
  "no rating": "sin calificación",
  "not applicable": "no aplica",
  "insufficient data": "datos insuficientes",
};

// Buttons in the report: big enough to tap, with a border that shows against the page.
const btn = "min-h-12 rounded-full border-2 border-stone-600 bg-white px-5 py-2 text-lg font-semibold";

/** "2023-04" → "April 2023" (or "abril de 2023"). Anything else is shown as it is. */

type SrcKind = "reported" | "worked" | "model" | "self";
/** One quiet line under a figure: who reported it, or that we worked it out
 * from whose data, and the date of our copy. Kept short so it doesn't distract. */
function SourceLine({ kind, who, layer, report, pick, fallback }: { kind: SrcKind; who: string; layer: string; report: Report; pick?: RegExp; fallback?: string }) {
  const { t, lang } = useLang();
  const m = report.meta?.[layer];
  const pulled = m?.sources?.map((x) => x.pulled).find((x) => typeof x === "string" && /^\d{4}-\d{2}/.test(x)) ?? m?.built ?? m?.date_built ?? null;
  // A layer can hold several sources (the hazards layer has CDC, FEMA and Census),
  // so `pick` chooses this figure's own source. With no match there is no link,
  // because a link to another agency's page would be wrong.
  const url = m?.sources
    ?.map((x) => x.url)
    .find((x) => typeof x === "string" && /^https:\/\//.test(x) && (!pick || pick.test(x))) ?? fallback;
  const words = t(`src_${kind}`, { who: t(who) });
  return (
    <p className="text-base text-stone-600">
      {url ? (
        <a href={url} target="_blank" rel="noopener noreferrer" className="underline">
          {words}
        </a>
      ) : (
        words
      )}
      {pulled ? ` ${t("src_copy", { date: monthYear(pulled, lang) })}` : ""}
    </p>
  );
}

/** "5125550100" → "(512) 555-0100" for reading; the link keeps the digits. */
function showPhone(p: string) {
  const d = p.replace(/^\+?1/, "");
  return /^\d{10}$/.test(d) ? `(${d.slice(0, 3)}) ${d.slice(3, 6)}-${d.slice(6)}` : p;
}

/** How long an open violation has lasted, in plain words. */
function howLongSince(begin: string, t: (k: string, p?: Record<string, string | number>) => string) {
  const b = new Date(begin);
  const e = new Date();
  if (Number.isNaN(b.getTime()) || Number.isNaN(e.getTime()) || e < b) return null;
  const months = (e.getFullYear() - b.getFullYear()) * 12 + (e.getMonth() - b.getMonth());
  if (months < 1) return t("dur_lt_month");
  if (months < 24) return months === 1 ? t("dur_month") : t("dur_months", { n: months });
  return t("dur_years", { n: Math.floor(months / 12) });
}

/** What the record says about a violation that EPA has closed, in plain words. It never says fixed: see violations.ts.
 * apart: the step of the rule is left out, because StepLine gives it on a line of its own. */
function closedLine(l: VioLine, t: (k: string, p?: Record<string, string | number>) => string, lang: "en" | "es", apart = false) {
  if (l.end !== null && l.end < l.begin) return t("vio_odd", { date: monthYear(l.begin, lang) });
  const p = { when: monthSpan(l.begin, l.end ?? l.begin, lang), n: l.quarters };
  const what = l.limit ? "over" : "rule";
  const level = apart && l.level?.s ? null : levelWords(l.contaminant, l.level, l.count, t, lang);
  if (l.ahead) return withLevel(t(`vio_${what}_ahead`, p), level);
  const row = l.quarters > 1 ? t(l.fromStart ? "vio_row_start" : "vio_row", p) : "";
  const base = l.quarters > 1 ? t(`vio_${what}_every`, p) : t(`vio_${what}`, p);
  if (l.kind === "now") return withLevel(`${base}, ${t("vio_newest")}${row}`, level);
  return `${withLevel(`${base}${row}`, level)}${l.resolved ? `. ${t("vio_resolved")}` : ""}`;
}

/** An open line about the operator's license: which months EPA's file has it for. Not how long it has lasted, because one record can cover one month. */
function staffLine(l: VioLine, t: ReturnType<typeof useLang>["t"], lang: Lang) {
  const last = l.lastBegin ?? l.begin;
  return t(l.count > 1 ? "staff_open_many" : "staff_open", { n: l.count, from: monthYear(l.begin, lang), to: monthYear(last, lang) });
}

/** Which step of the rule a violation was about, on a line of its own under the violation. In parentheses it made lines of a hundred words. */
function StepLine({ level }: { level?: Level }) {
  const { t, lang } = useLang();
  const words = level?.s && levelWords("", level, 1, t, lang);
  return words ? <>{" "}<span data-step className="block text-stone-700">{words.charAt(0).toUpperCase() + words.slice(1)}.</span></> : null;
}
/** An end date before the start: the line says only that, without a level or a step. */
const odd = (l: VioLine) => l.kind !== "open" && l.end !== null && l.end < l.begin;

/** What the end dates can and can't tell, for the lines shown. */
function ViolationNotes({ lines, newest }: { lines: VioLine[]; newest: string | null }) {
  const { t, lang } = useLang();
  const to = newest && recordsReach(lines, newest);
  return (
    <>
      {lines.some((l) => l.kind === "now") && newest && <p>{to ? t("vio_note_now", { to: monthYear(to, lang) }) : t("vio_note_now_some")}</p>}
      {lines.some((l) => l.kind === "past") && <p className="text-stone-700">{t("vio_note_past")}</p>}
      {lines.some((l) => isPipeList(l.contaminant)) && <p><Words>{t("pipe_list_note")}</Words></p>}
    </>
  );
}

/** Where the levels on the lines come from and what they are: once under a system's lines. */
function LevelNote({ lines, date }: { lines: { contaminant: string; level?: Level }[]; date: string | null }) {
  const { t, lang } = useLang();
  if (!date || !lines.some((l) => l.level && !l.level.s)) return null;
  return <p data-level-note className="text-stone-700"><Words>{[t(lines.some((l) => l.level?.lv !== undefined) ? "lv_note" : "lv_note_none", { date: fullDate(date, lang) ?? "" }), ...unitKeys(lines).map((k) => t(k))].join(" ")}</Words></p>;
}

/** What a rule's name or EPA's word means, in plain words: once for each, under the lines that name it. */
function PlainNotes({ names }: { names: string[] }) {
  const { t } = useLang();
  const has = new Set(names.map(plainWords));
  return (
    <>
      {has.has("swt") && <p>{t("swt_note")}{names.some((x) => /long term 2/i.test(x)) && <> <Words>{t("swt_note_lt2")}</Words></>} {t("swt_note_ask")}</p>}
      {has.has("toc") && <p><Words>{t("toc_note")}</Words></p>}
      {has.has("gwr") && <p>{t("gwr_note")}</p>}
      {has.has("lcr") && <p data-lcr-note><Words>{t("lcr_note")}</Words></p>}
    </>
  );
}

/** The lines that show: the first few, and the pipe list and the operator license always, so neither is one of "3 more" without its name. */
const shownLines = (lines: VioLine[], max: number) => lines.filter((l, i) => i < max || isPipeList(l.contaminant) || isStaffing(l.contaminant));

/** A system's violations, one line per run of quarters. */
function ViolationList({ lines, max }: { lines: VioLine[]; max: number }) {
  const { t, lang } = useLang();
  const first = shownLines(lines, max);
  const rest = lines.filter((l) => !first.includes(l));
  return (
    <>
      <ul className="list-disc space-y-2 pl-6">
        {first.map((l, i) => (
          <li key={i}>
            {isPipeList(l.contaminant) ? <Words>{t("pipe_list")}</Words> : <VioName name={l.contaminant} open={l.kind === "open"} />}
            {l.kind === "open" && isStaffing(l.contaminant) ? (
              <>: <strong>{staffLine(l, t, lang)}</strong></>
            ) : l.kind === "open" ? (
              <>
                {" "}({monthYear(l.begin, lang)}):{" "}
                <strong>{l.disputed ? t("violation_disputed") : howLongSince(l.begin, t) ? t("violation_open_for", { dur: howLongSince(l.begin, t) ?? "" }) : t("violation_open")}</strong>
                {l.level && !l.level.s && ` (${levelWords(l.contaminant, l.level, l.count, t, lang)})`}
              </>
            ) : (
              <>: {l.kind === "now" ? <strong>{closedLine(l, t, lang, true)}</strong> : closedLine(l, t, lang, true)}</>
            )}
            {l.same > 1 && <span className="text-stone-700">{l.kind === "past" && closedLine(l, t, lang, true).endsWith(".") ? " " : ". "}{t("vio_times", { n: l.same })}</span>}
            {!odd(l) && !(l.kind === "open" && isStaffing(l.contaminant)) && <StepLine level={l.level} />}
          </li>
        ))}
      </ul>
      {rest.length > 0 && <p>{t("violations_more", { n: rest.reduce((n, l) => n + l.count, 0) })}</p>}
    </>
  );
}

/** The name of what a violation is about, marked as English for a screen reader when it has no Spanish one. */
function VioName({ name, open = false }: { name: string; open?: boolean }) {
  const { lang } = useLang();
  const only = lang === "es" && !hasSpanish(name) ? "en" : undefined;
  return <span lang={only}><Words lang={only}>{violationStart(name, lang, open)}</Words></span>;
}

/** What the state's own yearly reports list and EPA's file doesn't have: its own block, with the state named as the source and each report's link. */
function StateViolations({ system, state }: { system: Pick<WaterSystem, "state_reports" | "state">; state: string }) {
  const { t, lang } = useLang();
  const lines = stateLines(system);
  const r = system.state_reports;
  if (!r || !lines.length) return null;
  const has = (x: RegExp) => lines.some((l) => x.test(l.contaminant));
  const one = r.violations.length === 1;
  return (
    <div data-state-reports className="space-y-3">
      <p className="font-semibold">{t(r.other_kind ? "state_vio_head_kind" : one ? "state_vio_head_one" : "state_vio_head", { n: r.violations.length, state: stateName(system.state ?? state, lang) })}</p>
      <ul className="list-disc space-y-2 pl-6">
        {lines.map((l, i) => (
          <li key={i}><VioName name={l.contaminant} />: {l.end ? closedLine(l, t, lang, true) : t("state_vio_no_end", { date: monthYear(l.begin, lang) })}{l.end && !odd(l) && <StepLine level={l.level} />}</li>
        ))}
      </ul>
      <p>{t(r.notice ? (one ? "state_vio_note_notice_one" : "state_vio_note_notice") : one ? "state_vio_note_one" : "state_vio_note")}{lines.some((l) => l.limit && !l.level) && ` ${t(one ? "state_vio_no_level_one" : "state_vio_no_level")}`}</p>
      {has(/^groundwater rule/i) && <p className="text-stone-700">{t("state_vio_gwr")}</p>}
      {has(/^e\. coli/i) && <p className="text-stone-700"><Words>{t("state_vio_ecoli")}</Words></p>}
      {has(/^pfas/i) && <p className="text-stone-700"><Words>{t("state_vio_pfas")}</Words></p>}
      <p className="text-stone-700">
        {t("state_vio_source")}{" "}
        {r.reports.map((x, i) => (
          <span key={x.year}>
            {i > 0 && ", "}
            <a href={x.url} target="_blank" rel="noopener noreferrer" className="font-semibold underline">{t(x.dated ? "state_vio_report_dated" : "state_vio_report", { year: x.year, date: monthYear(x.dated, lang) })}<span className="sr-only"> {t("new_tab")}</span></a>
          </span>
        ))}.
      </p>
    </div>
  );
}

/** Where EPA's two public files say something different about a violation: one line for each, with what each file says and its date. */
function DiffersLines({ list }: { list?: FilesDiffer[] }) {
  const { t, lang } = useLang();
  if (!list?.length) return null;
  const link = (href: string, k: "differs_link" | "differs_link_2") => <a href={href} target="_blank" rel="noopener noreferrer" className="font-semibold underline">{t(k)}<span className="sr-only"> {t("new_tab")}</span></a>;
  return (
    <>
      {list.map((d, i) => (
        <p key={i} data-differs className="text-stone-700">
          <VioName name={d.contaminant} />: {t(d.kind === "real" ? "differs_real" : d.says === "Unaddressed" ? "differs_unaddressed" : d.says === "Resolved" ? "differs_resolved" : "differs_status", { when: d.end ? monthSpan(d.begin, d.end, lang) : "", from: monthYear(d.begin, lang), to: d.end ? fullDate(d.end, lang) ?? "" : "", says: d.says, pulled: fullDate(d.pulled, lang) ?? "", read: fullDate(d.read, lang) ?? "" })}
        </p>
      ))}
      <p>{link("https://echo.epa.gov/tools/data-downloads/sdwa-download-summary", "differs_link")} · {link("https://www.epa.gov/DWdata/sdwis-federal-reporting-services-data-dictionary", "differs_link_2")}</p>
    </>
  );
}

/** What EPA's file still has open from before the five years a report lists. Never "over the limit today": open is about the file. */
function OlderOpenList({ list, since }: { list: (OlderViolation & { ended?: string })[]; since: string }) {
  const { t, lang } = useLang();
  if (!list.length) return null;
  return (
    <>
      <p className="font-semibold">{t("older_open_head", { since })}</p>
      <ul className="list-disc space-y-2 pl-6">
        {list.map((v, i) => (
          <li key={i}>
            <VioName name={v.contaminant} open />: <strong>{!v.from ? t("older_open_undated") : t(v.n > 1 ? "older_open_many" : "older_open_one", { n: v.n, date: monthYear(v.from, lang) })}</strong>
            {levelOf(v) && !v.s && ` (${levelWords(v.contaminant, levelOf(v), v.n, t, lang)})`}
            {v.ended && <>. {t("older_open_twin", { date: monthYear(v.ended, lang) })}</>}
            <StepLine level={levelOf(v)} />
          </li>
        ))}
      </ul>
    </>
  );
}

/** How many of the older violations that aren't open stand in the quiet line. With more, the rest fold under it. */
const OLDER_SHOWN = 3;
/** Violations from before the five years a report lists that EPA's file has closed or archived: a short quiet list with the dates, the newest first. */
function OlderLine({ list, since }: { list: OlderViolation[]; since: string }) {
  const { t, lang } = useLang();
  if (!list.length) return null;
  const what = (v: OlderViolation) => withLevel(when(v), v.s ? null : levelWords(v.contaminant, levelOf(v), v.n, t, lang));
  const when = (v: OlderViolation) => {
    if (!v.from) return t(v.limit ? "older_over_undated" : "older_rule_undated");
    const p = { when: monthSpan(v.from, v.to ?? v.from, lang), n: v.n };
    return v.limit ? t((v.runs ?? 1) > 1 ? "older_over_times" : "vio_over", p) : t(v.n > 1 ? "older_rule_many" : "vio_rule", p);
  };
  const row = (v: OlderViolation, i: number) => (
    <li key={i}>
      <VioName name={v.contaminant} />: {what(v)}
      <StepLine level={levelOf(v)} />
    </li>
  );
  return (
    <>
      <div className="space-y-2 text-stone-700">
        <p>{t("older_lead", { since })}</p>
        <ul className="list-disc space-y-2 pl-6">{(list.length > OLDER_SHOWN ? weightiestFirst(list) : list).slice(0, OLDER_SHOWN).map(row)}</ul>
      </div>
      {list.length > OLDER_SHOWN && (
        <details data-section className="text-stone-700">
          <summary className="min-h-12 cursor-pointer font-semibold">{t("older_all", { n: list.length, since })}</summary>
          <ul className="list-disc space-y-2 pl-6">{list.map(row)}</ul>
        </details>
      )}
    </>
  );
}

/** The end of the wording key for each kind of Census area of tribal land. */
const LAND_WORDS: Record<string, string> = { "statistical area": "_stat", "native village area": "_village", "home land": "_home" };
/** Who to ask about a system on tribal land. */
const OVERSEER_URL = {
  nnepa: "https://navajoepa.org/public-water-systems-supervision-program",
  epa: "https://www.epa.gov/tribaldrinkingwater/regional-tribal-drinking-water-coordinators",
};
/** False where FEMA says a hazard doesn't apply here or couldn't be rated. */
const rated = (r?: { rating: string } | null) => !!r?.rating && !/not applicable|no rating|insufficient/i.test(r.rating);
/** Systems with something to look at that show in full. Past this many they fold, still marked, so the page isn't a wall. */
const FULL_FLAGGED = 4;
/** A list of names longer than this gets a box to search it. */
const LONG_LIST = 12;
/** The kinds of radioactivity named in a system's violations, for the plain-words list under them. */
const radTerms = (vs: { contaminant: string }[]) =>
  [["rad_uranium", /uranium/i], ["rad_radium", /radium/i], ["rad_alpha", /gross alpha/i]].flatMap(([k, re]) => (vs.some((v) => (re as RegExp).test(v.contaminant)) ? [k as string] : []));
/** "This water system", not "these", over a list with one name in it. */
const one = (key: string, list: unknown[]) => (list.length === 1 ? `${key}_1` : key);
/** "_0", "_1" or "": which wording fits a count. */
const count = (x: number) => (x === 0 ? "_0" : x === 1 ? "_1" : "");

/** A list of places: six in view, and the rest folded under one line that says how many. */
function Nearest({ children }: { children: React.ReactNode[] }) {
  const { t } = useLang();
  const ul = (rows: React.ReactNode[]) => <ul className="list-disc pl-6 space-y-2">{rows}</ul>;
  return (
    <>
      {ul(children.slice(0, 6))}
      {children.length > 6 && (
        <details data-section>
          <summary className="min-h-12 cursor-pointer font-semibold">{t("nearby_more", { n: children.length - 6 })}</summary>
          <div className="pt-2">{ul(children.slice(6))}</div>
        </details>
      )}
    </>
  );
}

function Section({
  id,
  title,
  tone = "plain",
  flag,
  summary,
  children,
}: {
  id: string;
  title: string;
  tone?: "act" | "plain";
  flag?: string;
  /** One line that says what's inside, shown while the section is folded. */
  summary?: string;
  children: React.ReactNode;
}) {
  return (
    <section
      id={id}
      className="scroll-mt-4 rounded-2xl border-2 border-stone-300 bg-white"
    >
      {/* Every section starts folded and looks the same, so the eye goes to
          "Things you can do this week" first. A section that needs a look
          says so in words, here and in the side menu. */}
      <details data-section className="group">
        <summary className="flex min-h-12 cursor-pointer list-none items-start gap-3 p-5 sm:p-6 [&::-webkit-details-marker]:hidden">
          <span
            aria-hidden="true"
            className="inline-flex h-11 w-11 flex-none items-center justify-center rounded-full border-2 border-stone-400 text-3xl leading-none transition-transform group-open:rotate-90 print:hidden"
          >
            ▸
          </span>
          <span className="flex-1">
            <h2 className="text-2xl font-bold"><Words title>{title}</Words></h2>
            {/* Says it in words too, so the warning doesn't rely on color alone. */}
            {tone === "act" && flag && (
              <span className="mt-2 inline-block rounded-lg border-2 border-amber-700 bg-white px-3 py-1 text-lg font-semibold text-amber-900">
                <span aria-hidden="true">! </span>
                {flag}
              </span>
            )}
            {summary && (
              <span data-no-read className="mt-1 block text-lg text-stone-700 group-open:hidden">
                <Words title>{summary}</Words>
              </span>
            )}
          </span>
        </summary>
        <div className="space-y-3 px-5 pb-5 text-lg leading-relaxed sm:px-6 sm:pb-6">{children}</div>
      </details>
    </section>
  );
}

type NavItem = { id: string; title: string; act: boolean };

/** Opens a folded section and brings it into view, for the menu's links. */
function goTo(id: string, from: Element) {
  const sec = document.getElementById(id);
  if (!sec) return;
  toPart(from);
  const d = sec.querySelector("details[data-section]") as HTMLDetailsElement | null;
  if (d) d.open = true;
  sec.scrollIntoView({ block: "start" });
  (sec.querySelector("summary") as HTMLElement | null)?.focus({ preventScroll: true });
}

function setAll(open: boolean) {
  document.querySelectorAll<HTMLDetailsElement>("#gt-report details[data-section]").forEach((d) => (d.open = open));
}

function SectionMenu({
  items,
  t,
  side,
}: {
  items: NavItem[];
  t: (k: string, p?: Record<string, string | number>) => string;
  side?: boolean;
}) {
  const links = (
    <ul className="space-y-1">
      {items.map((it) => (
        <li key={it.id}>
          <a
            href={`#${it.id}`}
            onClick={(e) => {
              e.preventDefault();
              goTo(it.id, e.currentTarget);
            }}
            className="flex min-h-11 items-center gap-2 rounded-lg px-2 py-1 text-lg underline-offset-4 hover:bg-stone-100 hover:underline"
          >
            <span className="flex-1"><Words title>{it.title}</Words></span>
            {it.act && (
              <span className="rounded border-2 border-amber-700 bg-white px-1 text-sm font-semibold text-amber-900">
                <span aria-hidden="true">!</span>
                <span className="sr-only">{t("needs_look")}</span>
              </span>
            )}
          </a>
        </li>
      ))}
    </ul>
  );
  const allButtons = (
    <div className="mt-3 flex flex-wrap gap-2">
      <button type="button" onClick={() => setAll(true)} className="min-h-11 rounded-full border-2 border-stone-600 bg-white px-4 text-base font-semibold">
        {t("open_all")}
      </button>
      <button type="button" onClick={() => setAll(false)} className="min-h-11 rounded-full border-2 border-stone-600 bg-white px-4 text-base font-semibold">
        {t("close_all")}
      </button>
    </div>
  );
  if (!side)
    return (
      // Phones and smaller screens: a menu that folds away at the top.
      <details className="rounded-2xl border-2 border-stone-300 bg-white xl:hidden print:hidden" data-no-read>
        <summary className="min-h-12 cursor-pointer px-5 py-3 text-lg font-semibold">{t("jump_to")}</summary>
        <nav aria-label={t("jump_to")} className="px-3 pb-4">
          {links}
          {allButtons}
        </nav>
      </details>
    );
  // Wide screens: the same menu stays beside the report.
  return (
      <nav aria-label={t("jump_to")} className="hidden xl:block print:hidden" data-no-read>
        <div className="sticky top-4">
          <p className="mb-2 text-lg font-bold">{t("on_this_page")}</p>
          {links}
          {allButtons}
        </div>
      </nav>
  );
}

/** The names of systems a report doesn't show in full. The ones with violations come first, with what's on record; a long
 * list of the rest folds, with a box to find the name on a water bill. */
function NamesList({ list, lines, since, newest, readOn, levelsRead, report }: { levelsRead: string | null; report: Report; list: NamedSystem[]; lines: (x: NamedSystem) => VioLine[]; since: string | null; newest: string | null; readOn: string | null }) {
  const { t, lang } = useLang();
  const [find, setFind] = useState("");
  const named = (x: NamedSystem) => `${niceName(x.name)}${x.state ? ` (${stateName(x.state, lang)})` : ""}`;
  const { notes, advice } = report;
  const onRecord = (x: NamedSystem) => x.violations_5y.length > 0 || olderOpen(x).length > 0;
  const marked = (x: NamedSystem) => !!advice[x.pwsid] || onRecord(x) || !!x.state_reports;
  // The ones with advice on what to drink come first.
  const withV = list.filter(marked).sort((a, b) => Number(!!advice[b.pwsid]) - Number(!!advice[a.pwsid]));
  const clean = list.filter((x) => !marked(x));
  const past = (x: NamedSystem) => since && <OlderLine list={x.older?.past ?? []} since={since} />;
  const long = list.length > LONG_LIST;
  const words = find.toLowerCase().split(/\s+/).filter(Boolean);
  const hit = (x: NamedSystem) => words.every((w) => `${x.name} ${niceName(x.name)}`.toLowerCase().includes(w));
  const flagged = words.length ? withV.filter(hit) : withV;
  const rest = words.length ? clean.filter(hit) : clean;
  const bare = (
    <ul className="list-disc space-y-2 pl-6">
      {rest.map((x) => (
        <li key={x.pwsid} data-term-block>
          {named(x)}
          {past(x)}
          <SystemNotes notes={notes} pwsid={x.pwsid} />
        </li>
      ))}
    </ul>
  );
  const gap = rest.map((x) => recordsGap(x.pwsid)).find(Boolean);
  const some = gap ? t("gap_names", { n: rest.length, state: stateName(gap, lang) }) : t(since ? "water_missing_clean_since" : "water_missing_clean", { n: rest.length, since: since ?? "" });
  const gapFlagged = flagged.filter(onRecord).map((x) => recordsGap(x.pwsid)).find(Boolean);
  const copy = <p>{t(whoseCopy(rest.map((x) => x.pwsid)))}</p>;
  return (
    <>
      {long && (
        <label className="block space-y-1 print:hidden" data-no-read>
          <span className="font-semibold">{t("water_filter")}</span>
          <input
            type="search"
            value={find}
            onChange={(e) => setFind(e.target.value)}
            autoComplete="off"
            className="block min-h-12 w-full rounded-xl border-2 border-stone-600 bg-white px-4 py-2 text-lg"
          />
        </label>
      )}
      {long && words.length > 0 && flagged.length + rest.length === 0 && <p role="status">{t("water_filter_none")}</p>}
      {flagged.length > 0 && (
        <>
          {flagged.some(onRecord) && <p>{t(since && !list.some((x) => x.older) ? "water_missing_marked_since" : "water_missing_marked", { since: since ?? "" })}</p>}
          <ul className="list-disc space-y-2 pl-6">
            {flagged.map((x) => (
              <li key={x.pwsid} data-term-block>
                {named(x)}
                {advice[x.pwsid] && <strong className="block text-amber-900">{t("needs_look")}</strong>}
                <div className="space-y-2 pb-3 pt-1">
                  <AdviceLines report={report} pwsid={x.pwsid} />
                  {since && <OlderOpenList list={olderOpen(x)} since={since} />}
                  <ViolationList lines={lines(x)} max={3} />
                  <DiffersLines list={x.differs} />
                  {past(x)}
                  {!onRecord(x) && <NoneOnRecord report={report} pwsid={x.pwsid} since={since} />}
                  <StateViolations system={x} state={report.state} />
                  <SystemNotes notes={notes} pwsid={x.pwsid} />
                </div>
              </li>
            ))}
          </ul>
          {gapFlagged && <p>{t("gap_more", { state: stateName(gapFlagged, lang) })}</p>}
          {flagged.some((x) => olderOpen(x).length > 0) && <p className="text-stone-700">{t("older_open_note")}</p>}
          <ViolationNotes lines={flagged.flatMap((x) => shownLines(lines(x), 3))} newest={newest} />
          {flagged.some((x) => x.envirofacts) && <p className="text-stone-700">{readOn && !flagged.some((x) => x.envirofacts && x.state) ? t("vio_envirofacts_some_read", { date: fullDate(readOn, lang) }) : t("vio_envirofacts_some")}</p>}
          <LevelNote lines={flagged.flatMap((x) => [...shownLines(lines(x), 3), ...olderOpen(x).map((v) => ({ contaminant: v.contaminant, level: levelOf(v) }))])} date={levelsRead} />
          <PlainNotes names={flagged.flatMap((x) => [...shownLines(lines(x), 3), ...olderOpen(x)].map((l) => l.contaminant))} />
        </>
      )}
      {rest.length > 0 &&
        (long && !words.length ? (
          <details data-section>
            <summary className="min-h-12 cursor-pointer font-semibold">{withV.length ? some : t("water_missing_show", { n: rest.length })}</summary>
            <div className="space-y-2 pt-2">
              {gap && !withV.length && <p>{some}</p>}
              {(withV.length > 0 || gap) && copy}
              {bare}
            </div>
          </details>
        ) : (
          <>
            {(flagged.length > 0 || gap) && <><p>{some}</p>{copy}</>}
            {bare}
          </>
        ))}
    </>
  );
}

/** One part of a water system's record, under its own small heading, so the parts don't run together. */
function RecordPart({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div data-record-part className="space-y-3">
      <h4 className="border-b border-stone-300 pb-1 text-lg font-bold text-emerald-900"><Words title>{title}</Words></h4>
      {children}
    </div>
  );
}

type SectionName = Report["notes"][number]["section"];
/** One of the state's own lines, with its link. The section on fish ends with a link to the state's list, so a note from that list doesn't have it too (linked). */
function NoteText({ note, linked = true }: { note: StateNote; linked?: boolean }) {
  const { t, lang } = useLang();
  return (
    <p>
      <Words>{note[lang]}</Words>
      {note.url && linked && (
        <>
          {" "}
          <a href={note.url} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
            {note.link?.[lang] ?? t("link_more")}
            <span className="sr-only"> {t("new_tab")}</span>
          </a>
        </>
      )}
    </p>
  );
}
/** A note with advice, one that sends the reader to the box above the list, or one marked first comes first in a system's record. */
const leads = (x: StateNote) => !!x.advice || !!x.first || pointsUp(x);
/** What the state's file says about one water system, inside that system's record, under the rest of it. */
function SystemNotes({ notes, pwsid }: { notes: StateNote[]; pwsid: string }) {
  return <>{notes.filter((x) => x.systems?.includes(pwsid) && !leads(x)).map((x, i) => <NoteText key={i} note={x} />)}</>;
}
/** First in the record of a system our own notes give advice on: the advice, or one line that says it's in the box above. */
function AdviceLines({ report, pwsid }: { report: Report; pwsid: string }) {
  const { t } = useLang();
  const own = report.notes.filter((x) => x.systems?.includes(pwsid) && leads(x));
  return (
    <>
      {report.advice[pwsid]?.where === "box" && !own.some(pointsUp) && <p>{t("advice_in_box")}</p>}
      {own.map((x, i) => <NoteText key={i} note={x} />)}
    </>
  );
}
/** Results newer than EPA's file, newest first, with their source. EPA's older word on the same thing follows them. */
function NewerRows({ report, pwsid, part, level }: { report: Report; pwsid: string; part: TestPart; /** The action level, for lead. */ level?: number }) {
  const { t, lang } = useLang();
  const x = report.local?.tests?.[pwsid], rows = rowsFor(x, part);
  if (!x || !rows.length) return null;
  const limits = part !== "lead" && part !== "pfas" ? testLimits(rows, pwsid, t, lang) : part === "pfas" ? x.pfas_limit?.[lang] : null;
  const v = part === "lead" && typeof rows[0].v === "number" ? rows[0].v : null;
  return (
    <div data-newer-tests={part} className="space-y-3">
      <p><Words>{t("nt_head", { by: x.by?.[lang] ?? t("nt_by") })}</Words></p>
      <ul className="list-disc space-y-1 pl-6">
        {rows.map((r, i) => {
          const { when, said } = testLine(r, t, lang);
          return <li key={i}><strong>{when}:</strong> <Words>{said}</Words>{i === 0 && v !== null && level !== undefined && <> {v > level ? <strong><Words>{t("nt_over_lead", { level })}</Words></strong> : <Words>{t(v === level ? "nt_at_lead" : "nt_under_lead", { level })}</Words>}</>}</li>;
        })}
      </ul>
      {part === "lead" && <p><Words>{t("nt_note_lead")}</Words></p>}
      {limits && <p className="text-stone-700"><Words>{limits}</Words>{(part === "rad" || part === "arsenic" || part === "dbp") && <> {t("nt_limit_year")}</>}</p>}
      <Credit words={t("nt_source")} url={x.url} />
    </div>
  );
}
/** "No violations", whose record that is, and, where a notice or advice stands above it, where that comes from. */
function NoneOnRecord({ report, pwsid, since }: { report: Report; pwsid: string; since: string | null }) {
  const { t, lang } = useLang();
  const basis = report.advice[pwsid]?.basis;
  const gap = recordsGap(pwsid);
  return (
    <p>
      {gap ? t("gap_none", { since: since ? t("gap_none_since", { since }) : t("gap_none_5y"), state: stateName(gap, lang) }) : <>{since ? t("violations_none_since", { since }) : t("violations_none")} {t(whoseCopy([pwsid]))}</>}
      {report.notices[pwsid] ? <> {t("none_but_notice")}</> : basis && <> <Words>{t("none_but_advice", { from: basis[lang] })}</Words></>}
    </p>
  );
}
/** A line for one city's customers, in a box with its own heading, so nobody reads it as part of the record above it. */
function HeadedNote({ note }: { note: StateNote }) {
  const { lang } = useLang();
  return (
    <div className="space-y-2 rounded-xl border-2 border-stone-300 p-4">
      <h3 className="text-xl font-bold"><Words>{note.heading![lang]}</Words></h3>
      <NoteText note={note} />
    </div>
  );
}
/** Advice with a heading, for one city's or area's customers: it stands above the list of water systems. */
const headed = (x: StateNote) => x.section === "water" && !!x.heading;
/** Everything on what to drink that must not be missed, above the list. */
function AboveList({ report }: { report: Report }) {
  return (
    <>
      <AdviceBox report={report} />
      {report.notes.filter(headed).map((x, i) => <HeadedNote key={i} note={x} />)}
    </>
  );
}
/** Advice in force on a water system here, from the state's own list, above the list of systems: a person may be about to drink it. */
function AdviceBox({ report }: { report: Report }) {
  const { t, lang } = useLang();
  const list = adviceLines(report);
  const limits = limitGroups(report);
  const single = list.length + new Set(limits.flatMap((g) => g.items.map((x) => x.pwsid))).size === 1;
  return list.length + limits.length === 0 ? null : (
    <div data-term-block data-advice className="space-y-3 rounded-xl border-2 border-stone-300 p-4">
      <h3 className="text-xl font-bold">{t(single ? "advice_title_one" : "advice_title")}</h3>
      {list.length > 0 && <p>{t(list.length === 1 ? "advice_who_one" : "advice_who")}</p>}
      {list.length > 0 && <ul className="space-y-4">
        {list.map((f) => (
          <li key={f.key} className="space-y-1">
            <p>
              <strong><Words>{f[lang].one}</Words></strong> <Words>{f[lang].note ?? ""}</Words>
            </p>
            <Credit words={f[lang].source} url={f.url} />
          </li>
        ))}
      </ul>}
      {limits.length > 0 && <Limits report={report} groups={limits} />}
    </div>
  );
}
/** Over a federal limit in EPA's newest records: what to do, once for each of the four, over the systems it is for. */
function Limits({ report, groups }: { report: Report; groups: ReturnType<typeof limitGroups> }) {
  const { t, lang } = useLang();
  const all = groups.flatMap((g) => g.items);
  const office = stateInfo(report.state).waterOffice;
  const made = (report.meta?.water as { over?: { epa_file_made?: string } } | undefined)?.over?.epa_file_made;
  const tel = (n: string) => <a href={`tel:${n}`} className="font-semibold underline whitespace-nowrap">{showPhone(n)}</a>;
  const row = (what: string, x: LimitItem) => (
    <li key={x.pwsid} data-limit={x.pwsid}>
      <strong>{x.name}</strong>: {x.v !== undefined && `${t("limit_found", { v: x.v.toLocaleString(lang === "es" ? "es-US" : "en-US"), unit: t(`limit_unit_${what}`) })}, `}
      {x.end ? monthSpan(x.begin, x.end, lang) : t("limit_open", { date: monthYear(x.begin, lang) })}.
      {x.alpha && <> <Words>{t("limit_alpha_too", { v: (x.alpha.v ?? 15).toLocaleString(lang === "es" ? "es-US" : "en-US"), when: x.alpha.end ? monthSpan(x.alpha.begin, x.alpha.end, lang) : t("limit_open", { date: monthYear(x.alpha.begin, lang) }) })}</Words></>}
      {x.late && <> {t("limit_late")}</>}
      {x.phone && <> {t("limit_call")} {tel(x.phone)}.</>}
      {x.far && <> {t("limit_far")}</>}
    </li>
  );
  return (
    <>
      <p>{t(new Set(all.map((x) => x.pwsid)).size === 1 ? "limit_who_one" : "limit_who")}</p>
      {groups.map((g) => (
        <div key={g.what} data-limit-group={g.what} className="space-y-2">
          <p><strong><Words>{t(`limit_head_${g.what}`)}</Words></strong></p>
          <ul className="list-disc space-y-1 pl-6">{g.items.map((x) => row(g.what, x))}</ul>
          <p><Words>{t(`limit_do_${g.what}`)}</Words></p>
          <Credit words={t(`limit_from_${g.what}`, { date: fullDate(READ, lang) })} url={ADVICE_URL[g.what]} />
        </div>
      ))}
      {office && all.some((x) => !x.phone) && <p>{t("limit_office", { office: office[lang] })} {tel(office.phone)}.</p>}
      <Credit words={t("limit_source", { date: fullDate(made ?? "", lang) })} url="https://echo.epa.gov/tools/data-downloads" />
    </>
  );
}
/** The short line in a system's record that sends the reader to that box. */
function LimitAbove({ report, pwsid }: { report: Report; pwsid: string }) {
  const { t, lang } = useLang();
  const what = boxedFor(report, pwsid);
  return what.length === 0 ? null : <p><strong><Words>{t("limit_box_above", { what: joinList(lang, what.map((x) => t(`limit_el_${x}`))) })}</Words></strong></p>;
}
/** What the state's list has open on one system, inside its record. In full only when the box above the list doesn't have it, so nobody reads the same notice three times. */
function Notice({ report, pwsid, name }: { report: Report; pwsid: string; /** Where the line doesn't stand under the system's name. */ name?: string }) {
  const { lang } = useLang();
  const x = report.notices[pwsid], short = noticeAbove(report, pwsid, lang);
  return short ? (
    <div className="space-y-1">
      <p>{name && `${name}: `}<strong><Words>{short}</Words></strong></p>
      <Credit words={x.from![lang].source} url={x.from!.url} />
    </div>
  ) : (
    <p>
      <strong><Words>{x[lang]}</Words></strong> <Words>{x.todo?.[lang] ?? ""}</Words>
    </p>
  );
}
function Credit({ words, url }: { words: string; url?: string }) {
  const { t } = useLang();
  return (
    <p className="text-base text-stone-600">
      {url && /^https:\/\//.test(url) ? (
        <a href={url} target="_blank" rel="noopener noreferrer" className="underline">
          {words}
          <span className="sr-only"> {t("new_tab")}</span>
        </a>
      ) : (
        words
      )}
    </p>
  );
}
/** What the state's own files add to one part of the report: notes, places on its maps, its numbers, and any card that has no
 * fixed place. */
function StateParts({ report, section }: { report: Report; section: SectionName }) {
  const { t, lang } = useLang();
  const at = section === "nearby" ? "industry" : section;
  const boxed = adviceLines(report);
  const n = (x: number) => x.toLocaleString(lang === "es" ? "es-US" : "en-US");
  const credit = (words: string, url?: string) => <Credit words={words} url={url} />;
  return (
    <>
      {report.notes
        .filter((x) => x.section === section && !x.systems && !headed(x))
        .map((x, i) => <NoteText key={`n${i}`} note={x} linked={section !== "fish" || x.url !== report.local?.fish_list?.url} />)}
      {report.facts
        .filter((f) => f.section === section && !boxed.includes(f))
        .map((f) => {
          const w = f[lang];
          const line = f.n === 0 ? w.zero : f.n === 1 ? ((f.partOnly && w.part_one) || w.one) : ((f.partOnly && w.part_many) || w.many);
          return line ? (
            <div key={f.key} className="space-y-1">
              <p>
                <Words>{line.replace("{n}", n(f.n))}</Words> {w.note && <span className="text-stone-700"><Words>{w.note}</Words></span>}
              </p>
              {credit(w.source, f.url)}
            </div>
          ) : null;
        })}
      {report.sites
        .filter((g) => g.section === section)
        .map((g) => {
          const w = g[lang];
          return (
            <div key={g.key} className="space-y-2">
              <p className="font-semibold"><Words>{((report.place.kind === "zip" && w.title_zip) || w.title).replace("{mi}", n(g.miles))}</Words></p>
              <ul className="list-disc space-y-2 pl-6">
                {g.near.map((x, i) => (
                  <li key={i}>{w.item.replace("{name}", x.name ?? "").replace("{fish}", x.fish?.[lang] ?? "").replace("{miles}", x.miles < 0.05 ? (lang === "es" ? "menos de 0.1" : "less than 0.1") : x.miles.toFixed(1)).trim()}{x.n > 1 && t("sites_same", { n: x.n })}</li>
                ))}
              </ul>
              {g.more > 0 && <p className="text-stone-700">{t("mines_more", { n: g.more })}</p>}
              <p className="text-stone-700"><Words>{w.note}</Words></p>
              {g.card && <CardDisclosure id={g.card} />}
              {credit(w.source, g.url)}
            </div>
          );
        })}
      {(report.local?.extra_cards ?? [])
        .filter((c) => (FISH_CARDS.includes(c.id) ? section === "fish" : c.category === at))
        .map((c) => (
          <CardDisclosure key={c.id} id={c.id} />
        ))}
    </>
  );
}

/** Fish nobody should eat, in one sentence that points to the card with the full advice, its date and its source. */
function FishLine({ a }: { a: Action }) {
  const { t, lang } = useLang();
  return (
    <>
      <Words>{t(fishLineKey(a.params?.as_of), { fish: a.params?.[`fish_${lang}`] ?? "", date: fullDate(a.params?.as_of, lang) ?? "" })}</Words>{" "}
      <a href="#sec-fish" onClick={(e) => { e.preventDefault(); goTo("sec-fish", e.currentTarget); }} className="font-semibold underline">{t("act_fish_more")}</a>
    </>
  );
}

export function ReportView({ report, onReset }: { report: Report; onReset: () => void }) {
  const { t, lang } = useLang();
  const heading = useRef<HTMLHeadingElement>(null);
  const { box: actions, under: fishUnder } = topActions(report);
  // The window the violation counts cover: from the pipeline when it says, else 5 years before our copy.
  const wMeta = report.meta?.water as (Record<string, unknown> & { built?: string }) | undefined;
  const winStart =
    typeof wMeta?.window_start === "string"
      ? (wMeta.window_start as string)
      : typeof wMeta?.built === "string" && /^\d{4}-\d{2}/.test(wMeta.built)
        ? `${Number(wMeta.built.slice(0, 4)) - 5}${wMeta.built.slice(4, 7)}`
        : null;
  const since = winStart ? monthYear(winStart, lang) : null;
  const qEnd = typeof wMeta?.quarters_end === "string" ? (wMeta.quarters_end as string) : null;
  const levelsRead = (wMeta?.levels as { epa_file_pulled?: string } | undefined)?.epa_file_pulled ?? null;
  const readOn = (wMeta?.rule500 as { read?: string } | undefined)?.read ?? null;
  const title = report.place.kind === "zip" ? t("report_for_zip", { zip: report.place.zip ?? "" }) : t("report_for_pin");
  // The tab title never names the place: browsers sync titles into history.
  useDocTitle(`${t("doc_title_report")} · Ground Truth`);
  // When the report appears, start at the top and move focus to its title so
  // screen readers announce it.
  useEffect(() => {
    window.scrollTo(0, 0);
    heading.current?.focus({ preventScroll: true });
  }, []);
  // English names from the records (like "Arsenic") are marked so a Spanish voice reads them right.
  const enName = lang === "es" ? "en" : undefined;
  const newTab = <span className="sr-only"> {t("new_tab")}</span>;
  const n = (x: number | null | undefined) =>
    typeof x === "number" && Number.isFinite(x) ? x.toLocaleString(lang === "es" ? "es-US" : "en-US") : "—";
  const miss = (layer: string) => report.missing.includes(layer);
  const didntLoad = <p className="font-semibold text-red-800">{t("layer_failed")}</p>;
  // ZIP lookups measure from the middle of the ZIP area; say so.
  const fromWhere = report.place.kind === "zip" ? t("from_zip_middle") : "";
  const where = t(report.place.kind === "zip" ? "nearby_where_zip" : "nearby_where_pin", { mi: MILES_NEARBY });
  const listed = report.nearOutside ? t("nearby_where_near") : where;
  const level = leadActionLevel();
  // "Osage County", and in the middle of a Spanish sentence "condado de Osage".
  const inText = (county: string) => (lang === "es" ? t("county", { county }).replace(/^Condado/, "condado") : t("county", { county }));
  const noZipData = report.place.kind === "pin" && !report.zcta;
  const nri = (r?: string) => {
    if (!r) return "—";
    return lang === "es" ? (NRI_ES[r.toLowerCase()] ?? r) : r;
  };
  // "About 42% of its people live where FEMA rates it higher, up to Very High." Nothing where hardly anyone does.
  const part = (x?: PartRating, key = "climate_part") => {
    const h = higherPart(x);
    return h ? ` ${t(key, { p: pct(h.share), rating: nri(h.to) })}` : "";
  };

  const flaggedSystem = (s: WaterSystem) => needsLook(s, report.newestQuarter, report.limits[s.pwsid], report.pfas[s.pwsid], report.notices[s.pwsid], report.advice[s.pwsid]);
  /** The most urgent reason a system has its mark, in one sentence, for its folded line. */
  const whyFlagged = (s: WaterSystem, lines: VioLine[]) => {
    const limit = report.limits[s.pwsid];
    if (limit && isOutage(limit)) return t("limit_outage", { date: monthYear(limit.reported, lang) });
    if (report.notices[s.pwsid]) return noticeAbove(report, s.pwsid, lang) ?? report.notices[s.pwsid][lang];
    if (report.advice[s.pwsid]) return t(`advice_in_${report.advice[s.pwsid].where}`);
    const v = lines.find((l) => l.kind !== "past");
    // A late pipe list never stands in front of a lead test over the limit.
    if (v && !((isPipeList(v.contaminant) || isStaffing(v.contaminant)) && leadAbove(s))) {
      if (v.kind === "open" && isStaffing(v.contaminant)) return `${violationStart(v.contaminant, lang, true)}: ${staffLine(v, t, lang)}.`;
      const open = howLongSince(v.begin, t);
      return `${isPipeList(v.contaminant) ? t("pipe_list") : violationStart(v.contaminant, lang, v.kind === "open")}: ${v.kind === "open" ? (v.disputed ? t("violation_disputed") : open ? t("violation_open_for", { dur: open }) : t("violation_open")) + (v.level ? ` (${levelWords(v.contaminant, v.level, v.count, t, lang)})` : "") : closedLine(v, t, lang)}.`;
    }
    const st = stateLines(s).find((l) => l.now);
    if (st) return `${violationStart(st.contaminant, lang, false)}: ${closedLine(st, t, lang)}. ${t("state_vio_source")} ${t("state_vio_report", { year: st.end!.slice(0, 4) })}.`;
    if (leadAbove(s)) return s.lead_copper ? (leadKept(s.lead_copper, leadActionLevel()) && leadOther(s.lead_copper, leadActionLevel(), t, lang)) || leadResult(s.lead_copper, t, lang) : t("lead_above", { level: leadActionLevel() });
    if (s.history?.serious_violator) return t("hist_serious");
    // Its newest months on record are older than the state's newest quarter, as with radium, whose records come in later.
    if (s.over?.length) return t("limit_flag", { what: joinList(lang, s.over.map((x) => t(`limit_el_${x.what}`))), date: monthYear(s.over[0].end ?? s.over[0].begin, lang) });
    if (limit) return t("limit_use", { date: monthYear(limit.reported, lang), stage: limit.stage ?? limit.priority ?? "" });
    const old = olderOpen(s)[0];
    if (old && !pfasOver(report.pfas[s.pwsid])) return `${violationStart(old.contaminant, lang, true)}: ${t(old.from ? "older_open_flag" : "older_open_flag_undated", { date: monthYear(old.from, lang) })}.`;
    return t("flag_pfas");
  };
  // A system no map ties to this ZIP code counts too when a notice or our own advice names it: the list below marks it.
  const waterAct = report.water.some((w) => flaggedSystem(w.system)) || [...report.unplaced, ...report.nowhere].some((x) => report.notices[x.pwsid] || report.advice[x.pwsid]) || limitGroups(report).length > 0;
  const waterLookup = stateInfo(report.state).waterLookup;
  const links = report.local?.links ?? {};
  const hasCard = (id: string) => !!report.local?.cards.includes(id);
  const hasLayer = (id: string) => !!report.local?.layers.includes(id);
  // Systems nothing ties to a ZIP code: said plainly, by name, so nobody reads their absence as "no system".
  const latestDays = report.hazards?.pm25_days_over_35?.slice().sort((a, b) => b.year - a.year)[0];
  const wellAct = wellRisky(report);
  const air = yearlyAir(report);

  // Fold every section open for printing, then put them back.
  useEffect(() => {
    let was: boolean[] = [];
    const all = () => [...document.querySelectorAll<HTMLDetailsElement>("#gt-report details[data-section]")];
    const before = () => {
      was = all().map((d) => d.open);
      all().forEach((d) => (d.open = true));
    };
    const after = () => all().forEach((d, i) => (d.open = was[i] ?? d.open));
    window.addEventListener("beforeprint", before);
    window.addEventListener("afterprint", after);
    return () => {
      window.removeEventListener("beforeprint", before);
      window.removeEventListener("afterprint", after);
    };
  }, []);

  const nri0 = report.hazards?.nri;
  const fire = hasLayer("fires") || rated(nri0?.wildfire);
  // The heading names what this state has: every state has factories, cleanup sites and data centers; some have more.
  const nearby = ["factories", "cleanup", ...(report.hasMines ? ["uranium"] : []), ...(hasLayer("oilgas") ? ["oilgas"] : []), "dc"];
  const nearbyTitle = t("sec_nearby", { list: joinList(lang, nearby.map((x) => t(`part_${x}`))) });
  // The closed line also counts what the state's own files add here, but only when there is some: wells, old mine areas, the state's cleanup list.
  const wells = report.oilGas?.wells ? t(report.oilGas.outside ? "sum_oilgas_part" : "sum_oilgas", { n: n(report.oilGas.wells) }) : "";
  const nearbyMore = [wells, ...report.facts.filter((f) => f.n > 0 && ["old_mine_areas", "cleanup"].includes(f.key)).map((f) => t(`sum_fact_${f.key}`, { n: n(f.n) }))].filter(Boolean);
  const dcNamed = report.namedDataCenters.length + report.otherDataCenters.length;
  const nearbyCounts: Record<string, number> = { factories: report.tri.length, cleanup: report.superfund.length, uranium: report.mines.length, dc: report.dataCenters.length };
  const secNearby = nearbyTitle.charAt(0).toUpperCase() + nearbyTitle.slice(1);
  const folded = (x?: PartRating) => {
    const high = namedPart(x);
    if (x?.rating && !rated(x)) return high ? t("sum_unrated_part", { high: nri(high) }) : t("sum_unrated");
    return high && rated(x) ? t("sum_part", { rating: nri(x?.rating), high: nri(high) }) : nri(x?.rating);
  };
  /** What the closed line names and FEMA has no rating for, here or for most of the people: said in the open part too. */
  const unrated = ([["heat", nri0?.heat_wave], ...(fire ? [["fire", nri0?.wildfire]] : []), ["flood", nri0?.riverine_flooding]] as [string, PartRating | undefined][])
    .filter(([, x]) => x?.rating && !rated(x));
  const secHome = t(hasCard("radon") ? "sec_home_radon" : "sec_home");
  const secClimate = t(fire ? "sec_climate_fire" : "sec_climate");
  const fish = fishState(report);
  const fishWords = { state: stateName(report.state, lang), date: fullDate(fish.list?.read, lang), mi: fish.list?.miles ?? 0 };
  /** What the state's list says here, or that nobody read it. Beside waters named above it, what those leave out. */
  const fishAfter = fish.found || fish.partly || (fish.some && fish.how === "unread");
  const fishSays = fish.how === "failed" ? didntLoad : fishAfter && !(fish.partly && !fish.found && fish.how === "read")
    ? t(fish.how === "read" ? "fish_others" : "fish_rest_unread", fishWords)
    : fish.how === "read" ? t(fish.list?.miles ? "fish_none_miles" : "fish_none", fishWords) : t("fish_unread", fishWords);
  const housingOk = !!report.hazards?.housing && housingShown(report.hazards.housing);
  const sum = {
    water: miss("water")
      ? t("layer_failed_short")
      : report.water.every((w) => sellsOn(w.system))
        ? t("sum_water_none")
        : report.waterScope === "county"
          ? t(report.water.length + report.waterMore === 1 ? "sum_water_county_1" : "sum_water_county", { n: report.water.length + report.waterMore })
          : report.water.length + report.waterMore === 1
          ? t("sum_water_one")
          : t("sum_water", { n: report.water.length + report.waterMore }),
    well: miss("wells") ? t("layer_failed_short") : report.well
        ? t("sum_well", {
            n: Math.max(report.well.arsenic?.wells ?? 0, report.well.fluoride?.wells ?? 0, report.well.nitrate?.wells ?? 0, report.well.sulfate?.wells ?? 0, report.well.uranium?.wells ?? 0),
          })
        : t("sum_well_none"),
    fish: t(fish.found ? "sum_fish_found" : fish.how === "failed" ? "layer_failed_short" : fish.partly ? "sum_fish_partly" : fish.how === "read" ? "sum_fish_none" : fish.some ? "sum_fish_some" : "sum_fish_unread", { date: fullDate(fish.list?.read, lang) }),
    nearby: miss("facilities")
      ? t("layer_failed_short")
      : nearby.filter((x) => x in nearbyCounts).map((x) => (x === "dc" && dcNamed > 0 ? t("sum_dc_named", { n: nearbyCounts.dc, m: dcNamed }) : t(`sum_${x}`, { n: nearbyCounts[x] }))).concat(nearbyMore).join(" · "),
    home: housingOk
      ? t(hasCard("radon") ? "sum_home_radon" : "sum_home", { p: pct(report.hazards!.housing!.built_before_1980) })
      : t(hasCard("radon") ? "sum_home_none_radon" : "sum_home_none"),
    safe: t("sum_safe"),
    climate: nri0
      ? t(fire ? "sum_climate_fire" : "sum_climate", { heat: folded(nri0.heat_wave), flood: folded(nri0.riverine_flooding), fire: folded(nri0.wildfire) })
      : t("sum_none"),
    air: air ? t(air.from === "monitor" ? "sum_air_monitor" : "sum_air", { v: air.v.toFixed(1) }) : t("sum_none"),
    moving: t("sum_moving"),
  };
  const menu: NavItem[] = [
    { id: "sec-water", title: t("sec_water"), act: waterAct },
    { id: "sec-well", title: t("sec_well"), act: wellAct },
    { id: "sec-fish", title: t("sec_fish"), act: fish.found },
    { id: "sec-nearby", title: secNearby, act: false },
    { id: "sec-home", title: secHome, act: false },
    { id: "sec-safe", title: t("sec_safe_water"), act: false },
    { id: "sec-climate", title: secClimate, act: false },
    { id: "sec-air", title: t("sec_air"), act: !!air?.over },
    ...(report.studies.length ? [{ id: "sec-studies", title: t("sec_studies"), act: false }] : []),
    { id: "sec-moving", title: t("sec_moving"), act: false },
  ];

  // The systems the list can't show: said once, by name, so nobody takes a missing name for "no record".
  const hereCounty = report.zcta?.county_name ? t("county", { county: report.zcta.county_name }) : "";
  const left = report.waterOthers.length + report.unplaced.length + report.nowhere.length;
  // A name alone would hide what's on record, so any violations stand under it.
  const namedLines = (x: NamedSystem) => violationLines(x.violations_5y, report.newestQuarter, winStart);
  const names = (list: NamedSystem[]) => <NamesList list={list} lines={namedLines} since={since} newest={report.newestQuarter} readOn={readOn} levelsRead={levelsRead} report={report} />;
  // The two lists nothing on a map ties to this ZIP code.
  const unsure = [...report.unplaced, ...report.nowhere];
  const unsureNotices = unsure.filter((x) => report.notices[x.pwsid]);
  const unplacedLook = unsureNotices.length > 0 || unsure.some((x) => report.advice[x.pwsid] || x.over?.length) || unsure.some((x) => currentViolations(x.violations_5y, report.newestQuarter).length > 0 || olderOpen(x).length > 0);
  const missing = left > 0 && (
    <details>
      <summary className="min-h-12 cursor-pointer font-semibold">{t(unsure.length === 0 ? "water_missing" : report.waterOthers.length === 0 ? "water_missing_unsure" : "water_missing_both", { n: report.waterOthers.length, m: unsure.length })}{unplacedLook && <>. <strong>{t("needs_look")}</strong></>}</summary>
      <div className="space-y-3 pt-2">
        {report.waterOthers.length > 0 && (
          <>
            <p>{t(one(report.waterScope === "county" ? "water_missing_countywide" : "water_missing_zip", report.waterOthers), { county: hereCounty })}</p>
            {names(report.waterOthers)}
          </>
        )}
        {unsureNotices.map((x) => (
          <Notice key={x.pwsid} report={report} pwsid={x.pwsid} name={niceName(x.name)} />
        ))}
        {report.unplaced.length > 0 && (
          <>
            <p>{t(one("water_missing_unplaced", report.unplaced), { county: hereCounty })}</p>
            {names(report.unplaced)}
          </>
        )}
        {report.nowhere.length > 0 && (
          <>
            <p>{t(one("water_missing_nowhere", report.nowhere))}</p>
            {names(report.nowhere)}
          </>
        )}
        <p>{t("water_missing_end")}</p>
      </div>
    </details>
  );

  return (
    <TermsProvider cards={report.local?.cards}>
    <div className="xl:-mx-36 xl:grid xl:grid-cols-[13rem_minmax(0,1fr)] xl:items-start xl:gap-8">
    <SectionMenu items={menu} t={t} side />
    <div id="gt-report" className="space-y-6">
      <header className="space-y-2">
        <h1 ref={heading} tabIndex={-1} className="text-3xl sm:text-4xl font-bold">
          {title}
        </h1>
        {report.place.asked && (
          <p id="gt-asked" className="rounded-xl border-2 border-stone-600 bg-white p-4 text-lg">
            {t(report.place.asked.elsewhere ? "box_report_far" : "box_report", { zip: report.place.asked.zip, town: report.place.asked.town, to: report.place.zip ?? "" })}
          </p>
        )}
        {report.countyName && <p className="text-xl text-stone-700">{t("county", { county: report.countyName })}</p>}
        {report.place.kind === "pin" && report.zcta && (
          <p className="text-lg text-stone-700">
            {report.zctaHow === "inside" ? t("pin_in_zip", { zip: report.zcta.zcta }) : t("pin_near_zip", { zip: report.zcta.zcta })}
          </p>
        )}
        {report.place.kind === "pin" && !report.zcta && (
          <p className="text-lg text-stone-700">
            {report.outsideZipNear ? t("pin_no_zip", { zip: report.outsideZipNear }) : t("pin_no_zip_plain")}
          </p>
        )}
        {/* One line for each kind of area, because a statistical area isn't a reservation. */}
        {[...new Set(report.lands.map((l) => LAND_WORDS[l.kind] ?? ""))].map((kind) => (
          <p key={kind} className="text-lg text-stone-700">
            {report.chapter && report.lands[0].name === "Navajo Nation"
              ? t("land_pin_chapter", { chapter: report.chapter })
              : t(`land_${report.landsOf}${kind}`, { names: report.lands.filter((l) => (LAND_WORDS[l.kind] ?? "") === kind).map((l) => l.name).join(", ") })}
          </p>
        ))}
        {report.saved && (
          <p id="gt-saved-copy" className="rounded-xl border-2 border-stone-600 bg-white p-4 text-lg">
            {t("saved_copy", { state: stateName(report.state, lang) })} {report.saved.built ? `${t("saved_copy_day", { date: fullDate(report.saved.built, lang) })} ` : ""}
            {t("saved_copy_since")}
          </p>
        )}
        <div className="flex flex-wrap gap-3 pt-2 print:hidden" data-no-read>
          <button type="button" onClick={onReset} className={btn}>
            <span aria-hidden="true">← </span>
            {t("new_search")}
          </button>
          <ReadAloud targetId="gt-report" className={btn} />
          <button type="button" onClick={() => window.print()} className={btn}>
            {t("print")}
          </button>
          <SaveTop state={report.state} className={btn} quiet={!!report.saved} />
        </div>
        {report.local?.records_gap && (
          <div id="gt-records-gap" className="space-y-2 rounded-xl border-2 border-stone-600 bg-white p-4 text-lg">
            <h2 className="text-xl font-bold">{report.local.records_gap.heading[lang]}</h2>
            <p><Words>{report.local.records_gap[lang]}</Words></p>
            {report.local.records_gap.links.map((x) => (
              <p key={x.url}>
                <a href={x.url} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
                  {x[lang]}
                  {newTab}
                </a>
              </p>
            ))}
          </div>
        )}
      </header>

      <section className="on-green rounded-2xl bg-emerald-900 text-white p-5 sm:p-6 print:border-2 print:border-black print:bg-white print:text-black">
        <h2 className="text-2xl font-bold mb-3">{actions.length === 3 ? t("three_things") : t("things_to_do")}</h2>
        {actions.length === 0 ? (
          <p className="text-lg">{report.missing.length ? t("nothing_some_missing") : t(report.local?.records_gap ? "gap_nothing" : "nothing_urgent")}</p>
        ) : (
          <>
            <ol className="list-decimal pl-6 space-y-3 text-lg leading-relaxed">
              {actions.map((a) => (
                <li key={a.key}>
                  {a.key === "act_fish" ? <FishLine a={a} /> : <Words>{a.text
                    ? a.text[lang]
                    : t(a.key, {
                        ...a.params,
                        ...(a.params?.system ? { system: asName(a.params.system) } : {}),
                        ...(a.params?.what ? { what: /_(violation|run|older)/.test(a.key) ? violationFor(a.params.what, lang) : contaminantName(a.params.what, lang) } : {}),
                        ...(a.params?.names ? { names: orList(lang, a.params.names.split("\n")).split(/( o | u | or |, )/).map((x, i) => (i % 2 ? x : asName(x))).join("") } : {}),
                        ...(a.params?.els ? { els: orList(lang, a.params.els.split(",").map((x) => t(`limit_el_${x}`))) } : {}),
                        ...(a.params?.date ? { date: monthYear(a.params.date, lang) } : {}),
                        also: a.ask?.length ? ` ${t("act_well_also", { what: joinList(lang, a.ask.map((k) => t(`ask_${k}`))) })}` : "",
                      })}</Words>}
                  {a.params?.what && plainWords(a.params.what) && plainWords(a.params.what) !== "lcr" && ` ${t(`act_plain_${plainWords(a.params.what)}`)}`}
                </li>
              ))}
            </ol>
            {/* A short list can look like an all-clear; say when part of the data is missing. */}
            {report.missing.length > 0 && <p className="mt-3 text-lg font-semibold">{t("nothing_some_missing")}</p>}
          </>
        )}
      </section>

      {/* The box is full of things about drinking water, so the line on fish stands right under it, in the open. */}
      {fishUnder && <p id="fish-line" className="text-lg leading-relaxed"><FishLine a={fishUnder} /></p>}

      <SectionMenu items={menu} t={t} />

      <Section id="sec-water" title={t("sec_water")} tone={waterAct ? "act" : "plain"} flag={t("needs_look")} summary={sum.water}>
        {miss("water") ? (
          <>
            {didntLoad}
            <AboveList report={report} />
          </>
        ) : report.water.length === 0 ? (
          <>
            <p>{t("water_none")}</p>
            <AboveList report={report} />
            {missing}
          </>
        ) : (
          <>
            <p>
              {!report.water.some((w) => w.system.population !== 0)
                ? t("water_intro_sellers")
                : report.water.every((w) => sellsOn(w.system))
                ? t("water_intro_sellers_few")
                : report.waterScope === "spot"
                ? report.water.length > 1
                  ? t("water_intro_pin_many", { zip: report.zcta?.zcta ?? "" })
                  : t("water_intro_pin_one")
                : report.waterScope === "community"
                  ? t(one(communityIntro(report.water), report.water))
                  : report.waterScope === "zip_near"
                  ? t(one("water_intro_near", report.water), { zip: report.zcta?.zcta ?? "" })
                  : report.waterScope === "county"
                    ? t(report.water.some((w) => w.system.state) ? "water_intro_county_across" : one("water_intro_county", report.water), { county: inText(report.countyName ?? "") })
                    : t(one("water_intro_zip", report.water))}
            </p>
            <AboveList report={report} />
            {report.water.some((w) => w.open) && <p className="text-stone-700">{t("water_open")}</p>}
            <ul className="space-y-8">
              {report.water.map(({ system: s, how, share, inside, places, places_es }, wi) => {
                const tribal = tribalOverseer(s.pwsid);
                const office = stateInfo(s.state ?? report.state).waterOffice;
                const gap = recordsGap(s.pwsid);
                const gapState = gap && stateName(gap, lang);
                const serves = (lang === "es" ? places_es : undefined) ?? places;
                const lc = s.lead_copper;
                const lines = violationLines(s.violations_5y, report.newestQuarter, winStart);
                const { open, past } = since ? olderRecord(s) : { open: [], past: [] };
                const staff = s.violations_5y.filter((v) => isStaffing(v.contaminant)).length;
                const cards = new Set(cardsFor(since ? s : { violations_5y: s.violations_5y, state_reports: s.state_reports }));
                // The lead explainer is the same for every system, so show it once, under the first that has lead tests.
                const firstLead = report.water.findIndex((w) => typeof w.system.lead_copper?.lead_90th_ppb === "number");
                if (wi === firstLead) cards.add("lead");
                const sysAct = flaggedSystem(s);
                const shareLine =
                  how === "overlap" && inside !== undefined ? t(inside === 0 ? "water_inside_none" : "water_inside", { p: inside < 0.01 ? t("inside_under") : t("inside_about", { p: pct(inside) }) }) : how === "overlap" && typeof share === "number" ? share < 0.01 ? t("water_share_low") : t(WHOLESALERS.has(s.pwsid) ? "water_share_seller" : "water_share", { share: pct(share) }) : null;
                const tested = report.local?.tests?.[s.pwsid];
                const own = ownParts(tested);
                const newLead = rowsFor(tested, "lead");
                const leadBlock = lc && typeof lc.lead_90th_ppb === "number" && (
                  <>
                    <NewerRows report={report} pwsid={s.pwsid} part="lead" level={level} />
                    <p>
                      {newLead.length > 0 && <>{t((lc.period_end ?? "").slice(0, 7) < [newLead[0].when].flat().at(-1)! ? "nt_epa_lead" : "nt_epa_lead_same")} </>}
                      <Words>{leadResult(lc, t, lang)}</Words>{" "}
                      {/* Where a newer test of the whole system stands above, EPA's older one isn't today's word. */}
                      {newLead[0]?.v !== undefined ? lc.lead_90th_ppb > level && <Words>{t("nt_epa_lead_was", { level })}</Words> : lc.lead_90th_ppb > level ? <strong><Words>{t("lead_above", { level })}</Words></strong> : <Words>{t("lead_below", { level })}</Words>}
                    </p>
                    {leadMore(lc, level, t, lang).map((x) => <p key={x}><Words>{x}</Words></p>)}
                    <p className="text-stone-700"><Words>{t("lead_system_note")}</Words></p>
                    {lc.period_end && new Date().getFullYear() - Number(lc.period_end.slice(0, 4)) > 5 && (
                      <p className="text-stone-700"><Words>{t("lead_old", { year: lc.period_end.slice(0, 4) })}</Words></p>
                    )}
                  </>
                );
                // A lead test over the limit comes before the violations when one of those is only the pipe list.
                const leadFirst = leadAbove(s) && lines.some((l) => isPipeList(l.contaminant) || isStaffing(l.contaminant));
                const leadPart = leadBlock && <RecordPart title={t("rec_lead")}>{leadBlock}</RecordPart>;
                const contact = report.local?.contacts?.find((x) => x.system === s.pwsid);
                const across = s.state ? stateInfo(s.state).waterLookupWords?.[lang] : undefined;
                const named = [...shownLines(lines, 6), ...open];
                const rads = radTerms([...s.violations_5y, ...past]);
                const pastNote = past.length > 0 && !shownLines(lines, 6).some((l) => l.kind === "past");
                const levels = [...shownLines(lines, 6), ...[...open, ...past].map((v) => ({ contaminant: v.contaminant, level: levelOf(v) }))];
                const explains = staff > 0 || named.some((l) => isStaffing(l.contaminant) || plainWords(l.contaminant)) || (!!levelsRead && levels.some((l) => l.level && !l.level.s)) || !!s.envirofacts || rads.length > 0;
                const hasNotes = report.notes.some((x) => x.systems?.includes(s.pwsid) && !leads(x));
                // What to do comes first, then what the system is, what is on record, what that means, the tests, and who to ask.
                const body = (
                  <div className="space-y-6">
                    {/* First, because a person may be about to drink it, with what to do. The source stands with the state's own line. */}
                    {report.notices[s.pwsid] && (
                      <Notice report={report} pwsid={s.pwsid} />
                    )}
                    <AdviceLines report={report} pwsid={s.pwsid} />
                    <LimitAbove report={report} pwsid={s.pwsid} />
                    {report.limits[s.pwsid] && (
                      <p>
                        <strong>
                          {isOutage(report.limits[s.pwsid])
                            ? t("limit_outage", { date: monthYear(report.limits[s.pwsid].reported, lang) })
                            : t("limit_use", {
                                date: monthYear(report.limits[s.pwsid].reported, lang),
                                stage: report.limits[s.pwsid].stage ?? report.limits[s.pwsid].priority ?? "",
                              })}
                        </strong>
                      </p>
                    )}
                    <div className="space-y-1">
                      <p className="text-stone-700">
                        {t(s.population === 0 ? "water_people_none" : tribal?.by === "epa" ? "water_people_tribal" : "water_people", { n: n(s.population) })}
                        {" · "}
                        {s.source === "ground"
                          ? t("water_source_ground")
                          : s.source === "surface"
                            ? t("water_source_surface")
                            : t("water_source_purchased")}
                      </p>
                      {report.water[wi].atSpot && <p className="font-semibold">{t("water_at_spot")}</p>}
                      {/* The line of a folded system with nothing to look at says it already. */}
                      {shareLine && (wi === 0 || sysAct) && <p className="text-stone-700">{shareLine}</p>}
                      {how === "zip_listed" && !!serves?.length && !report.water[wi].atSpot && <p className="text-stone-700">{t("water_by_hand", { places: serves.join(", ") })}</p>}
                      {how === "community" && (
                        <p className="text-stone-700">
                          {serves?.length ? t(tribal && places_es?.length ? "water_community" : "water_community_town", { places: serves.join(", "), id: s.pwsid }) : t("water_community_land")}
                          {!tribal && !!serves?.length && report.water.some((o) => o.system !== s && o.system.name.toUpperCase().includes(serves[0].toUpperCase())) && <> {t("water_community_same", { place: serves[0] })}</>}
                        </p>
                      )}
                      {s.boundary_type === "modeled" && !(how === "zip_listed" && !!serves?.length && !report.water[wi].atSpot) && <p className="text-stone-700">{t("water_modeled")}</p>}
                      {s.state && (
                        <p>
                          {t("water_across", { other: stateName(s.state, lang) })}
                          {!tribal && !stateInfo(s.state).waterLookup && <> {t("water_yearly")}</>}
                        </p>
                      )}
                      {report.grades[s.pwsid] && (
                        <p>
                          {t(typeof report.grades[s.pwsid].score === "number" ? "water_grade_score" : "water_grade", {
                            year: report.grades[s.pwsid].year,
                            grade: report.grades[s.pwsid].grade,
                            score: report.grades[s.pwsid].score ?? "",
                          })}
                        </p>
                      )}
                    </div>
                    {leadFirst && leadPart}
                    <RecordPart title={t("rec_violations")}>
                      {s.history?.serious_violator && (
                        <p>
                          <strong>{t("hist_serious")}</strong>
                        </p>
                      )}
                      {typeof s.history?.quarters_with_violations_3y === "number" && s.history.quarters_with_violations_3y > 0 && (
                        <p>
                          {qEnd
                            ? t("hist_quarters_end", { n: s.history.quarters_with_violations_3y, end: monthYear(qEnd, lang) })
                            : t("hist_quarters", { n: s.history.quarters_with_violations_3y })}
                        </p>
                      )}
                      {typeof s.history?.formal_actions_5y === "number" && s.history.formal_actions_5y > 0 && (
                        <p>{t(`${s.history.formal_actions_5y === 1 ? "hist_formal_one" : "hist_formal"}${tribal ? "_tribal" : ""}`, { n: s.history.formal_actions_5y })}</p>
                      )}
                      {since && <OlderOpenList list={open} since={since} />}
                      {open.length > 0 && <p className="text-stone-700">{t("older_open_note")}</p>}
                      {s.violations_5y.length === 0 ? (
                        <NoneOnRecord report={report} pwsid={s.pwsid} since={since} />
                      ) : (
                        <>
                          <p className="font-semibold">
                            {since
                              ? s.violations_5y.length === 1
                                ? t("violations_one_since", { since })
                                : t("violations_some_since", { n: s.violations_5y.length, since })
                              : s.violations_5y.length === 1
                                ? t("violations_one")
                                : t("violations_some", { n: s.violations_5y.length })}
                          </p>
                          <ViolationList lines={lines} max={6} />
                          <ViolationNotes lines={shownLines(lines, 6)} newest={report.newestQuarter} />
                          <DiffersLines list={s.differs} />
                          {staff > 0 && s.violations_5y.length > 1 && (
                            <p>{t(staff === s.violations_5y.length ? "staff_all" : staff === 1 ? "staff_some_one" : "staff_some", { k: staff, n: s.violations_5y.length })}</p>
                          )}
                        </>
                      )}
                      {s.violations_5y.length > 0 && gapState && <p>{t("gap_more", { state: gapState })}</p>}
                      <StateViolations system={s} state={report.state} />
                      {since && <OlderLine list={past} since={since} />}
                      {pastNote && <p className="text-stone-700">{t("vio_note_past")}</p>}
                      {own.length > 0 && <p><Words>{own.length === 1 ? t("nt_see", { part: t(`rec_${own[0]}`) }) : t("nt_see_many", { parts: joinList(lang, own.map((x) => `"${t(`rec_${x}`)}"`)) })}</Words></p>}
                    </RecordPart>
                    {own.map((x) => (
                      <RecordPart key={x} title={t(`rec_${x}`)}>
                        <NewerRows report={report} pwsid={s.pwsid} part={x} />
                        <p>{t(epaIsOlder(s, rowsFor(tested, x)) ? "nt_epa_older" : "nt_epa_same")}{[...new Set(rowsFor(tested, x).map((r) => r.what))].map((w) => epaOlder(s, w, t, lang)).filter((y) => y !== null).map((y) => <span key={y}> <Words>{y}</Words></span>)}</p>
                      </RecordPart>
                    ))}
                    {explains && (
                      <RecordPart title={t("rec_means")}>
                        {(staff > 0 || open.some((v) => isStaffing(v.contaminant))) && <p>{t("staff_note")}</p>}
                        <PlainNotes names={named.map((l) => l.contaminant)} />
                        <LevelNote lines={levels} date={levelsRead} />
                        {!!s.envirofacts && (
                          <p className="text-stone-700">{t(s.envirofacts === 1 ? "vio_envirofacts_one" : "vio_envirofacts", { n: n(s.envirofacts), date: fullDate(readOn, lang) })}</p>
                        )}
                        {rads.length > 0 && (
                          <>
                            <p className="text-stone-700">{t("rad_intro")}</p>
                            <ul className="list-disc pl-6 text-stone-700">
                              {rads.map((k) => (
                                <li key={k}><Words>{t(k)}</Words></li>
                              ))}
                            </ul>
                          </>
                        )}
                      </RecordPart>
                    )}
                    {!leadFirst && leadPart}
                    {report.pfas[s.pwsid] &&
                      (() => {
                        const p = report.pfas[s.pwsid];
                        const [a, o] = [p.pfoa_max_ppt, p.pfos_max_ppt];
                        const over =
                          a != null && o != null ? t("pfas_over", { pfoa: a, pfos: o })
                            : a != null ? t("pfas_over_one", { found: "PFOA", ppt: a, none: "PFOS" })
                              : t("pfas_over_one", { found: "PFOS", ppt: o ?? 0, none: "PFOA" });
                        return (
                          <RecordPart title={t("rec_pfas")}>
                            <NewerRows report={report} pwsid={s.pwsid} part="pfas" />
                            {rowsFor(tested, "pfas").length > 0 && <p>{t("nt_epa_pfas", { date: fullDate(p.last_sample, lang) })}</p>}
                            <p>
                              <Words>{pfasOver(p)
                                ? over
                                : p.any_found
                                  ? t("pfas_some")
                                  : t("pfas_none")}</Words>{" "}
                              <span className="text-stone-700">{t("pfas_rule")}</span>
                            </p>
                          </RecordPart>
                        );
                      })()}
                    {hasNotes && (
                      <RecordPart title={t("rec_notes")}>
                        <SystemNotes notes={report.notes} pwsid={s.pwsid} />
                      </RecordPart>
                    )}
                    <RecordPart title={t("rec_ask")}>
                      {s.phone && (
                        <p>
                          {t("water_call")}{" "}
                          <a href={`tel:${s.phone}`} className="font-semibold whitespace-nowrap underline">
                            {showPhone(s.phone)}
                          </a>
                        </p>
                      )}
                      {!s.phone && contact && (
                        <p>
                          {contact.call.map((x) => (
                            <span key={x.tel}>
                              {x[lang]}{" "}
                              <a href={`tel:${x.tel}`} className="font-semibold whitespace-nowrap underline">
                                {showPhone(x.tel)}
                              </a>
                              .{" "}
                            </span>
                          ))}
                          <a href={contact.url} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
                            {contact.link[lang]}
                            {newTab}
                          </a>
                        </p>
                      )}
                      {!s.phone && !contact && (
                        <p>
                          {t(noPhone(s.population))}
                          {/* A system on tribal land doesn't answer to the state: who to contact comes further down. */}
                          {!tribal && office && s.population > 0 && (
                            <>
                              {" "}
                              {t("water_office", { office: office[lang] })}{" "}
                              <a href={`tel:${office.phone}`} className="font-semibold whitespace-nowrap underline">
                                {showPhone(office.phone)}
                              </a>
                              {office.free && (
                                <>
                                  {" "}
                                  {t("water_office_free")}{" "}
                                  <a href={`tel:${office.free}`} className="font-semibold whitespace-nowrap underline">
                                    {showPhone(office.free)}
                                  </a>
                                </>
                              )}
                              .
                            </>
                          )}
                        </p>
                      )}
                      {s.state && !tribal && stateInfo(s.state).waterLookup && (
                        <p>
                          {across?.before ?? t("water_tests_before")}{" "}
                          <a href={stateInfo(s.state).waterLookup!} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
                            {across?.link ?? t(stateInfo(s.state).waterLookup!.startsWith("https://echo.epa.gov") ? "water_tests_link_epa" : "water_tests_link_other", { other: stateName(s.state, lang) })}
                            {newTab}
                          </a>{" "}
                          <Words>{across ? across.after.replace("{id}", s.pwsid) : t("water_tests_after", { id: s.pwsid })}</Words>
                        </p>
                      )}
                      {s.pwsid.startsWith(report.state) && waterLookup && (
                        <p>
                          {t("water_tests_before")}{" "}
                          {/* The state's own lookup. It has no link to one system's page, so the report gives the number to search for. */}
                          <a href={waterLookup} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
                            {t("water_tests_link")}
                          </a>{" "}
                          <Words>{t("water_tests_after", { id: s.pwsid })}</Words>
                        </p>
                      )}
                      {tribal && (
                        <p>
                          {t(`overseer_${tribal.by}`, tribal.by === "epa" ? { region: tribal.region } : {})}{" "}
                          <a href={OVERSEER_URL[tribal.by]} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
                            {t("overseer_link")}
                            {newTab}
                          </a>
                        </p>
                      )}
                    </RecordPart>
                    <div>
                      {[...cards].map((c) => (
                        <CardDisclosure key={c} id={c} level={4} />
                      ))}
                    </div>
                  </div>
                );
                // The first system stays open, and so do the first few with something to look at. The rest fold to one
                // line, so a ZIP with many systems isn't a wall of text. A folded one with something to look at keeps
                // its mark and says the most urgent thing on record.
                const nth = report.water.slice(0, wi).filter((w) => flaggedSystem(w.system)).length;
                if (wi === 0 || (sysAct && nth < FULL_FLAGGED)) {
                  return (
                    <li key={s.pwsid} data-term-block className="border-t-2 border-stone-400 pt-4">
                      <h3 className="text-xl font-bold">{niceName(s.name)}</h3>
                      {sysAct && <p className="font-semibold text-amber-900">{t("needs_look")}</p>}
                      <div className="pt-2">{body}</div>
                    </li>
                  );
                }
                if (sysAct) {
                  return (
                    <li key={s.pwsid} data-term-block className="border-t-2 border-stone-400 pt-4">
                      <details data-section>
                        <summary className="min-h-12 cursor-pointer">
                          <h3 className="inline text-xl font-bold">{niceName(s.name)}</h3>
                          <span className="block font-semibold text-amber-900">{t("needs_look")}</span>
                          <span className="block text-stone-700">
                            <Words title>{whyFlagged(s, lines)}</Words>{" "}
                            {t("sys_flagged_open")}
                          </span>
                        </summary>
                        <div className="pt-2">{body}</div>
                      </details>
                    </li>
                  );
                }
                return (
                  <li key={s.pwsid} data-term-block className="border-t-2 border-stone-400 pt-4">
                    <details data-section>
                      <summary className="min-h-12 cursor-pointer">
                        <h3 className="inline text-xl font-bold">{niceName(s.name)}</h3>
                        <span className="block text-stone-700">
                          {shareLine && `${shareLine} `}
                          {/* "Nothing flagged" alone would hide a long record that has ended. */}
                          {s.state_reports && !s.violations_5y.length
                            ? t(s.state_reports.violations.length === 1 ? "sys_state_only_one" : "sys_state_only", { n: s.state_reports.violations.length })
                            : s.violations_5y.length > 0 && since
                            ? t(s.violations_5y.length === 1 ? "sys_nothing_open_one" : "sys_nothing_open", { n: n(s.violations_5y.length), since })
                            : past.length > 0
                              ? gapState ? `${t("gap_closed", { state: gapState })} ${t("gap_older", { since: since ?? "" })}` : t("sys_nothing_flagged_older", { since: since ?? "" })
                              : gapState ? t("gap_closed", { state: gapState }) : t("sys_nothing_flagged")}
                          {gapState && s.violations_5y.length > 0 && ` ${t("gap_more", { state: gapState })}`}
                          {s.state_reports && s.violations_5y.length > 0 && ` ${t("sys_state_also", { n: s.state_reports.violations.length })}`}
                        </span>
                      </summary>
                      <div className="pt-2">{body}</div>
                    </details>
                  </li>
                );
              })}
            </ul>
            {missing}
            <p className="text-stone-700">{t("records_miss")}</p>
            <p className="text-stone-700">
              <Words>{t("boil_notices_note")}</Words>
              {links.boil && (
                <>
                  {" "}
                  <a href={links.boil} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
                    {t("link_boil")}
                    {newTab}
                  </a>
                </>
              )}
            </p>
            {links.pfas && hasWords(report.state, "pfas_state") && (
              <p className="text-stone-700">
                <Words>{t("pfas_state")}</Words>{" "}
                <a href={links.pfas} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
                  {t("pfas_state_link")}
                  {newTab}
                </a>
              </p>
            )}
          </>
        )}
        {(miss("grades") || miss("lands") || miss("neighbors")) && didntLoad}
        <StateParts report={report} section="water" />
        <LooseCards />
        <div className="space-y-1">
          {report.water.some((w) => w.atSpot || !(w.how === "zip_listed" && w.places?.length)) && <SourceLine kind="worked" who={report.water.some((w) => w.inside !== undefined) ? "who_service_people" : "who_service_maps"} layer="zctaWater" report={report} pick={/service-area-boundaries/i} />}
          {report.water.length > 0 && <SourceLine kind="reported" who="who_epa" layer="water" report={report} pick={/echo\.epa\.gov/i} />}
          {report.water.some((w) => w.how === "zip_listed" && w.places?.length) && <SourceLine kind="worked" who="who_by_hand" layer="zctaWater" report={report} pick={/^$/} />}
          {/* How systems the map leaves out were placed. Some states say it the same way for all of them, once. */}
          {[...new Map(
            report.water
              .filter((w) => w.how === "community")
              .map((w) => (w.system.pwsid.startsWith("NN") ? "who_community" : tribalOverseer(w.system.pwsid) ? "who_tribal_match" : "who_town_match"))
              .map((k) => [t(k), k] as const),
          ).values()].map((k) => (
            <SourceLine key={k} kind="worked" who={k} layer={hasLayer("lands") ? "lands" : "zctaWater"} report={report} pick={hasLayer("lands") ? /census\.gov/i : /^$/} />
          ))}
          {report.lands.length > 0 && <SourceLine kind="worked" who="who_lands" layer="lands" report={report} pick={/census\.gov/i} />}
          {Object.keys(report.pfas).length > 0 && <SourceLine kind="reported" who="who_epa_ucmr" layer="pfas" report={report} />}
          {Object.keys(report.limits).length > 0 && <SourceLine kind="reported" who="who_limits" layer="limits" report={report} />}
          {Object.keys(report.grades).length > 0 && (
            <>
              <SourceLine kind="reported" who="who_ldh" layer="grades" report={report} fallback="https://ldh.la.gov/watergrade" />
              <p className="text-base text-stone-600">{t("water_grade_note")}</p>
            </>
          )}
        </div>
      </Section>

      <Section id="sec-well" title={t("sec_well")} tone={wellAct ? "act" : "plain"} flag={t("needs_look")} summary={sum.well}>
        <p>{t("well_intro")}</p>
        {hasWords(report.state, "well_hauled") && <p><Words>{t("well_hauled")}</Words></p>}
        {miss("wells") ? (
          didntLoad
        ) : !report.well ? (
          <p>{t("well_none")}</p>
        ) : (
          <>
            {(() => {
              const w = report.well!;
              const tests = [w.arsenic, w.uranium, w.fluoride, w.nitrate, w.sulfate].filter((x) => !!x);
              const year = Math.max(0, ...tests.map((x) => x.newest_year ?? 0));
              // Each test has its own number of wells, and sometimes a much older newest sample. Both are said on its line.
              const line = (key: string, x: (typeof tests)[number] | null | undefined, over: string, over2?: string) => {
                if (!x) return null;
                const n = (k: string) => {
                  const c = wellsOver(x, k);
                  return c === 0 ? t("well_none_over") : typeof c === "number" ? c : pct(c.share);
                };
                return (
                  <li>
                    <Words>{t(key, { wells: x.wells, n: n(over), ...(over2 ? { n2: n(over2) } : {}) })}</Words>
                    {x.newest_year && x.newest_year < year - 5 ? ` ${t("well_own_year", { year: x.newest_year })}` : ""}
                    {key === "well_uranium" && (x.share_over?.uranium_30 ?? 0) > 0 && (
                      <>
                        {" "}
                        <Words>{t("well_uranium_where")}</Words>
                        {report.nearestMill && <> <Words>{t("well_uranium_mill", { name: asName(report.nearestMill.name), miles: Math.max(1, Math.round(report.nearestMill.miles)) })}</Words></>}
                      </>
                    )}
                  </li>
                );
              };
              return (
                <>
                  <p className="text-stone-700">{t("well_wells", { n: Math.max(0, ...tests.map((x) => x.wells)), year: year || "—" })}</p>
                  {year > 0 && new Date().getFullYear() - year > 15 && <p className="text-stone-700">{t("well_old")}</p>}
                  <ul className="list-disc pl-6 space-y-2">
                    {line("well_arsenic", w.arsenic, "arsenic_10")}
                    {line("well_uranium", w.uranium, "uranium_30")}
                    {line("well_fluoride", w.fluoride, "fluoride_2", "fluoride_4")}
                    {line("well_nitrate", w.nitrate, "nitrate_10")}
                    {line("well_sulfate", w.sulfate, "sulfate_250", "sulfate_500")}
                  </ul>
                </>
              );
            })()}
            {report.well.aquifers.length > 0 && <p className="text-stone-700">{t("well_aquifer", { aquifers: report.well.aquifers.join(", ") })}</p>}
          </>
        )}
        {report.arsenicModelP !== null && <p><Words>{t("well_model", { p: chance(report.arsenicModelP, lang) })}</Words></p>}
        {["arsenic", "uranium", "fluoride", "nitrate", "sulfate-and-sulfur-smell", "coliform-and-e-coli"].map((c) => (
          <CardDisclosure key={c} id={c} />
        ))}
        <StateParts report={report} section="well" />
        <div className="space-y-1">
          {report.well && <SourceLine kind="worked" who="who_wells" layer="wells" report={report} pick={/twdb\.texas\.gov|waterquality|wqp/i} />}
          {report.arsenicModelP !== null && <SourceLine kind="model" who="who_usgs" layer="wells" report={report} pick={/usgs|doi\.org\/10\.5066/i} />}
        </div>
      </Section>

      <Section id="sec-fish" title={t("sec_fish")} tone={fish.found ? "act" : "plain"} flag={t("needs_look")} summary={sum.fish}>
        {/* What the state says about the waters here comes first. Without any, the first line says if its list was read, so nobody takes silence for "no warning". */}
        {!fishAfter && <div>{fishSays}</div>}
        <StateParts report={report} section="fish" />
        {fishAfter && <div>{fishSays}</div>}
        {fish.list && (
          <p>
            <a href={fish.list.url} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
              {t(fish.how === "read" ? "fish_full" : "fish_look")}
              {newTab}
            </a>
          </p>
        )}
        {(fish.found || fish.how === "read") && <p className="text-base text-stone-600">{t(fish.list?.miles ? "fish_match_miles" : "fish_match", { mi: fish.list?.miles ?? 0 })}</p>}
      </Section>

      <Section id="sec-nearby" title={secNearby} tone="plain" summary={sum.nearby}>
        {fromWhere && <p className="text-stone-700">{fromWhere}</p>}
        {report.nearOutside && <p className="text-stone-700">{t("nearby_outside")}</p>}
        {miss("facilities") && didntLoad}
        {!miss("facilities") && report.tri.length === 0 && report.superfund.length === 0 ? (
          <p>{t("nearby_none", { where })}</p>
        ) : null}
        {report.tri.length > 0 && (
          <>
            <p className="font-semibold">{t("nearby_tri", { where: listed })}</p>
            <Nearest>
              {report.tri.map((f) => (
                <li key={f.id}>
                  {f.total_onsite_lbs > 0 && BASES.has(f.id)
                    ? t("nearby_base_item", { name: f.name, lbs: pounds(f.total_onsite_lbs, lang), year: f.year })
                    : f.total_onsite_lbs > 0
                    ? t("nearby_tri_item", { name: f.name, miles: f.miles.toFixed(1), lbs: pounds(f.total_onsite_lbs, lang), year: f.year })
                    : t("nearby_tri_item_zero", { name: f.name, miles: f.miles.toFixed(1), year: f.year })}
                  {f.top_chemicals.length > 0 && (
                    <span className="text-stone-700" lang={enName}> ({f.top_chemicals.slice(0, 3).map((c, i) => <Fragment key={i}>{i > 0 && ", "}<Words lang="en" start>{c.name}</Words></Fragment>)})</span>
                  )}
                  {f.total_onsite_lbs > 0 && BASES.has(f.id) && t("nearby_base_spot", { miles: f.miles.toFixed(1) })}
                </li>
              ))}
            </Nearest>
            <p className="text-stone-700">{t("nearby_tri_note")}</p>
            <CardDisclosure id="toxic-release-facilities" />
          </>
        )}
        {report.superfund.length > 0 && (
          <>
            <p className="font-semibold">{t("nearby_superfund", { where: listed })}</p>
            <Nearest>
              {report.superfund.map((s) => (
                <li key={s.id}>
                  {s.url && /^https:\/\//i.test(s.url) ? (
                    <a href={s.url} target="_blank" rel="noopener noreferrer" className="underline">
                      {s.name}
                      {newTab}
                    </a>
                  ) : (
                    s.name
                  )}
                  , {t("miles_away", { miles: s.miles.toFixed(1) })}
                </li>
              ))}
            </Nearest>
            <CardDisclosure id="superfund-sites" />
          </>
        )}
        {report.mines.length > 0 && (
          <>
            <p className="font-semibold"><Words>{t("mines_intro", { where: listed })}</Words></p>
            <Nearest>
              {report.mines.map((m) => (
                <li key={`${m.kind}-${m.id}-${m.lat}`}>
                  {[
                    t(m.kind === "mill" ? "mines_mill" : "mines_mine", { name: m.name || t("mines_unnamed"), miles: m.miles.toFixed(1) }),
                    m.last_year ? t("mines_year", { year: m.last_year }) : "",
                    m.land ? t("mines_land", { land: m.land }) : "",
                  ]
                    .filter(Boolean)
                    .join(", ")}
                </li>
              ))}
            </Nearest>
            <p className="text-stone-700"><Words>{t("mines_note")}</Words>{report.studies.some((s) => s.id.startsWith("epa-soil-")) && <> <Words>{t("mines_soil")}</Words></>}</p>
            <CardDisclosure id="uranium" />
          </>
        )}
        {miss("oilgas") && didntLoad}
        {report.oilGas && (
          <p>
            {t(`oilgas_${report.oilGas.outside ? "part" : report.oilGas.around}${count(report.oilGas.wells)}`, { n: n(report.oilGas.wells), mi: MILES_CLOSE, county: inText(report.oilGas.outside ?? "") })}{" "}
            <span className="text-stone-700"><Words>{t(report.oilGas.wells === 0 ? "oilgas_note_0" : "oilgas_note")}</Words></span>
          </p>
        )}
        {report.dataCenters.length > 0 ? (
          <>
            <p className="font-semibold">{t("nearby_dc", { mi: MILES_DATA_CENTERS })}</p>
            <Nearest>
              {report.dataCenters.map((d) => (
                <li key={d.osm_id}>
                  {dataCenterName(d, lang)}, {t("miles_away", { miles: d.miles.toFixed(1) })}
                </li>
              ))}
            </Nearest>
          </>
        ) : miss("facilities") ? null : (
          <p>{t(dcNamed > 0 ? "nearby_dc_none_but" : "nearby_dc_none", { mi: MILES_DATA_CENTERS, date: fullDate(report.dataCentersMap, lang) })}</p>
        )}
        {([["named", report.namedDataCenters, "dcn_h"], ["other", report.otherDataCenters, report.namedDataCenters.length > 0 ? "odc_h_more" : "odc_h"]] as const).map(([which, sites, head]) => sites.length > 0 && (
          <div key={which} data-named-dc={which}>
            <p className="font-semibold">{t(head)}</p>
            <ul className="list-disc pl-6 space-y-2">
              {sites.map((s) => (
                <li key={s.place.en}>
                  <span className="font-semibold">{s.place[lang]}.</span> {t(s.kind === "confirmed" ? "dcn_confirmed" : "dcn_not")} {s.by[lang]}. {s.now[lang]}{" "}
                  {s.mapped === false && <>{t("dcn_unmapped")} </>}
                  {"county" in s.how ? t("dcn_county", { county: inText(s.how.county) }) : t("dcn_town", { town: s.how.town, mi: MILES_DATA_CENTERS })}
                  {!s.mapped && <> {t("dcn_far")}</>}
                  <span className="block text-stone-700">
                    {t("sources")}:{" "}
                    {s.sources.map((u, i) => (
                      <span key={u.url}>
                        {i > 0 && "; "}
                        {u.who[lang]}, {u.read ? t("src_read", { date: fullDate(u.date, lang) }) : fullDate(u.date, lang)} (<SourceLink s={u.url} />)
                      </span>
                    ))}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        ))}
        {dcNamed > 0 && <p className="text-stone-700">{t("dcn_checked", { date: fullDate(report.dataCentersChecked, lang) })}</p>}
        <CardDisclosure id="data-centers" />
        <StateParts report={report} section="nearby" />
        <div className="space-y-1">
          {report.tri.length > 0 && <SourceLine kind="self" who="who_epa" layer="facilities" report={report} pick={/toxics-release-inventory/i} />}
          {report.superfund.length > 0 && <SourceLine kind="reported" who="who_epa" layer="facilities" report={report} pick={/\/frs\/|superfund|sems/i} />}
          {report.mines.length > 0 && <SourceLine kind="worked" who="who_uranium" layer="facilities" report={report} pick={/emnrd\.nm\.gov\/mmd|uranium/i} />}
          {report.oilGas && <SourceLine kind="worked" who="who_oilgas" layer="oilGas" report={report} />}
          <p className="text-base text-stone-600">
            {t("osm_credit")}{" "}
            <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer" className="underline">
              © OpenStreetMap contributors
            </a>
          </p>
        </div>
      </Section>

      <Section id="sec-home" title={secHome} summary={sum.home}>
        {hasCard("radon") && (
          <>
            <p><Words>{t("radon_intro")}</Words></p>
            {links.radon && (
              <p>
                <a href={links.radon} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
                  {t("radon_kit")}
                  {newTab}
                </a>
              </p>
            )}
            <CardDisclosure id="radon" />
          </>
        )}
        <p><Words>{t("home_intro")}</Words></p>
        {miss("hazards") ? (
          didntLoad
        ) : noZipData ? (
          <p>{t("no_zip_data")}</p>
        ) : report.hazards?.housing && housingShown(report.hazards.housing) ? (
          <p>
            {t("home_share", {
              p1950: pct(report.hazards.housing.built_before_1950),
              p1980: pct(report.hazards.housing.built_before_1980),
            })}
          </p>
        ) : report.hazards?.housing?.units != null && report.hazards.housing.built_before_1980 !== null ? (
          <p>{t("home_few")}</p>
        ) : (
          <p>{t("home_unknown")}</p>
        )}
        <CardDisclosure id="lead-paint-old-homes" />
        <StateParts report={report} section="home" />
        {report.hazards?.housing && <SourceLine kind="worked" who="who_census" layer="hazards" report={report} pick={/census\.gov\/programs-surveys\/acs/i} />}
      </Section>

      <Section id="sec-safe" title={t("sec_safe_water")} summary={sum.safe}>
        <ul className="list-disc pl-6 space-y-2">
          <li><Words>{t("safe_boil")}</Words></li>
          <li>
            <Words>{t("safe_baby")}</Words>{" "}
            <a href="https://www.cdc.gov/infant-toddler-nutrition/formula-feeding/preparation-and-storage.html" target="_blank" rel="noopener noreferrer" className="underline">
              CDC{newTab}
            </a>
          </li>
          <li>
            {t("safe_immune")}{" "}
            <a href="https://www.cdc.gov/parasites/crypto/gen_info/filters.html" target="_blank" rel="noopener noreferrer" className="underline">
              CDC{newTab}
            </a>
          </li>
          <li><Words>{t("safe_no_water")}</Words></li>
        </ul>
        <StateParts report={report} section="safe" />
      </Section>

      <Section id="sec-climate" title={secClimate} summary={sum.climate}>
        {miss("hazards") ? (
          didntLoad
        ) : noZipData ? (
          <p>{t("no_zip_data")}</p>
        ) : !Object.values(report.hazards?.nri ?? {}).some(rated) ? (
          <p>{t(fire ? "climate_none_fire" : "climate_none")}</p>
        ) : null}
        {report.hazards?.nri ? (
          <ul className="list-disc pl-6 space-y-2">
            {rated(report.hazards.nri.heat_wave) && <li>{t("climate_heat", { rating: nri(report.hazards.nri.heat_wave?.rating) })}</li>}
            {rated(report.hazards.nri.wildfire) && <li>{t("climate_wildfire", { rating: nri(report.hazards.nri.wildfire?.rating) })}{part(report.hazards.nri.wildfire)}</li>}
            {rated(report.hazards.nri.riverine_flooding) && (
              <li>
                {t("climate_flood", { rating: nri(report.hazards.nri.riverine_flooding?.rating) })}
                {part(report.hazards.nri.riverine_flooding)} {t("climate_flood_home")}{" "}
                <a href="https://msc.fema.gov/portal/search" target="_blank" rel="noopener noreferrer" className="underline">
                  {t("climate_flood_map")}
                </a>
                .
              </li>
            )}
            {rated(report.hazards.nri.hurricane) && (
              <li>{t("climate_hurricane", { rating: nri(report.hazards.nri.hurricane?.rating) })}</li>
            )}
            {rated(report.hazards.nri.coastal_flooding) ? (
              <li>
                {t("climate_coast", { rating: nri(report.hazards.nri.coastal_flooding?.rating) })}
                {part(report.hazards.nri.coastal_flooding)}
              </li>
            ) : (
              higherPart(report.hazards.nri.coastal_flooding) && <li>{part(report.hazards.nri.coastal_flooding, "climate_coast_part").trim()}</li>
            )}
            {unrated.map(([k, x]) => {
              const h = higherPart(x);
              return h && <li key={k}>{t("climate_part_only", { what: t(`nri_${k}`), p: pct(h.share), rating: nri(h.to) })}</li>;
            })}
            {unrated.some(([, x]) => !higherPart(x)) && Object.values(report.hazards.nri).some(rated) && (
              <li>{t("climate_unrated", { list: joinList(lang, unrated.filter(([, x]) => !higherPart(x)).map(([k]) => t(`nri_in_${k}`))) })}</li>
            )}
          </ul>
        ) : null}
        {report.floodClaims && report.floodClaims.claims > 0 && (
          <p>
            {report.floodClaims.claims === 1
              ? t("flood_claims_one", { year: report.floodClaims.last_year ?? "—" })
              : report.floodClaims.first_year && report.floodClaims.first_year === report.floodClaims.last_year
                ? t("flood_claims_year", { n: n(report.floodClaims.claims), year: report.floodClaims.first_year })
                : t("flood_claims", {
                    n: n(report.floodClaims.claims),
                    from: report.floodClaims.first_year ?? "—",
                    to: report.floodClaims.last_year ?? "—",
                  })}{" "}
            <span className="text-stone-700">{t("flood_claims_note")}</span>
          </p>
        )}
        {Object.values(report.hazards?.nri ?? {}).some(rated) && (
          <p className="text-stone-700">
            {t(report.hazards?.nri_by_land ? "climate_note_land" : "climate_note_people")} {t("climate_note")}
          </p>
        )}
        {miss("fires") && didntLoad}
        {report.fires.length > 0 && (
          <>
            <p className="font-semibold">{t(report.place.kind === "pin" ? "fires_pin" : "fires_zip", { mi: MILES_CLOSE })}</p>
            <ul className="list-disc pl-6 space-y-2">
              {report.fires.slice(0, 6).map((f) => (
                <li key={f.id}>{t("fires_item", { name: f.name, year: f.year, acres: n(f.acres) })}</li>
              ))}
            </ul>
            {report.fires.length > 6 && <p className="text-stone-700">{t("fires_more", { n: report.fires.length - 6 })}</p>}
            <p className="text-stone-700">{t("fires_note")}</p>
          </>
        )}
        <CardDisclosure id="extreme-heat" />
        <CardDisclosure id="flooding-and-mold" />
        <StateParts report={report} section="climate" />
        <div className="space-y-1">
          {report.hazards?.nri && <SourceLine kind="worked" who="who_nri" layer="hazards" report={report} pick={/national-risk-index/i} />}
          {report.fires.length > 0 && <SourceLine kind="worked" who="who_nifc" layer="fires" report={report} />}
          {report.floodClaims && <SourceLine kind="worked" who="who_openfema" layer="flood" report={report} />}
          {report.floodClaims && (
            <p className="text-base text-stone-600" lang="en">
              This product uses the Federal Emergency Management Agency&apos;s OpenFEMA API, but is not endorsed by FEMA.
            </p>
          )}
        </div>
      </Section>

      <Section id="sec-air" title={t("sec_air")} tone={air?.over ? "act" : "plain"} flag={t("needs_look")} summary={sum.air}>
        {miss("hazards") ? (
          didntLoad
        ) : noZipData ? (
          <p>{t("no_zip_data")}</p>
        ) : air ? (
          <p>
            <Words>{air.from === "monitor" ? t("air_pm_monitor", { v: air.v.toFixed(1) }) : t("air_pm", { year: air.year ?? "", v: air.v.toFixed(1) })}</Words>{" "}
            {air.over ? <strong>{t("air_pm_above")}</strong> : t("air_pm_below")}
          </p>
        ) : (
          <p>{t("air_none")}</p>
        )}
        {!noZipData && latestDays && (
          <p>
            {t(`air_days${count(latestDays.days)}`, { year: latestDays.year, n: latestDays.days })}{" "}
            {latestDays.days > 0 && <span className="text-stone-700">{t("air_days_note")}</span>}
          </p>
        )}
        {hasWords(report.state, "air_radiation") && <p className="text-stone-700"><Words>{t("air_radiation")}</Words></p>}
        <CardDisclosure id="fine-particles-pm25" />
        <StateParts report={report} section="air" />
        {air?.from === "area" && <SourceLine kind="worked" who="who_cdc" layer="hazards" report={report} pick={/data\.cdc\.gov/i} />}
      </Section>

      {report.studies.length > 0 && (
        <Section
          id="sec-studies"
          title={t("sec_studies")}
          summary={report.studies.length === 1 ? t("sum_studies_one") : t("sum_studies", { n: report.studies.length })}
        >
          <p>{t("studies_intro")}</p>
          {report.studies.map((s) => {
            const words = lang === "es" ? s.es : s.en;
            return (
              <article key={s.id} className="space-y-2 rounded-xl border-2 border-stone-200 p-4">
                <h3 className="text-xl font-bold"><Words title>{words.title}</Words></h3>
                {words.distance_note && <p className="font-semibold"><Words>{words.distance_note}</Words></p>}
                <p className="text-stone-700">
                  <Words>{words.who
                    ? t("study_who_full", { who: words.who, when: words.when })
                    : t("study_who", { who: s.who, kind: t(`study_kind_${s.who_kind.replace(/ /g, "_")}`), when: words.when })}</Words>
                </p>
                <p>
                  <strong>{t("study_found")}</strong> <Words>{words.found}</Words>
                </p>
                <p>
                  <strong>{t("study_cant")}</strong> <Words>{words.cant_tell}</Words>
                </p>
                <p>
                  <a href={s.url} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
                    {t("study_read")}
                  </a>
                </p>
              </article>
            );
          })}
          <p className="text-stone-700"><Words>{t("studies_note")}</Words></p>
        </Section>
      )}

      <Section id="sec-moving" title={t("sec_moving")} summary={sum.moving}>
        <p>{t("moving_intro")}</p>
        <ul className="list-disc pl-6 space-y-2">
          <li><Words>{t("moving_water")}</Words></li>
          <li><Words>{t("moving_well")}</Words></li>
          <li><Words>{t("moving_flood")}</Words></li>
          <li><Words>{t("moving_nearby")}</Words></li>
          <li><Words>{t("moving_lead")}</Words></li>
          {hasCard("radon") && <li><Words>{t("moving_radon")}</Words></li>}
        </ul>
        <StateParts report={report} section="moving" />
      </Section>

      <SaveState state={report.state} />

      {report.dataBuilt && <p className="text-lg text-stone-700">{t("data_as_of", { date: fullDate(report.dataBuilt.most, lang) })}{report.dataBuilt.newer && ` ${t(report.dataBuilt.newer === "notices" ? "data_newer_notices" : "data_newer")}`}</p>}
      <p className="text-lg text-stone-700 border-t border-stone-300 pt-4">{t("not_advice")}</p>

      <div className="print:hidden" data-no-read>
        <button type="button" onClick={onReset} className={`${btn} w-full sm:w-auto`}>
          <span aria-hidden="true">← </span>
          {t("new_search")}
        </button>
      </div>
    </div>
    </div>
    </TermsProvider>
  );
}
