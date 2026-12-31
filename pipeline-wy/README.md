# pipeline-wy: Wyoming's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/WY/site/.

| Script | What it does |
|---|---|
| wy.py | `fetch` downloads the open maps into data/raw/WY-local/<day>/, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| wy_towns.py | `rows` and `look`: which system is a town's own, how many of a ZIP area's people live in the town, and what a person should look at on EPA's service map |
| own_town-WY.csv | the towns' own systems, each read by a person against EPA's list and the Census Bureau's towns on December 29, 2026 |
| stray.py | cuts the pieces of an outline that lie far from the rest of a system, and marks the ZIP codes where the records don't show who serves the most homes. Its rows go into pipeline-us/places/by_hand.csv |
| ky_tools.py, akaz_tools.py | shared helpers, unchanged copies of Kentucky's |
| test_wy.py | tests on made-up pages and made-up land; no network |

Sources, all public: EPA's map of the state's 2024 report on lakes and streams, the Department of Environmental Quality (old mine lands, orphan sites, algae warnings) and the National Inventory of Dams.

- **Never ask these servers for all fields.** Some lists hold the names, streets and phones of owners. Each layer's few fields are named in wy.py.
- **EPA runs drinking water in Wyoming**, not the state. EPA's Region 8 is the office behind every system, tribal or not.
- EPA drew most outlines from addresses, and some addresses were put in the wrong place: Bear River's system, at Evanston, had 20 spots around Jackson. stray.py names each one that was cut, and why.
- By land every system here has 1 percent or less of its ZIP area. So the order goes by where people live (wy_towns.py).
- Dams, mines and cleanups are shown with no name, because some carry a family's or a shop's name. Lakes keep theirs.
- LaPrele Dam, near Douglas, was taken down in 2025 and is still on the federal list. It is left out.
- Not in it, and the report says so: oil and gas wells. The Oil and Gas Conservation Commission's map didn't answer in December 2026, and neither did the state's servers for spills, storage tanks and water wells. There is no public list of boil water notices.
