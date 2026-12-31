# pipeline-wa: Washington State's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/WA/site/.

| Script | What it does |
|---|---|
| wa.py | `fetch` downloads the open records into data/raw, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| wa_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/WA/site after every rebuild** |
| wa_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| wa_fish.py | matches the state's fish fact sheets to ZIP codes (fish-zips.json) |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_wa.py | tests on made-up rows; no network |

After `app`: pipeline/older.py, the 500-foot rule, pipeline-us/risk_by_people.py, pipeline-us/by_hand.py, then wa_names.py, then `pipeline/lead.py` and `pipeline/limits.py` last.

- **Read again right before every release:** the state's list of water alerts (https://doh.wa.gov/community-and-environment/drinking-water/active-alerts), all 64 rows. It can lag: Sumner lifted its notice on December 21, 2026, and the state still listed it on December 30. Then the PFAS table, the systems over a limit, and the systems with lead over 15.
- **Alerts are matched by name and county, by hand.** 32 rows fit no system in EPA's file and show by county. Never tie a doubtful one.
- **PFAS.** The state's results table is newer than EPA's tests. Only rows that carry an action level count; the table repeats some results without one, and those halve the averages. The state's color map still shows the levels from before January 15, 2026.
- **The fish table.** The state's own dashboard is kept by Esri, whose terms bar copying it by hand or by script. Don't script it. The report uses the state's fact sheets (PDF) and links to the dashboard.
- **fortress.wa.gov** (Sentry) opens only after "I Accept". Don't script it and don't accept it.
- **"Fixed" dates.** In all 157 rows for nitrate, arsenic and uranium, EPA's date is only the last day of the period.
- **Outlines.** EPA's map draws 20 systems outside their county. They are taken off or cut in pipeline-us/places/by_hand.csv.
- **ZIP codes work badly here.** There are 2,373 systems, many very small. A map pin is much better, and the page says so.
- **Not in it:** the state's 14,000 cleanup places, fuel tanks, lead pipes by address, animal feeding places, algae warnings.
