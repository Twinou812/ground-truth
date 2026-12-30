"use client";
// The opening screen: what the report can get wrong, and one OK button to get in. src/lib/opening.ts says when it shows.
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";
import { OPENING, OPENING_KEY, READING_KEY } from "@/lib/opening";
import { useLang } from "./LangProvider";
import { ThemeToggle } from "./ThemeToggle";

const root = () => document.documentElement;
const noteReading = (on: boolean) => {
  try {
    if (on) window.sessionStorage.setItem(READING_KEY, "1");
    else window.sessionStorage.removeItem(READING_KEY);
  } catch {}
};

export function Opening() {
  const { t, lang, setLang } = useLang();
  const path = usePathname();
  const heading = useRef<HTMLHeadingElement>(null);
  // Set while a person reads the About page from here, before pressing OK. The screen comes back when they leave it.
  const reading = useRef(false);
  useEffect(() => {
    if (path.startsWith("/about")) {
      try {
        if (window.sessionStorage.getItem(READING_KEY) === "1") reading.current = true;
      } catch {}
      return;
    }
    noteReading(false);
    if (!reading.current) return;
    reading.current = false;
    root().dataset.opening = "1";
    window.scrollTo(0, 0);
    heading.current?.focus({ preventScroll: true });
  }, [path]);

  const ok = () => {
    if (OPENING === "first")
      try {
        window.localStorage.setItem(OPENING_KEY, "1");
      } catch {}
    reading.current = false;
    noteReading(false);
    delete root().dataset.opening;
    // A link to one part of a page still goes there: it couldn't scroll while the page was hidden.
    const part = window.location.hash ? document.getElementById(window.location.hash.slice(1)) : null;
    if (part) part.scrollIntoView({ block: "start" });
    else window.scrollTo(0, 0);
    document.getElementById("main")?.focus({ preventScroll: true });
  };
  const other = lang === "en" ? "es" : "en";
  return (
    <div id="gt-opening" role="main" aria-labelledby="gt-opening-title" data-no-read className="mx-auto w-full max-w-xl px-4 py-6 print:hidden">
      <div className="flex flex-wrap justify-end gap-2 text-lg">
        <button type="button" onClick={() => setLang(other)} lang={other} className="min-h-11 rounded-full border-2 border-stone-600 bg-white px-4 font-semibold">
          {t("lang_toggle")}
        </button>
        <ThemeToggle />
      </div>
      <div className="mt-6 space-y-4 rounded-2xl border border-stone-300 bg-white p-5 text-xl leading-relaxed">
        <h1 id="gt-opening-title" ref={heading} tabIndex={-1} className="text-3xl font-bold" lang="en">
          {t("site_name")}
        </h1>
        <p>{t("front_limits")}</p>
        <p>
          <Link
            href="/about/#limits"
            onClick={(e) => {
              if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return; // opens in another tab or window
              reading.current = true;
              noteReading(true);
              delete root().dataset.opening;
            }}
            className="inline-flex min-h-11 items-center font-semibold underline underline-offset-4"
          >
            {t("front_limits_link")}
          </Link>
        </p>
        <button type="button" onClick={ok} className="min-h-14 w-full rounded-xl bg-emerald-800 px-6 py-3 text-xl font-semibold text-white">
          {t("opening_ok")}
        </button>
      </div>
    </div>
  );
}
