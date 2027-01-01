// The steps a person takes inside the first page: from it to a report, and from a line in the report to a science card or
// another part. Each one is an entry in the browser's history, so the Back button, on a phone or in a browser, goes one step
// back and leaves the app only from the first page.
//
// The history entry holds a made-up number and how many steps it is from the first page, never the place. What the step
// showed stays in this page's memory: it is not in the address, not stored on the device, and gone when the page is closed.
import type { Report } from "./lookup";

export type Step = {
  id: string;
  /** Steps since the first page. */
  depth: number;
  /** Null for the first page. */
  report: Report | null;
  /** Where the page was scrolled to. */
  y: number;
  /** Something that was on the screen and how far down, which still finds the place when a card above it was opened. */
  spot: { el: Element; top: number } | null;
  /** What was unfolded, for when the page has to be drawn again. */
  open: string[];
  /** What was on the page then. When it still is, its folds are as the person left them. */
  root: Element | null;
};

const ID = "gtStep", DEPTH = "gtDepth";
// A page loaded again starts a new count, and must not take an old entry for one of its own.
const load = Math.random().toString(36).slice(2, 10);
let count = 0;
const steps = new Map<string, Step>();
let now: Step | null = null;
let settling = false;

const main = () => document.getElementById("main");
const rootNow = () => document.getElementById("gt-report");

function add(depth: number, report: Report | null): Step {
  const step: Step = { id: `${load}-${++count}`, depth, report, y: 0, spot: null, open: [], root: null };
  steps.set(step.id, step);
  return step;
}

/** The step the browser is at, if this page knows it. */
export function here(): Step | null {
  return typeof window === "undefined" ? null : (steps.get(window.history.state?.[ID]) ?? null);
}

/** A name for each fold that is the same when the report is drawn again, in either language. */
function folds(): Map<string, HTMLDetailsElement> {
  const out = new Map<string, HTMLDetailsElement>(), seen = new Map<string, number>();
  for (const d of main()?.querySelectorAll("details") ?? []) {
    const base = [d.closest("section[id]")?.id, d.parentElement?.closest<HTMLElement>("[data-card]")?.dataset.card, d.dataset.card].map((x) => x ?? "").join("/");
    const n = seen.get(base) ?? 0;
    seen.set(base, n + 1);
    out.set(`${base}/${n}`, d);
  }
  return out;
}

/** Keeps what this step shows, before the page changes. `from` is the link that was pressed. */
function keep(from?: Element | null) {
  if (!now) return;
  const el = from ?? document.elementFromPoint?.(window.innerWidth / 2, window.innerHeight / 3) ?? null;
  now.spot = el && main()?.contains(el) ? { el, top: el.getBoundingClientRect().top } : null;
  now.open = [...folds()].filter(([, d]) => d.open).map(([k]) => k);
  now.root = rootNow();
}

function push(report: Report | null, from?: Element | null) {
  if (!now) return;
  if (!settling) now.y = window.scrollY;
  keep(from);
  now = add(now.depth + 1, report);
  window.history.pushState({ [ID]: now.id, [DEPTH]: now.depth }, "");
}

/** A report is about to take the first page's place. */
export const toReport = (report: Report) => push(report);
/** The page is about to jump to another part of the report. */
export function toPart(from?: Element | null) {
  if (now?.report) push(now.report, from);
}

/** Goes to the first page this report was opened from, however many steps ago. False when already there. */
export function toFirstPage(): boolean {
  if (!now?.depth) return false;
  window.history.go(-now.depth);
  return true;
}

// The site's name in the header leads to the first page, and the first page itself knows how to show it.
let home: (() => void) | null = null;
export const showHome = () => (home ? (home(), true) : false);

/** While the first page or a report is on the screen: follows the scrolling, and says when Back or Forward was pressed. */
export function watchSteps(arrive: (s: Step) => void, goHome: () => void) {
  const take = () => {
    let s = here();
    if (!s) {
      // Loaded again in the middle of a report. The report is gone, so go back to the first page it came from: staying
      // here would make the next Back do nothing that anyone could see.
      const depth = Number(window.history.state?.[DEPTH]) || 0;
      if (depth > 0) return window.history.go(-depth);
      s = add(0, null);
      window.history.replaceState({ ...window.history.state, [ID]: s.id, [DEPTH]: 0 }, "");
    }
    now = s;
    return s;
  };
  const scrolled = () => {
    if (now && !settling) now.y = window.scrollY;
  };
  const moved = (e: PopStateEvent) => {
    // Another page (that one draws itself), or a link to a part of this one.
    if (window.location.pathname !== "/" || !e.state) return;
    keep();
    const s = take();
    if (s) arrive(s);
  };
  const first = take();
  home = goHome;
  window.addEventListener("scroll", scrolled, { passive: true });
  window.addEventListener("popstate", moved);
  return {
    first: first ?? null,
    /** Has to run while the page is still drawn. */
    stop() {
      keep();
      now = null;
      home = null;
      window.removeEventListener("scroll", scrolled);
      window.removeEventListener("popstate", moved);
    },
  };
}

const TOUCH = ["wheel", "touchstart", "pointerdown", "keydown"] as const;
/** Puts the page back to where it was at this step, or to its `top`. Cards and lists come in a moment after the rest, so it
 * goes on until they are there, and stops as soon as the person touches the page. */
export function settle(s: Step, top = false): () => void {
  const todo = new Set(top || (s.root && s.root === rootNow()) ? [] : s.open);
  const started = Date.now();
  let still = 0, frame = 0;
  settling = true;
  const end = () => {
    if (!settling) return;
    settling = false;
    cancelAnimationFrame(frame);
    TOUCH.forEach((x) => window.removeEventListener(x, end));
  };
  const step = () => {
    if (todo.size) for (const [k, d] of folds()) if (todo.delete(k)) d.open = true;
    const spot = !top && s.spot?.el.isConnected ? s.spot : null;
    const y = Math.max(0, top ? 0 : spot ? window.scrollY + spot.el.getBoundingClientRect().top - spot.top : s.y);
    if (Math.abs(window.scrollY - y) > 1) {
      window.scrollTo({ top: y, behavior: "instant" });
      still = 0;
    } else still++;
    if ((still > 20 && !todo.size) || Date.now() - started > 4000) {
      end();
      if (now === s) s.y = window.scrollY;
    } else frame = requestAnimationFrame(step);
  };
  TOUCH.forEach((x) => window.addEventListener(x, end, { passive: true }));
  step();
  return end;
}

// What was picked on the first page, kept in this page's memory for when a person comes back to it.
const picks = new Map<string, unknown>();
export const pickOf = <T,>(key: string, none: T): T => (picks.has(key) ? (picks.get(key) as T) : none);
export const keepPick = (key: string, x: unknown) => void picks.set(key, x);
export const forgetPicks = (...keys: string[]) => keys.forEach((k) => picks.delete(k));
