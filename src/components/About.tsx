"use client";
import type { SourceLine } from "@/lib/meta-server";
import { useDocTitle, useLang } from "./LangProvider";
import { fullDate } from "@/lib/dates";
import { OPENING } from "@/lib/opening";

export function About({ sources: list, built }: { sources: SourceLine[]; built: { from: string; to: string } | null }) {
  const { t, lang } = useLang();
  useDocTitle(t("about_title"));
  const x = {
    title: t("about_title"),
    what_h: t("about_what_h"),
    what: t("about_what"),
    for_h: t("about_for_h"),
    for: t("about_for"),
    gaps_h: t("about_gaps_h"),
    gaps: t("about_gaps"),
    current_h: t("about_current_h"),
    current: t("about_current"),
    private_h: t("about_private_h"),
    private: [t("about_private_1"), t("about_private_2"), t("about_private_3") + (OPENING === "first" ? ` ${t("about_private_ok")}` : "")],
    data_h: t("about_data_h"),
    data_intro: t("about_data_intro"),
    honest_h: t("about_honest_h"),
    honest: [t("about_honest_1"), t("about_honest_2"), t("about_honest_3"), t("about_honest_4"), t("about_honest_5")],
    made_h: t("about_made_h"),
    made: t("about_made"),
    sci_h: t("about_sci_h"),
    sci: t("about_sci"),
    fix_h: t("about_fix_h"),
    fix: t("about_fix"),
  };
  const sources = new Map(list.map((s) => [s.name, s]));

  return (
    <article className="space-y-8 text-lg leading-relaxed">
      <h1 className="text-3xl sm:text-4xl font-bold">{x.title}</h1>
      <section>
        <h2 className="text-2xl font-bold">{x.what_h}</h2>
        <p>{x.what}</p>
      </section>
      {/* The first page links here. */}
      <section id="limits">
        <h2 className="text-2xl font-bold">{x.for_h}</h2>
        <p>{x.for}</p>
      </section>
      <section>
        <h2 className="text-2xl font-bold">{x.honest_h}</h2>
        <ul className="list-disc pl-6 space-y-2">
          {x.honest.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
      </section>
      <section>
        <h2 className="text-2xl font-bold">{x.gaps_h}</h2>
        <p>{x.gaps}</p>
      </section>
      <section>
        <h2 className="text-2xl font-bold">{x.current_h}</h2>
        <p>{x.current}</p>
      </section>
      <section>
        <h2 className="text-2xl font-bold">{x.private_h}</h2>
        <ul className="list-disc pl-6 space-y-2">
          {x.private.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
      </section>
      <section>
        <h2 className="text-2xl font-bold">{x.data_h}</h2>
        <p>{x.data_intro}</p>
        {built && <p className="text-stone-700">{t("about_data_built", { from: fullDate(built.from, lang), to: fullDate(built.to, lang) })}</p>}
        {sources.size > 0 && (
          <ul className="list-disc pl-6 space-y-1 mt-2">
            {[...sources.values()].map((s) => (
              <li key={s.name} lang={lang === "es" ? "en" : undefined}>
                {s.url && /^https:\/\//.test(s.url) ? (
                  <a href={s.url} target="_blank" rel="noopener noreferrer" className="underline">
                    {s.name}
                    <span className="sr-only"> {t("new_tab")}</span>
                  </a>
                ) : (
                  s.name
                )}
                {s.pulled ? ` (${s.pulled})` : ""}
              </li>
            ))}
          </ul>
        )}
        <p>{t("about_kinds")}</p>
        <p>{t("not_affiliated")}</p>
        <p>
          {t("osm_credit_about")}{" "}
          <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer" className="underline">
            © OpenStreetMap contributors
          </a>
        </p>
        <p lang="en">This product uses the Federal Emergency Management Agency&apos;s OpenFEMA API, but is not endorsed by FEMA.</p>
        <p>{t("about_code_license")}</p>
      </section>
      <section>
        <h2 className="text-2xl font-bold">{x.sci_h}</h2>
        <p>{x.sci}</p>
      </section>
      <section>
        <h2 className="text-2xl font-bold">{x.made_h}</h2>
        <p>{x.made}</p>
      </section>
      <section>
        <h2 className="text-2xl font-bold">{x.fix_h}</h2>
        <p>{x.fix}</p>
      </section>
    </article>
  );
}
