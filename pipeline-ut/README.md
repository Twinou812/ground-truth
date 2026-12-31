# pipeline-ut: Utah's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/UT/site/.

| Script | What it does |
|---|---|
| ut.py | `fetch` downloads the open records into data/raw, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| ut_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/UT/site after every rebuild** |
| ut_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| ut_fish.py | matches four waters on the state's fish page to ZIP codes (fish-zips.json) |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_ut.py | tests on made-up rows; no network |

After `app`: pipeline/older.py, the 500-foot rule, pipeline-us/risk_by_people.py, pipeline-us/by_hand.py, then ut_names.py, then `pipeline/lead.py` and `pipeline/limits.py` last.

- **Never script utah.gov.** Its terms allow copies only of whole, unchanged documents, and eight of its pages refused a script. Read them by eye. That is why the fish table isn't listed row by row.
- **Read again before a release:** Lynndyl's lead, the Hildale and Colorado City PFAS news, Webb Well and Irontown, Oak Haven's arsenic, and the state's fish page.
- **The state's yearly compliance report** would not open, so EPA's file has not been compared with it for violations EPA lacks.
- **"Fixed" dates.** EPA's date for a limit is only the last day of the period.
- **Hildale - Colorado City** (UTAH27006) also serves Arizona. Arizona's page shows its highest PFOS test, but no advice box.
- **Tribal systems.** Thirteen start with NN (the Navajo Nation checks them) and three with 08 (EPA does). Utah checks none of them.
- **ZIP codes** in places like Cedar City and Logan hold many small systems. A map pin is better, and the page says so.
- **Not in it:** the state's own PFAS tests, cleanup places, fuel tanks, lead pipes by address, old mines, oil and gas wells, algae warnings.
