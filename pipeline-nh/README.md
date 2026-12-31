# pipeline-nh: New Hampshire's own records

**No script may ask nh.gov or nh.us for anything:** no fetch, no link check, no page test. Those sites (des.nh.gov, pfas.des.nh.gov, wildlife.nh.gov, gc.nh.gov, www4.des.state.nh.us and the rest) answered our reader with "Access Denied". Use only pages a person saved. The app only links to them.

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/NH/site/.

| Script | What it does |
|---|---|
| nh.py | `fetch` downloads the open federal records into data/raw, `build` makes the local files (waters that miss the state's goals, dams), `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| nh_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/NH/site after every rebuild** |
| nh_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| nh_fish.py | matches the state's 2021 fish advice to ZIP codes with Census water shapes (fish-zips.json) |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_nh.py | tests on made-up rows; no network |

After `app`: `pipeline/rule500.py`, pipeline-us/by_hand.py for New Hampshire's rows of by_hand.csv, then nh_names.py, then `pipeline/lead.py` and `pipeline/limits.py` last.

- **Read again before every release, by a person in a browser:** https://www4.des.state.nh.us/Advisories/Drinking_Water/ . On December 30, 2026 it had four notices in force: T and T Mobile Home Park (Columbia), Miss Pattys Childcare (Dover), CET Tech (Windham) and 153 Lafayette Road (Hampton Falls). If one is gone, take out its note in content/states/NH/state.json and change `boil_notices_note` in words.json, in both languages. The page must never read as "no active orders".
- **Then the systems with an advice box.** The state's OneStop site holds newer results, and only a person can open it. Most useful first: Enfield, Eidelweiss, Freedom Village, Cornerstone Place (uranium), The Reserve at Snows Brook (arsenic), Alton, Lands End and Greenville (lead).
- **Uranium.** EPA's file stops at December 2025 for uranium here, so pipeline/limits.py finds none. The four boxes are written by hand. When newer quarters come in, read them again.
- **Lead.** 227 of 272 results in EPA's file are over 15, because it mostly holds the high ones. Never count or rank lead for the state.
- **Arsenic.** The state's limit is 5, the federal one 10, and EPA's file follows the federal one.
- **PFAS.** The state's own four limit numbers were never read on a state page. Don't print them until somebody has. EPA's file covers 49 of 706 systems.
- **Fish.** The sheet is from 2021. The page's "PFAS in Fish" part was closed in the saved copy, so `fish_list` has no `read` day. Goldman Dam isn't on the Census map: the Souhegan match runs from Riverway East to the middle of Milford.
- **ZIP codes are weak here.** Four people in ten live inside an outline. The page sends people to a map pin.
- **Phone.** 603-271-3503, Monday to Friday, 8 a.m. to 4 p.m. Eastern. No other state number was confirmed.
