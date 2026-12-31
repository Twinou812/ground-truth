// Fish that nobody should eat: the short line for the box at the top of the report, and what the section "Fish you catch" can say about a place.
import type { FishList, FishNone, StateBundle, StateLocal, StateNote, Words2 } from "./types";

/** The science cards on eating what you catch. They stand in the section "Fish you catch", whatever their category. */
export const FISH_CARDS = ["fish-you-catch", "mercury-in-fish"];

/** Advice not to eat any fish, or any of a named kind, from a water here. as_of is the day we last saw it on the agency's page or list. */
export type FishHere = Omit<FishNone, "zips"> & { as_of: string; url: string };

/** What the state's notes and its own list of places say for this spot. "Eat less of it" is never in here. */
export function fishHere(notes: StateNote[], sites: StateBundle["sites"], zip: string, milesTo: (lat: number, lon: number) => number): FishHere[] {
  const out: FishHere[] = [];
  const add = (x: FishHere) => { if (!out.some((o) => o.what.en === x.what.en && o.from.en === x.from.en)) out.push(x); };
  for (const x of notes) for (const { zips, ...f } of x.fish?.none ?? []) if (!zips || zips.includes(zip)) add({ ...f, as_of: x.fish!.as_of, url: x.url! });
  for (const g of sites ?? []) {
    if (!g.fish_as_of) continue;
    for (const { s } of g.sites.map((s) => ({ s, miles: milesTo(s.lat, s.lon) })).filter((x) => x.s.fish && x.miles <= g.miles).sort((a, b) => a.miles - b.miles))
      add({ what: s.fish!, from: { en: s.name!, es: `de ${s.name}` }, as_of: g.fish_as_of, url: g.url! });
  }
  return out;
}

/** What we know for this place. found: the state says nobody should eat some fish from a water here. some: there is other advice to show, like a limit or advice for some people only. partly: a line here says some people should eat none of a fish. how: "read" when all of the state's list was read and could be
 * matched to this place, "unread" when it wasn't, "failed" when the file that would tell didn't load. "read" without found is the only case that may say none matched. */
export function fishState(r: { fish: FishHere[]; notes: { section: string; some_none?: true }[]; sites: { section: string }[]; missing: string[]; zcta: unknown; local: Pick<StateLocal, "fish_list"> | null }): { found: boolean; some: boolean; partly: boolean; how: "read" | "unread" | "failed"; list: FishList | null } {
  const list = r.local?.fish_list ?? null;
  const how = !r.local || r.missing.includes("local") || r.missing.includes("sites") ? "failed" : list?.read && (list.miles || r.zcta) ? "read" : "unread";
  return { found: r.fish.length > 0, some: [...r.notes, ...r.sites].some((x) => x.section === "fish"), partly: r.notes.some((x) => x.section === "fish" && x.some_none), how, list };
}

/** The line at the top gives the day we last saw the advice. Where the advice itself is old, its as_of is a month, like "2003-07": the month it was written. The line then says so, and that we found nothing newer. */
export const fishLineKey = (as_of: unknown) => (/^\d{4}-\d\d$/.test(String(as_of)) ? "act_fish_dated" : "act_fish");

/** Longer than this, the line at the top says "some kinds of fish" where a water has a long list of them. The section names every one. */
const LONG_LINE = 150;

/** One sentence that names every water, the ones with the same fish together. The date is the oldest, so it is never too new for any of them. */
export function fishLine(all: FishHere[]): { text: Words2; as_of: string } | null {
  if (!all.length) return null;
  const full = oneLine(all);
  return { text: full.en.length > LONG_LINE ? oneLine(all.map((x) => ({ ...x, what: x.short ?? x.what }))) : full, as_of: all.map((x) => x.as_of).sort()[0] };
}

function oneLine(all: FishHere[]): Words2 {
  const kinds: { what: Words2; from: Words2[] }[] = [];
  for (const x of all) {
    const same = kinds.find((k) => k.what.en === x.what.en);
    if (same) same.from.push(x.from);
    else kinds.push({ what: x.what, from: [x.from] });
  }
  const list = (items: string[], last: string) => (items.length < 2 ? items[0] : `${items.slice(0, -1).join(", ")}${last}${items[items.length - 1]}`);
  const say = (l: "en" | "es") => list(kinds.map((k) => `${k.what[l]}${l === "en" ? " from" : ""} ${list(k.from.map((f) => f[l]), l === "en" ? " or " : " ni ")}`), l === "en" ? ", or " : ", ni ");
  return { en: say("en"), es: say("es") };
}
