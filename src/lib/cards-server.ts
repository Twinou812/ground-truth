import { existsSync, readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { STATES, stateName } from "./states";
import type { ScienceCard, MakerKind, MakerSource } from "./types";

const root = process.cwd();
const dir = path.join(root, "public", "data", "cards");
const cardFiles = (d: string) => (existsSync(d) ? readdirSync(d).filter((f) => f.endsWith(".json") && f !== "index.json" && !f.startsWith("all.")) : []);
const read = (f: string) => JSON.parse(readFileSync(f, "utf8")) as ScienceCard;

/** Cards the shared set doesn't have, like radon: from the first state that has one, with that state's own steps. */
function extras() {
  const out = new Map<string, { state: string; dir: string }>();
  const base = new Set(cardFiles(dir).map((f) => f.slice(0, -5)));
  for (const state of STATES) {
    const d = path.join(root, "content", `cards-${state}`);
    for (const f of cardFiles(d)) if (!base.has(f.slice(0, -5)) && !out.has(f.slice(0, -5))) out.set(f.slice(0, -5), { state, dir: d });
  }
  return out;
}

/** Words that make a step or a number one state's own. */
const TEXAN = /Texas|TCEQ|TWDB|AgriLife|ERCOT|DSHS|TDHCA|commissioners court|appraisal district/i;
const texan = (x: unknown) => TEXAN.test(JSON.stringify(x));

/** Reviewer notes are for us, not for the public pages. The shared cards were written for Texas first, and radon's comes from the
 * first state that has one. On a page anyone can open, one state's labs and phone numbers would read as everybody's, so they are left
 * out until the reader picks a state (then CardPage gets that state's own card). A step about danger right now always stays.
 * `en`: the English card, which says what is one state's own, so both languages leave out the same lines. */
function ready(c: ScienceCard, from?: string, en: ScienceCard = c): ScienceCard {
  const copy = { ...c };
  delete copy.reviewer_notes;
  // Uranium's shared card names no state, and a few states have their own: the page still offers those to pick.
  const own = STATES.some((s) => existsSync(path.join(root, "content", `cards-${s}`, `${c.id}.json`)));
  if (!from && !own && !texan({ ...en, reviewer_notes: "" })) return copy;
  const pick = STATES.filter((s) => (!from && texan({ ...en, reviewer_notes: "" })) || existsSync(path.join(root, "content", `cards-${s}`, `${c.id}.json`)));
  // Valley fever's card and a few more are about one state: nothing to pick, and the page says whose steps they are.
  if (from && pick.length === 1) return { ...copy, local_for: from };
  const general = {
    ...copy,
    pick,
    what_you_can_do: copy.what_you_can_do.filter((s, i) => s.always || (!from && !texan(en.what_you_can_do[i]))),
    who_to_call: from ? [] : copy.who_to_call.filter((_, i) => !texan(en.who_to_call[i])),
  };
  return from || texan(general) ? { ...general, local_for: from ?? "TX" } : general;
}

type Two = { en: string; es: string };
type Listed = { checked: string; states: Record<string, { kind: MakerKind; place: Two; by: Two; now: Two; sources: (Omit<MakerSource, "who"> & { who: Two })[] }[]> };
type Tied = { checked: string; filing: string; states: Record<string, { kind: MakerKind; place: Two; text: Two; sources: (Omit<MakerSource, "who"> & { who: Two })[] }[]> };

/** The data center card's own page, before a state is picked: every state's sites, those tied to Anthropic and the rest. With a state, the bundled card has that state's. */
function withMaker(c: ScienceCard, lang: "en" | "es"): ScienceCard {
  if (c.id !== "data-centers") return c;
  const all = JSON.parse(readFileSync(path.join(root, "content", "anthropic-data-centers.json"), "utf8")) as Tied;
  const sites = Object.entries(all.states)
    .map(([st, list]) => [stateName(st, lang), list] as const)
    .sort((a, b) => a[0].localeCompare(b[0]))
    .flatMap(([name, list]) => list.map((s) => ({ kind: s.kind, place: `${name}: ${s.place[lang]}`, text: s.text[lang], sources: s.sources.map((x) => ({ ...x, who: x.who[lang] })) })));
  const rest = JSON.parse(readFileSync(path.join(root, "content", "data-centers.json"), "utf8")) as Listed;
  const others = Object.entries(rest.states)
    .map(([st, list]) => [stateName(st, lang), list] as const)
    .sort((a, b) => a[0].localeCompare(b[0]))
    .flatMap(([name, list]) => list.map((s) => ({ kind: s.kind, place: `${name}: ${s.place[lang]}`, text: `${s.by[lang]}. ${s.now[lang]}`, sources: s.sources.map((x) => ({ ...x, who: x.who[lang] })) })));
  return { ...c, maker: { state: "", checked: all.checked, filing: all.filing, sites }, sites: { checked: rest.checked, sites: others } };
}

export function allCards(): ScienceCard[] {
  return cardFiles(dir)
    .map((f) => ready(read(path.join(dir, f))))
    .concat([...extras()].map(([id, x]) => ready(read(path.join(x.dir, `${id}.json`)), x.state)))
    .sort((a, b) => a.name.localeCompare(b.name));
}

export function getCard(id: string): ScienceCard | null {
  const c = allCards().find((x) => x.id === id);
  return c ? withMaker(c, "en") : null;
}

/** The Spanish card, or null when it hasn't been translated yet. */
export function getCardEs(id: string): ScienceCard | null {
  try {
    const x = extras().get(id);
    const from = x?.dir ?? dir;
    return withMaker(ready(read(path.join(from, "es", `${id}.json`)), x?.state, read(path.join(from, `${id}.json`))), "es");
  } catch {
    return null;
  }
}

export function allCardsEs(): ScienceCard[] {
  return allCards().map((c) => getCardEs(c.id) ?? c);
}
