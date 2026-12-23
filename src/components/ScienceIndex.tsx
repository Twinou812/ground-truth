"use client";
import Link from "next/link";
import type { ScienceCard } from "@/lib/types";
import { useDocTitle, useLang } from "./LangProvider";

const ORDER = ["water", "well", "air", "home", "industry", "climate"] as const;

type Brief = Pick<ScienceCard, "id" | "name" | "category" | "what_it_is">;

export function ScienceIndex({ cards: both }: { cards: { en: Brief[]; es: Brief[] } }) {
  const { t, lang } = useLang();
  useDocTitle(t("science_title"));
  const cards = [...both[lang]].sort((a, b) => a.name.localeCompare(b.name, lang));
  // A Spanish list may still hold a card that is only in English; mark it so it's read in English.
  const enText = new Map(both.en.map((c) => [c.id, c.what_it_is]));
  const isEnglish = (c: Brief) => lang === "es" && enText.get(c.id) === c.what_it_is;
  return (
    <div className="space-y-8">
      <div className="space-y-2">
        <h1 className="text-3xl sm:text-4xl font-bold">{t("science_title")}</h1>
        <p className="text-xl text-stone-700">{t("science_intro")}</p>
      </div>
      {ORDER.map((cat) => {
        const list = cards.filter((c) => c.category === cat);
        if (list.length === 0) return null;
        return (
          <section key={cat} className="space-y-3">
            <h2 className="text-2xl font-bold">{t(`cat_${cat}`)}</h2>
            <ul className="space-y-3">
              {list.map((c) => (
                <li key={c.id} lang={isEnglish(c) ? "en" : undefined}>
                  <Link href={`/science/${c.id}/`} className="block rounded-xl border-2 border-stone-300 bg-white p-4 hover:border-emerald-800">
                    <span className="text-xl font-semibold text-emerald-900 underline underline-offset-4">{c.name}</span>
                    <span className="block text-lg text-stone-700">{c.what_it_is}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}
