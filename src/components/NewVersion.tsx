"use client";
// Says that the site was updated since this page was opened, with a button to load it again. It never reloads by itself:
// someone may be reading a report, or have no signal to load it with.
import { useEffect, useState } from "react";
import { EVERY, isOld, siteVersion } from "@/lib/version";
import { useLang } from "./LangProvider";

const TRIED = "gt-reloaded-for";

export function NewVersion() {
  const { t } = useLang();
  const [site, setSite] = useState<string | null>(null);
  useEffect(() => {
    if (process.env.NODE_ENV !== "production") return;
    let last = 0;
    const look = async () => {
      if (document.visibilityState === "hidden" || Date.now() - last < EVERY) return;
      last = Date.now();
      const v = await siteVersion();
      let tried: string | null = null;
      try {
        tried = sessionStorage.getItem(TRIED);
      } catch {}
      if (isOld(document.body.dataset.version, v, tried)) setSite(v);
    };
    look();
    document.addEventListener("visibilitychange", look);
    window.addEventListener("pageshow", look);
    const timer = setInterval(look, 60 * 60 * 1000);
    return () => {
      document.removeEventListener("visibilitychange", look);
      window.removeEventListener("pageshow", look);
      clearInterval(timer);
    };
  }, []);
  const reload = () => {
    try {
      sessionStorage.setItem(TRIED, site ?? "");
    } catch {}
    window.location.reload();
  };
  return (
    <div role="status" data-no-read className="print:hidden">
      {site && (
        <div id="gt-new-version" className="border-b border-stone-300 bg-[var(--panel)]">
          <div className="mx-auto flex w-full max-w-3xl flex-wrap items-center gap-3 px-4 py-3 text-lg">
            <p className="min-w-60 flex-1">{t("new_version")}</p>
            <button type="button" onClick={reload} className="min-h-12 rounded-xl border-2 border-stone-600 bg-white px-5 py-2 text-lg font-semibold">
              {t("new_version_button")}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
