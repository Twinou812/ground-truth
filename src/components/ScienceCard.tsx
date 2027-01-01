"use client";
import { stateName } from "@/lib/states";
import type { ScienceCard as Card } from "@/lib/types";
import { CertaintyBadge } from "./Certainty";
import { useLang } from "./LangProvider";
import { fullDate } from "@/lib/dates";
import { SourceLink, sourceHref } from "./SourceLink";
import { InCard, Words } from "./Terms";

// Words inside the limits' value and unit fields, for Spanish readers.
const ES_WORDS: Record<string, string> = {
  "built before": "construidas antes de",
  "chance of flooding each year": "de probabilidad de inundación cada año",
  "full-time workers or more": "trabajadores de tiempo completo o más",
  "gallons per year or more": "galones al año o más",
  "gallons a day or more": "galones al día o más",
  "gallons a day per person": "galones al día por persona",
  "gallons a minute or less": "galones por minuto o menos",
  "megawatts or more": "megavatios o más",
  "mg/L (as nitrogen)": "mg/L (como nitrógeno)",
  "square feet or less": "pies cuadrados o menos",
  "pCi/L or more": "pCi/L o más",
  "°F (35°C) air temperature": "°F (35°C) de temperatura del aire",
  "°F or higher": "°F o más",
  "10 million": "10 millones",
  days: "días",
  ounces: "onzas",
  "meals a month": "comidas al mes",
  absent: "ausente (nada)",
  none: "ninguno",
};

/** A step that says to call 911, like the gas leak: a price beside it would read wrong. */
const urgent = (s: Card["what_you_can_do"][number]) => !!s.always || /\b911\b/.test(s.step);

export function ScienceCardView({
  card,
  compact = false,
  english = false,
  level,
  picker,
}: {
  card: Card;
  compact?: boolean;
  /** True when Spanish was asked for but only the English card exists. */
  english?: boolean;
  /** Heading level for the card's parts. On its own page the card name is the h1 and parts are h2. */
  level?: 2 | 3 | 4;
  /** On the card's own page: where to pick a state, so the steps and phone numbers are that state's. */
  picker?: React.ReactNode;
}) {
  const { t, lang, st } = useLang();
  // The names of elements and chemicals get their short form here too, and a link to their card when it's another one.
  const words = (x: string) => <Words lang={lang === "es" && english ? "en" : undefined}>{x}</Words>;
  const w = (x: string) => (lang === "es" ? (ES_WORDS[x] ?? x) : x);
  const H = `h${level ?? (compact ? 3 : 2)}` as "h2" | "h3" | "h4";
  const englishOnly = lang === "es" && english;
  // When only the English card exists, the card text is English but our own labels stay Spanish.
  const ui = englishOnly ? "es" : undefined;
  return (
    <InCard.Provider value={card.id}>
    <article className="space-y-5 text-lg leading-relaxed" lang={englishOnly ? "en" : undefined}>
      {englishOnly && (
        <p lang="es" className="rounded-lg bg-amber-50 border-2 border-amber-700 px-4 py-2 text-lg">
          {t("card_english_only")}
        </p>
      )}
      {!compact && <h1 className="text-3xl sm:text-4xl font-bold">{words(card.name)}</h1>}
      {card.local_for && card.local_for !== st && (
        <p lang={ui} className="rounded-lg bg-amber-50 border-2 border-amber-700 px-4 py-2 text-lg">
          {t(card.pick ? "card_other_examples" : "card_other_steps", { from: stateName(card.local_for, lang) })}
        </p>
      )}
      <section>
        <H lang={ui} className="text-xl font-bold">{t("card_what")}</H>
        <p>{words(card.what_it_is)}</p>
        {card.maker && <p className="mt-2">{t("maker_top")}</p>}
      </section>
      <section>
        <H lang={ui} className="text-xl font-bold">{t("card_where")}</H>
        <p>{words(card.where_it_comes_from)}</p>
      </section>
      {card.sites && <SitesPart list={card.sites} state={card.maker?.state ?? ""} H={H} />}
      <section>
        <H lang={ui} className="text-xl font-bold">{t("card_health")}</H>
        <ul className="space-y-4 mt-2">
          {card.health.map((h, i) => (
            <li key={i} className="rounded-xl border border-stone-200 bg-white p-4">
              <div lang={ui}>
                <CertaintyBadge c={h.certainty} />
              </div>
              <p className="mt-2">{words(h.statement)}</p>
              <p className="mt-1 text-stone-700">{words(t("card_who_studied", { who: h.who_studied }))}</p>
              <p className="mt-1 text-stone-700">
                {t("sources")}:{" "}
                {h.sources.map((s, j) => (
                  <span key={j}>
                    {j > 0 && ", "}
                    <SourceLink s={s} />
                  </span>
                ))}
              </p>
            </li>
          ))}
        </ul>
      </section>
      <section>
        <H lang={ui} className="text-xl font-bold">{t("card_risk")}</H>
        <p>{words(card.most_at_risk)}</p>
      </section>
      {card.limits.length > 0 && (
        <section>
          <H lang={ui} className="text-xl font-bold">{t("card_limits")}</H>
          <ul className="mt-2 space-y-2">
            {card.limits.map((l, i) => (
              <li key={i}>
                <span className="font-semibold">{words(l.label)}:</span> {lang === "es" && l.value === "none" && l.label.startsWith("Meta") ? "ninguna" : w(l.value)} {w(l.unit)}
                {l.note ? <span className="text-stone-700">: {words(l.note)}</span> : null}
              </li>
            ))}
          </ul>
        </section>
      )}
      <section>
        <H lang={ui} className="text-xl font-bold">{t("card_do")}</H>
        {card.what_you_can_do.length > 0 && (
          <ol className="mt-2 space-y-3 list-decimal pl-6">
            {card.what_you_can_do.map((s, i) => (
              <li key={i}>
                {words(s.step)}{!urgent(s) && <span className="text-stone-700"> ({words(t("cost", { cost: s.cost }))})</span>}
              </li>
            ))}
          </ol>
        )}
        {picker && <div lang={ui}>{picker}</div>}
      </section>
      {card.who_to_call.length > 0 && (
        <section>
          <H lang={ui} className="text-xl font-bold">{t("card_call")}</H>
          <ul className="mt-2 space-y-2">
            {card.who_to_call.map((c, i) => {
              const href = c.url ? sourceHref(c.url) : null;
              return (
                <li key={i}>
                  {href ? (
                    <a href={href} target="_blank" rel="noopener noreferrer" className="font-semibold underline">
                      {c.name}
                      <span className="sr-only"> {t("new_tab")}</span>
                    </a>
                  ) : (
                    <span className="font-semibold">{words(c.name)}</span>
                  )}
                  : {words(c.why)}
                </li>
              );
            })}
          </ul>
        </section>
      )}
      {card.maker && <MakerPart maker={card.maker} H={H} />}
      <section className="rounded-xl bg-stone-100 p-4">
        <H lang={ui} className="text-xl font-bold">{t("card_honest")}</H>
        <p>{words(card.honest_limits)}</p>
      </section>
      <p className="text-stone-700">{t("last_checked", { date: card.last_checked })}</p>
    </article>
    </InCard.Provider>
  );
}

const KINDS = ["confirmed", "reported", "guess", "talks"] as const;

/** On the data center card: Claude wrote it, Anthropic makes Claude, and which sites in the state are tied to Anthropic. On the card's own page, before a state is picked, it lists every state's. */
function MakerPart({ maker, H }: { maker: NonNullable<Card["maker"]>; H: "h2" | "h3" | "h4" }) {
  const { t, lang } = useLang();
  const Sub = `h${Number(H[1]) + 1}` as "h3" | "h4" | "h5";
  const state = maker.state ? stateName(maker.state, lang) : t("maker_us");
  const date = fullDate(maker.checked, lang);
  return (
    <section data-maker={maker.state}>
      <H className="text-xl font-bold">{t("maker_h")}</H>
      <p>{t("maker_intro")}</p>
      <p className="mt-1 text-stone-700">
        {t("maker_filing")}: <SourceLink s={maker.filing} />
      </p>
      {KINDS.map((k) => {
        const sites = maker.sites.filter((s) => s.kind === k);
        return sites.length === 0 ? null : (
          <div key={k} className="mt-4">
            <Sub className="font-bold">{t(`maker_${k}`, { state })}</Sub>
            <SiteList sites={sites} />
          </div>
        );
      })}
      {maker.sites.length === 0 && <p className="mt-4">{t("maker_none", { state, date })}</p>}
      <p className="mt-4">{t("maker_more", { date })}</p>
    </section>
  );
}

/** Each site with what is known, who published it and when. */
function SiteList({ sites }: { sites: NonNullable<Card["sites"]>["sites"] }) {
  const { t, lang } = useLang();
  return (
    <ul className="mt-2 space-y-4">
      {sites.map((s) => (
        <li key={s.place + s.text} className="rounded-xl border border-stone-200 bg-white p-4">
          <p className="font-semibold">{s.place}</p>
          <p>{s.text}</p>
          <p className="mt-1 text-stone-700">
            {t("sources")}:{" "}
            {s.sources.map((u, j) => (
              <span key={u.url}>
                {j > 0 && "; "}
                {u.who}, {u.read ? t("src_read", { date: fullDate(u.date, lang) }) : fullDate(u.date, lang)} (<SourceLink s={u.url} />)
              </span>
            ))}
          </p>
        </li>
      ))}
    </ul>
  );
}

/** On the data center card: every other company's sites and plans we name in the state, by the same rules (content/DATA-CENTER-RULES.md). */
function SitesPart({ list, state, H }: { list: NonNullable<Card["sites"]>; state: string; H: "h2" | "h3" | "h4" }) {
  const { t, lang } = useLang();
  const Sub = `h${Number(H[1]) + 1}` as "h3" | "h4" | "h5";
  return (
    <section data-sites={state}>
      <H className="text-xl font-bold">{t("sites_h", { state: state ? stateName(state, lang) : t("maker_us") })}</H>
      <p>{t("sites_intro")}</p>
      {(["confirmed", "reported"] as const).map((k) => {
        const sites = list.sites.filter((s) => s.kind === k);
        return sites.length === 0 ? null : (
          <div key={k} className="mt-4">
            <Sub className="font-bold">{t(`sites_${k}`)}</Sub>
            <SiteList sites={sites} />
          </div>
        );
      })}
      <p className="mt-4">{t("dcn_checked", { date: fullDate(list.checked, lang) })}</p>
    </section>
  );
}
