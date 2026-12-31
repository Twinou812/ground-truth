# pipeline-mo: Missouri's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/MO/site/.

| Script | What it does |
|---|---|
| mo.py | `fetch` downloads the open records into data/raw, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app. It holds the state's required statement, `DISCLAIMER` |
| mo_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/MO/site after every rebuild** |
| mo_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| mo_fish.py | matches the state's fish advice to ZIP codes (fish-zips.json) |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_mo.py | tests on made-up rows; no network |

After `app`: pipeline-us/places/by_hand.py puts Missouri's rows of by_hand.csv in, then mo_names.py, then `pipeline/lead.py` and `pipeline/limits.py` last.

- **The state's statement.** https://mo.gov/data-policy asks anyone who uses the state's data to show it word for word. Don't shorten it or translate it. A test compares it.
- **Water outlines are weak.** Of 1,434 systems, 309 have an outline that was given to EPA, 946 have EPA's estimate and 179 have none. 145 are in no ZIP code's list. Never tie one by its office's address: name it by county.
- **Boxes.** Read the state's boil order list, EPA's lead results and radium violations, and the PFAS samples again before a release.
- **The boil order list leaves out precautionary notices.** Never write that there are none.
- **PFAS.** Many of the state's samples are of well water before treatment. Only treated water supports a box.
- **Fish.** The list was last changed in March 2024. Susie Creek isn't on the federal map, so Logan Creek is run to the county line.
- **Held out:** counts of the state's cleanup sites and fuel tanks (`E_START` in mo.py). The state's map asks people to accept terms first, and Jonathan hasn't decided.
- **Don't script** the state's drinking water viewer (modwv.gecsws.com).
