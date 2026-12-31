# pipeline-il: Illinois' own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/IL/site/.

| Script | What it does |
|---|---|
| stray.py | finds pieces of EPA's outlines that lie far from the rest of a system, for the rows in pipeline-us/places/by_hand.csv, each read by a person. **Run `pipeline-us/places/by_hand.py --site` after every rebuild of site-data/IL/**, then il_people.py |
| il_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json |
| illinois.py | `fetch` downloads the open records into data/raw/IL-local/<day>/, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| il_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| il_fish.py | `fetch` gets the USGS map lines of the waters where the state says nobody should eat some fish, `zips` finds the ZIP areas they touch |
| fish-zips.json, people-count.json | what `zips` and `count` found on December 30, 2026 |
| ky_tools.py, akaz_tools.py | shared helpers, copies of Kentucky's and Alaska and Arizona's |
| test_il.py | tests on made-up rows; no network |

Sources, all public: EPA's map of the state's 2024 report on its waters, Illinois EPA's maps of groundwater ordinances and coal ash ponds, its lead service line counts, the Army Corps' National Inventory of Dams, the Census Bureau's 2020 blocks, and USGS's map of rivers and lakes.

- **Reuse.** Illinois EPA offers its records "as is" and doesn't bar reuse. Its map layers say nothing about it, and the health department gives no terms. Everything is credited and dated, and facts are told in our own words with a link. Ask before a release.
- **Most outlines are EPA's guess.** 190 of 1,788 systems gave EPA an outline. EPA worked out 1,435 by computer, and 163 have none. The order is by people living inside each outline. It doesn't say who serves a ZIP area.
- **Lead boxes.** A system gets a box when its newest full round on the state's Drinking Water Watch is over 15 ppb. Read again before a release: twelve boxes, most from June or December 2026.
- **PFAS boxes.** One place in EPA's tests averages 12 ppt or more of PFOA or PFOS (that line is ours), or its one result on the state's list is 12 or more. The state's Drinking Water Watch showed no PFAS for the systems we looked up.
- **Radium, arsenic and chlorine byproducts** use the state's 2026 tests. Our averages are plain means of the tests shown there, not the state's official running average.
- **EPA's two files** differ on 2 of 592 violations, both at IL0050100.
- **Gap.** Washington County Water Company shows in only 2 ZIP codes.
- **The state's cleanup and leaking tank maps failed** on December 30, 2026, and there is no statewide list of boil orders.
