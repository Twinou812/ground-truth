# pipeline-wi: Wisconsin's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/WI/site/.

| Script | What it does |
|---|---|
| wi.py | `fetch` downloads the open records into data/raw, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| wi_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/WI/site after every rebuild** |
| wi_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| wi_fish.py | reads the shapes of the waters and writes fish-zips.json. The notes in content/states/WI/state.json hold the same ZIP codes, so change both |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_wi.py | tests on made-up rows; no network |

After `app`, pipeline-us/places/by_hand.py puts the 43 Wisconsin rows of by_hand.csv in, and wi_names.py runs last.

- **The state's map server fails about half the questions it is asked** and answers the same one a second later. wi.py asks again, twelve times at most.
- **Water outlines.** Of 1,050 systems, 42 have an outline that was given to EPA, 871 have EPA's estimate and 137 have none. So the first system on a list is often not settled, and the report says so. A system is never tied to a ZIP code by its office's address.
- **PFAS.** The state's limits (4 parts per trillion for PFOA and for PFOS) took effect on July 1, 2026. The box at the top uses our own line, the same one as in Ohio and South Carolina: PFOA or PFOS averages 12 or more at one place, with "not found" counted as zero. Read each box again before a release: the state's drinking water portal has newer tests.
- **The state's PFAS map gives a group, never a number.** 38 systems are "above the health advisory level in one or more samples". Quote it as it is.
- **The state's Drinking Water System Portal is searched with a form. Don't script it.** A few boxed systems were looked up by hand.
- **Cleanup cases are counts only.** The layers hold names and addresses, and they are never asked for. Many places were reached by pollution from a neighbor.
- **Fish no one should eat**: the state's booklet, last revised in November 2026, read whole on December 30, 2026, in our own words with a link.
- **Reuse.** The Department of Natural Resources' legal page neither forbids reuse nor grants it. It says the department doesn't review summaries made with AI, so the report says the wording and counts are ours.
- Not in it: boil water notices for the whole state, and large farms by ZIP code. We found no public list of either that we could use.
