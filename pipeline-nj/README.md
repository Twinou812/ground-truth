# pipeline-nj: New Jersey's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/NJ/site/.

| Script | What it does |
|---|---|
| nj_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` first after every rebuild of site-data/NJ/** |
| newjersey.py | `fetch` downloads the open records into data/raw/NJ-local/<day>/, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| nj_names.py | writes out the short and cut-off names of the systems, in the app's copy only. **Run it with `--write` after every `app`** |
| nj_fish.py | reads USGS's streams and lakes and writes fish-zips.json. The notes in content/states/NJ/state.json hold the same ZIP codes, so change both. A test compares them |
| people-count.json | what `count` found on December 29, 2026 |
| ky_tools.py, akaz_tools.py | shared helpers, copies of Kentucky's and Alaska and Arizona's |
| test_nj.py | tests on made-up rows; no network |

After `app`, run `pipeline-us/risk_by_people.py <data> NJ --write --keep-high`. Without `--keep-high` it stops, because counting by people would lower a high grade in some ZIP areas.

Sources, all public: the state's map data (NJDEP), EPA's map of the state's 2022 report on its waters, the Army Corps' National Inventory of Dams, USGS's streams, and the Census Bureau's 2020 blocks.

- **The state's credit sentence must stay on the page, word for word** (CREDIT in newjersey.py). The state allows reuse of its map data if that sentence is printed and the metadata stays with the data. Every line links to the state's page for its layer. Nobody has asked the state yet if that link is enough for our cut-down copies.
- **Wells are by town.** Ground Truth matched towns to ZIP areas by land, and the report says so. The limit for arsenic there is New Jersey's 5, not the federal 10.
- **Violations of New Jersey's own PFAS limits aren't in EPA's file.** They were read by hand on https://waterviewer.nj.gov/ on December 29, 2026, with the newest tests. They move, so read them again before a release. A link to one system there doesn't open, so the report links to the search page.
- **Fish.** The guide has about 930 rows. Only the waters where everyone is told to eat none are matched to ZIP areas. Newark Bay's line was drawn by hand, because USGS has no shape for it.
- No site, dam or stream area is named in the report.
- Not in it, and the report says so: a public list of boil water notices for the whole state.
