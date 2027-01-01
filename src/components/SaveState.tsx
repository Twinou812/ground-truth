"use client";
// The choice to keep a state on this device for when there is no signal, and the list of what is kept. Nothing about a state
// is saved without it.
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { joinList } from "@/lib/i18n";
import { canSave, keepFromBefore, removeState, savedStates, saveSize, saveState, savingShare, watchSaving, type Saved, type SavedList as FileList } from "@/lib/saved";
import { stateName } from "@/lib/states";
import { toPart } from "@/lib/steps";
import { useLang } from "./LangProvider";

const button = "min-h-12 rounded-xl border-2 border-stone-600 bg-white px-5 py-2 text-lg font-semibold";
const mb = (bytes: number, lang: "en" | "es") => Math.max(0.1, bytes / 1e6).toLocaleString(lang === "es" ? "es-US" : "en-US", { maximumFractionDigits: bytes < 1e7 ? 1 : 0 });

const never = () => () => {};
// More than one list can be on a page, so a change in one tells the others to look again.
const lists = new Set<() => void>();
const changed = () => lists.forEach((f) => f());
/** What's saved here, kept up to date. Null until it's known, and in browsers that can't save. */
export function useSaved() {
  const can = useSyncExternalStore(never, canSave, () => false);
  const [list, setList] = useState<Saved[] | null>(null);
  const look = useCallback(() => {
    if (can) savedStates().then(setList).catch(() => setList(null));
  }, [can]);
  useEffect(() => {
    look();
    lists.add(look);
    return () => {
      lists.delete(look);
    };
  }, [look]);
  return { can, list };
}

/** At the top of a state's report: the button that saves it, with its size and how far it is. Once it's saved, a short line that
 * points to the box at the end, where it can be removed. With no signal it says why there is no button. `quiet`: the report
 * comes from the saved copy and says so itself. */
export function SaveTop({ state, className, quiet = false }: { state: string; className: string; quiet?: boolean }) {
  const { t, lang } = useLang();
  const { can, list } = useSaved();
  const [size, setSize] = useState<FileList | null | "asking">("asking");
  const [note, setNote] = useState<"save_failed" | "save_done" | null>(null);
  const share = useSyncExternalStore(watchSaving, () => savingShare(state), () => null);
  // The button that was pressed goes away, so what stands here takes its place for keyboards and screen readers.
  const here = useRef<HTMLDivElement>(null);
  const ask = useCallback(() => saveSize(state).then(setSize), [state]);
  useEffect(() => {
    if (!can) return;
    ask();
    window.addEventListener("online", ask);
    return () => window.removeEventListener("online", ask);
  }, [can, ask]);
  const name = { state: stateName(state, lang) };
  if (!can) return <p className="w-full text-lg text-stone-700">{t("save_cant", name)}</p>;
  if (!list) return null;
  const kept = list.some((s) => s.state === state);
  if ((!kept && size === "asking") || (kept && quiet && !note)) return null;

  async function save() {
    if (share !== null) return;
    setNote(null);
    try {
      await saveState(state);
      // Ask the device not to clear it when space runs low. Only now, because only now is there something to keep.
      await navigator.storage?.persist?.().catch(() => {});
      setNote("save_done");
    } catch {
      setNote("save_failed");
    }
    changed();
    here.current?.focus({ preventScroll: true });
  }

  function toBox(e: React.MouseEvent<HTMLAnchorElement>) {
    const box = document.getElementById("gt-save");
    if (!box) return;
    e.preventDefault();
    toPart(e.currentTarget);
    box.scrollIntoView({ block: "start" });
    box.querySelector("h2")?.focus({ preventScroll: true });
  }

  return (
    <div id="gt-save-top" ref={here} tabIndex={-1} className="w-full space-y-2 text-lg">
      {kept ? (
        <p>
          <span aria-hidden="true">✓ </span>
          {t("save_done", name)}{" "}
          <a href="#gt-save" onClick={toBox} className="inline-block min-h-11 py-2 font-semibold underline">
            {t("save_where_remove")}
          </a>
        </p>
      ) : size && size !== "asking" ? (
        <>
          <button type="button" className={`${className} aria-disabled:opacity-60`} aria-disabled={share !== null || undefined} aria-describedby="gt-save-size" onClick={save}>
            {share === null ? t("save_button", name) : t("save_busy", { ...name, p: Math.round(share * 100) })}
          </button>
          <p id="gt-save-size" className="text-stone-700">
            {t("save_why", name)} {t("save_size", { mb: mb(size.sent, lang), disk: mb(size.bytes, lang) })}
          </p>
        </>
      ) : (
        <>
          <p>{t("save_no_signal", name)}</p>
          <button type="button" className={className} onClick={ask}>
            {t("try_again")}
          </button>
        </>
      )}
      <p role="status" className={note === "save_failed" ? "font-semibold" : "sr-only"}>
        {note === "save_failed" || (note === "save_done" && kept) ? t(note, name) : share !== null ? t("save_started", name) : ""}
      </p>
    </div>
  );
}

/** At the end of a state's report, only when it is saved here: remove it. Saving is at the top (SaveTop). */
export function SaveState({ state }: { state: string }) {
  const { t, lang } = useLang();
  const { list } = useSaved();
  const [removed, setRemoved] = useState(false);
  // The button that was pressed goes away, so the heading takes its place for keyboards and screen readers.
  const heading = useRef<HTMLHeadingElement>(null);
  const kept = !!list?.some((s) => s.state === state);
  if (!kept && !removed) return null;
  const name = { state: stateName(state, lang) };
  return (
    <section id="gt-save" data-no-read className="space-y-3 rounded-2xl border-2 border-stone-300 bg-white p-5 text-lg print:hidden sm:p-6">
      <h2 ref={heading} tabIndex={-1} className="text-2xl font-bold">{t("save_title", name)}</h2>
      {kept && (
        <>
          <p>
            {t("save_done", name)} {t("save_done_update")} {t("saved_miss")}
          </p>
          <button type="button" className={button} onClick={() => removeState(state).then(() => (setRemoved(true), changed(), heading.current?.focus({ preventScroll: true })))}>
            {t("save_remove", name)}
          </button>
        </>
      )}
      <p role="status" className={kept ? "sr-only" : "font-semibold"}>
        {kept ? "" : t("save_removed", name)}
      </p>
    </section>
  );
}

/** On the first page, near the top: that a state can be saved, how, and which ones are. */
export function SaveHint() {
  const { t, lang } = useLang();
  const { can, list } = useSaved();
  if (!can) return null;
  return (
    <p id="gt-save-hint" className="text-lg text-stone-700">
      {t("save_hint")}{" "}
      {list && (
        <strong>{list.length ? t("save_hint_have", { states: joinList(lang, list.map((s) => stateName(s.state, lang))) }) : t("save_hint_none")}</strong>
      )}
    </p>
  );
}

/** On the first page: the states kept here, each with a way to remove it. `before` shows only the note about states an
 * older version kept by itself, near the top; without it, the plain list. */
export function SavedStates({ before = false }: { before?: boolean }) {
  const { t, lang } = useLang();
  const { list } = useSaved();
  const [gone, setGone] = useState<string | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  // Said even when the last one is removed and the list itself goes away.
  const said = (
    <p role="status" className="sr-only">
      {gone ? t("save_removed", { state: stateName(gone, lang) }) : ""}
    </p>
  );
  const old = !!list?.some((s) => s.from === "before");
  if (!list?.length || old !== before) return said;
  return (
    <section className="space-y-3 rounded-2xl border-2 border-stone-300 bg-white p-5 text-lg">
      {said}
      <h2 ref={heading} tabIndex={-1} className="text-xl font-bold">
        {t("saved_title")}
      </h2>
      <p>{t(old ? "saved_kept" : "saved_intro")}</p>
      <p>{t("saved_miss")}</p>
      <ul className="space-y-3">
        {list.map((s) => (
          <li key={s.state} className="flex flex-wrap items-center justify-between gap-3">
            <span className="font-semibold">{t("saved_item", { state: stateName(s.state, lang), disk: mb(s.bytes, lang) })}</span>
            <button type="button" className={button} onClick={() => removeState(s.state).then(() => (setGone(s.state), heading.current?.focus({ preventScroll: true }), changed()))}>
              {t("save_remove", { state: stateName(s.state, lang) })}
            </button>
          </li>
        ))}
      </ul>
      {old && (
        <button type="button" className={button} onClick={() => keepFromBefore().then(changed)}>
          {t("saved_keep")}
        </button>
      )}
    </section>
  );
}
