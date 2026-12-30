"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { loadCard } from "@/lib/data";
import { stateName } from "@/lib/states";
import type { ScienceCard } from "@/lib/types";
import { useDocTitle, useLang } from "./LangProvider";
import { ScienceCardView } from "./ScienceCard";
import { TermsProvider } from "./Terms";

/** `all`: every card that has a page, so a name in this card links only to a page that is there. */
export function CardPage({ en, es, all }: { en: ScienceCard; es: ScienceCard | null; all: string[] }) {
  const { lang, t, st: looking } = useLang();
  // Picked here, for this card only: it doesn't change the state the rest of the site shows.
  const [picked, setPicked] = useState<string | null>(null);
  const st = picked ?? looking;
  // While someone is looking at a state, the card gives that state's own steps and phone numbers.
  const [own, setOwn] = useState<{ card: ScienceCard; english: boolean; st: string; lang: string } | null>(null);
  useEffect(() => {
    let live = true;
    if (st) loadCard(en.id, lang, st).then((r) => live && r.card && setOwn({ card: r.card, english: r.english, st, lang }));
    return () => {
      live = false;
    };
  }, [en.id, lang, st]);
  const mine = own && own.st === st && own.lang === lang ? own : null;
  const card = mine?.card ?? (lang === "es" && es ? es : en);
  const states = en.pick ?? [];
  const picker = states.length > 0 && (
    <div className="mt-4 space-y-2 rounded-xl border-2 border-stone-300 p-4">
      <p>{t("card_pick")}</p>
      <label className="flex flex-wrap items-center gap-3 font-semibold">
        {t("card_pick_label")}
        <select
          className="min-h-12 rounded-lg border-2 border-stone-600 bg-white px-3 text-lg font-normal"
          value={st && states.includes(st) ? st : ""}
          onChange={(e) => setPicked(e.target.value || null)}
        >
          <option value="">{t("card_pick_none")}</option>
          {states.map((s) => (
            <option key={s} value={s}>{stateName(s, lang)}</option>
          ))}
        </select>
      </label>
    </div>
  );
  useDocTitle(`${card.name} · Ground Truth`);
  return (
    <TermsProvider cards={all} within="gt-card">
    <div id="gt-card" className="space-y-6">
      <Link href="/science/" className="inline-flex min-h-11 items-center text-lg underline underline-offset-4">
        <span aria-hidden="true">←&nbsp;</span>
        {t("back_to_science")}
      </Link>
      <ScienceCardView card={card} english={lang === "es" && (mine ? mine.english : !es)} picker={picker} />
    </div>
    </TermsProvider>
  );
}
