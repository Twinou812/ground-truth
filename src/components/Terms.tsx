"use client";
import { createContext, useCallback, useContext, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import { hasTermCard, pickNames, termPieces, termRuns, type TermPiece } from "@/lib/terms";
import { CardDisclosure } from "./CardDisclosure";
import { useLang } from "./LangProvider";

type Ctx = {
  /** The names that get their short form here (pickNames in src/lib/terms.ts). */
  first: ReadonlySet<string>;
  /** Cards a link points to that no part of the report shows by itself. */
  loose: string[];
  has: (card: string) => boolean;
  /** Something with a name in it came or went. */
  changed: () => void;
};
const TermsContext = createContext<Ctx | null>(null);
const HINT = "gt-term-hint";
const REPORT = "gt-report";

/** In a folded part inside a section, like the record of the third water system. */
const tuckedAway = (el: Element) => {
  const d = el.parentElement?.closest("details");
  return !!d && !d.matches("section > details");
};

/** One water system's record, or else the part of the report. People compare a system's lines with its own yearly report, so each has the short forms. */
const blockOf = (el: Element) => el.closest("[data-term-block]") ?? el.closest("section");
/** How many folds it is under inside its block. */
const folds = (el: Element, block: Element) => {
  let n = 0;
  for (let d = el.parentElement?.closest("details"); d && block.contains(d); d = d.parentElement?.closest("details")) n++;
  return n;
};

/** Goes around the report. It looks at the page itself to find each block's first mention, because only the page knows the order. */
export function TermsProvider({ cards, children }: { cards: string[] | undefined; children: React.ReactNode }) {
  const { t } = useLang();
  const [found, setFound] = useState<{ first: ReadonlySet<string>; loose: string[] }>({ first: new Set(), loose: [] });
  const has = useCallback((card: string) => hasTermCard(card, cards), [cards]);
  const look = useCallback(() => {
    const root = document.getElementById(REPORT);
    if (!root) return;
    const els = pickNames(
      [...root.querySelectorAll<HTMLElement>("[data-term]")].map((el) => {
        const block = blockOf(el) ?? root;
        return { el, key: el.dataset.term!, block, depth: folds(el, block) + (el.dataset.termYields ? 0.5 : 0), run: el.dataset.termRun };
      }),
    ).map((x) => x.el);
    const first = new Set(els.map((el) => el.dataset.termId!));
    const linked = new Set(els.flatMap((el) => (el.dataset.termCard && has(el.dataset.termCard) ? [el.dataset.termCard] : [])));
    const loose = [...linked].filter((id) => ![...root.querySelectorAll(`[data-card="${id}"]`)].some((c) => !c.closest("[data-loose]"))).sort();
    setFound((was) => (was.first.size === first.size && [...first].every((x) => was.first.has(x)) && was.loose.join() === loose.join() ? was : { first, loose }));
  }, [has]);
  // Many names come and go together, so one look at the end is enough. It still runs before the page is painted.
  const waiting = useRef(false);
  const changed = useCallback(() => {
    if (waiting.current) return;
    waiting.current = true;
    queueMicrotask(() => {
      waiting.current = false;
      look();
    });
  }, [look]);
  useEffect(changed, [changed]);
  const value = useMemo(() => ({ ...found, has, changed }), [found, has, changed]);
  return (
    <TermsContext.Provider value={value}>
      {children}
      <span id={HINT} hidden>{t("term_opens")}</span>
    </TermsContext.Provider>
  );
}

/** Opens a science card that is on the page, the closest one, with whatever it is folded in. False when there is none. */
function openCard(from: HTMLElement, id: string) {
  const find = (where: Element | null | undefined) => {
    const all = [...(where?.querySelectorAll<HTMLDetailsElement>(`details[data-card="${id}"]`) ?? [])];
    return all.find((c) => !tuckedAway(c)) ?? all[0];
  };
  const card = find(from.closest("[data-term-block]")) ?? find(from.closest("section")) ?? find(document.getElementById(REPORT));
  if (!card) return false;
  for (let d: HTMLDetailsElement | null | undefined = card; d; d = d.parentElement?.closest("details")) d.open = true;
  card.scrollIntoView({ block: "start" });
  card.querySelector("summary")?.focus({ preventScroll: true });
  return true;
}

function Name({ piece, run, yields }: { piece: TermPiece; run?: string; yields?: boolean }) {
  const id = useId();
  const ctx = useContext(TermsContext);
  const changed = ctx?.changed;
  const { key, card, text, abbr, tail } = piece;
  useLayoutEffect(() => {
    changed?.();
    return changed;
  }, [changed, key, card]);
  const first = !!ctx?.first.has(id);
  // The short form isn't read by the Read aloud button: its voice would say "as" for As.
  const words = (
    <>
      {text}
      {first && abbr && <span data-no-read> ({abbr})</span>}
    </>
  );
  return (
    <span data-term={key} data-term-id={id} data-term-card={card} data-term-run={run} data-term-yields={yields || undefined}>
      {first && card && ctx?.has(card) ? (
        <a
          href={`/science/${card}/`}
          aria-describedby={HINT}
          className="term"
          onClick={(e) => {
            // With a key held down it opens the card's own page in a new tab, like any link.
            if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
            if (openCard(e.currentTarget, card)) e.preventDefault();
          }}
        >
          {words}
        </a>
      ) : (
        words
      )}
      {tail && (first && abbr ? `, ${tail}` : ` (${tail})`)}
    </span>
  );
}

/** A line of the report. The names of elements and chemicals in it get their short form and a link, each at its first mention in that part, and in each water system's record.
 * `lang` is the language of the words when it isn't the reader's, like EPA's English names in a Spanish report. `start` is for the name of a
 * chemical: "Lead compounds" is about lead, and "Sodium nitrite" isn't what a water test calls nitrite. A line that
 * `yields` leaves the short form to a later line, like the note on pipe lists to the system's own lead test. */
export function Words({ children, lang, start, yields }: { children: string; lang?: "en" | "es"; start?: boolean; yields?: boolean }) {
  const reader = useLang().lang;
  const line = useId();
  const pieces = termPieces(children, lang ?? reader);
  if (start && typeof pieces[0] === "string") return children;
  const runs = termRuns(pieces);
  return pieces.map((x, i) => (typeof x === "string" ? x : <Name key={i} piece={x} yields={yields} run={runs[i] === undefined ? undefined : `${line}-${runs[i]}`} />));
}

/** The cards that a link opens and no part of this report has, like Lead where no lead test is on record. Closed, like every card. */
export function LooseCards() {
  const ctx = useContext(TermsContext);
  if (!ctx?.loose.length) return null;
  return (
    <div data-loose>
      {ctx.loose.map((id) => (
        <CardDisclosure key={id} id={id} />
      ))}
    </div>
  );
}
