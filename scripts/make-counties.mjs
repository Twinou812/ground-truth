// Builds public/data/<state>/counties.json (county or parish outlines) from the
// us-atlas package (U.S. Census Bureau cartographic boundaries, public domain).
// Usage: node scripts/make-counties.mjs [TX|LA|NM]
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { feature } from "topojson-client";

const topo = JSON.parse(
  readFileSync(new URL("../node_modules/us-atlas/counties-10m.json", import.meta.url)),
);
const all = feature(topo, topo.objects.counties);
const round = (c) =>
  Array.isArray(c[0]) ? c.map(round) : [Math.round(c[0] * 1e4) / 1e4, Math.round(c[1] * 1e4) / 1e4];
const st = (process.argv[2] ?? "TX").toUpperCase();
const fips = { TX: "48", LA: "22", NM: "35" }[st];
if (!fips) throw new Error(`unknown state ${st}`);
const tx = all.features
  .filter((f) => String(f.id).startsWith(fips))
  .map((f) => ({
    type: "Feature",
    id: String(f.id),
    properties: { fips: String(f.id), name: f.properties.name },
    geometry: { type: f.geometry.type, coordinates: round(f.geometry.coordinates) },
  }));
const out = {
  type: "FeatureCollection",
  meta: {
    sources: [{ name: "U.S. Census Bureau cartographic boundary files, via the us-atlas package (1:10m)", url: "https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html" }],
    note: "Simplified outlines for the map only. Not for legal boundary use.",
  },
  features: tx,
};
mkdirSync(new URL(`../public/data/${st}/`, import.meta.url), { recursive: true });
writeFileSync(new URL(`../public/data/${st}/counties.json`, import.meta.url), JSON.stringify(out));
console.log(`${st} counties or parishes:`, tx.length);
