# pipeline-co: Colorado's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/CO/site/.

| Script | What it does |
|---|---|
| co.py | `fetch` downloads the open records into data/raw, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| co_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/CO/site after every rebuild** |
| co_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_co.py | tests on made-up rows; no network |

After `app`: pipeline-us/places/by_hand.py puts Colorado's rows of by_hand.csv in, then co_names.py, then `pipeline/lead.py` last.

- **Water outlines are weak.** Of 1,060 systems, 254 have an outline that was given to EPA, 478 have EPA's estimate and 328 have none. 314 are in no ZIP code's list. Never tie one by its office's address: name it by county.
- **Boxes.** 26 systems have advice in a box. Read EPA's violations and lead results again before a release. Eleven radium violations and one for uranium are open since July 1, 2026. Ten more systems, and Walsh with nitrate too, were over in April to June 2026, the newest quarter in the file. EPA's file gives the numbers (VIOL_MEASURE; pipeline/limits.py picks them), and the boxes say them: change both together.
- **Fish.** Only the state's general table was read. 41 lakes and rivers have their own sheets on a dashboard nobody has read. Don't put `read` in `fish_list` before all are read.
- **PFAS.** EPA's tests only. The state's dashboard didn't open.
- **Don't script** cdphe.colorado.gov (it refused), ecmc.colorado.gov (robots.txt closes its files) or Google Drive files.
- **Not in it:** leaking fuel tanks (Division of Oil and Public Safety), oil and gas wells, and the state's newest sample file.
- **Reuse.** The state's open data has a warning about accuracy and no licence. Nobody has asked yet.
