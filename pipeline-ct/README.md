# pipeline-ct: Connecticut's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/CT/site/.

| Script | What it does |
|---|---|
| connecticut.py | `fetch` downloads the open records into data/raw/CT-local/<day>/, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| ct_lines.py | splits one outline on EPA's map between six water systems (below). **Run it first after every rebuild of site-data/CT/**, then `pipeline-us/places/by_hand.py --site`, then ct_people.py |
| ct_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json |
| ct_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| ct_fish.py | `fetch` reads USGS's streams and lakes, `zips` writes fish-zips.json. The notes in content/states/CT/state.json hold the same ZIP codes, so change both |
| people-count.json | what `count` found on December 29, 2026 |
| by_hand_rows.csv | the 25 rows for Connecticut in pipeline-us/places/by_hand.csv, each with its reason |
| ky_tools.py, akaz_tools.py | shared helpers, copies of Kentucky's and Alaska and Arizona's |
| test_ct.py | tests on made-up rows; no network |

Sources, all public: EPA's map of the state's 2024 report on its waters, the state's open data list of contaminated or potentially contaminated sites, the Army Corps' National Inventory of Dams, and the Census Bureau's 2020 blocks and town lines.

- **One outline, six systems.** The state gave EPA one merged outline for Aquarion's systems in Eastern Fairfield County, Greenwich, Stamford, Darien, New Canaan and Newtown. With it, every ZIP code there named the wrong system first. ct_lines.py cuts it along 2020 town lines. The people inside each part come close to the number each system says it serves; the figures are at the top of the script. Newtown has two of these systems, so there the line is our best reading. The report says that Ground Truth moved the lines.
- **The state's own map of service areas is not here.** Its page asks people to call first (maps.dph.ct.gov). Nobody has called, so the report links to it.
- **Fish no one should eat.** Read in the state's 2026 guide on December 29, 2026, and told in our own words with a link. We matched the ZIP codes with USGS's map of streams and lakes, only for the part the guide names. For the Hockanum River in Ellington the guide says both no fish and no bass. The report shows the stricter one and says so.
- **Never ask the state's site list for all fields.** It holds names and street addresses. The few fields we take are named in connecticut.py. No site or dam is named in the report.
- Counties are the eight old ones (FIPS 09001 to 09015), as in the Census ZIP file, not the planning regions.
- 06390 (Fishers Island) is New York's.
- Not in it, and the report says so: a public list of boil water notices for the whole state, and a state table of PFAS results for every system.
