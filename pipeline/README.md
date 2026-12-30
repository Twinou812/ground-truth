# Ground Truth pipeline (Texas)

This folder turns the public datasets in `data/raw/` into small JSON files in `site-data/TX/` that a static website can load. Nothing in the build talks to the internet: the downloads are done first by `download/pull.py` (in the working tree, `scripts/pull.py`) and are listed, with dates and checksums, in `data/raw/MANIFEST.csv`.

All paths are relative to the **project folder**: the folder that holds `pipeline/` (the repository root in a clone). `data/`, `site-data/`, `pipeline-v4/raw/` and `.venv/` live there and are not in git.

## From a fresh clone

The published data was built with Python 3.14.4 and Node 24.24.0. The Texas and Louisiana downloads take about 2.1 GB of disk.

```
cd ground-truth                                     # the project folder (repository root)
npm ci                                              # the app; make_counties.mjs also reads us-atlas from node_modules
python3 -m venv .venv
.venv/bin/pip install -r pipeline/requirements.txt  # versions the published data was built with
.venv/bin/python -I pipeline/download/pull.py       # public downloads into data/raw/ (+ MANIFEST.csv rows)
.venv/bin/python -I pipeline/download/clip_arsenic.py
```

Four more public files are read from `pipeline-v4/raw/` (save them there by hand; `extras.py` names each source and date in its output):

| File | From |
|---|---|
| `pipeline-v4/raw/echo/SDWA_system_search_download.zip` | https://echo.epa.gov/files/echodownloads/SDWA_system_search_download.zip |
| `pipeline-v4/raw/ucmr5/ucmr5-occurrence-data.zip` | UCMR 5 occurrence data zip, https://www.epa.gov/dwucmr/occurrence-data-unregulated-contaminant-monitoring-rule |
| `pipeline-v4/raw/tceq/droughtw.html` | the page https://www.tceq.texas.gov/drinkingwater/trot/droughtw.html, saved as HTML |
| `pipeline-v4/raw/fema/tx_claims.json` | `.venv/bin/python -I pipeline/download/fetch_fema.py pipeline-v4/raw/fema/pages` (OpenFEMA NFIP claims, ZIP and year only) |

## How to run

```
cd ground-truth                                     # the project folder
.venv/bin/python -I pipeline/build_all.py
```

Then copy `site-data/TX/site/` into the app's `public/data/TX/` and build the app.

The full build takes a few minutes and runs these steps in order. Each step can also be run alone, for example `.venv/bin/python pipeline/water.py`.

| Step | Script | Makes |
|---|---|---|
| A | `geography.py` | `zcta.json` (Texas ZIP code areas), `basemap.geojson` (county outlines + 100 largest places) |
| B | `water.py` | `water-systems.json`, `water-boundaries.geojson`, `zcta-water.json` |
| C | `wells.py` | `wells-grid.json` (measured groundwater quality), `arsenic-model-grid.json` (USGS model) |
| D | `facilities.py` | `facilities.json` (toxic-release reporters, Superfund sites, data centers) |
| D | `hazards.py` | `zcta-hazards.json` (PM2.5 air pollution, heat and flood risk, housing age) |
| F | `export_site.py` | `site/` folder: the exact files the website reads (renamed fields, `meta` = sources/built/notes, 4-decimal lat/lon, 2-decimal shares) |
| G | `extras.py` | adds to `site/`: phone, violation status, `history` (quarters in violation, formal actions, serious violator) in `water-systems.json`; `water-limits.json` (TCEQ), `pfas.json` (UCMR 5), `flood-claims.json` (FEMA NFIP), `counties.json`, `towns.json`. Was `pipeline-v4/scripts/build_v4.py`. |
| H | `publish.py` | publishing rules: phone null for systems of 500 people or fewer; OpenStreetMap/ODbL credit in `facilities.json`; every file's `meta.sources` has name, https url and pulled date (stops the build if not) |
| E | `checks.py` | `BUILD-REPORT.md` (counts, missing data, file sizes, ZIP spot checks, problems) |
| last | `check_violations.py TX` | recounts violations, lead values and formal actions straight from EPA's raw file and compares with `site/water-systems.json`; any difference stops the build (non-zero exit). Louisiana runs it as `check_violations.py LA` from `pipeline-la/build_all.py`. |
| after | `older.py release/public/data TX` | adds each system's health violations from before the five years to `water-systems.json` and `neighbors.json` in the app's data, the ones still open apart from the rest. For any state, live or new; `npm run check-data` stops when a state lacks them |
| also after | `lead.py release/public/data TX --write` | picks each system's newest lead result, also from test periods that aren't over, and the older or overlapping one when the two are on different sides of 15 ppb. `test_lead.py` tries its rule; `npm run check-data` stops when a state lacks it or has no result from an open period |
| after that | `rule500.py fetch release/public/data TX`, then `rule500.py release/public/data TX --write` | adds the health violations that EPA's download leaves out (rule code 500, mostly limits a state set itself), from EPA's Envirofacts. The only step here that goes online. On fresh files, always after `older.py`; `npm run check-data` stops when a state lacks them. Each violation the two files say something different about goes into `status-differences.json` and the system's `differs`, and the report states it. `rule500.py compare release/public/data TX` only writes that log |
| last of these | `limits.py release/public/data TX --write` | marks each system over a federal limit for nitrate, arsenic, uranium, radium or gross alpha in EPA's newest records, with the number and the months. The box that says what to drink is made from it. `test_limits.py` tries its rule; `npm run check-data` stops when a state lacks it, or has such a violation with no mark |

The website loads only `site-data/TX/site/`; the other files in `site-data/TX/` are the fuller Step A-D outputs kept for checking. `common.py` holds shared helpers. `data/work/` holds in-between files that the website doesn't need.

## What every output has

Every JSON file starts with a `meta` block that lists:
- each source dataset, with page URL, file URL, date pulled and checksum;
- the date the file was built;
- plain-English notes on how the numbers were made and what they don't mean.

The website should show these notes.

## What one violation is (EPA SDWA download)

`SDWA_VIOLATIONS_ENFORCEMENT.csv` has **one row per violation per enforcement action**. A violation that got three
actions (say a notice, a public-notice request and a compliance order) appears on three rows; every violation column
(dates, contaminant, rule, status, health-based flag) is the same on each of those rows, only the `ENFORCEMENT_*`
columns change. A violation with no action has one row with an empty `ENFORCEMENT_ID`. In the 2026-12-22 Texas data:
1,073,753 rows, 296,146 violations, about 3.3 rows per violation (up to 20).

**`VIOLATION_ID` is only unique inside one water system.** EPA reuses the same number in other systems (20,313 Texas
violation IDs appear in more than one system). So one violation = one **(`PWSID`, `VIOLATION_ID`)** pair, and every
de-duplication or count in this pipeline is keyed on that pair, never on `VIOLATION_ID` alone. `ENFORCEMENT_ID` is the
same: reused between systems (39,859 Texas IDs), so formal actions are counted per system as distinct
(`PWSID`, `ENFORCEMENT_ID`). Until 2026-12-23 water.py removed duplicates by `VIOLATION_ID` across the whole state,
which kept 2,789 of Texas's 6,489 health-based violations from the last 5 years; `check_violations.py` now guards this.

Counted in `violations_5y`: health-based (`IS_HEALTH_BASED_IND = Y`) violations of active community systems whose
`NON_COMPL_PER_BEGIN_DATE` is on or after the build date minus 5 years (in this file that date equals
`COMPL_PER_BEGIN_DATE`). Open = status Unaddressed or Addressed.

Lead and copper: `water.py` picks the latest monitoring period that has ended (`SAMPLING_END_DATE` on or before the build
date; ties: the later start, then the higher `SAR_ID`). That is not always the newest result: EPA's file already has results
for periods that run to the end of the year or longer. So `lead.py`, run on the app's data, replaces that pick with the
newest result and marks one whose period isn't over. Its first lines say how it decides and what it keeps from the old rule.

Other ID joins checked (2026-12-23): LCR samples are picked per (PWSID, contaminant), never by `SAMPLE_ID` (which
EPA also reuses: 338 Texas IDs in more than one system); UCMR 5 PFAS are grouped per PWSID and sample events are
counted inside each PWSID; TRI facilities by `TRIFD` (one facility each, one state per file); Superfund by EPA site ID
(no repeats); TWDB wells by `StateWellNumber` (no repeats in WellMain); Louisiana wells by USGS monitoring location
ID; Louisiana LDH grades by PWSID (no repeats; the PDF parse refuses repeats); the serious-violator flag and
quarters-with-violations are per PWSID (quarters use (PWSID, VIOLATION_ID)).

## Choices worth knowing

- **Areas, systems and facilities only.** Nothing describes people.
- **No private-well locations.** Groundwater results are pooled into 10 km squares (EPSG:5070 Albers grid). A square is published only if it holds 3 or more sampled wells.
- **ZIPs are Census ZCTAs.** A ZCTA is the Census Bureau's version of a ZIP code. PO-box-only ZIPs have none.
- **Water systems to ZIPs.** Texas doesn't tell EPA which ZIPs a water system serves, only counties. So systems are linked to ZIPs by overlaying EPA's service-area maps.
- **Area weighting.** Tract data (PM2.5, FEMA risk) are converted to ZIPs by area, not by population.
- **Units.** Nitrate is reported "as N". Results reported "as NO3" are multiplied by 0.2259. Lead is in ppb (EPA's mg/L × 1000).
- **Non-detects.** A result flagged "<" or "not detected" counts as below every yardstick and is left out of medians.
- **FEMA's National Risk Index is frozen.** FEMA retired the NRI application, so v1.20 (Dec 2025) is the last version.
- **USGS arsenic is a model**, not a measurement.
- **Data centers come from OpenStreetMap** (ODbL licence; attribution is in `facilities.json` meta). The list is incomplete.

## Adding a new download

Add a step to `download/pull.py` (`scripts/pull.py` in the working tree), so the file lands in `data/raw/<source>/<date>/` with a manifest row. Then point the pipeline step at it with `raw("<part of file name>")`. That always picks the newest dated copy.
