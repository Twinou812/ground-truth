# pipeline-ga: Georgia's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/GA/site/.

| Script | What it does |
|---|---|
| ga.py | `fetch` downloads the open records into data/raw, `build` makes the local files (the state's cleanup sites and dams), `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| ga_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/GA/site after every rebuild** |
| ga_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| ga_fish.py | matches the state's fish advice to ZIP codes (fish-zips.json) |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_ga.py | tests on made-up rows; no network |

After `app`: pipeline-us/by_hand.py puts Georgia's rows of by_hand.csv in, then ga_names.py, then `pipeline/lead.py` and `pipeline/limits.py` last.

- **Water outlines are weak.** Of 1,743 systems, 107 have an outline that was given to EPA, 1,268 have EPA's estimate and 368 have none we can use. 268 are in no ZIP code's list. Never tie one by its office's address: name it by county.
- **"Returned to compliance" means little here.** For radium, uranium, gross alpha and arsenic, each violation covers one quarter, and EPA's return date is that quarter's last day. Read the newest tests on the state's site instead.
- **Read again before a release:** the systems named in content/states/GA/state.json, on Georgia's Drinking Water Watch (https://gadrinkingwater.net/DWWPUB/), one page at a time and slowly. Its "4002" is gross alpha with uranium counted in.
- **Lead:** Gordon and Federated Trust have a lower number on the state's site than in EPA's file. The report shows both.
- **No list of boil notices was found.** Never write that there are none.
- **PFAS** are EPA's own tests (UCMR 5) only. The state's map (https://arcg.is/00va4v1) wasn't read.
- **Fish.** The state's booklet of 2023, every page read by eye.
- **Cleanup sites:** 440, from the state's own table with its coordinates (revised July 2026). The state gives no guarantee, and names aren't shown.
- **Don't script** the state's pipe map (ga-epd.120water-ptd.com).
