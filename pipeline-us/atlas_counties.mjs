// Parish/county outlines for one state from the us-atlas package the site already uses (read from the app's node_modules:
// ../node_modules in a clone, ../release/node_modules in the working tree; never written). Same shape and meta as release/scripts/make-counties.mjs (the app script). Usage: node make_counties.mjs <state fips> <out.json>
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
const nm = [process.env.GT_ROOT ? `file://${process.env.GT_ROOT}/node_modules/` : null, process.env.GT_ROOT ? `file://${process.env.GT_ROOT}/release/node_modules/` : null, "../node_modules/", "../release/node_modules/"].filter(Boolean).map((d) => new URL(d, import.meta.url))
  .find((u) => existsSync(new URL("us-atlas/package.json", u)));
if (!nm) throw new Error("run npm ci in the app folder first (us-atlas and topojson-client are read from its node_modules)");
const { feature } = createRequire(new URL("package.json", nm))("topojson-client");
const [fips, out] = process.argv.slice(2);
const topo = JSON.parse(readFileSync(new URL("us-atlas/counties-10m.json", nm)));
const round = (c) => (Array.isArray(c[0]) ? c.map(round) : [Math.round(c[0] * 1e4) / 1e4, Math.round(c[1] * 1e4) / 1e4]);
const features = feature(topo, topo.objects.counties).features
  .filter((f) => String(f.id).startsWith(fips))
  .map((f) => ({ type: "Feature", id: String(f.id), properties: { fips: String(f.id), name: f.properties.name },
                 geometry: { type: f.geometry.type, coordinates: round(f.geometry.coordinates) } }));
writeFileSync(out, JSON.stringify({ type: "FeatureCollection",
  meta: { sources: [{ name: "U.S. Census Bureau cartographic boundary files, via the us-atlas package (1:10m)",
                       url: "https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html" }],
          note: "Simplified outlines for the map only. Not for legal boundary use." }, features }));
