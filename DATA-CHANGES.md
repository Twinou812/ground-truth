# Data changes

Changes made to the published data files after they were built by the pipeline.

## 2026-12-23 (pre-launch safety pass)

### public/data/TX/water-systems.json
- Phone numbers removed (`phone: null`) for every water system serving 500 people
  or fewer: 1,877 numbers removed (109 more already had no number). Small systems
  often list an owner's own phone. Larger systems keep the number EPA lists.
- Names were checked for ones that read like a person's name rather than a utility.
  A short list was sent for review; no names were changed. All names
  are as EPA's SDWIS records them.

### public/data/TX/wells-grid.json
- Checked: holds only 10 km grid squares with 3 or more sampled wells (lowest
  count in any square: 3). No owner name, address, well id or exact well location.
  No change.

### public/data/TX/facilities.json
- `meta.notes`: added the full OpenStreetMap credit and ODbL 1.0 licence link, and
  that the rest of the file comes from EPA.
- `meta.sources`: added "OpenStreetMap contributors (ODbL)",
  https://www.openstreetmap.org/copyright.

### public/data/TX/counties.json
- Rebuilt with `node scripts/make-counties.mjs TX`; its meta now credits the U.S.
  Census Bureau cartographic boundary files (via the us-atlas package).

### Source checks (meta.sources: name, https url, pulled date)
- All files have `meta.sources` with a name and an https url.
- No `pulled` date, left as is (no single clear date in data/raw/MANIFEST.csv):
  - counties.json: Census boundaries come from the us-atlas npm package, not a
    download in the manifest.
  - facilities.json: the "OpenStreetMap contributors (ODbL)" entry is a credit
    line; the OSM pull date is on the Geofabrik entry above it (2026-12-22).

## 2026-12-23 (JOB21): violation counts fixed, data rebuilt by the pipeline

- Fixed: water-systems.json `violations_5y` was missing violations, because pipeline/water.py removed duplicates
  by `VIOLATION_ID` across all systems and EPA reuses violation IDs between systems. Duplicates are now removed by
  (PWSID, VIOLATION_ID). Texas: 6,489 health-based violations from the last 5 years (was 2,789), in 1,500 systems
  (was 680); 305 systems have one still open (was 110). Louisiana: 2,752 (was 2,202), in 433 systems (was 369),
  172 with one open (was 145). City of Georgetown now shows its TTHM violation (Apr 2026); City of La Grulla shows 12.
- Lead: when EPA has two lead results for the same period end, the later period start (then EPA's newer record) is
  used, so the value no longer depends on file order. 6 Texas systems changed (listed in the JOB21 report).
- The hand edits above (phones, OpenStreetMap credit, sources, counties meta) are now made by the pipeline
  (pipeline/publish.py), so a monthly refresh keeps them. counties.json and facilities.json sources now carry a
  pulled date. Louisiana water-limits.json now names the LDH page checked.
- pipeline/check_violations.py recounts from EPA's raw file on every build and stops the build on any difference.
- towns.json (Texas) was not rebuilt: it stays the 2025 Census Gazetteer version.

## 2026-12-23 (JOB22): germ alert, window labels, one private name

- E. coli told apart from coliform: under the Revised Total Coliform Rule, EPA files an E. coli maximum contaminant
  level violation as contaminant 8000 with violation code 1A (code 3014 is only source-water monitoring). The pipeline
  named every contaminant-8000 violation "Coliform bacteria (total coliform rule)". Code 1A is now named
  "E. coli bacteria (total coliform rule)"; treatment-technique codes 2A-2D keep the coliform name. Texas: 29 of 108
  coliform-rule violations are E. coli (none still open). The app now picks the most urgent open violation
  (E. coli, then coliform, then nitrate, ...) instead of the first one in the file.
- water-systems.json `meta.window_start` (first noncompliance start date the 5-year count includes) and
  `meta.quarters_end` (last quarter of the 12-quarter count, e.g. "September 2026") are written by the pipeline; the
  app prints them next to the counts. check_violations.py fails the build if `window_start` doesn't match its recount.
- TX1260090 (159 people) is listed by EPA under what reads as a private person's name. It is shown as
  "Small private water system (TX1260090)", from pipeline/name_overrides.csv, so a refresh keeps it. Business names
  are unchanged.

## 2026-12-25 (JOB62): systems drawn in the wrong place, and New Mexico's state and tribal well tests

- EPA's service map draws 13 systems in Texas and Louisiana in another county, or in another state: 3 in Louisiana and 10 in Texas (pipeline/wrong_maps.csv,
  each checked against EPA's own record of the county it serves). Their outlines, map labels and 14 ties to ZIP areas are taken out (pipeline/fix_maps.py).
  The one that mattered most: Turkey Creek Water System (Franklin Parish, 3,429 people, 14 open violations) showed for ZIP 70585, the village of Turkey Creek
  in Evangeline Parish, and nobody in Franklin Parish saw it. It is now named, with its violations, in Franklin Parish. City of Zachary keeps its
  tie to 70791; only its outline, drawn on the Georgia and Alabama line, is gone.
- New Mexico's wells: test results that state and tribal agencies sent without a USGS code were left out when their unit was written with capitals ("mg/L"),
  and uncoded nitrate was left out altogether, because the script read a column by the wrong name. 329 more results are counted, and 25 of the 10 km
  squares change (pipeline-nm/wells.py). Texas and Louisiana's wells don't change.
