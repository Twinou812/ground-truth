# pipeline-ri: Rhode Island's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/RI/site/.

| Script | What it does |
|---|---|
| ri.py | `fetch` downloads the open records into data/raw, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| ri_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/RI/site after every rebuild** |
| ri_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| ri_fish.py | reads the shapes of the waters and writes fish-zips.json. The notes in content/states/RI/state.json hold the same ZIP codes, so change both |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_ri.py | tests on made-up rows; no network |

After `app`, pipeline-us/places/by_hand.py puts the 17 Rhode Island rows of by_hand.csv in, and ri_names.py runs last.

- **Water outlines.** Of 88 systems, 30 have an outline that was given to EPA, 47 have EPA's estimate and 11 have none. A system is never tied to a ZIP code by its office's address.
- **Lead.** `pipeline/lead.py` picks each system's newest EPA lead result, also from a period that isn't over, so run it after `app`. Read all six lead boxes again before a release.
- **Newport** has two lead results in EPA's file that differ, 27.7 and a newer 4.4. Never show one without the other. Nobody has explained it yet.
- **University of Rhode Island.** EPA's PFAS results are older than the filter that started in October 2024. Read the university's page again before a release.
- **Two PFAS limits.** The state's is 20 for six added together, with a do-not-drink notice above 70. The federal one is 4 for each of two, and it doesn't apply yet. Always say which.
- **The state's PFAS table** has tests received by October 17, 2023. Newer results by system are in a vendor's viewer whose terms nobody read. Don't script it.
- **Water notices.** The state's list covers schools, businesses and campgrounds that aren't in our list. Read it again before a release. Never tie one to a ZIP code by an address.
- **Don't script** risegis.ri.gov, ridwv.gecsws.com or ridoh.120water-ptd.com. Never use the state's sheet of addresses that refused a lead pipe inspection.
- **Cleanup sites.** The state's list has addresses and no map points. Don't guess them.
- **Fish no one should eat**: the state's page of August 6, 2026, three rows. ZIP codes are our match.
- **Reuse.** The state's web policy says information on the site may be distributed or copied, and asks for credit.
