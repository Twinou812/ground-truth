import type { PartRating } from "./types";

/** FEMA's ratings, lowest first. The same order as `people` in zcta-hazards.json (pipeline-us/risk_by_people.py). */
const ORDER = ["very low", "relatively low", "relatively moderate", "relatively high", "very high"];
const NAMES = ["Very Low", "Relatively Low", "Relatively Moderate", "Relatively High", "Very High"];
/** Below this share a higher part isn't named: the shares are worked out from land, and one or two in a hundred is within their error. */
const SAID = 0.02;

const sum = (xs: number[]) => xs.reduce((a, b) => a + b, 0);

/** The people of a ZIP code who live under a higher rating than the one the report shows: their share, and the highest rating among them. */
export function higherPart(x?: PartRating | null): { share: number; to: string } | null {
  if (!x?.people) return null;
  const up = ORDER.indexOf(x.rating?.toLowerCase()) + 1;
  const share = sum(x.people.slice(up));
  const to = NAMES.filter((_, i) => i >= up && x.people![i] > 0).pop();
  return share >= SAID - 1e-9 && to ? { share, to } : null;
}

/** The share of the people who live where FEMA's rating is high or very high. */
export const highShare = (x?: PartRating | null) => sum(x?.people?.slice(3) ?? []);
