# Ground Truth pipeline: Nevada's own layers
`pipeline-us/` builds what every state shares. `nv.py` adds what only Nevada's records have, in the shapes any state can use (`content/states/README.md`). It needs geopandas, which is in the server's .venv, and nothing else: `more.py` and `akaz_tools.py` are in this folder too. Nothing is installed.
```
.venv/bin/python -I pipeline-nv/nv.py fetch       # saves every page and answer as it was sent, in data/raw/NV-local/<date>/as-sent/, then reads them all
.venv/bin/python -I pipeline-nv/nv.py read        # reads the saved ones again, with no download: after a mend in nv.py
.venv/bin/python -I pipeline-nv/nv.py look <an empty folder> <studies.json>   # every step below tried on the real data, in that folder only
.venv/bin/python -I pipeline-nv/nv.py places pipeline-us/places/NV.csv     # systems the shared build couldn't place; build Nevada again after it
.venv/bin/python -I pipeline-nv/nv.py build       # site-data/NV/local/
.venv/bin/python -I pipeline-nv/nv.py check       # counted again by other code
.venv/bin/python -I pipeline-nv/nv.py app release/public/data   # the shared files, these and neighbors.json into the app
.venv/bin/python -I pipeline-nv/test_nv.py release/public/data/AZ <an empty folder>   # the whole run on made-up data, under a minute
.venv/bin/python -I pipeline-nv/nv_points.py [--write | after]   # mines and ranges that EPA has at a town or an office: adds their rows to places/facility_points.csv
.venv/bin/python -I pipeline-nv/military.py       # where each base's one point stands. Only reads
.venv/bin/python -I pipeline-nv/study_reach.py <studies.json> <zcta.json> <towns.json>   # which ZIP codes see each study. Only reads
```
- **No fault hides the next one.** Every part of Nevada's lines stands alone: one bad page or layer costs its own part, never the rest. fetch, build and look list every fault they meet, with its address, headings and first two rows, in three kinds: OUT (the part can't be told, so none of its lines are written), SHORT (written, but something is missing), LOOK (nothing is missing, a person should know).
- **`check` ends in one of three ways:** PASS; NOT WHOLE, when what is there is right but a part is OUT or SHORT; FAIL. With anything OUT or SHORT, or a fetch or build that never ended, `app` refuses.

What it writes, all in local-facts.json: systems on the state's quarterly list (over a limit, or a serious fault not repaired in time), the state's PFAS table, the university's radon tests by ZIP code, watched groundwater basins, oil, gas and geothermal wells, open spill cleanups, Clark County's zone for extra soil checks, and days over the ozone and dust levels.

- **more.py and akaz_tools.py are California's mended ones of December 27, 2026 (JOB91f), kept here,** so a later change there can't reach Nevada. They join a map server's rings without the map library's build_area; a ring sent twice counts once; a ZIP code area whose outline touches itself keeps all of its land, and a hole that shares a side with the edge stays a hole.
- **Everything is measured in meters** (EPSG:26911, UTM zone 11), and every layer is asked for in degrees first, whatever units it is stored in.
- **A well or a spill up to half a mile outside every ZIP code area counts for the closest one.** `check` counts again by the same rule with other code, and allows only for points close to a line. Nevada's areas have long straight sides, and those bend a little from one map to another.
- **The quarterly list is typed.** `nv-state-list.csv` is the state's list for the third quarter of 2026, from its PDF, read twice. When the state posts a new quarter, type it again, change LIST_PDF, LIST_EN and LIST_ES in nv.py, the "third quarter of 2026" in its two source lines, and the first water note in content/states/NV/state.json, in both languages.
- **The university's radon pages hold every table twice,** once for the screen and once for print, and the table's first heading can name another county. So the county comes from the page's title, and the same row counts once. All 17 county pages were read on December 27, 2026, and a missing one makes the radon part SHORT. fetch reads the 17 it knows and the statewide page. Any other page that one links is only named: it also links itself, and that stopped JOB100b.
- **Radon counts are never added up or picked.** Storey County's page lists three ZIP codes of its neighbors again, and on some pages a row doesn't add up. A ZIP code whose numbers don't agree gets a range, with the numbers and the reason in its line (`radon_range_<ZIP>`), or both counts when they are too few (`radon_counts_<ZIP>`).
- **Nevada hides where its public wells are,** within hexagons about 3 miles across. So a system can stand in two or three ZIP code areas, and the report says so.
- **Names and streets never leave the state's servers.** The spill layer has addresses and free text, the PFAS table has addresses, the geothermal layer has homeowners' names. nv.py names every field it asks for, never those, and never all of them. The well logs aren't opened at all.
- **A download far from the size it had on December 26, 2026 makes its part SHORT,** and a status word nobody has read the meaning of puts it OUT.
- **Mines and ranges stand where a public map or record shows them** (`nv_points.csv`, looked up on December 27, 2026): the state's map of active mines, EPA's own facility record, the land survey's map, the U.S. Geological Survey's list of names. Only a site that EPA's release file has over 3 miles off gets a row (Jerritt Canyon 15, because its mill stands apart from the mine).
- **Zero is not written,** except for radon: "No home radon test from this ZIP code was high" needs at least 10 tests.
