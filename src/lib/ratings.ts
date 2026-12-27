import type { PartRating } from "./types";

/** FEMA's ratings, lowest first. The same order as `people` in zcta-hazards.json (pipeline-us/risk_by_people.py). */
const ORDER = ["very low", "relatively low", "relatively moderate", "relatively high", "very high"];
const NAMES = ["Very Low", "Relatively Low", "Relatively Moderate", "Relatively High", "Very High"];
/** Below this share a higher part isn't named: the shares are worked out from land, and one or two in a hundred is within their error. */
const SAID = 0.02;
/** The folded line gives no share, so it names a rating only when more than that live under it or a higher one. */
const NAMED = 0.03;

const sum = (xs: number[]) => xs.reduce((a, b) => a + b, 0);

/** The people of a ZIP code who live under a higher rating than the one the report shows: their share, and the highest rating among them. */
export function higherPart(x?: PartRating | null): { share: number; to: string } | null {
  if (!x?.people) return null;
  const up = ORDER.indexOf(x.rating?.toLowerCase()) + 1;
  const share = sum(x.people.slice(up));
  const to = NAMES.filter((_, i) => i >= up && x.people![i] > 0).pop();
  return share >= SAID - 1e-9 && to ? { share, to } : null;
}

/** The rating the folded line adds, as in "Relatively Low, Relatively High in part": the highest one that at least 3 in 100 live under or above. */
export function namedPart(x?: PartRating | null): string | null {
  if (!x?.people) return null;
  const up = ORDER.indexOf(x.rating?.toLowerCase()) + 1;
  return NAMES.filter((_, i) => i >= up && sum(x.people!.slice(i)) >= NAMED - 1e-9).pop() ?? null;
}

/** The share of the people who live where FEMA's rating is high or very high. */
export const highShare = (x?: PartRating | null) => sum(x?.people?.slice(3) ?? []);
