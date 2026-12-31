# pipeline-vt: Vermont's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/VT/site/.

| Script | What it does |
|---|---|
| vt.py | `fetch` downloads the open records into data/raw, `build` makes the local files (waters that miss the state's goals, dams), `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| vt_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/VT/site after every rebuild** |
| vt_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| vt_state_reports.py | violations in the state's yearly reports that EPA's file lacks. `check` lists them, `app <public/data folder>` writes them. **Run `app` last, after every rebuild.** A new kind of violation stops it until somebody adds its name |
| vt_fish.py | matches the state's fish advice to ZIP codes (fish-zips.json) |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_vt.py | tests on made-up rows; no network |

After `app`: pipeline-us/by_hand.py puts Vermont's rows of by_hand.csv in, then vt_names.py, then `pipeline/lead.py` and `pipeline/limits.py` last.

- **Read again before every release,** in the state's water search (https://anrapp.vermont.gov/drinkingwater), by system number: Mountainside Resort (VT0005165, PFAS), and lead at Woodside Manor (VT0005404), Pinnacle (VT0005540), Christmas Tree - Sundown (VT0005589, radium too), West Wind (VT0005557), Snowtree (VT0005542), Killington Gateway I (VT0021207) and Mansfield View (VT0005385). Then the other systems with a line of their own in content/states/VT/state.json. New results can come any day.
- **The boil list.** The state's old address only says its search has moved, and the list wasn't found in the new one. The page says so. It must never read as "there are none".
- **PFAS.** Vermont's limits changed on January 1, 2026 (4 for PFOA, 4 for PFOS). Never print the old limit of 20 as today's. EPA's file covers 34 of 404 systems.
- **"What to do" advice** for arsenic, uranium, radium and gross alpha was written for home wells. Say so. For uranium, radium and gross alpha the state says to treat the water. It doesn't say to stop drinking it.
- **ZIP codes are weak here.** 73 of 265 ZIP code areas have no water system, and about 4 in 10 homes have their own well or spring. The page sends people to a map pin and puts the well test in the first three steps nearly everywhere.
- **Fish.** The state has no map file to download. The match with ZIP codes is Ground Truth's work. The state's page doesn't say if the Hoosic advice takes in the North Branch in Stamford.
- **Reuse.** The state's pages neither allow nor forbid copying, except for photos. The report restates facts with their source and date, and uses no photos.
- Don't show the state search's contact page: it has people's names.
