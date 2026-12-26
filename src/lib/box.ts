// ZIP codes that aren't a place on the Census map, or are the wrong one. Most are for post office boxes: 78627 is a ZIP code of
// Georgetown, Texas, and has no area. 99635 is Nikiski, Alaska, and the area with that number is empty land miles away.
// Which town each belongs to comes with the state's own file (content/box-zips.json, made by pipeline-us/box_zips.py).
import type { Place } from "./lookup";
import type { StateBundle } from "./types";

export type TypedZip =
  /** A report for this area. */
  | { place: Place }
  /** No report: the town has several areas, and nobody but the reader knows which. `zips`: the town's own, when they are few. */
  | { town: string; zips: string[] }
  /** Nothing known. It may be one for post office boxes that the list doesn't have. */
  | null;

export function typedZip(b: StateBundle, zip: string): TypedZip {
  const area = (z: string) => b.zctas.find((x) => x.zcta === z);
  const box = b.local?.box_zips?.[zip];
  const own = area(zip);
  const to = box?.to ? area(box.to) : undefined;
  if (box && to) return { place: { kind: "zip", zip: to.zcta, lat: to.lat, lon: to.lon, asked: { zip, town: box.town, elsewhere: !!own } } };
  if (own) return { place: { kind: "zip", zip, lat: own.lat, lon: own.lon } };
  return box ? { town: box.town, zips: (box.zips ?? []).filter(area) } : null;
}
