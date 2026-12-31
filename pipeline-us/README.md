# Ground Truth pipeline: any state or territory

One build for all 56, made from the New Mexico scripts. It reads the national files the live builds already downloaded, keeps its own downloads and its own list (`data/raw/US/`), and never writes to Texas's, Louisiana's or New Mexico's folders.

```
.venv/bin/python -I pipeline-us/pull.py national          # country-wide files, once
.venv/bin/python -I pipeline-us/split.py                  # EPA's files, one part per state; decides which state each tribal system is in
.venv/bin/python -I pipeline-us/zip_parts.py              # people of each ZIP area on each side of a state line, once
.venv/bin/python -I pipeline-us/zip_state.py              # ZIP areas at a state line: which state they go to (test_zip_state.py tests it)
.venv/bin/python -I pipeline-us/pull.py states OK AK AZ   # what those states need
.venv/bin/python -I pipeline-us/build.py OK AK AZ         # site-data/XX/site/
.venv/bin/python -I pipeline-us/check.py OK AK AZ         # everything counted again from EPA's own file
.venv/bin/python -I pipeline-us/summary.py                # us-results/: summary, what each state can't show, sizes, lists to work through
.venv/bin/python -I pipeline-us/cant_show.py              # one page of it to read
.venv/bin/python -I pipeline-us/neighbors.py              # systems of a neighbor state that serve homes across the line
.venv/bin/python -I pipeline-us/line_zips.py NM release/public/data/NM --out 86515 --in 87328   # change a live state's files when a ZIP code moves (see places/zip_go.csv)
.venv/bin/python -I pipeline-us/test_line_zips.py         # the note that says which ZIP codes a state leaves out, and why
.venv/bin/python -I pipeline-us/test_rules.py             # how often the rules for systems without a map are right, on systems that have one
.venv/bin/python -I pipeline-us/risk_by_people.py release/public/data AR --write   # once a state's files are in the app: FEMA's ratings from where its people live (test_risk_by_people.py tests it)
.venv/bin/python -I pipeline-us/by_people.py TX LA NM OK AZ   # ZIP areas whose county, point or outline doesn't fit where their people are; only a list
```

## What a state's own work adds
| File | What for |
|---|---|
| `places/XX.csv` | Water systems EPA's map leaves out, tied to a place by a person: `pwsid,kind,census_id,name,zips,serves_en,serves_es,basis`. kind is `chapter` (Census subdivision number), `land` (name as in lands.json), `town`, `zip`, or `none` with the reason. Start from `us-results/unplaced-XX.csv`. A row here wins over EPA's own record. |
| `places/map_wrong-XX.csv` | `pwsid,reason`: systems EPA's map draws in the wrong place, as the operator or the state shows. The outline isn't used; give the place in `places/XX.csv`. |
| `places/by_hand.csv` | `state,pwsid,do,zip,places_en,places_es,basis,people`: systems of any state placed by hand from their sources, where EPA's map doesn't show them or shows them wrongly. `by_hand.py` puts them into the built files. |
| `places/own_town-MS.csv` | `pwsid,town`: every system that is a town's own, read by a person. Mississippi's outlines are utility permit areas, which leave a city's own land out. After `build.py`, `own_towns.py` finds the ZIP codes where such a town's people live but its system is missing, and the outlines drawn miles from a system's own wells, and writes rows for `places/by_hand.csv` (test_own_towns.py tests it). |
| `places/far_piece-MS.csv` | `pwsid,lat,lon,do,whose`: pieces of an outline far from the system's own wells and county, and whose land they are, read by a person. EPA gave some systems the permit area of another one with a similar name. `own_towns.py` cuts the pieces marked `cut`. |
| `places/found-AL.csv` | `pwsid,kind,census_id,name,zips,serves_en,serves_es,basis`: where Alabama's big rural systems are, read by a person at their own pages. EPA's computer draws many of them as a tiny spot. After `build.py`, `told_epa.py` puts each system in the ZIP codes it told EPA it serves (its PFAS testing) and writes rows for `places/by_hand.csv`; this table is used only for a system that gave EPA no list (test_told_epa.py tests it). Any state where EPA's map is a model can use it. |
| `places/own-AL.csv` | `pwsid,name,town,zip,why`: systems of a town, a base or a place whose name doesn't say so, and the ZIP code of the post office each is named for. `told_epa.py` reads it. |
| `places/unsettled-AL.csv` | `zip,pwsid,do,place,why`: ZIP codes where the records don't show which system serves the most homes (`open`), a tie that goes (`off`) and a piece of an outline in the wrong place (`cut`). `unsettled.py` runs after `told_epa.py`, on its rows (test_unsettled.py tests it). |
| `places/box_add.csv` | `zip,state,town,to,zips,far,why`: post office box ZIP codes that the rules of `box_zips.py` miss. |
| `places/map_right-XX.csv` | `pwsid,name,reason`: maps that are right though EPA's record gives another county. |
| `places/live_zip_places.csv` | `state,zcta,county_fips,county,lat,lon,why`: ZIP codes of the live states whose county or point follows the people, made by `live_places.py pick`. `geography.py` reads it when one of them is built again. |
| `places/facility_points.csv` | `id,name,lat,lon,basis`: factories and mines that EPA's release file has at an office. basis names the paper that shows the site; with no lat and lon the site is left out. `facility_check.py` lists the ones to look at. `facility_move.py` moves one in a live state's file. |
| `places/names-XX.csv` | `census_name,shown`: a tribe's or nation's own name for its land. |
| `places/name_overrides.csv` | `pwsid,name,reason`: tiny systems filed under a private person's name. Start from `us-results/names-to-check-XX.csv`. |
| `tribal_state.csv` | Which state a system on tribal land is in, when EPA's clues disagree or say nothing: `pwsid,state,reason`. Run split.py again after a change. |

Then run build.py and check.py for that state again. Nothing needs downloading.

## Differences from the three live builds
- Water systems on tribal land are found by several clues (split.py), not a list of prefixes.
- A tribal system EPA's map leaves out is tied to its chapter, reservation or town from EPA's own record when that record is clear (`tribal_auto.py`; the list is `tribal-auto.csv` in the state's folder). Everything else waits for a person.
- An outline EPA drew from a computer model that lies more than 8 km from every county in EPA's record isn't used, and neither is one a state or utility drew more than 25 km away. The ZIP codes a system gave EPA in its PFAS testing decide where there are any, and a state's or utility's map at the one town EPA's record names stays. Systems that serve 0 people are only listed. Every one is in `us-results/far-maps.csv`.
- A system EPA's map leaves out goes, in this order, to: the ZIP codes it gave EPA in its PFAS testing; the town in its name; the town in EPA's record, when it is small or all in one ZIP area; its county, when that is all one ZIP area; in Puerto Rico, the barrio of its name. The rest are named in their county.
- Alaska, Hawaii and the islands use their own equal-area projection. The 180th meridian is handled (`one_side`).
- A ZIP area's county is the one most of its people live in, its point moves to a town when the people are at least 3 miles closer to it, and where most of the land is 25 miles or more from them and in another county, hazards, fires and water shares go by the rest (`by_people.py`). No outline is ever cut: a far piece can be a village. The files of Texas, Louisiana, New Mexico and Oklahoma still go by land.
- Connecticut keeps its eight counties. The Census Bureau's planning regions replaced them in 2022, but EPA and older tables still use them.
- Towns and townships that aren't Census places are in the town list where most people live in them (`TOWNSHIPS`).
- Data centers come from one question to OpenStreetMap's query service, not a file per state.
- `us-results/border-links.json` lists the systems whose service area reaches into a neighbor state's ZIP areas, so the app can name them once both states are on.
- A layer a source doesn't cover is empty, and summary.py says so.
