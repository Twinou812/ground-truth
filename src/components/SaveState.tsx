"use client";
// The choice to keep a state on this device for when there is no signal, and the list of what is kept. Nothing about a state
// is saved without it.
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { canSave, keepFromBefore, removeState, savedStates, saveSize, saveState, type Saved, type SavedList as FileList } from "@/lib/saved";
import { stateName } from "@/lib/states";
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

/** On a state's report: save it, or remove it. */
export function SaveState({ state }: { state: string }) {
  const { t, lang } = useLang();
  const { can, list } = useSaved();
  const [size, setSize] = useState<FileList | null>(null);
  const [share, setShare] = useState<number | null>(null);
  const [note, setNote] = useState<"save_failed" | "save_removed" | "save_done" | null>(null);
  // The button that was pressed goes away, so the heading takes its place for keyboards and screen readers.
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    let live = true;
    if (can) saveSize(state).then((s) => live && setSize(s));
    return () => {
      live = false;
    };
  }, [can, state]);
  if (!can || !list) return null;
  const kept = list.some((s) => s.state === state);
  if (!kept && !size) return null;
  const name = { state: stateName(state, lang) };

  async function save() {
    setNote(null);
    setShare(0);
    try {
      await saveState(state, setShare);
      // Ask the device not to clear it when space runs low. Only now, because only now is there something to keep.
      await navigator.storage?.persist?.().catch(() => {});
      setNote("save_done");
    } catch {
      setNote("save_failed");
    }
    setShare(null);
    changed();
    heading.current?.focus({ preventScroll: true });
  }

  return (
    <section id="gt-save" data-no-read className="space-y-3 rounded-2xl border-2 border-stone-300 bg-white p-5 text-lg print:hidden sm:p-6">
      <h2 ref={heading} tabIndex={-1} className="text-2xl font-bold">{t("save_title", name)}</h2>
      {kept ? (
        <>
          <p>
            {t("save_done", name)} {t("save_done_update")}
          </p>
          <button type="button" className={button} onClick={() => removeState(state).then(() => (setNote("save_removed"), changed(), heading.current?.focus({ preventScroll: true })))}>
            {t("save_remove", name)}
          </button>
        </>
      ) : (
        <>
          <p>{t("save_offer", name)}</p>
          <p className="text-stone-700">{t("save_size", { mb: mb(size!.sent, lang), disk: mb(size!.bytes, lang) })}</p>
          <button type="button" className={`${button} disabled:opacity-60`} disabled={share !== null} onClick={save}>
            {share === null ? t("save_button", name) : t("save_busy", { ...name, p: Math.round(share * 100) })}
          </button>
        </>
      )}
      <p role="status" className={note && note !== "save_done" ? "font-semibold" : "sr-only"}>
        {note ? t(note, name) : ""}
      </p>
    </section>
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
