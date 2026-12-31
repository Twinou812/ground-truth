# pipeline-me: Maine's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/ME/site/.

| Script | What it does |
|---|---|
| me.py | `fetch` downloads the open records into data/raw, `build` makes the local files (the state's cleanup places), `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| me_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/ME/site after every rebuild** |
| me_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| me_fish.py | matches the state's fish advice to ZIP codes (fish-zips.json) |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_me.py | tests on made-up rows; no network |

After `app`: pipeline-us/by_hand.py puts Maine's rows of by_hand.csv in, then me_names.py, then `pipeline/lead.py` and `pipeline/limits.py` last.

- **Read again before every release:** the state's list of boil and do-not-drink orders. It can change any day. The boxes and lines in content/states/ME/state.json follow it, by federal system number.
- **Don't script www.maine.gov.** It turned a script away. Open its pages in a browser. gis.maine.gov is open.
- **Water outlines are weak.** Of 386 systems, 6 have an outline that was given to EPA, 260 have EPA's estimate and 120 have none. 20 outlines were in the wrong town. 160 of 426 ZIP codes have no system at all.
- **PFAS** are the state's own tests, from a PDF whose long rows wrap. Two wrapped rows were added by hand (Hallowell and Mountain View). The state's limit of 20 ends April 26, 2027: change the wording then.
- **"What to drink" advice** for arsenic and uranium was written for home wells. Say so.
- **Reuse.** maine.gov says "All rights reserved". The report restates facts with their source and date. The cleanup file says "No restrictions".
