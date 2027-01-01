"use client";
import Link from "next/link";
import { showHome } from "@/lib/steps";
import { useLang } from "./LangProvider";
import { ThemeToggle } from "./ThemeToggle";

// Links and buttons here are at least 44 px tall so they are easy to tap.
const navItem = "inline-flex min-h-11 items-center rounded-lg px-2 underline underline-offset-4 decoration-stone-600 hover:decoration-stone-900";

export function Header() {
  const { t, lang, setLang } = useLang();
  const other = lang === "en" ? "es" : "en";
  return (
    <header className="border-b border-stone-300 bg-[var(--panel)] print:hidden">
      <a
        href="#main"
        onClick={(e) => {
          // Not a step of its own: Back would seem to do nothing.
          e.preventDefault();
          const main = document.getElementById("main");
          main?.scrollIntoView({ block: "start" });
          main?.focus({ preventScroll: true });
        }}
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded-lg focus:bg-white focus:px-4 focus:py-3 focus:text-lg focus:font-semibold"
      >
        {t("skip_to_content")}
      </a>
      <div className="mx-auto max-w-3xl flex flex-wrap items-center justify-between gap-x-3 gap-y-1 px-4 py-2">
        <Link
          href="/"
          onClick={(e) => {
            if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return; // opens in another tab or window
            if (showHome()) e.preventDefault();
          }}
          className="inline-flex min-h-11 items-center text-2xl font-bold text-emerald-900"
          lang="en"
        >
          {t("site_name")}
        </Link>
        <nav aria-label={t("nav_label")} className="flex flex-wrap items-center gap-x-2 gap-y-1 text-lg">
          <Link href="/science/" className={navItem}>
            {t("nav_science")}
          </Link>
          <Link href="/about/" className={navItem}>
            {t("nav_about")}
          </Link>
          <button
            type="button"
            onClick={() => setLang(other)}
            className="min-h-11 rounded-full border-2 border-stone-600 bg-white px-4 font-semibold"
            lang={other}
          >
            {t("lang_toggle")}
          </button>
          <ThemeToggle />
        </nav>
      </div>
      {t("ai_translation") && (
        <p className="mx-auto max-w-3xl px-4 pb-3 text-base text-stone-700">{t("ai_translation")}</p>
      )}
    </header>
  );
}

export function Footer() {
  const { t } = useLang();
  return (
    <footer className="mt-12 border-t border-stone-300 bg-[var(--panel)]">
      <div className="mx-auto max-w-3xl px-4 py-6 space-y-2 text-lg text-stone-700">
        <p>{t("privacy_line")}</p>
        <p>{t("not_advice")}</p>
        <p>{t("not_affiliated")}</p>
        {t("ai_translation") && <p>{t("ai_translation")}</p>}
        <p>
          {t("footer_from")}{" "}
          <a href="https://onthehousesoftware.com" className="underline" lang="en">
            On the House Software
          </a>
          .
        </p>
      </div>
    </footer>
  );
}
