"use client";
import { useEffect } from "react";

/** Registers the offline copy. Production only, so development stays simple. */
export function Offline() {
  useEffect(() => {
    if (process.env.NODE_ENV !== "production" || !("serviceWorker" in navigator)) return;
    navigator.serviceWorker.register("/sw.js").catch(() => {});
    // Ask the phone not to clear the saved copy when space runs low.
    navigator.storage?.persist?.().catch(() => {});
  }, []);
  return null;
}
