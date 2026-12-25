import { existsSync, readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { STATES } from "./states";
import type { ScienceCard } from "./types";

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

/** Reviewer notes are for us, not for the public pages. The shared cards were written for Texas first, so one with a Texas
 * agency in it says so, unless the reader is looking at a state (then CardPage gets that state's own card). */
function ready(c: ScienceCard, from?: string): ScienceCard {
  const copy = { ...c };
  delete copy.reviewer_notes;
  const local_for = from ?? (/Texas|TCEQ|TWDB|AgriLife|ERCOT/.test(JSON.stringify(copy)) ? "TX" : undefined);
  return local_for ? { ...copy, local_for } : copy;
}

export function allCards(): ScienceCard[] {
  return cardFiles(dir)
    .map((f) => ready(read(path.join(dir, f))))
    .concat([...extras()].map(([id, x]) => ready(read(path.join(x.dir, `${id}.json`)), x.state)))
    .sort((a, b) => a.name.localeCompare(b.name));
}

export function getCard(id: string): ScienceCard | null {
  return allCards().find((c) => c.id === id) ?? null;
}

/** The Spanish card, or null when it hasn't been translated yet. */
export function getCardEs(id: string): ScienceCard | null {
  try {
    const x = extras().get(id);
    return ready(read(path.join(x?.dir ?? dir, "es", `${id}.json`)), x?.state);
  } catch {
    return null;
  }
}

export function allCardsEs(): ScienceCard[] {
  return allCards().map((c) => getCardEs(c.id) ?? c);
}
