"use client";
import { useEffect } from "react";

/** Keeps the site's own pages on the device, so they open with a weak signal. A state's data is saved only when a person
 * chooses to (SaveState). Production only, so development stays simple. */
export function Offline() {
  useEffect(() => {
    if (process.env.NODE_ENV !== "production" || !("serviceWorker" in navigator)) return;
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }, []);
  return null;
}
