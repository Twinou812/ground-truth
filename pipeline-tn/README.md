# pipeline-tn: Tennessee's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/TN/site/.

| Script | What it does |
|---|---|
| tn.py | `fetch` downloads the open records into data/raw, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| tn_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/TN/site after every rebuild** |
| tn_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| tn_fish.py | reads the shapes of the waters and writes fish-zips.json. The notes in content/states/TN/state.json hold the same ZIP codes, so change both |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_tn.py | tests on made-up rows; no network |

After `app`, pipeline-us/places/by_hand.py puts the one Tennessee row of by_hand.csv in, and tn_names.py runs last.

- **Water outlines.** Of 445 systems, 426 have an outline that was given to EPA, 17 have EPA's estimate and 2 have none. A system is never tied to a ZIP code by its office's address. In 37830 (Oak Ridge) no outline covers more than a small part. Don't force one.
- **The state's PFAS samples (2023 to 2025) are of water before treatment.** Say so every time one is shown. None may lead to a box, or be set against a tap water limit as if it were the tap. The nine boxes rest on EPA's tests of treated water, and our own line: PFOA or PFOS averages 12 or more at one place, with "not found" counted as zero. Read each box again before a release.
- **Boil water notices.** The state's status list has a yes or no for 447 systems. On December 30, 2026 none said yes, 2 said no and 445 were blank. Read it again before a release. Never write that there are none.
- **Drinking Water Watch** (on data.tn.gov) is a set of pages for people. Don't script it.
- **Lead pipes** are the state's count of June 3, 2025: 23,020 lead, 41,167 galvanized and 615,053 unknown, of 2,851,409. The unknown count always goes beside the known one.
- **Cleanup sites are counts only.** The layer gives no kind of pollution and no date, and "Unknown" under site controls for every site. It holds names, and they are never asked for.
- **Fish no one should eat**: the state's list of August 2026. The state's PDF refuses scripts, so don't script it. All 18 do-not-eat rows were checked by eye against the pages on December 30, 2026, from a copy saved by hand.
- **Reuse.** Nothing on tn.gov forbids reuse, and nothing grants it. The state was not asked yet.
- Not in it: large farms by ZIP code, and state tests of home wells. We found no public list of either that we could use.
