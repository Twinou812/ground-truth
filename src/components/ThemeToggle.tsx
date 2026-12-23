"use client";
import { useSyncExternalStore } from "react";
import { useLang } from "./LangProvider";

type Theme = "light" | "dark";

function current(): Theme {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}
const listeners = new Set<() => void>();
function subscribe(f: () => void) {
  listeners.add(f);
  return () => listeners.delete(f);
}

/** Light or dark colors. Starts from the phone's own setting; a choice made
 * here is kept on this phone only. */
export function ThemeToggle() {
  const { t } = useLang();
  // Reads what the early script in the page head already set.
  const theme = useSyncExternalStore<Theme | null>(subscribe, current, () => null);
  if (!theme) return null;
  const next: Theme = theme === "dark" ? "light" : "dark";
  return (
    <button
      type="button"
      onClick={() => {
        document.documentElement.dataset.theme = next;
        try {
          window.localStorage.setItem("gt-theme", next);
        } catch {}
        listeners.forEach((f) => f());
      }}
      aria-label={t(next === "dark" ? "theme_label_dark" : "theme_label_light")}
      className="min-h-11 rounded-full border-2 border-stone-600 bg-white px-4 font-semibold"
    >
      <span aria-hidden="true">{next === "dark" ? "\u263E " : "\u2600 "}</span>
      {t(next === "dark" ? "theme_dark" : "theme_light")}
    </button>
  );
}
