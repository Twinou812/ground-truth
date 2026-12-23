"use client";
import { createContext, useCallback, useContext, useEffect, useState, useSyncExternalStore } from "react";
import { translate, type Lang } from "@/lib/i18n";
import type { StateCode } from "@/lib/states";

type Ctx = {
  lang: Lang;
  setLang: (l: Lang) => void;
  /** The US state being looked at. Not saved anywhere: it starts as Texas each visit. */
  st: StateCode;
  setSt: (s: StateCode) => void;
  t: (k: string, p?: Record<string, string | number>) => string;
};
let memory: Lang | null = null;
const listeners = new Set<() => void>();
function subscribe(f: () => void) {
  listeners.add(f);
  return () => listeners.delete(f);
}
function readLang(): Lang {
  if (memory) return memory;
  let saved: string | null = null;
  try {
    saved = window.localStorage.getItem("gt-lang");
  } catch {}
  if (saved === "es" || saved === "en") return (memory = saved);
  return (memory = navigator.language?.toLowerCase().startsWith("es") ? "es" : "en");
}

const LangContext = createContext<Ctx | null>(null);

export function LangProvider({ children }: { children: React.ReactNode }) {
  // The language choice is kept on this device only.
  const lang = useSyncExternalStore(subscribe, readLang, () => "en" as Lang);
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);
  const setLang = useCallback((l: Lang) => {
    try {
      window.localStorage.setItem("gt-lang", l);
    } catch {}
    memory = l;
    listeners.forEach((f) => f());
  }, []);
  const [st, setSt] = useState<StateCode>("TX");
  const t = useCallback((k: string, p?: Record<string, string | number>) => translate(lang, k, p, st), [lang, st]);
  return <LangContext.Provider value={{ lang, setLang, st, setSt, t }}>{children}</LangContext.Provider>;
}

export function useLang() {
  const ctx = useContext(LangContext);
  if (!ctx) throw new Error("useLang must be used inside LangProvider");
  return ctx;
}

/** Sets the browser tab title in the chosen language (screen readers announce it on page changes). */
export function useDocTitle(title: string) {
  useEffect(() => {
    if (!title) return;
    const apply = () => {
      if (document.title !== title) document.title = title;
    };
    apply();
    // The page's built-in English title can be written in after this runs, so put ours back.
    const watch = new MutationObserver(apply);
    watch.observe(document.head, { childList: true, subtree: true, characterData: true });
    return () => watch.disconnect();
  }, [title]);
}
