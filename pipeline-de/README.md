# pipeline-de: Delaware's own records

**No script may ask a delaware.gov site for anything:** no fetch, no link check, no page test. The health department's sites (dhss.delaware.gov, drinkingwater.dhss.delaware.gov, dph.delaware.gov) refused our reader, and so did the city of New Castle's and one page of the environment department's. Use only pages a person saved. The app only links to them.

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/DE/site/.

| Script | What it does |
|---|---|
| de.py | `fetch` downloads the open federal records into data/raw, `build` makes the local files (waters that miss the state's goals, dams), `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| de_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/DE/site after every rebuild** |
| de_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| de_fish.py | matches the waters on the state's fish chart to ZIP codes with Census water shapes (fish-zips.json) |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_de.py | tests on made-up rows; no network |

After `app`: `pipeline/rule500.py`, pipeline-us/by_hand.py for Delaware's rows of by_hand.csv, then de_names.py, then `pipeline/lead.py` and `pipeline/limits.py` last.

- **Read again before every release, by a person in a browser:** the state's notices page. On December 30, 2026 it held two notices, both from August 2020, with no end date. If there is a newer one, add a note. The page must never read as "no notices", because the list isn't kept up.
- **Then the systems with an advice box:** Georgetown (PFAS), Lewes Board of Public Works (lead), Fish Hook (nitrate). The state's Drinking Water Watch may hold newer results, and only a person may open it.
- **PFAS.** The state's numbers are 4.0 for PFOA and 4.0 for PFOS, on a yearly average, in law since January 15, 2026. Over it isn't a violation until 2029, so never write "violation" about PFAS. EPA's file covers 34 of 204 systems.
- **Filters added since EPA's tests:** Newark (September 2024, city memo) and Veolia (June 2025, WHYY). Their lines say the tests are older.
- **New Castle.** A number for the city from August 2026 was only seen second-hand. It stays out until a person reads the city's own notice.
- **State limits stricter than EPA's:** PCE, TCE and vinyl chloride 0.001 mg/L, MTBE 0.01, nickel 0.1, fluoride 2.0. EPA's file can't show who is over them.
- **Fish.** Chart file dated August 27, 2025. Pennsylvania, New Jersey and Maryland share waters and have their own advice.
- **ZIP codes are weak here.** The page sends people to a map pin.
- **Phones.** Office of Drinking Water 302-741-8630. Well kits 302-744-1220. Fish 302-739-9939. Spills 800-662-8802 and radon kits 800-464-4357 (both seen in search results for the state's own pages).
