# Ground Truth pipeline: New Mexico

Reads like `pipeline-la/` and reuses it: `common.py`, `fetch.py` and `publish.py` load Louisiana's copy and change only the state settings; `make_counties.mjs`, `make_towns.py` and `topo-check-la.mjs` are used as they are. Texas and Louisiana data and runs are never changed. Outputs go to `site-data/NM/`; in-between files to `data/work/NM/`; downloads to `data/raw/NM/`.

## How to run

Set up the project folder first as in "From a fresh clone" in `pipeline/README.md`. Then:

```
.venv/bin/python -I pipeline-nm/pull_nm.py           # downloads (name steps to run only those, e.g. pull_nm.py cws tri)
.venv/bin/python -I pipeline-nm/clip_arsenic_nm.py   # clips the national USGS arsenic raster already in data/raw
.venv/bin/python -I pipeline-nm/build_all.py         # every step, the report, and the check against EPA's file
cd release && node ../pipeline-la/topo-check-la.mjs ../site-data/NM/site
```

## What is different from Louisiana

| Step | What |
|---|---|
| Scope | EPA numbers systems on tribal land without the state's letters: 0635 (EPA Region 6), NN35 (Navajo Nation EPA), 0935 (EPA Region 9). `common.in_state()` counts them. Without it 99 systems would be missing. `pipeline/check_violations.py NM` uses the same rule, written separately. |
| lands.py | Tribal land and Navajo chapters per ZIP area and for a map pin. Names follow the New Mexico Indian Affairs Department's directory. |
| tribal_places.csv | EPA's service map has no Navajo Nation system. Each unmapped system is tied to the chapters or communities its EPA record or name gives; `basis` says why. Edit this file to correct a match. If EPA adds a map, the map wins. |
| served_zips.csv | `pwsid,zip,basis`: a ZIP area that a system on EPA's map serves too, though the map doesn't reach it. `water.py` ties it there as `zip_listed`. |
| water.py | A tribal system's area on EPA's map is used only if it is on or near tribal land. EPA draws Louisiana's Tunica-Biloxi system in New Mexico, so this can happen. |
| wells.py | Adds uranium, by weight only. Nitrate without a USGS code is used only when the row says "as N" or "as NO3". |
| facilities.py | Adds the state's list of old uranium mines and mills. |
| hazards.py | Adds wildfire rating and days above 35 ug/m3; no coastal or hurricane. |
| extras.py | Adds fires (300 acres or more since 2021; Hermits Peak and Calf Canyon burned together and are one entry) and active oil and gas wells. No water grades: New Mexico has none. |

After publish, `pipeline/add_by_town.py NM` ties the remaining unmapped systems to the ZIP area of the town in their name or EPA's record. The report names the ones nothing can place.

The state's uranium list names private landowners. Those names are never saved to the site files or printed.

The data center file is named `new_mexico_dc_osm.geojson` on purpose: Texas and Louisiana look files up by part of the name, and must not find this one.
