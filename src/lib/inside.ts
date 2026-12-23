// Is a point inside a polygon? Flat-map math (fine for ZIP- and county-sized
// shapes in Texas), and it doesn't care which way a file winds its rings,
// which differs between tools. Holes count as outside (even-odd rule).
import type { Feature, Geometry, Position } from "geojson";

function inRing(x: number, y: number, ring: Position[]) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

function inPolygon(x: number, y: number, rings: Position[][]) {
  let inside = false;
  for (const r of rings) if (inRing(x, y, r)) inside = !inside;
  return inside;
}

export function geometryContains(g: Geometry | null | undefined, lon: number, lat: number): boolean {
  if (!g) return false;
  switch (g.type) {
    case "Polygon":
      return inPolygon(lon, lat, g.coordinates);
    case "MultiPolygon":
      return g.coordinates.some((p) => inPolygon(lon, lat, p));
    case "GeometryCollection":
      return g.geometries.some((x) => geometryContains(x, lon, lat));
    default:
      return false;
  }
}

// Each shape's bounding box, worked out once, so a tap skips the thousands of
// shapes that are nowhere near it (matters on a cheap phone).
const boxes = new WeakMap<object, [number, number, number, number]>();

function boxOf(g: Geometry | null | undefined): [number, number, number, number] {
  const b: [number, number, number, number] = [Infinity, Infinity, -Infinity, -Infinity];
  const add = (p: Position) => {
    if (p[0] < b[0]) b[0] = p[0];
    if (p[1] < b[1]) b[1] = p[1];
    if (p[0] > b[2]) b[2] = p[0];
    if (p[1] > b[3]) b[3] = p[1];
  };
  const walk = (x: Geometry | null | undefined) => {
    if (!x) return;
    if (x.type === "Polygon") x.coordinates.forEach((r) => r.forEach(add));
    else if (x.type === "MultiPolygon") x.coordinates.forEach((p) => p.forEach((r) => r.forEach(add)));
    else if (x.type === "GeometryCollection") x.geometries.forEach(walk);
  };
  walk(g);
  return b;
}

export function featureContains(f: Feature, lon: number, lat: number) {
  if (!f || !Number.isFinite(lon) || !Number.isFinite(lat)) return false;
  let b = boxes.get(f);
  if (!b) {
    b = boxOf(f.geometry);
    boxes.set(f, b);
  }
  if (lon < b[0] || lon > b[2] || lat < b[1] || lat > b[3]) return false;
  return geometryContains(f.geometry, lon, lat);
}
