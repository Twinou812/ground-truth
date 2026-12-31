# pipeline-sd: South Dakota's own records

Run from ~/projects/ground-truth with `.venv/bin/python -I`. Nothing here writes in site-data/SD/site or in the app, but for `sd.py app`.

| Script | What it does |
|---|---|
| sd.py | `fetch` downloads the state's open maps into data/raw/SD-local/<day>/, `build` makes the four files in site-data/SD/local/, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| sd_towns.py | `points`, `rows` and `look`: which system is a town's own, how many of a ZIP area's people live in the town, and what a person should look at on EPA's service map |
| own_town-SD.csv | the towns' own systems, each read by a person against EPA's list and the Census Bureau's towns on December 28, 2026 |
| military.py | is Ellsworth's one point in EPA's release data still where we read it |
| address_ties.py | `drop` takes away a ZIP code that a system has only by its address, when its own outline is more than 3 miles away; `rows` makes the words for the ones that stay. After `sd.py app`, run `drop --write` before pipeline-us/by_hand.py |
| study_reach.py | which ZIP codes each study in content/states/SD/studies.json reaches |
| ky_tools.py, akaz_tools.py | shared helpers, unchanged copies of Kentucky's |
| test_sd.py, test_sd_towns.py, test_address_ties.py | tests on made-up servers and made-up land; no network |

Sources, all public: the Department of Agriculture and Natural Resources (well reports, spills, tanks, pits, dams, lakes and streams, algae samples, fish advisories), the South Dakota Geological Survey at the University of South Dakota (oil and gas wells, rock map).

- **Never ask these servers for all fields.** Some lists also hold the names, streets and phones of owners. Each script names the few fields it wants.
- Dams are shown with no name, because some carry a family's name.
- EPA's outline of a rural water district is its whole territory, up to 20,000 square kilometers. So the order of the systems in a ZIP code goes by where people live (sd_towns.py), not by land alone.
- The state has no open map of feedlots, gold mines or old uranium mines, no public list of boil water notices, and no count of home wells with bad tests. The report says so.
- The kinds of spill cases are read against the state's own key (the link is in sd.py). "Combined" and "Unknown" are in it, "Hazardous Waste" isn't: those three closed cases were read one by one. A kind that isn't on the list stops the build, so that a new word is read before it is counted.
- One stretch of the Grand River's South Fork has two numbers at the state, 03 in the table of tests and 02 on the map, with the same words for its place. sd.py takes them as one.
- The lake and stream list is for 2026, and comes out every two years. The algae samples are one summer's.
