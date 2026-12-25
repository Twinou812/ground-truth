"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { loadCard } from "@/lib/data";
import type { ScienceCard } from "@/lib/types";
import { useDocTitle, useLang } from "./LangProvider";
import { ScienceCardView } from "./ScienceCard";

export function CardPage({ en, es }: { en: ScienceCard; es: ScienceCard | null }) {
  const { lang, t, st } = useLang();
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
  useDocTitle(`${card.name} · Ground Truth`);
  return (
    <div className="space-y-6">
      <Link href="/science/" className="inline-flex min-h-11 items-center text-lg underline underline-offset-4">
        <span aria-hidden="true">←&nbsp;</span>
        {t("back_to_science")}
      </Link>
      <ScienceCardView card={card} english={lang === "es" && (mine ? mine.english : !es)} />
    </div>
  );
}
