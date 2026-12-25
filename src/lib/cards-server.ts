import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { STATES } from "./states";
import type { ScienceCard } from "./types";

const dir = path.join(process.cwd(), "public", "data", "cards");
/** Cards only one state has (New Mexico's uranium and radon cards), with that state's own steps. */
const only = STATES.includes("NM") ? { state: "NM", dir: path.join(process.cwd(), "content", "cards-NM"), ids: ["uranium", "radon"] } : null;

/** Reviewer notes are for us, not for the public pages. */
function strip(c: ScienceCard): ScienceCard {
  const copy = { ...c };
  delete copy.reviewer_notes;
  return copy;
}

export function allCards(): ScienceCard[] {
  return readdirSync(dir)
    .filter((f) => f.endsWith(".json") && f !== "index.json" && !f.startsWith("all."))
    .map((f) => strip(JSON.parse(readFileSync(path.join(dir, f), "utf8")) as ScienceCard))
    .concat((only?.ids ?? []).map((id) => ({ ...strip(JSON.parse(readFileSync(path.join(only!.dir, `${id}.json`), "utf8")) as ScienceCard), local_for: only!.state })))
    .sort((a, b) => a.name.localeCompare(b.name));
}

export function getCard(id: string): ScienceCard | null {
  return allCards().find((c) => c.id === id) ?? null;
}

/** The Spanish card, or null when it hasn't been translated yet. */
export function getCardEs(id: string): ScienceCard | null {
  try {
    if (only?.ids.includes(id)) return { ...strip(JSON.parse(readFileSync(path.join(only.dir, "es", `${id}.json`), "utf8")) as ScienceCard), local_for: only.state };
    return strip(JSON.parse(readFileSync(path.join(dir, "es", `${id}.json`), "utf8")) as ScienceCard);
  } catch {
    return null;
  }
}

export function allCardsEs(): ScienceCard[] {
  return allCards().map((c) => getCardEs(c.id) ?? c);
}
