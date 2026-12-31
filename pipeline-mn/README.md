# pipeline-mn: Minnesota's own records

**No script may ask these sites for anything:** no fetch, no link check, no page test. `health.state.mn.us`, `health.mn.gov` and their subdomains (mnccr, mndata) refused our reader. `pca.state.mn.us`, `rosemountmn.gov`, `ci.faribault.mn.us` and `faribaultmn.gov` ran a browser check. `woodburymn.gov` refused our reader. LakeFinder (`dnr.state.mn.us/lakefind`) is closed to scripts by its robots file. Use only pages a person opened. The app only links to them.

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/MN/site/.

| Script | What it does |
|---|---|
| mn.py | `fetch` downloads the open federal records into data/raw, `build` makes the local files (waters that miss the state's goals, dams), `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| mn_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/MN/site after every rebuild** |
| mn_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| mn_fish.py | matches the waters on the state's fish lists to ZIP codes with Census water shapes (fish-zips.json) |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_mn.py | tests on made-up rows; no network |

After `app`: `pipeline/rule500.py`, pipeline-us/by_hand.py for Minnesota's rows of by_hand.csv, then mn_names.py, then `pipeline/lead.py` and `pipeline/limits.py` last.

- **Read again before every release, by a person in a browser:** the systems with an advice box. Hastings and Waite Park (PFAS, each city's yearly report), and Faribault, Benson, Waverly, Springfield, Richmond, Hector and City Limits (lead).
- **Inver Grove Heights** is shown by the city's notice of August 10, 2026, which has both averages under the limits. EPA's file still has it over. When EPA's file catches up, take `newer_under` out.
- **Rosemount.** EPA's file has it over for gross alpha. The city's page could not be read, so the page says that.
- **PFAS.** Minnesota has guide numbers (HBVs) and no limit that systems must meet. Never write "violation" about one sample. EPA's file covers 197 of 999 systems. Our line for a box is an average of 12 or more at one place.
- **Fish.** River list updated March 2026, lake table of April 2025. Advice for each lake sits only in LakeFinder. Never set `read` in `fish_list`: that would let the page say a lake has no warning.
- **Tribal land.** 30 systems are checked by EPA, not the state. Six have an open violation.
- **Boil notices.** No public list was found. The page must never read as "no notices".
- **ZIP codes are weak here.** The page sends people to a map pin.
- **Phones.** Drinking water 651-201-4700. Wells 800-383-9808. Fish 800-657-3908. Radon 651-201-4601. Spills 800-422-0798. Nobody has called any of them.
