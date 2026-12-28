// ZIP codes that aren't a place on the Census map, or are the wrong one. Most are for post office boxes: 78627 is a ZIP code of
// Georgetown, Texas, and has no area. 99635 is Nikiski, Alaska, and the area with that number is empty land miles away.
// Which town each belongs to comes with the state's own file (content/box-zips.json, made by pipeline-us/box_zips.py).
import type { Place } from "./lookup";
import type { StateBundle } from "./types";

export type TypedZip =
  /** A report for this area. */
  | { place: Place }
  /** No report: the town has several areas, and nobody but the reader knows which. `zips`: the town's own, when they are few. `far`: the
   * Census area with this number is somewhere else. 99519 is for post office boxes in Anchorage, and its area is Prudhoe Bay, 600 miles north. */
  | { town: string; zips: string[]; far?: true }
  /** Nothing known. It may be one for post office boxes that the list doesn't have. */
  | null;

/** picked: from its county's list, where the area itself is meant and not the town. */
export function typedZip(b: StateBundle, zip: string, picked = false): TypedZip {
  const area = (z: string) => b.zctas.find((x) => x.zcta === z);
  const box = b.local?.box_zips?.[zip];
  const own = area(zip);
  if (own && picked) return { place: { kind: "zip", zip, lat: own.lat, lon: own.lon } };
  const to = box?.to ? area(box.to) : undefined;
  if (box && to) return { place: { kind: "zip", zip: to.zcta, lat: to.lat, lon: to.lon, asked: { zip, town: box.town, elsewhere: !!own } } };
  if (own && !box?.far) return { place: { kind: "zip", zip, lat: own.lat, lon: own.lon } };
  return box ? { town: box.town, zips: (box.zips ?? []).filter(area), ...(own ? { far: true as const } : {}) } : null;
}
