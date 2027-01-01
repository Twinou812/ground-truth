"use client";
import { createContext, useCallback, useContext, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import { cardIn, LINE, hasTermCard, pickNames, termPieces, termRuns, type TermPiece } from "@/lib/terms";
import { useRouter } from "next/navigation";
import { toPart } from "@/lib/steps";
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
/** The science card that the words stand in: a name in its own card gets no link to that card. */
export const InCard = createContext<string | null>(null);
const TermsContext = createContext<Ctx | null>(null);
const HINT = "gt-term-hint";
const REPORT = "gt-report";

/** In a folded part inside a section, like the record of the third water system. */
const tuckedAway = (el: Element) => {
  const d = el.parentElement?.closest("details");
  return !!d && !d.matches("section > details");
};

/** The list item or paragraph that a name is in. People read one line of a record and not all of it, so each has the short forms and the links itself. */
const lineOf = (el: Element) => el.closest(LINE);

/** Goes around the report, or a science card on its own page (`within` is the id of the element to look at). It looks at the page itself to find the first mention in each line, because one line can be put together from several parts. */
export function TermsProvider({ cards, children, within = REPORT }: { cards: string[] | undefined; children: React.ReactNode; within?: string }) {
  const { t } = useLang();
  const [found, setFound] = useState<{ first: ReadonlySet<string>; loose: string[] }>({ first: new Set(), loose: [] });
  const has = useCallback((card: string) => hasTermCard(card, cards), [cards]);
  const look = useCallback(() => {
    const root = document.getElementById(within);
    if (!root) return;
    const els = pickNames(
      [...root.querySelectorAll<HTMLElement>("[data-term]")].map((el) => ({ el, key: el.dataset.term!, line: lineOf(el) ?? el, run: el.dataset.termRun })),
    ).map((x) => x.el);
    const first = new Set(els.map((el) => el.dataset.termId!));
    const linked = new Set(els.flatMap((el) => (el.dataset.termCard && has(el.dataset.termCard) && lineOf(el)?.closest<HTMLElement>("[data-card]")?.dataset.card !== el.dataset.termCard ? [el.dataset.termCard] : [])));
    // A card someone is reading stays, even when the line that brought it is folded away.
    root.querySelectorAll<HTMLElement>("[data-loose] details[data-card][open]").forEach((c) => linked.add(c.dataset.card!));
    const loose = [...linked].filter((id) => ![...root.querySelectorAll(`[data-card="${id}"]`)].some((c) => !c.closest("[data-loose]"))).sort();
    setFound((was) => (was.first.size === first.size && [...first].every((x) => was.first.has(x)) && was.loose.join() === loose.join() ? was : { first, loose }));
  }, [has, within]);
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
  toPart(from);
  for (let d: HTMLDetailsElement | null | undefined = card; d; d = d.parentElement?.closest("details")) d.open = true;
  card.scrollIntoView({ block: "start" });
  card.querySelector("summary")?.focus({ preventScroll: true });
  return true;
}

function Name({ piece, run, title }: { piece: TermPiece; run?: string; title?: boolean }) {
  const id = useId();
  const ctx = useContext(TermsContext);
  const changed = ctx?.changed;
  const { st } = useLang();
  const router = useRouter();
  const { key, text, abbr, tail } = piece;
  const own = useContext(InCard);
  const main = piece.card && cardIn(piece.card, st);
  const card = main && piece.other && !ctx?.has(main) ? piece.other : main;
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
    <span data-term={key} data-term-id={id} data-term-card={title ? undefined : card} data-term-run={run}>
      {first && !title && card && card !== own && ctx?.has(card) ? (
        <a
          href={`/science/${card}/`}
          aria-describedby={HINT}
          className="term"
          onClick={(e) => {
            // With a key held down it opens the card's own page in a new tab, like any link.
            if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
            e.preventDefault();
            // Without loading the whole site again, which would forget the report that Back leads to.
            if (!openCard(e.currentTarget, card)) router.push(`/science/${card}/`);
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

/** A line of the report. The names of elements and chemicals in it get their short form and a link, each at its first mention in that list item or paragraph, whatever stood before it.
 * `lang` is the language of the words when it isn't the reader's, like EPA's English names in a Spanish report. `start` is for the name of a
 * chemical: "Lead compounds" is about lead, and "Sodium nitrite" isn't what a water test calls nitrite. `title` is for
 * a heading, the line on a fold or the words of another link: the short form, and no link, because pressing it does something else. */
export function Words({ children, lang, start, title }: { children: string; lang?: "en" | "es"; start?: boolean; title?: boolean }) {
  const reader = useLang().lang;
  const line = useId();
  const pieces = termPieces(children, lang ?? reader);
  if (start && typeof pieces[0] === "string") return children;
  // Only the first name in "Barium compounds (except for barium sulfate)" is what the company reported.
  if (start) return pieces.map((x, i) => (typeof x === "string" ? x : i === 0 ? <Name key={i} piece={x} /> : x.text + (x.tail ? ` (${x.tail})` : "")));
  const runs = termRuns(pieces);
  return pieces.map((x, i) => (typeof x === "string" ? x : <Name key={i} piece={x} title={title} run={runs[i] === undefined ? undefined : `${line}-${runs[i]}`} />));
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
