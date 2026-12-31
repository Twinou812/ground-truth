# pipeline-ia: Iowa's own records

`iowadnr.gov` and `hhs.iowa.gov` answered our script with a bot check. **Never read either one with a script, the link checker included.** What the app says from them comes from pages a person saved on December 30, 2026 (reports-dec26/IA-research/saved-by-jonathan), and links to them are only for people to click.

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/IA/site/.

| Script | What it does |
|---|---|
| ia.py | `fetch` downloads the open federal records into data/raw, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| ia_state_reports.py | reads the state's compliance report for 2025 from the saved page, compares every health violation with both of EPA's files, and `app <folder>` writes the ones EPA lacks into water-systems.json as `state_reports` |
| ia_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/IA/site after every rebuild.** `open` marks the ZIP areas where part of the people live outside every outline. `first` puts Albia's own system first in 52531 |
| ia_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| ia_fish.py | matches the two waters the fish page names to ZIP codes with Census water shapes (fish-zips.json) |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_ia.py | tests on made-up rows; no network |

After `app`: `pipeline/older.py`, `pipeline/rule500.py`, pipeline-us/risk_by_people.py, pipeline-us/by_hand.py for Iowa's rows of by_hand.csv, `ia_people.py open`, `ia_people.py first`, `ia_names.py`, then `pipeline/lead.py` and `pipeline/limits.py`, and `ia_state_reports.py app` last.

- **EPA's file is missing violations here.** Ten health violations from the state's 2025 report are in neither of EPA's files: eight at Leon, one at Montezuma, one at Autumn Ridge Estates. Anamosa's is in Envirofacts only. EPA's file has no byproduct violation in Iowa that began after 2021. Only 2025 was compared, and the page says so. When the state posts its report for 2026, compare again.
- **Iowa files nitrate by the month**, which `pipeline/limits.py` doesn't take. A new nitrate or nitrite violation needs a box written by hand in state.json. tests/headlines.test.ts fails when one from the newest quarter has none.
- **ZIP codes are weak here.** 35 of 1,083 systems gave EPA an outline, EPA worked out 931, and 117 have none. 44 systems are in no ZIP code. None of them has an advice box.
- **Not covered:** churches, camps, schools and other places with a well of their own. The state's report lists 26 nitrate violations at them for 2025.
- **Tribal land.** One system, on the Meskwaki Settlement, is checked by EPA, not the state.
- **Read again before every release:** the nitrate and nitrite boxes (Dawson, Bristow, Schaller), the lead boxes (Bennett, Greenwood Acres, Victor, Scranton) and the four from the limits file (Grinnell, Kesslers, McBride Pointe Third, Woodlyn Hills).
- **Fish.** Two waters with a limit for everyone (1 serving a week) and one mercury chart for some people, read by eye. The page has no date. None says eat none for everyone, so nothing goes in the green box.
- **Boil orders.** No public list was found, only news releases. The page must never read as "no notices".
- **Manganese.** The state has advice, but no results by system were found. The page must never read as "none found".
- **Phones.** State 515-725-8200. Hygienic Laboratory 800-421-4692. Radon 800-383-5992. Beaches 515-725-3434. Spills 515-725-8694. EPA Region 7 800-223-0425. Nobody has called any of them.
