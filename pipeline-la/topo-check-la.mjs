// Decode the TopoJSON files with topojson-client and sanity-check them. Louisiana copy (JOB18): reads site-data/LA/site. Run from the app folder (uses its node_modules, read-only); optional argument: the site folder (default ../site-data/LA/site).
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
const req = createRequire(process.cwd() + "/package.json");
const load = async (m) => { try { return req(m); } catch { return import(pathToFileURL(req.resolve(m)).href); } };
const { feature } = await load("topojson-client");
const { geoContains, geoArea } = await load("d3-geo");
const D = process.argv[2] ?? "../site-data/LA/site";
const zs = JSON.parse(readFileSync(`${D}/zcta-shapes.json`));
const zc = JSON.parse(readFileSync(`${D}/zcta.json`)).rows;
const fc = feature(zs, zs.objects.zcta);
const byZ = new Map(fc.features.map((f) => [f.properties.zcta, f]));
const missing = zc.filter((z) => !byZ.has(z.zcta)).map((z) => z.zcta);
const empty = fc.features.filter((f) => !f.geometry || geoArea(f) === 0).map((f) => f.properties.zcta);
const huge = fc.features.filter((f) => geoArea(f) > 2 * Math.PI).map((f) => f.properties.zcta); // inverted ring
let inside = 0; const outside = [];
for (const z of zc) { const f = byZ.get(z.zcta); if (f && geoContains(f, [z.lon, z.lat])) inside++; else outside.push(z.zcta); }
console.log(`zcta-shapes: ${fc.features.length} features, missing ${missing.length}, empty ${empty.length}, inverted ${huge.length}; Gazetteer point inside own shape: ${inside}/${zc.length}`);
if (outside.length) console.log("  point not inside own shape:", outside.slice(0, 15).join(", "));
const wb = JSON.parse(readFileSync(`${D}/water-boundaries.json`));
const wf = feature(wb, wb.objects.water);
const wg = JSON.parse(readFileSync(`${D}/water-boundaries.geojson`));
console.log(`water-boundaries.json: ${wf.features.length} features (geojson ${wg.features.length}), empty ${wf.features.filter((f) => !f.geometry || geoArea(f) === 0).length}, inverted ${wf.features.filter((f) => geoArea(f) > 2 * Math.PI).length}`);
const zi = new Map(zc.map((z) => [z.zcta, z]));
const inv = fc.features.filter((f) => geoArea(f) > 2 * Math.PI).map((f) => f.properties.zcta);
console.log("inverted ZCTAs (land sq mi):", inv.map((z) => `${z}:${zi.get(z)?.land_sq_mi ?? "?"}`).join(" "));
console.log("outside-and-inverted overlap:", outside.filter((z) => inv.includes(z)).length, "of", outside.length);
console.log("water-boundaries.geojson inverted (no TopoJSON step):", wg.features.filter((f) => geoArea(f) > 2 * Math.PI).length);
