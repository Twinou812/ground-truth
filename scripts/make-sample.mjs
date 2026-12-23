// Writes MADE-UP sample files so the site can be tested before the real
// pipeline output arrives. Every file says sample: true, and the site shows a
// banner. `npm run check-data` refuses to ship them.
import { writeFileSync, mkdirSync } from "node:fs";
const out = process.argv[2] ?? "sample-data/TX";
mkdirSync(out, { recursive: true });
const meta = { sample: true, built: "2026-12-22", notes: "Made-up numbers for testing only.", sources: [{ name: "Sample data (not real)" }] };
const w = (f, o) => writeFileSync(`${out}/${f}`, JSON.stringify(o));

const zctas = [
  { zcta: "76537", lat: 30.82, lon: -97.6, county_fips: "48491", county_name: "Williamson" },
  { zcta: "78626", lat: 30.66, lon: -97.66, county_fips: "48491", county_name: "Williamson" },
  { zcta: "79936", lat: 31.77, lon: -106.3, county_fips: "48141", county_name: "El Paso" },
  { zcta: "77029", lat: 29.76, lon: -95.26, county_fips: "48201", county_name: "Harris" },
  { zcta: "79101", lat: 35.2, lon: -101.84, county_fips: "48375", county_name: "Potter" },
];
w("zcta.json", { meta, rows: zctas });

const sys = (pwsid, name, extra = {}) => ({
  pwsid, name, population: 5000, source: "ground", boundary_type: "modeled", phone: "5125550100",
  history: { quarters_with_violations_3y: 0, serious_violator: false, formal_actions_5y: 0 },
  violations_5y: [], lead_copper: { lead_90th_ppb: 2, copper_90th_mgl: 0.2, period_end: "2025-09-30", lead_above_action: false, copper_above_action: false },
  ...extra,
});
w("water-systems.json", { meta, rows: [
  sys("TX0000001", "Sample Water System A"),
  sys("TX0000002", "Sample Water System B", {
    violations_5y: [{ contaminant: "Arsenic", rule: "Arsenic", begin: "2024-01-01", end: "open", returned_to_compliance: false, status: "Unaddressed" }],
    history: { quarters_with_violations_3y: 9, serious_violator: true, formal_actions_5y: 2 },
    has_arsenic_issue: true,
  }),
  sys("TX0000003", "Sample Water System C", {
    lead_copper: { lead_90th_ppb: 22, copper_90th_mgl: 0.4, period_end: "2025-06-30", lead_above_action: true, copper_above_action: false },
  }),
]});
w("zcta-water.json", { meta, rows: [
  { zcta: "76537", systems: [{ pwsid: "TX0000001", share: 0.8, match: "overlap" }] },
  { zcta: "78626", systems: [{ pwsid: "TX0000002", share: 1, match: "overlap" }] },
  { zcta: "79936", systems: [{ pwsid: "TX0000003", share: 1, match: "overlap" }] },
  { zcta: "77029", systems: [{ pwsid: "TX0000001", match: "zip_listed" }] },
]});
const stat = (median, over) => ({ wells: 14, samples: 31, median, share_over: over, newest_year: 2019 });
w("wells-grid.json", { meta, rows: [
  { id: "c1", lat: 30.84, lon: -97.62, aquifers: ["Sample Aquifer"],
    arsenic: stat(4, { arsenic_10: 0.12 }), fluoride: stat(1.6, { fluoride_2: 0.3, fluoride_4: 0.05 }),
    sulfate: stat(310, { sulfate_250: 0.55, sulfate_500: 0.1 }), nitrate: stat(1, { nitrate_10: 0 }), arsenic_model_p: 0.18 },
  // Model-only cell (no tests), slightly closer to 76537's center than c1.
  { id: "c1m", lat: 30.825, lon: -97.605, aquifers: [], arsenic_model_p: 0.05 },
  { id: "c2", lat: 35.22, lon: -101.8, aquifers: ["Sample Aquifer 2"],
    arsenic: stat(9, { arsenic_10: 0.4 }), fluoride: stat(3.1, { fluoride_2: 0.7, fluoride_4: 0.25 }), arsenic_model_p: 0.45 },
]});
w("facilities.json", { meta,
  tri: [{ id: "T0", name: "Sample Transfer-Only Shop", lat: 31.78, lon: -106.31, city: "El Paso", industry: "Metal", year: 2024, total_onsite_lbs: 0, top_chemicals: [] },
    { id: "T1", name: "Sample Plant", lat: 29.75, lon: -95.25, city: "Houston", industry: "Chemicals", year: 2024, total_onsite_lbs: 120000, top_chemicals: [{ name: "Benzene", lbs: 3000, carcinogen: true }, { name: "Toluene", lbs: 9000 }] }],
  // Reports only off-site transfers: 0 lb on site.
  superfund: [{ id: "S1", name: "Sample Cleanup Site", lat: 29.77, lon: -95.27, city: "Houston" }],
  data_centers: [{ osm_id: "way/1", name: "Sample Data Center", operator: "Sample Co", lat: 30.7, lon: -97.65 }],
});
w("zcta-hazards.json", { meta, rows: zctas.map((z, i) => ({
  zcta: z.zcta,
  pm25: [{ year: 2020, value: 7 + i }, { year: 2021, value: 7.5 + i }],
  nri: { heat_wave: { rating: i % 2 ? "Relatively High" : "Relatively Moderate", score: 60 + i }, riverine_flooding: { rating: "Relatively Low", score: 30 }, coastal_flooding: { rating: "No Rating", score: null } },
  housing: { built_before_1950: 0.04 + i * 0.05, built_before_1980: i === 4 ? 0.9 : 0.2 + i * 0.08, units: i === 4 ? 14 : 2000 + i },
}))});
w("water-limits.json", { meta, rows: [{ pwsid: "TX0000002", stage: "Stage 3", priority: "Outage", reported: "2026-11-02" }] });
w("pfas.json", { meta, rows: [
  { pwsid: "TX0000001", samples: 4, pfoa_max_ppt: null, pfos_max_ppt: null, any_found: false, last_sample: "2024-08-01" },
  { pwsid: "TX0000003", samples: 4, pfoa_max_ppt: 6.1, pfos_max_ppt: 3.2, any_found: true, last_sample: "2025-02-11" },
]});
w("towns.json", { meta, rows: [
  { name: "Jarrell", kind: "city", lat: 30.8249, lon: -97.6045 },
  { name: "Georgetown", kind: "city", lat: 30.6527, lon: -97.7128 },
  { name: "Weir", kind: "city", lat: 30.6727, lon: -97.5878 },
  { name: "Galena Park", kind: "city", lat: 29.7419, lon: -95.2366 },
  { name: "Sandy Point", kind: "community", lat: 29.3858, lon: -95.4836 },
]});
w("flood-claims.json", { meta, rows: [{ zcta: "77029", claims: 412, first_year: 1979, last_year: 2024, years_with_claims: 21 }] });
// ZIP outlines as plain squares around each sample center (GeoJSON).
const sq = (lat, lon, d = 0.08) => [[[lon - d, lat - d], [lon + d, lat - d], [lon + d, lat + d], [lon - d, lat + d], [lon - d, lat - d]]];
w("zcta-shapes.json", { type: "FeatureCollection", meta, features: zctas.map((z) => ({ type: "Feature", properties: { zcta: z.zcta }, geometry: { type: "Polygon", coordinates: sq(z.lat, z.lon) } })) });
console.log("sample written to", out);
