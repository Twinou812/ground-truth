# pipeline-sc: South Carolina's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/SC/site/.

| Script | What it does |
|---|---|
| sc.py | `fetch` downloads the open records into data/raw, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| sc_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/SC/site after every rebuild** |
| sc_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| sc_fish.py | `fetch` reads the shapes of the waters, `zips` writes fish-zips.json. The notes in content/states/SC/state.json hold the same ZIP codes, so change both |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_sc.py | tests on made-up rows; no network |

After `app` and sc_names.py, pipeline-us/places/by_hand.py puts the 68 South Carolina rows of by_hand.csv in.

- **Water outlines.** Of 559 systems, 46 have an outline that was given to EPA, 439 have EPA's estimate and 74 have none. So the first system on a list is often not settled, and the report says so. The 68 rows by hand come from the state's own map of active public wells. A system is never tied to a ZIP code by its office's address.
- **PFAS.** The state has no limit of its own. A system gets advice in the box at the top when PFOA or PFOS averages 12 parts per trillion or more at one place, with "not found" counted as zero. That line is ours, the same one used for Ohio and North Carolina. The state's tests are from 2020 to 2023, EPA's from 2023 to 2025. Read each box again before a release.
- **The state's map of private wells tested for PFAS is never used**, and neither is its map layer of Superfund sites, which holds people's names.
- **Animal farms are counts only.** The list holds names and addresses, and they are never asked for.
- **Fish no one should eat**: the state's table, read whole on December 30, 2026, in our own words with a link. The table shows no date. The file itself was made in April 2020.
- **Reuse.** The state's map page says its data is for public use and gives no warranty. We found nothing about reuse of its fish and PFAS tables, so the report uses its own words, with credit, date and a link.
- Not in it: boil water notices and lead service lines for the whole state. We found no public list of either.
