# pipeline-nd: North Dakota's own records

`deq.nd.gov` had no robots file and no terms against scripts when this was built (December 30, 2026). News sites are only linked, never asked by a script.

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/ND/site/.

| Script | What it does |
|---|---|
| nd.py | `fetch` downloads the open federal records into data/raw, `build` makes the local files (waters that miss the state's goals, dams), `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| nd_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/ND/site after every rebuild.** `open` marks the ZIP areas where part of the people live outside every outline |
| nd_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| nd_fish.py | matches the four waters the fish guide names to ZIP codes with Census water shapes (fish-zips.json) |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_nd.py | tests on made-up rows; no network |

After `app`: `pipeline/rule500.py`, pipeline-us/by_hand.py for North Dakota's rows of by_hand.csv, then nd_names.py, then `pipeline/lead.py` and `pipeline/limits.py` last.

- **ZIP codes are weak here.** 36 of 319 systems gave EPA an outline, EPA worked out 254, and 29 have none. Eight outlines had a piece 10 to 27 miles from the town, and by_hand.csv takes that tie out. About 140 ties come from the ZIP code lists the systems themselves gave EPA for its fifth unregulated contaminant rule. `rank` in zcta-water.json puts a city's own system first where its outline is far too small (Grand Forks).
- **22 systems are in no ZIP code.** None has an advice box.
- **Tribal land.** 14 systems (numbers that start with 08) are checked by EPA, not the state.
- **Read again before every release:** Cando's lead test (the one advice box), Emerado (its "Do Not Use" order of June 9, 2026 ended June 12, by KNOX radio), and the Parshall notices of December 2026.
- **Fish.** One guide, July 2003, mercury only. The whole chart was read by eye. `as_of` is a month, "2003-07", so the page says how old it is and that nothing newer was found. Minnesota's advice for the Red River is newer and stricter.
- **PFAS.** No limit of the state's own was found. EPA's file has 40 systems, none with PFOA or PFOS.
- **Boil orders.** No public list was found. The page must never read as "no notices".
- **Oil and gas wells, spills, fuel tanks and the state's cleanup records are not in the report.** The page says so.
- **Phones.** Drinking water 701-328-5211. Wells, fish and algae 701-328-5210. Radon 701-328-5166. Spills 833-997-7455. EPA Region 8 800-227-8917. Nobody has called any of them.
