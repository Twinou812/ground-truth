# pipeline-ks: Kansas's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/KS/site/.

| Script | What it does |
|---|---|
| ks.py | `fetch` downloads the open records into data/raw, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| ks_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/KS/site after every rebuild** |
| ks_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| ks_fish.py | matches the state's fish advice to ZIP codes (fish-zips.json) |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_ks.py | tests on made-up rows; no network |

After `app`: pipeline/older.py, the 500-foot rule, pipeline-us/risk_by_people.py, pipeline-us/by_hand.py, then ks_names.py, then `pipeline/lead.py` and `pipeline/limits.py` last.

- **Read again before every release:** lead at Jefferson County RWD 11 (KS2008712), Montgomery County RWD 2C B (KS2012516) and Wilson County RWD 4 (KS2020504); PFAS at Fort Riley (KS2006114); uranium at Rush Center (KS2016506); radium at Beverly (KS2010504); and the 13 systems over the nitrate limit.
- **The state's sites.** www.kdhe.ks.gov and ksoutdoors.gov refused our reader, and kansas.gov's terms name bots. Don't script them. The fish, boil and PFAS pages were saved by hand on December 30, 2026 (reports-dec26/KS-research/saved-by-jonathan).
- **Drinking Water Watch** (https://dww.kdhe.ks.gov/DWW/) showed a sign-in page for results. The report links to EPA's ECHO instead.
- **The boil list.** There is none that we found. Each notice is a news release with no system number. It must never read as "there are none".
- **What to drink.** The state has no wording for nitrate or lead that we read. All of it is our advice, and the page says so.
- **Fish.** The advice comes out most Januaries. Look for the 2027 one. The match with ZIP codes is Ground Truth's work. TIGER has no lake named for Antioch Park or Arkalon Park, so those two use the park's water shapes and 500 meters around the park's point.
- **Cleanup places.** The state's map is titled "no download", so its counts are left out until the state says yes.
- **Reuse.** Nothing in writing allows copying. The report restates facts with their source and date.
