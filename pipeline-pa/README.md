# pipeline-pa: Pennsylvania's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/PA/site/.

| Script | What it does |
|---|---|
| pa.py | `fetch` downloads the open maps into data/raw/PA-local/<day>/, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app |
| pa_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` again after every rebuild of site-data/PA/** |
| pa.py lead | takes out one lead result that can't be real (East Taylor, 3 percent lead in EPA's file). Run it after `app` |
| pa_names.py | writes out the short words in the names of 1,120 systems, in the app's copy only. **Run it with `--write` after every `app`** |
| people-count.json | what `count` found on December 29, 2026 |
| ky_tools.py, akaz_tools.py | shared helpers, unchanged copies of Kentucky's |
| test_pa.py | tests on made-up rows; no network |

Sources, all public: EPA's map of the state's 2026 report on lakes and streams, the Department of Environmental Protection's maps (mines, oil and gas wells, cleanups, streams hurt by mine water), the National Inventory of Dams and the Census Bureau's 2020 blocks.

- **Never ask these servers for all fields.** Some layers hold the names of owners, operators, clients and tenants. Each layer's few fields are named in pa.py.
- The state gave EPA the outlines of 1,742 of its 1,849 systems, so the outlines are good here. By land, though, a system with a lot of farmland comes before the town's own. So the order goes by the people who live inside each outline. That isn't the number of homes connected: some inside an outline still use a well.
- Dams, mines, wells and cleanups are shown with no name, because some carry a family's or a shop's name.
- Old mine hazards are the ones the state rates as a danger to health or safety and doesn't mark as done. The 18,626 it rates only as a harm to nature are left out.
- A cleanup in the list may be finished. The state's map doesn't say which, and neither do we.
- Not in it, and the report says so: the state's own drinking water search page didn't answer in December 2026, and there is no public list of boil water notices.
