# Ground Truth pipeline: Louisiana (JOB18)

A copy of `pipeline/` (Texas) set to Louisiana, so the Texas run is never changed. State settings are at the top of `common.py` (`ST`, `ST_FIPS`, `ST_NAME`). Outputs go to `site-data/LA/`; in-between files to `data/work/LA/`.

## How to run

Set up the project folder first as in "From a fresh clone" in `pipeline/README.md` (npm ci, .venv, requirements, the national downloads). Then:

```
cd ground-truth                                     # the project folder (repository root)
.venv/bin/python -I pipeline-la/pull_la.py          # downloads into data/raw/LA/ (+ MANIFEST.csv rows, sources named la_*)
.venv/bin/python -I pipeline-la/clip_arsenic_la.py  # clips the national USGS arsenic raster already in data/raw
.venv/bin/python -I pipeline-la/build_all.py        # steps A-G and the report
node pipeline-la/topo-check-la.mjs site-data/LA/site  # d3-geo check of the TopoJSON files (uses the app's node_modules)
```

`tx_hurricane.py` writes the one Texas addition JOB18 asked for, `site-data/TX/site/zcta-hazards-hurricane.json`, a new file; no other Texas file is touched.

## Differences from Texas

| Step | Texas | Louisiana |
|---|---|---|
| wells.py | TWDB Groundwater Database | USGS/EPA Water Quality Portal (site type Well); same grid, 3-well rule, latest result per well, units |
| hazards.py | heat, riverine, coastal | also `hurricane` (NRI HRCN) |
| water.py | boundary types from TWDB/utility | adds `local_mapped`; almost every Louisiana map is EPA-modeled |
| extras.py | (built by later Texas jobs) | v4 water-system fields, pfas, flood-claims, water-limits (empty), water-grades (LDH PDF), counties (us-atlas), towns |

National files are reused, not downloaded again: ECHO SDWA, NRI, Census ZCTA/county shapes and Gazetteer ZCTAs, ACS B25034, USGS arsenic zip (all in `data/raw/`), and the ECHO system-search and UCMR 5 zips from `pipeline-v4/raw/`.

## Violations: one violation = one (PWSID, VIOLATION_ID) (2026-12-23)

See "What one violation is" in `pipeline/README.md`. Louisiana's raw rows behave the same way (161,270 rows, 37,622
violations; 4,312 violation IDs reused in more than one system). For health-based violations of active community
systems, `NON_COMPL_PER_BEGIN_DATE` equals `COMPL_PER_BEGIN_DATE` (they differ only on non-health rows).
`build_all.py` now also runs `extras.py`, `publish.py` (same file as `pipeline/publish.py`) and ends with
`../pipeline/check_violations.py LA`, which stops the build on any difference from EPA's raw file.
