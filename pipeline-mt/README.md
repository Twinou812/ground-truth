# pipeline-mt: Montana's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/MT/site/.

| Script | What it does |
|---|---|
| stray.py | writes Montana's rows for pipeline-us/places/by_hand.csv: pieces of EPA's outlines that lie far from the rest of a system, each read by a person. **Run `pipeline-us/places/by_hand.py --site` after every rebuild of site-data/MT/**, then mt_people.py |
| mt_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json |
| montana.py | `fetch` downloads the open records into data/raw/MT-local/<day>/, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| mt_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| mt_fish.py | `fetch` gets the USGS map lines of the waters in the state's fish guide where nobody should eat some fish, `zips` finds the ZIP areas they touch. Three waters are tied by hand |
| fish-zips.json | what `zips` found on December 29, 2026 |
| people-count.json | what `count` found on December 29, 2026 |
| ky_tools.py, akaz_tools.py | shared helpers, copies of Kentucky's and Alaska and Arizona's |
| test_mt.py | tests on made-up rows; no network |

Sources, all public: EPA's map of the state's 2024 report on its waters, the Army Corps' National Inventory of Dams, the Census Bureau's 2020 blocks, and USGS's map of rivers and lakes.

- **The state environment department's map layers are not here.** They carry no license, and some use number codes that nobody has explained. Facts from the state's pages are told in our own words with a link and a date.
- **Most outlines are EPA's guess.** 151 of 851 systems gave EPA an outline. EPA worked out 487 by computer, and 213 have none. In 74 ZIP areas the first system isn't clear, and the report says so. The order is by people living inside each outline. It doesn't say who serves a ZIP area.
- **Stray pieces.** Belt (59463), Lodge Grass (59025) and Glasgow (59225) had spots 20 miles or more from the rest of their systems, so they were cut.
- **Water advice was read in the state's water report tool on December 29, 2026**, one system at a time. The tests move, so read them again before a release. EPA's file alone can't say if a problem is over: it marks most as archived. Tribal systems aren't in the state's tool.
- **Two boil notices come from EPA's emergency orders** at Fort Belknap Agency and Hays. We found no paper that ends them. Ask again before a release.
- **EPA's two files differ** on three violations (South Chester, Valley View and Hartland Colony, July to September 2026). They show as open, and the report says so.
- **Fish.** The guide of April 21, 2026 is a picture of a table. It was read by eye twice, and both readings agree. The green box holds only what nobody should eat. The advice for women and children, and the general size rules, are in the fish section only.
- No dam, stream or cleaned-up yard is named in the report. The asbestos hotline looks up a Libby property.
- Not in it, and the report says so: a public list of boil water notices for the whole state, and the state's maps of cleanup places, spills and tanks.
