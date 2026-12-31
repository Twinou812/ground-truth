# pipeline-nc: North Carolina's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/NC/site/.

| Script | What it does |
|---|---|
| nc.py | `fetch` downloads the open maps and lists into data/raw/NC-local/<day>/, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| nc_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` again after every rebuild of site-data/NC/** |
| nc_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| people-count.json | what `count` found on December 29, 2026 |
| ky_tools.py, akaz_tools.py | shared helpers, copies of Kentucky's and Alaska and Arizona's |
| test_nc.py | tests on made-up rows; no network |

Sources, all public: EPA's map of the state's 2022 report on its waters, the Department of Environmental Quality's list of permitted animal farms (April 23, 2026) and its maps (tank leaks, old waste sites, old landfills, dry cleaner cleanups, sewage spills, coal ash fills, dams), and the Census Bureau's 2020 blocks.

- **Never ask these servers for all fields.** Some layers hold the names of owners, farms, shops and people. Each layer's few fields are named in nc.py. The farm workbook has names and addresses in other columns, and those are never read.
- Farms, tanks, sites, spills, fills and dams are shown with no name.
- 1,177 of the 1,982 water systems have an outline that a water agency gave; 632 more have one that EPA worked out, and 173 have none. The order goes by the people who live inside each outline, which isn't the number of homes connected. Where two systems are close, or the first has a worked-out outline, the report says the records don't show who serves the most homes.
- 91 systems are in no ZIP code area. They are not tied to one by their office address.
- A farm on the list has a permit. Most chicken and turkey farms keep dry waste and aren't on the list.
- Coal ash fills from before 1994 didn't have to be reported, so some are missing.
- Not in it, and the report says so: the state's own drinking water search page refused the request on December 29, 2026, and we found no public list of boil water notices for the whole state.
