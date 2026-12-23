"use client";
import { useEffect, useMemo, useState, useSyncExternalStore } from "react";
import { speechPieces, voiceMatches } from "@/lib/speech";
import { useLang } from "./LangProvider";

const noop = () => () => {};
const BLOCKS = "h1,h2,h3,h4,p,li,summary,dt,dd";

/** Reads the report out loud with the device's own voice. Nothing is sent anywhere. */
export function ReadAloud({ targetId, className }: { targetId: string; className?: string }) {
  const { t, lang } = useLang();
  const [speaking, setSpeaking] = useState(false);
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const supported = useSyncExternalStore(
    noop,
    () => "speechSynthesis" in window,
    () => false,
  );
  // Some browsers list their voices a moment after the page loads, so keep listening.
  useEffect(() => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    const s = window.speechSynthesis;
    const load = () => setVoices(s.getVoices());
    load();
    s.addEventListener?.("voiceschanged", load);
    // A few browsers never fire the event; look once more shortly after.
    const again = window.setTimeout(load, 1200);
    return () => {
      s.removeEventListener?.("voiceschanged", load);
      window.clearTimeout(again);
    };
  }, []);
  useEffect(() => {
    return () => {
      if (typeof window !== "undefined" && "speechSynthesis" in window) window.speechSynthesis.cancel();
    };
  }, []);
  // Changing the language mid-sentence would keep reading in the old one, so stop.
  useEffect(() => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) window.speechSynthesis.cancel();
  }, [lang]);
  // Only a voice that runs on this device. Letting the browser choose could
  // pick an online voice and send the whole report, ZIP included, to a server.
  const local = useMemo(() => voices.find((v) => v.localService && voiceMatches(v.lang, lang)) ?? null, [voices, lang]);
  if (!supported) return null;
  // The voice list has loaded and this device has no offline voice for the language:
  // say so up front, with how to add one, instead of a button that can't work.
  if (voices.length > 0 && !local) {
    return (
      <div role="note" className="w-full space-y-2 rounded-xl border-2 border-amber-700 bg-amber-50 px-4 py-3 text-lg">
        <p className="font-semibold">{t("no_device_voice")}</p>
        <details>
          <summary className="min-h-11 cursor-pointer font-semibold underline">{t("voice_how")}</summary>
          <ul className="mt-2 list-disc space-y-2 pl-6">
            <li>{t("voice_windows")}</li>
            <li>{t("voice_android")}</li>
            <li>{t("voice_iphone")}</li>
            <li>{t("voice_mac")}</li>
          </ul>
          <p className="mt-2">{t("voice_after")}</p>
        </details>
      </div>
    );
  }
  function toggle() {
    const synth = window.speechSynthesis;
    if (speaking) {
      synth.cancel();
      setSpeaking(false);
      return;
    }
    const voice = local ?? synth.getVoices().find((v) => v.localService && voiceMatches(v.lang, lang)) ?? null;
    if (!voice) {
      // The list may still be loading; it shows the message above once it has.
      setVoices(synth.getVoices());
      return;
    }
    const el = document.getElementById(targetId);
    if (!el) return;
    // Read the whole report, folded parts too, but skip closed science cards (titles too, so the
    // same "What the science says" isn't repeated a dozen times), the buttons,
    // and words that are only there for screen readers.
    const clone = el.cloneNode(true) as HTMLElement;
    clone.querySelectorAll("details:not([open]):not([data-section]), [data-no-read], .sr-only, [aria-hidden='true']").forEach((n) => n.remove());
    // Put a pause after each heading, paragraph and list item so words don't run together.
    clone.querySelectorAll(BLOCKS).forEach((n) => n.append("\n"));
    const text = (clone.textContent ?? "")
      .split("\n")
      .map((s) => s.replace(/\s+/g, " ").trim())
      .filter(Boolean)
      .map((s) => (/[.:!?…]$/.test(s) ? s : `${s}.`))
      .join(" ");
    const pieces = speechPieces(text);
    if (!pieces.length) return;
    synth.cancel();
    pieces.forEach((p, i) => {
      const u = new SpeechSynthesisUtterance(p);
      u.lang = voice.lang;
      u.voice = voice;
      u.rate = 0.95;
      if (i === pieces.length - 1) u.onend = () => setSpeaking(false);
      u.onerror = (e) => {
        // "interrupted" and "canceled" come from pressing Stop.
        if (e.error !== "interrupted" && e.error !== "canceled") synth.cancel();
        setSpeaking(false);
      };
      synth.speak(u);
    });
    setSpeaking(true);
  }
  return (
    <button
      type="button"
      onClick={toggle}
      className={className ?? "min-h-12 rounded-full border-2 border-stone-600 bg-white px-5 py-2 text-lg font-semibold"}
    >
      {speaking ? t("stop_reading") : t("read_aloud")}
    </button>
  );
}
