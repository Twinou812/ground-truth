# pipeline-id: Idaho's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/ID/site/.

| Script | What it does |
|---|---|
| stray.py | writes Idaho's rows for pipeline-us/places/by_hand.csv: pieces of EPA's outlines that lie far from the rest of a system, each read by a person. **Run `pipeline-us/places/by_hand.py --site` after every rebuild of site-data/ID/**, then id_people.py |
| id_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json |
| idaho.py | `fetch` downloads the open records into data/raw/ID-local/<day>/, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| id_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| people-count.json | what `count` found on December 29, 2026 |
| ky_tools.py, akaz_tools.py | shared helpers, copies of Kentucky's and Alaska and Arizona's |
| test_id.py | tests on made-up rows; no network |

Sources, all public: EPA's map of the state's 2024 report on its waters, the Army Corps' National Inventory of Dams, and the Census Bureau's 2020 blocks.

- **The state's own data files are not here.** That covers private well samples, well counts by ZIP code, and its map layers. Nobody has said yet that they may be used. Facts from the state's pages are told in our own words with a link and a date.
- **Most outlines are EPA's guess.** Only 13 of 771 systems gave EPA an outline. EPA worked out 580 by computer, and 178 have none. 169 systems are tied to no ZIP code, and the report lists them by county. In 88 ZIP areas the first system isn't clear, and the report says so.
- **Stray pieces.** Priest River (83821), Mountain View (83611), Roberts (83425) and five spots of Twin Falls lie 10 miles or more from the rest of their systems, so they were cut.
- **Water advice was read on the state's Drinking Water Watch on December 29, 2026**, one system at a time. The tests move, so read them again before a release. EPA's file alone can't say if a problem is over: it marks most as archived.
- **Copper at Indian Village is 63 parts per million in EPA's file.** That is probably a mistake there. We left the number alone, and the report says so.
- **Fish.** The state has no water where everyone is told to eat no fish (read December 29, 2026). Its limits are in pictures from 2020 and 2021, read by eye. We matched the waters to counties, not ZIP codes.
- No dam or stream is named in the report.
- Not in it, and the report says so: a public list of boil water notices for the whole state, old mines on a map, and the state's cleanup map.
