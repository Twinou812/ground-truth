"use client";
import { useEffect, useRef } from "react";
import { niceName } from "@/lib/names";
import { cardFor, housingShown, isOutage, leadAbove, needsLook, pfasOver, pickActions, wellRisky } from "@/lib/actions";
import { currentViolations, violationLines, type VioLine } from "@/lib/violations";
import { pct } from "@/lib/i18n";
import { leadActionLevel, MILES_CLOSE, MILES_DATA_CENTERS, MILES_NEARBY, type NamedSystem, type Report } from "@/lib/lookup";
import { STATE_INFO, isState, tribalOverseer } from "@/lib/states";
import { fullDate, monthSpan, monthYear } from "@/lib/dates";
import { CardDisclosure } from "./CardDisclosure";
import { useDocTitle, useLang } from "./LangProvider";
import { ReadAloud } from "./ReadAloud";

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

/** What the record says about a violation that EPA has closed, in plain words. It never says fixed: see violations.ts. */
function closedLine(l: VioLine, t: (k: string, p?: Record<string, string | number>) => string, lang: "en" | "es") {
  if (l.end !== null && l.end < l.begin) return t("vio_odd", { date: monthYear(l.begin, lang) });
  const p = { when: monthSpan(l.begin, l.end ?? l.begin, lang), n: l.quarters };
  const what = l.limit ? "over" : "rule";
  const row = l.quarters > 1 ? t(l.fromStart ? "vio_row_start" : "vio_row", p) : "";
  const base = l.quarters > 1 ? t(`vio_${what}_every`, p) : t(`vio_${what}`, p);
  if (l.kind === "now") return `${base}, ${t("vio_newest")}${row}`;
  return `${base}${row}${l.resolved ? `. ${t("vio_resolved")}` : ""}`;
}

/** What the end dates can and can't tell, for the lines shown. */
function ViolationNotes({ lines, newest }: { lines: VioLine[]; newest: string | null }) {
  const { t, lang } = useLang();
  return (
    <>
      {lines.some((l) => l.kind === "now") && newest && <p>{t("vio_note_now", { to: monthYear(newest, lang) })}</p>}
      {lines.some((l) => l.kind === "past") && <p className="text-stone-700">{t("vio_note_past")}</p>}
    </>
  );
}

/** A system's violations, one line per run of quarters. */
function ViolationList({ lines, max }: { lines: VioLine[]; max: number }) {
  const { t, lang } = useLang();
  const first = lines.slice(0, max);
  return (
    <>
      <ul className="list-disc pl-6">
        {first.map((l, i) => (
          <li key={i}>
            <span lang={lang === "es" ? "en" : undefined}>{l.contaminant}</span>
            {l.kind === "open" ? (
              <>
                {" "}({monthYear(l.begin, lang)}):{" "}
                <strong>{howLongSince(l.begin, t) ? t("violation_open_for", { dur: howLongSince(l.begin, t) ?? "" }) : t("violation_open")}</strong>
              </>
            ) : (
              <>: {l.kind === "now" ? <strong>{closedLine(l, t, lang)}</strong> : closedLine(l, t, lang)}</>
            )}
          </li>
        ))}
      </ul>
      {lines.length > max && <p>{t("violations_more", { n: lines.slice(max).reduce((n, l) => n + l.count, 0) })}</p>}
    </>
  );
}

// Pages New Mexico's report links to.
const NM_LINKS = {
  boil: "https://www.env.nm.gov/drinking_water/boil-water-advisories/",
  radon: "https://www.env.nm.gov/rcb/indoor-radon-outreach-program/",
  pfas: "https://www.env.nm.gov/pfas/state-pfas-study/",
  nnepa: "https://navajopublicwater.navajo-nsn.gov/Contact-Us",
  epaTribal: "https://www.epa.gov/tribaldrinkingwater/regional-tribal-drinking-water-coordinators",
};
/** The kinds of radioactivity named in a system's violations, for the plain-words list under them. */
const radTerms = (vs: { contaminant: string }[]) =>
  [["rad_uranium", /uranium/i], ["rad_radium", /radium/i], ["rad_alpha", /gross alpha/i]].flatMap(([k, re]) => (vs.some((v) => (re as RegExp).test(v.contaminant)) ? [k as string] : []));
/** "_0", "_1" or "": which wording fits a count. */
const count = (x: number) => (x === 0 ? "_0" : x === 1 ? "_1" : "");

function Section({
  id,
  title,
  tone = "plain",
  flag,
  summary,
  open,
  children,
}: {
  id: string;
  title: string;
  tone?: "act" | "plain";
  flag?: string;
  /** One line that says what's inside, shown while the section is folded. */
  summary?: string;
  /** Kept for callers; sections now always start folded. */
  open?: boolean;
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
            <h2 className="text-2xl font-bold">{title}</h2>
            {/* Says it in words too, so the warning doesn't rely on color alone. */}
            {tone === "act" && flag && (
              <span className="mt-2 inline-block rounded-lg border-2 border-amber-700 bg-white px-3 py-1 text-lg font-semibold text-amber-900">
                <span aria-hidden="true">! </span>
                {flag}
              </span>
            )}
            {summary && (
              <span data-no-read className="mt-1 block text-lg text-stone-700 group-open:hidden">
                {summary}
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
function goTo(id: string) {
  const sec = document.getElementById(id);
  if (!sec) return;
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
              goTo(it.id);
            }}
            className="flex min-h-11 items-center gap-2 rounded-lg px-2 py-1 text-lg underline-offset-4 hover:bg-stone-100 hover:underline"
          >
            <span className="flex-1">{it.title}</span>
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


export function ReportView({ report, onReset }: { report: Report; onReset: () => void }) {
  const { t, lang } = useLang();
  const heading = useRef<HTMLHeadingElement>(null);
  const actions = pickActions(report);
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
  const level = leadActionLevel();
  const noZipData = report.place.kind === "pin" && !report.zcta;
  const nri = (r?: string) => {
    if (!r) return "—";
    return lang === "es" ? (NRI_ES[r.toLowerCase()] ?? r) : r;
  };

  const waterAct = report.water.some(
    (w) => needsLook(w.system, report.newestQuarter, report.limits[w.system.pwsid], report.pfas[w.system.pwsid]),
  );
  const isNM = report.state === "NM";
  // Systems nothing ties to a ZIP code: said plainly, by name, so nobody reads their absence as "no system".
  const latestDays = report.hazards?.pm25_days_over_35?.slice().sort((a, b) => b.year - a.year)[0];
  const wellAct = wellRisky(report);
  const latestPm = report.hazards?.pm25?.slice().sort((a, b) => b.year - a.year)[0];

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
  const housingOk = !!report.hazards?.housing && housingShown(report.hazards.housing);
  const sum = {
    water: miss("water")
      ? t("layer_failed_short")
      : report.water.length === 0
        ? t("sum_water_none")
        : report.water.length + report.waterMore === 1
          ? t("sum_water_one")
          : t("sum_water", { n: report.water.length + report.waterMore }),
    well: miss("wells") ? t("layer_failed_short") : report.well
        ? t("sum_well", {
            n: Math.max(report.well.arsenic?.wells ?? 0, report.well.fluoride?.wells ?? 0, report.well.nitrate?.wells ?? 0, report.well.sulfate?.wells ?? 0, report.well.uranium?.wells ?? 0),
          })
        : t("sum_well_none"),
    nearby: miss("facilities")
      ? t("layer_failed_short")
      : t("sum_nearby", { a: report.tri.length, b: report.superfund.length, c: report.dataCenters.length, m: report.mines.length + report.minesMore }),
    home: housingOk ? t("sum_home", { p: pct(report.hazards!.housing!.built_before_1980) }) : t("sum_home_none"),
    safe: t("sum_safe"),
    climate: nri0
      ? t("sum_climate", { heat: nri(nri0.heat_wave?.rating), flood: nri(nri0.riverine_flooding?.rating), fire: nri(nri0.wildfire?.rating) })
      : t("sum_none"),
    air: latestPm ? t("sum_air", { v: latestPm.value.toFixed(1) }) : t("sum_none"),
    moving: t("sum_moving"),
  };
  const menu: NavItem[] = [
    { id: "sec-water", title: t("sec_water"), act: waterAct },
    { id: "sec-well", title: t("sec_well"), act: wellAct },
    { id: "sec-nearby", title: t("sec_nearby"), act: false },
    { id: "sec-home", title: t("sec_home"), act: false },
    { id: "sec-safe", title: t("sec_safe_water"), act: false },
    { id: "sec-climate", title: t("sec_climate"), act: false },
    { id: "sec-air", title: t("sec_air"), act: !!latestPm && latestPm.value > 9 },
    ...(report.studies.length ? [{ id: "sec-studies", title: t("sec_studies"), act: false }] : []),
    { id: "sec-moving", title: t("sec_moving"), act: false },
  ];

  // The systems the list can't show: said once, by name, so nobody takes a missing name for "no record".
  const hereCounty = report.zcta?.county_name ? t("county", { county: report.zcta.county_name }) : "";
  const left = report.waterOthers.length + report.unplaced.length;
  // A name alone would hide what's on record, so any violations stand under it.
  const namedLines = (x: NamedSystem) => violationLines(x.violations_5y, report.newestQuarter, winStart);
  const names = (list: NamedSystem[]) => (
    <>
      {list.some((x) => x.violations_5y.length > 0) && <p>{t(since ? "water_missing_marked_since" : "water_missing_marked", { since: since ?? "" })}</p>}
      <ul className="list-disc pl-6 space-y-2">
        {list.map((x) => (
          <li key={x.pwsid}>
            {niceName(x.name)}
            {x.violations_5y.length > 0 && (
              <div className="pb-2">
                <ViolationList lines={namedLines(x)} max={3} />
              </div>
            )}
          </li>
        ))}
      </ul>
      <ViolationNotes lines={list.flatMap((x) => namedLines(x).slice(0, 3))} newest={report.newestQuarter} />
    </>
  );
  const unplacedLook = report.unplaced.some((x) => currentViolations(x.violations_5y, report.newestQuarter).length > 0);
  const missing = left > 0 && (
    <details>
      <summary className="min-h-12 cursor-pointer font-semibold">{t(report.unplaced.length === 0 ? "water_missing" : report.waterOthers.length === 0 ? "water_missing_unsure" : "water_missing_both", { n: report.waterOthers.length, m: report.unplaced.length })}{unplacedLook && <>. <strong>{t("needs_look")}</strong></>}</summary>
      <div className="space-y-3 pt-2">
        {report.waterOthers.length > 0 && (
          <>
            <p>{t(report.waterScope === "county" ? "water_missing_countywide" : "water_missing_zip", { county: hereCounty })}</p>
            {names(report.waterOthers)}
          </>
        )}
        {report.unplaced.length > 0 && (
          <>
            <p>{t("water_missing_unplaced", { county: hereCounty })}</p>
            {names(report.unplaced)}
          </>
        )}
        <p>{t("water_missing_end")}</p>
      </div>
    </details>
  );

  return (
    <div className="xl:-mx-36 xl:grid xl:grid-cols-[13rem_minmax(0,1fr)] xl:items-start xl:gap-8">
    <SectionMenu items={menu} t={t} side />
    <div id="gt-report" className="space-y-6">
      <header className="space-y-2">
        <h1 ref={heading} tabIndex={-1} className="text-3xl sm:text-4xl font-bold">
          {title}
        </h1>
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
        {report.lands.length > 0 && (
          <p className="text-lg text-stone-700">
            {report.chapter && report.lands[0] === "Navajo Nation"
              ? t("land_pin_chapter", { chapter: report.chapter })
              : t(report.place.kind === "pin" ? "land_pin" : "land_zip", { names: report.lands.join(", ") })}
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
        </div>
      </header>

      <section className="rounded-2xl bg-emerald-900 text-white p-5 sm:p-6 print:border-2 print:border-black print:bg-white print:text-black">
        <h2 className="text-2xl font-bold mb-3">{actions.length === 3 ? t("three_things") : t("things_to_do")}</h2>
        {actions.length === 0 ? (
          <p className="text-lg">{report.missing.length ? t("nothing_some_missing") : t("nothing_urgent")}</p>
        ) : (
          <>
            <ol className="list-decimal pl-6 space-y-3 text-lg leading-relaxed">
              {actions.map((a) => (
                <li key={a.key}>
                  {t(a.key, a.params?.date ? { ...a.params, date: monthYear(a.params.date, lang) } : a.params)}
                </li>
              ))}
            </ol>
            {/* A short list can look like an all-clear; say when part of the data is missing. */}
            {report.missing.length > 0 && <p className="mt-3 text-lg font-semibold">{t("nothing_some_missing")}</p>}
          </>
        )}
      </section>

      <SectionMenu items={menu} t={t} />

      <Section id="sec-water" title={t("sec_water")} tone={waterAct ? "act" : "plain"} flag={t("needs_look")} summary={sum.water} open={miss("water")}>
        {miss("water") ? (
          didntLoad
        ) : report.water.length === 0 ? (
          <>
            <p>{t("water_none")}</p>
            {missing}
          </>
        ) : (
          <>
            <p>
              {report.waterScope === "spot"
                ? report.water.length > 1
                  ? t("water_intro_pin_many", { zip: report.zcta?.zcta ?? "" })
                  : t("water_intro_pin_one")
                : report.waterScope === "community"
                  ? t(report.water.some((w) => w.how === "community" && w.system.pwsid.startsWith("NN")) ? "water_intro_community" : report.water.some((w) => w.how === "community" && tribalOverseer(w.system.pwsid)) ? "water_intro_community_land" : "water_intro_community_town")
                  : report.waterScope === "zip_near"
                  ? t("water_intro_near", { zip: report.zcta?.zcta ?? "" })
                  : report.waterScope === "county"
                    ? t("water_intro_county", { county: report.countyName ?? "" })
                    : t("water_intro_zip")}
            </p>
            <ul className="space-y-5">
              {report.water.map(({ system: s, how, share, places, places_es }, wi) => {
                const tribal = tribalOverseer(s.pwsid);
                const serves = (lang === "es" ? places_es : undefined) ?? places;
                const lc = s.lead_copper;
                const lines = violationLines(s.violations_5y, report.newestQuarter, winStart);
                const cards = new Set<string>();
                s.violations_5y.forEach((v) => {
                  const c = cardFor(v.contaminant);
                  if (c) cards.add(c);
                });
                // The lead explainer is the same for every system, so show it once, under the first that has lead tests.
                const firstLead = report.water.findIndex((w) => typeof w.system.lead_copper?.lead_90th_ppb === "number");
                if (wi === firstLead) cards.add("lead");
                const sysAct = needsLook(s, report.newestQuarter, report.limits[s.pwsid], report.pfas[s.pwsid]);
                const shareLine =
                  how === "overlap" && typeof share === "number" ? t("water_share", { share: share < 0.01 ? "<1%" : pct(share) }) : null;
                const body = (
                  <>
                    <p className="text-stone-700">
                      {t(tribal && tribal !== "nnepa" ? "water_people_tribal" : "water_people", { n: n(s.population) })}
                      {" · "}
                      {s.source === "ground"
                        ? t("water_source_ground")
                        : s.source === "surface"
                          ? t("water_source_surface")
                          : t("water_source_purchased")}
                    </p>
                    {report.water[wi].atSpot && <p className="font-semibold">{t("water_at_spot")}</p>}
                    {shareLine && <p className="text-stone-700">{shareLine}</p>}
                    {how === "community" && (
                      <p className="text-stone-700">
                        {serves?.length ? t(tribal && !isNM ? "water_community" : "water_community_town", { places: serves.join(", "), id: s.pwsid }) : t("water_community_land")}
                        {!tribal && !!serves?.length && report.water.some((o) => o.system !== s && o.system.name.toUpperCase().includes(serves[0].toUpperCase())) && <> {t("water_community_same", { place: serves[0] })}</>}
                      </p>
                    )}
                    {s.boundary_type === "modeled" && <p className="text-stone-700">{t("water_modeled")}</p>}
                    {s.phone && (
                      <p>
                        {t("water_call")}{" "}
                        <a href={`tel:${s.phone}`} className="font-semibold underline">
                          {showPhone(s.phone)}
                        </a>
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
                    {/^(TX|LA|NM)\d{7}$/.test(s.pwsid) && isState(report.state) && (
                      <p>
                        {t("water_tests_before")}{" "}
                        {/* The state's own lookup. It has no link to one system's page, so the report gives the number to search for. */}
                        <a href={STATE_INFO[report.state].waterViewer} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
                          {t("water_tests_link")}
                        </a>{" "}
                        {t("water_tests_after", { id: s.pwsid })}
                      </p>
                    )}
                    {tribal && (
                      <p>
                        {t(`overseer_${tribal}`)}{" "}
                        <a href={tribal === "nnepa" ? NM_LINKS.nnepa : NM_LINKS.epaTribal} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
                          {t("overseer_link")}
                          {newTab}
                        </a>
                      </p>
                    )}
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
                    {s.violations_5y.length === 0 ? (
                      <p>{since ? t("violations_none_since", { since }) : t("violations_none")}</p>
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
                        <ViolationNotes lines={lines.slice(0, 6)} newest={report.newestQuarter} />
                        {isNM && radTerms(s.violations_5y).length > 0 && (
                          <>
                            <p className="text-stone-700">{t("rad_intro")}</p>
                            <ul className="list-disc pl-6 text-stone-700">
                              {radTerms(s.violations_5y).map((k) => (
                                <li key={k}>{t(k)}</li>
                              ))}
                            </ul>
                          </>
                        )}
                      </>
                    )}
                    {lc && typeof lc.lead_90th_ppb === "number" && (
                      <>
                        <p>
                          {lc.lead_90th_ppb === 0
                            ? t("lead_result_zero", { date: monthYear(lc.period_end, lang) })
                            : t("lead_result", { date: monthYear(lc.period_end, lang), ppb: lc.lead_90th_ppb })}{" "}
                          {leadAbove(s) ? <strong>{t("lead_above", { level })}</strong> : t("lead_below", { level })}
                        </p>
                        <p className="text-stone-700">{t("lead_system_note")}</p>
                        {lc.period_end && new Date().getFullYear() - Number(lc.period_end.slice(0, 4)) > 5 && (
                          <p className="text-stone-700">{t("lead_old", { year: lc.period_end.slice(0, 4) })}</p>
                        )}
                      </>
                    )}
                    {report.pfas[s.pwsid] &&
                      (() => {
                        const p = report.pfas[s.pwsid];
                        const [a, o] = [p.pfoa_max_ppt, p.pfos_max_ppt];
                        const over =
                          a != null && o != null ? t("pfas_over", { pfoa: a, pfos: o })
                            : a != null ? t("pfas_over_one", { found: "PFOA", ppt: a, none: "PFOS" })
                              : t("pfas_over_one", { found: "PFOS", ppt: o ?? 0, none: "PFOA" });
                        return (
                          <p>
                            {pfasOver(p)
                              ? over
                              : p.any_found
                                ? t("pfas_some")
                                : t("pfas_none")}{" "}
                            <span className="text-stone-700">{t("pfas_rule")}</span>
                          </p>
                        );
                      })()}
                    {[...cards].map((c) => (
                      <CardDisclosure key={c} id={c} level={4} />
                    ))}
                  </>
                );
                // The first system, and any with something to look at, stay open.
                // The rest fold to one line so a ZIP with four systems isn't a wall of text.
                if (wi === 0 || sysAct) {
                  return (
                    <li key={s.pwsid} className="border-t border-stone-200 pt-4">
                      <h3 className="text-xl font-bold">{niceName(s.name)}</h3>
                      {sysAct && wi > 0 && <p className="font-semibold text-amber-900">{t("needs_look")}</p>}
                      {body}
                    </li>
                  );
                }
                return (
                  <li key={s.pwsid} className="border-t border-stone-200 pt-4">
                    <details data-section>
                      <summary className="min-h-12 cursor-pointer">
                        <h3 className="inline text-xl font-bold">{niceName(s.name)}</h3>
                        {shareLine && <span className="block text-stone-700">{shareLine} {t("sys_nothing_flagged")}</span>}
                        {!shareLine && <span className="block text-stone-700">{t("sys_nothing_flagged")}</span>}
                      </summary>
                      <div className="space-y-3 pt-2">{body}</div>
                    </details>
                  </li>
                );
              })}
            </ul>
            {missing}
            <p className="text-stone-700">{t("records_miss")}</p>
            <p className="text-stone-700">
              {t("boil_notices_note")}
              {isNM && (
                <>
                  {" "}
                  <a href={NM_LINKS.boil} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
                    {t("link_boil")}
                    {newTab}
                  </a>
                </>
              )}
            </p>
            {isNM && (
              <p className="text-stone-700">
                {t("pfas_state")}{" "}
                <a href={NM_LINKS.pfas} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
                  {t("pfas_state_link")}
                  {newTab}
                </a>
              </p>
            )}
          </>
        )}
        <div className="space-y-1">
          {report.water.length > 0 && <SourceLine kind="worked" who="who_service_maps" layer="zctaWater" report={report} pick={/service-area-boundaries/i} />}
          {report.water.length > 0 && <SourceLine kind="reported" who="who_epa" layer="water" report={report} pick={/echo\.epa\.gov/i} />}
          {!isNM && report.water.some((w) => w.how === "community" && !tribalOverseer(w.system.pwsid)) && <SourceLine kind="worked" who="who_town_match" layer="zctaWater" report={report} pick={/^$/} />}
          {!isNM && report.water.some((w) => w.how === "community" && tribalOverseer(w.system.pwsid)) && <SourceLine kind="worked" who="who_tribal_match" layer="zctaWater" report={report} pick={/^$/} />}
          {isNM && report.water.some((w) => w.how === "community") && <SourceLine kind="worked" who="who_community" layer="lands" report={report} pick={/census\.gov/i} />}
          {report.lands.length > 0 && <SourceLine kind="worked" who="who_lands" layer="lands" report={report} pick={/census\.gov/i} />}
          {Object.keys(report.pfas).length > 0 && <SourceLine kind="reported" who="who_epa_ucmr" layer="pfas" report={report} />}
          {Object.keys(report.limits).length > 0 && <SourceLine kind="reported" who="who_tceq" layer="limits" report={report} />}
          {Object.keys(report.grades).length > 0 && (
            <>
              <SourceLine kind="reported" who="who_ldh" layer="grades" report={report} fallback="https://ldh.la.gov/watergrade" />
              <p className="text-base text-stone-600">{t("water_grade_note")}</p>
            </>
          )}
        </div>
      </Section>

      <Section id="sec-well" title={t("sec_well")} tone={wellAct ? "act" : "plain"} flag={t("needs_look")} summary={sum.well} open={miss("wells")}>
        <p>{t("well_intro")}</p>
        {isNM && <p>{t("well_hauled")}</p>}
        {miss("wells") ? (
          didntLoad
        ) : !report.well ? (
          <p>{t("well_none")}</p>
        ) : (
          <>
            {(() => {
              const w = report.well!;
              const wells = Math.max(w.arsenic?.wells ?? 0, w.fluoride?.wells ?? 0, w.nitrate?.wells ?? 0, w.sulfate?.wells ?? 0, w.uranium?.wells ?? 0);
              const year = Math.max(
                w.arsenic?.newest_year ?? 0,
                w.fluoride?.newest_year ?? 0,
                w.nitrate?.newest_year ?? 0,
                w.sulfate?.newest_year ?? 0,
                w.uranium?.newest_year ?? 0,
              );
              return (
                <>
                  <p className="text-stone-700">{t("well_wells", { n: wells, year: year || "—" })}</p>
                  {year > 0 && new Date().getFullYear() - year > 15 && <p className="text-stone-700">{t("well_old", { year })}</p>}
                </>
              );
            })()}
            <ul className="list-disc pl-6 space-y-2">
              {report.well.arsenic && <li>{t("well_arsenic", { share: pct(report.well.arsenic.share_over?.arsenic_10) })}</li>}
              {report.well.uranium && (
                <li>
                  {t("well_uranium", { n: Math.round((report.well.uranium.share_over?.uranium_30 ?? 0) * report.well.uranium.wells), wells: report.well.uranium.wells })}
                  {(report.well.uranium.share_over?.uranium_30 ?? 0) > 0 && (
                    <>
                      {" "}
                      {t("well_uranium_where")}
                      {report.nearestMill && <> {t("well_uranium_mill", { name: report.nearestMill.name, miles: Math.max(1, Math.round(report.nearestMill.miles)) })}</>}
                    </>
                  )}
                </li>
              )}
              {report.well.fluoride && (
                <li>
                  {t("well_fluoride", {
                    share2: pct(report.well.fluoride.share_over?.fluoride_2),
                    share4: pct(report.well.fluoride.share_over?.fluoride_4),
                  })}
                </li>
              )}
              {report.well.nitrate && <li>{t("well_nitrate", { share: pct(report.well.nitrate.share_over?.nitrate_10) })}</li>}
              {report.well.sulfate && (
                <li>
                  {t("well_sulfate", {
                    share: pct(report.well.sulfate.share_over?.sulfate_250),
                    share500: pct(report.well.sulfate.share_over?.sulfate_500),
                  })}
                </li>
              )}
            </ul>
            {report.well.aquifers.length > 0 && <p className="text-stone-700">{t("well_aquifer", { aquifers: report.well.aquifers.join(", ") })}</p>}
          </>
        )}
        {report.arsenicModelP !== null && <p>{t("well_model", { p: pct(report.arsenicModelP) })}</p>}
        {["arsenic", ...(isNM ? ["uranium"] : []), "fluoride", "nitrate", "sulfate-and-sulfur-smell", "coliform-and-e-coli"].map((c) => (
          <CardDisclosure key={c} id={c} />
        ))}
        <div className="space-y-1">
          {report.well && <SourceLine kind="worked" who={report.state === "TX" ? "who_twdb" : "who_wqp"} layer="wells" report={report} pick={report.state === "TX" ? /twdb\.texas\.gov/i : /waterquality|wqp/i} />}
          {report.arsenicModelP !== null && <SourceLine kind="model" who="who_usgs" layer="wells" report={report} pick={/usgs|doi\.org\/10\.5066/i} />}
        </div>
      </Section>

      <Section id="sec-nearby" title={t("sec_nearby")} tone="plain" summary={sum.nearby} open={miss("facilities")}>
        {fromWhere && <p className="text-stone-700">{fromWhere}</p>}
        {miss("facilities") && didntLoad}
        {!miss("facilities") && report.tri.length === 0 && report.superfund.length === 0 ? (
          <p>{t("nearby_none", { mi: MILES_NEARBY })}</p>
        ) : null}
        {report.tri.length > 0 && (
          <>
            <p className="font-semibold">{t("nearby_tri", { mi: MILES_NEARBY })}</p>
            <ul className="list-disc pl-6 space-y-2">
              {report.tri.map((f) => (
                <li key={f.id}>
                  {f.total_onsite_lbs > 0
                    ? t("nearby_tri_item", { name: f.name, miles: f.miles.toFixed(1), lbs: n(Math.round(f.total_onsite_lbs)), year: f.year })
                    : t("nearby_tri_item_zero", { name: f.name, miles: f.miles.toFixed(1), year: f.year })}
                  {f.top_chemicals.length > 0 && (
                    <span className="text-stone-700" lang={enName}> ({f.top_chemicals.slice(0, 3).map((c) => c.name).join(", ")})</span>
                  )}
                </li>
              ))}
            </ul>
            <p className="text-stone-700">{t("nearby_tri_note")}</p>
            <CardDisclosure id="toxic-release-facilities" />
          </>
        )}
        {report.superfund.length > 0 && (
          <>
            <p className="font-semibold">{t("nearby_superfund", { mi: MILES_NEARBY })}</p>
            <ul className="list-disc pl-6 space-y-2">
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
            </ul>
            <CardDisclosure id="superfund-sites" />
          </>
        )}
        {report.mines.length > 0 && (
          <>
            <p className="font-semibold">{t("mines_intro", { mi: MILES_NEARBY })}</p>
            <ul className="list-disc pl-6 space-y-2">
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
            </ul>
            {report.minesMore > 0 && <p className="text-stone-700">{t("mines_more", { n: report.minesMore })}</p>}
            <p className="text-stone-700">{t("mines_note")}{report.studies.some((s) => s.id.startsWith("epa-soil-")) && <> {t("mines_soil")}</>}</p>
            <CardDisclosure id="uranium" />
          </>
        )}
        {miss("oilgas") && didntLoad}
        {report.oilGas && (
          <p>
            {t(`oilgas_${report.oilGas.around}${count(report.oilGas.wells)}`, { n: n(report.oilGas.wells), mi: MILES_CLOSE })}{" "}
            <span className="text-stone-700">{t("oilgas_note")}</span>
          </p>
        )}
        {report.dataCenters.length > 0 ? (
          <>
            <p className="font-semibold">{t("nearby_dc", { mi: MILES_DATA_CENTERS })}</p>
            <ul className="list-disc pl-6 space-y-2">
              {report.dataCenters.map((d) => (
                <li key={d.osm_id}>
                  {d.name || d.operator || "—"}, {t("miles_away", { miles: d.miles.toFixed(1) })}
                </li>
              ))}
            </ul>
          </>
        ) : miss("facilities") ? null : (
          <p>{t("nearby_dc_none", { mi: MILES_DATA_CENTERS })}</p>
        )}
        <CardDisclosure id="data-centers" />
        <div className="space-y-1">
          {report.tri.length > 0 && <SourceLine kind="self" who="who_epa" layer="facilities" report={report} pick={/toxics-release-inventory/i} />}
          {report.superfund.length > 0 && <SourceLine kind="reported" who="who_epa" layer="facilities" report={report} pick={/\/frs\/|superfund|sems/i} />}
          {report.mines.length > 0 && <SourceLine kind="worked" who="who_uranium" layer="facilities" report={report} pick={/emnrd\.nm\.gov\/mmd/i} />}
          {report.oilGas && <SourceLine kind="worked" who="who_ocd" layer="oilGas" report={report} />}
          <p className="text-base text-stone-600">
            {t("osm_credit")}{" "}
            <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer" className="underline">
              © OpenStreetMap contributors
            </a>
          </p>
        </div>
      </Section>

      <Section id="sec-home" title={t("sec_home")} summary={sum.home}>
        {isNM && (
          <>
            <p>{t("radon_intro")}</p>
            <p>
              <a href={NM_LINKS.radon} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
                {t("radon_kit")}
                {newTab}
              </a>
            </p>
            <CardDisclosure id="radon" />
          </>
        )}
        <p>{t("home_intro")}</p>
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
        {report.hazards?.housing && <SourceLine kind="worked" who="who_census" layer="hazards" report={report} pick={/census\.gov\/programs-surveys\/acs/i} />}
      </Section>

      <Section id="sec-safe" title={t("sec_safe_water")} summary={sum.safe}>
        <ul className="list-disc pl-6 space-y-2">
          <li>{t("safe_boil")}</li>
          <li>
            {t("safe_baby")}{" "}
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
          <li>{t("safe_no_water")}</li>
        </ul>
      </Section>

      <Section id="sec-climate" title={t("sec_climate")} summary={sum.climate}>
        {miss("hazards") ? (
          didntLoad
        ) : noZipData ? (
          <p>{t("no_zip_data")}</p>
        ) : !report.hazards?.nri ? (
          <p>{t("climate_none")}</p>
        ) : null}
        {report.hazards?.nri ? (
          <ul className="list-disc pl-6 space-y-2">
            {report.hazards.nri.heat_wave && <li>{t("climate_heat", { rating: nri(report.hazards.nri.heat_wave.rating) })}</li>}
            {report.hazards.nri.wildfire && <li>{t("climate_wildfire", { rating: nri(report.hazards.nri.wildfire.rating) })}</li>}
            {report.hazards.nri.riverine_flooding && (
              <li>{t("climate_flood", { rating: nri(report.hazards.nri.riverine_flooding.rating) })}</li>
            )}
            {report.hazards.nri.hurricane && !/not applicable|no rating|insufficient/i.test(report.hazards.nri.hurricane.rating) && (
              <li>{t("climate_hurricane", { rating: nri(report.hazards.nri.hurricane.rating) })}</li>
            )}
            {report.hazards.nri.coastal_flooding && !/not applicable|no rating/i.test(report.hazards.nri.coastal_flooding.rating) && (
              <li>{t("climate_coast", { rating: nri(report.hazards.nri.coastal_flooding.rating) })}</li>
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
        <p className="text-stone-700">{t("climate_note")}</p>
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

      <Section id="sec-air" title={t("sec_air")} tone={latestPm && latestPm.value > 9 ? "act" : "plain"} flag={t("needs_look")} summary={sum.air}>
        {miss("hazards") ? (
          didntLoad
        ) : noZipData ? (
          <p>{t("no_zip_data")}</p>
        ) : latestPm ? (
          <p>
            {t("air_pm", { year: latestPm.year, v: latestPm.value.toFixed(1) })}{" "}
            {latestPm.value > 9 ? <strong>{t("air_pm_above")}</strong> : t("air_pm_below")}
          </p>
        ) : (
          <p>{t("air_none")}</p>
        )}
        {isNM && !noZipData && latestDays && (
          <p>
            {t(`air_days${count(latestDays.days)}`, { year: latestDays.year, n: latestDays.days })}{" "}
            {latestDays.days > 0 && <span className="text-stone-700">{t("air_days_note")}</span>}
          </p>
        )}
        {isNM && <p className="text-stone-700">{t("air_radiation")}</p>}
        <CardDisclosure id="fine-particles-pm25" />
        {latestPm && <SourceLine kind="worked" who="who_cdc" layer="hazards" report={report} pick={/data\.cdc\.gov/i} />}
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
                <h3 className="text-xl font-bold">{words.title}</h3>
                {words.distance_note && <p className="font-semibold">{words.distance_note}</p>}
                <p className="text-stone-700">
                  {words.who
                    ? t("study_who_full", { who: words.who, when: words.when })
                    : t("study_who", { who: s.who, kind: t(`study_kind_${s.who_kind.replace(/ /g, "_")}`), when: words.when })}
                </p>
                <p>
                  <strong>{t("study_found")}</strong> {words.found}
                </p>
                <p>
                  <strong>{t("study_cant")}</strong> {words.cant_tell}
                </p>
                <p>
                  <a href={s.url} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
                    {t("study_read")}
                  </a>
                </p>
              </article>
            );
          })}
          <p className="text-stone-700">{t("studies_note")}</p>
        </Section>
      )}

      <Section id="sec-moving" title={t("sec_moving")} summary={sum.moving}>
        <p>{t("moving_intro")}</p>
        <ul className="list-disc pl-6 space-y-2">
          <li>{t("moving_water")}</li>
          <li>{t("moving_well")}</li>
          <li>{t("moving_flood")}</li>
          <li>{t("moving_nearby")}</li>
          <li>{t("moving_lead")}</li>
          {isNM && <li>{t("moving_radon")}</li>}
        </ul>
      </Section>

      {report.dataBuilt && <p className="text-lg text-stone-700">{t("data_as_of", { date: fullDate(report.dataBuilt, lang) })}</p>}
      <p className="text-lg text-stone-700 border-t border-stone-300 pt-4">{t("not_advice")}</p>

      <div className="print:hidden" data-no-read>
        <button type="button" onClick={onReset} className={`${btn} w-full sm:w-auto`}>
          <span aria-hidden="true">← </span>
          {t("new_search")}
        </button>
      </div>
    </div>
    </div>
  );
}
