# pipeline-fl: Florida's own steps

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/FL/site/.

| Script | What it does |
|---|---|
| fl.py | `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| fl_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/FL/site after every rebuild** |
| fl_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| fl_fish.py | matches the state's fish advice to ZIP codes (fish-zips.json) |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_fl.py | tests on made-up rows; no network |

After `app`, in this order: older.py, rule500.py (fetch the state's file first), pipeline-us/risk_by_people.py, pipeline-us/by_hand.py, fl_names.py, then `pipeline/lead.py` and `pipeline/limits.py` last.

- **Try again before every release:** the health department's boil notice page. Its rows were blank on December 30, 2026. If they show, match them by name and county, because it has no system numbers.
- **PFAS boxes** follow EPA's tests of 2023 to 2025. The line of 12 is ours. Florida's systems must finish their first tests by April 26, 2027, so newer numbers will come.
- **Systems buy water from each other.** The seller is in EPA's record of water sources. A box says so where both have PFAS.
- **EPA's "fixed" date is only the end of the period.** The state has no page with newer results.
- **What to drink:** the state has words only for nitrate, written in 2015 for home wells. The rest is ours and says so.
- **Reuse.** Neither agency forbids copying or grants it. The health department warns about its pictures, so none are used.
