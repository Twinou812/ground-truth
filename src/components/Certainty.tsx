"use client";
import type { Certainty } from "@/lib/types";
import { useLang } from "./LangProvider";

const style: Record<Certainty, string> = {
  strong: "bg-emerald-100 text-emerald-900 border-emerald-700",
  moderate: "bg-sky-100 text-sky-900 border-sky-700",
  low: "bg-amber-50 text-amber-900 border-amber-700",
  unknown: "bg-stone-100 text-stone-800 border-stone-600",
  contested: "bg-violet-100 text-violet-900 border-violet-700",
};

/** "How sure the science is: Likely" — said in words, not only by color. */
export function CertaintyBadge({ c }: { c: Certainty }) {
  const { t } = useLang();
  return (
    <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-base text-stone-700">
      <span>{t("certainty_label")}:</span>
      <span className={`inline-block rounded-lg border px-3 py-0.5 text-base font-semibold ${style[c] ?? style.unknown}`}>
        {t(`certainty_${c}`)}
      </span>
    </p>
  );
}
