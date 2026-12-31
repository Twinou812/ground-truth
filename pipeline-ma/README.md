# pipeline-ma: Massachusetts' own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/MA/site/.

| Script | What it does |
|---|---|
| massachusetts.py | `fetch` downloads the open records into data/raw, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| ma_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json and takes out sellers of water and ties by an office address. **Run `write` on site-data/MA/site after every rebuild** |
| ma_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| ma_fish.py | `fetch` reads the shapes of the waters, `zips` writes fish-zips.json. The notes in content/states/MA/state.json hold the same ZIP codes, so change both |
| people-count.json | what `count` found on December 30, 2026 |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_ma.py | tests on made-up rows; no network |

After `app` and ma_names.py, pipeline-us/places/by_hand.py puts the 36 Massachusetts rows of by_hand.csv in.

- **PFAS.** The state's limit is 20 parts per trillion for six PFAS added together (PFAS6), judged on an average over three months. EPA's coming limits are 4 each for PFOA and PFOS alone. Never put a number for one next to the limit for the other. The averages in the report are ours: each quarter counts once, last four quarters.
- **The state's test records** are its public data portal. Finished water only. A place not tested for two years is left out. Read each result again before a release: they change every week.
- **Water outlines are estimates**, and the state says so of its own. Credit for its service areas: MassDEP, Water Utility Resilience Program. Credit for the map layers: MassGIS (Bureau of Geographic Information), Commonwealth of Massachusetts EOTSS.
- **Home wells tested for PFAS** come by town, not by address. Ground Truth matched towns to ZIP codes, and the report says so.
- **Cleanup sites are counts only.** The list holds addresses. No site or dam is named in the report. Never ask a server for all fields.
- **Open water orders** were read by hand on the state's list on December 30, 2026 and typed into state.json. Read the list again on the day of a release.
- **Fish no one should eat**: the state's table, all 292 rows, read on December 30, 2026, in our own words with a link. New Bedford Harbor comes from the state's page on eating fish.
- Not in it: the state's lead pipe counts by system (a spreadsheet nobody has opened), and which cities have combined sewers.
