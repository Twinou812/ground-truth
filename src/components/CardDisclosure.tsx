"use client";
import { useEffect, useState } from "react";
import { loadCard } from "@/lib/data";
import { cardIn } from "@/lib/terms";
import type { ScienceCard } from "@/lib/types";
import { useLang } from "./LangProvider";
import { ScienceCardView } from "./ScienceCard";
import { InCard, Words } from "./Terms";

/** "What the science says about X" — opens the card right here, no new page.
 * `level` is the heading level for the card's own parts (one below the section it sits in). */
export function CardDisclosure({ id: asked, level = 3 }: { id: string; level?: 3 | 4 }) {
  const { t, lang, st } = useLang();
  const id = cardIn(asked, st);
  const [open, setOpen] = useState(false);
  const [loaded, setLoaded] = useState<{ card: ScienceCard | null; english: boolean } | null>(null);
  useEffect(() => {
    let live = true;
    if (st) loadCard(id, lang, st).then((r) => live && setLoaded(r));
    return () => {
      live = false;
    };
  }, [id, lang, st]);
  const card = loaded?.card;
  // It marks its place before it has loaded, so a link in the report can tell that the card is here.
  if (!card) return <span hidden data-card={id} />;
  const english = lang === "es" && loaded?.english;
  return (
    <details
      data-card={id}
      className="mt-3 scroll-mt-4 rounded-xl border-2 border-stone-300 bg-[var(--panel)]"
      open={open}
      onToggle={(e) => setOpen((e.target as HTMLDetailsElement).open)}
    >
      <summary className="min-h-12 cursor-pointer px-4 py-3 text-lg font-semibold text-emerald-900">
        {t("learn_more")}: <span lang={english ? "en" : undefined}><InCard.Provider value={id}><Words lang={english ? "en" : undefined}>{card.name}</Words></InCard.Provider></span>
      </summary>
      <div className="px-4 pb-4">{open && <ScienceCardView card={card} compact english={loaded?.english} level={level} />}</div>
    </details>
  );
}
