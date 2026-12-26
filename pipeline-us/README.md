# Ground Truth pipeline: any state or territory

One build for all 56, made from the New Mexico scripts. It reads the national files the live builds already downloaded, keeps its own downloads and its own list (`data/raw/US/`), and never writes to Texas's, Louisiana's or New Mexico's folders.

```
.venv/bin/python -I pipeline-us/pull.py national          # country-wide files, once
.venv/bin/python -I pipeline-us/split.py                  # EPA's files, one part per state; decides which state each tribal system is in
.venv/bin/python -I pipeline-us/pull.py states OK AK AZ   # what those states need
.venv/bin/python -I pipeline-us/build.py OK AK AZ         # site-data/XX/site/
.venv/bin/python -I pipeline-us/check.py OK AK AZ         # everything counted again from EPA's own file
.venv/bin/python -I pipeline-us/summary.py                # us-results/: summary, what each state can't show, sizes, lists to work through
```

## What a state's own work adds
| File | What for |
|---|---|
| `places/XX.csv` | Water systems EPA's map leaves out, tied to a place by a person: `pwsid,kind,census_id,name,zips,serves_en,serves_es,basis`. kind is `chapter` (Census subdivision number), `land` (name as in lands.json), `town`, `zip`, or `none` with the reason. Start from `us-results/unplaced-XX.csv`. A row here wins over EPA's own record. |
| `places/map_wrong-XX.csv` | `pwsid,reason`: systems EPA's map draws in the wrong place, as the operator or the state shows. The outline isn't used; give the place in `places/XX.csv`. |
| `places/names-XX.csv` | `census_name,shown`: a tribe's or nation's own name for its land. |
| `places/name_overrides.csv` | `pwsid,name,reason`: tiny systems filed under a private person's name. Start from `us-results/names-to-check-XX.csv`. |
| `tribal_state.csv` | Which state a system on tribal land is in, when EPA's clues disagree or say nothing: `pwsid,state,reason`. Run split.py again after a change. |

Then run build.py and check.py for that state again. Nothing needs downloading.

## Differences from the three live builds
- Water systems on tribal land are found by several clues (split.py), not a list of prefixes.
- A tribal system EPA's map leaves out is tied to its chapter, reservation or town from EPA's own record when that record is clear (`tribal_auto.py`; the list is `tribal-auto.csv` in the state's folder). Everything else waits for a person.
- An outline EPA drew from a computer model that lies more than 8 km from every county in EPA's record isn't used. Others that far off are printed as "map kept, look at it".
- Alaska, Hawaii and the islands use their own equal-area projection. The 180th meridian is handled (`one_side`).
- Connecticut keeps its eight counties. The Census Bureau's planning regions replaced them in 2022, but EPA and older tables still use them.
- Towns and townships that aren't Census places are in the town list where most people live in them (`TOWNSHIPS`).
- Data centers come from one question to OpenStreetMap's query service, not a file per state.
- `us-results/border-links.json` lists the systems whose service area reaches into a neighbor state's ZIP areas, so the app can name them once both states are on.
- A layer a source doesn't cover is empty, and summary.py says so.
