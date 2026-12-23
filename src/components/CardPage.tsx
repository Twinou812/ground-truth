"use client";
import Link from "next/link";
import type { ScienceCard } from "@/lib/types";
import { useDocTitle, useLang } from "./LangProvider";
import { ScienceCardView } from "./ScienceCard";

export function CardPage({ en, es }: { en: ScienceCard; es: ScienceCard | null }) {
  const { lang, t } = useLang();
  const card = lang === "es" && es ? es : en;
  useDocTitle(`${card.name} · Ground Truth`);
  return (
    <div className="space-y-6">
      <Link href="/science/" className="inline-flex min-h-11 items-center text-lg underline underline-offset-4">
        <span aria-hidden="true">←&nbsp;</span>
        {t("back_to_science")}
      </Link>
      <ScienceCardView card={card} english={lang === "es" && !es} />
    </div>
  );
}
