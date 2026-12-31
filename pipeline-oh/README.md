# pipeline-oh: Ohio's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/OH/site/.

| Script | What it does |
|---|---|
| stray.py | writes Ohio's rows for pipeline-us/places/by_hand.csv: pieces of EPA's outlines that lie far from the rest of a system, each read by a person. **Run `pipeline-us/places/by_hand.py --site` after every rebuild of site-data/OH/**, then oh_people.py |
| oh_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json |
| ohio.py | `fetch` downloads the open records into data/raw/OH-local/<day>/, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| oh_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| oh_fish.py | `fetch` gets the USGS map lines of the waters where the state's fish booklet says not to eat some fish, or not to wade, `zips` finds the ZIP areas they touch |
| fish-zips.json | what `zips` found on December 30, 2026 |
| people-count.json | what `count` found on December 30, 2026 |
| ky_tools.py, akaz_tools.py | shared helpers, copies of Kentucky's and Alaska and Arizona's |
| test_oh.py | tests on made-up rows; no network |

Sources, all public: EPA's map of the state's 2024 report on its waters, Ohio EPA's map of Urban Setting Designation areas, the Army Corps' National Inventory of Dams, the Census Bureau's 2020 blocks, and USGS's map of rivers and lakes.

- **Ohio EPA asks for credit, word for word.** It is at the top of ohio.py. A note in the report credits the division. Its layers for PFAS, spills and fish have nothing in writing about reuse, so they are not here. Facts from the state's pages are told in our own words with a link.
- **Most outlines are EPA's guess.** 203 of 1,122 systems gave EPA an outline. EPA worked out 854 by computer, and 65 have none. The order is by people living inside each outline. It doesn't say who serves a ZIP area.
- **Stray piece.** Swanton had a spot 15 miles west of the rest of its system, so it was cut.
- **PFAS boxes.** A system gets a box when one place in EPA's tests (2023 to 2025) averages 12 ppt or more of PFOA or PFOS, counting "not found" as zero. That line is ours, first used in North Carolina. Six systems have one. Girard's and Youngstown's own reports show lower numbers for 2024, and their records say so. Look for newer tests before a release.
- **The state's advisory map would not open** on December 30, 2026, so no open boil notice could be looked for that way. The state's Drinking Water Viewer has a bot check, so no system was looked up there.
- **EPA's two files agree** on all 388 Ohio health violations.
- **Fish.** The 2026 booklet was read whole. Its short list and long table differ twice: the county of the Little Scioto stretch, and the Great Miami River in Dayton. The stricter one is used, and the report says so.
- No dam, stream or property on the map is named in the report.
