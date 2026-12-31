# Ground Truth pipeline: Kentucky's own layers
`pipeline-us/` builds what every state shares. `ky.py` adds what only Kentucky's records have, in the shapes any state can use (`content/states/README.md`). It needs geopandas, which is in the server's .venv. Nothing is installed, and nothing is read from another state's folder: `akaz_tools.py` is JOB91f's copy of `pipeline-akaz/tools.py`, with `outlines()` mended (a ZIP code area whose outline touches itself keeps all its land, and its holes), and `ky_tools.py` is Kentucky's own copy of `pipeline-coast/more.py` of December 26, 2026, with the shapes mended.
```
.venv/bin/python -I pipeline-ky/ky.py fetch       # downloads into data/raw/KY-local/<date>/
.venv/bin/python -I pipeline-ky/ky.py build       # site-data/KY/local/
.venv/bin/python -I pipeline-ky/ky.py check       # counted again by other code
.venv/bin/python -I pipeline-ky/ky.py app release/public/data   # the shared files, these and neighbors.json into the app
.venv/bin/python -I pipeline-ky/test_ky.py release/public/data/OK <an empty folder>   # the whole run on made-up data, about 30 seconds
.venv/bin/python -I pipeline-ky/military.py       # where each military base's one point stands. Only reads
.venv/bin/python -I pipeline-ky/look.py <the old pipeline-ky> <the old site-data/KY/local>   # what a new build changed, and why. Only reads
.venv/bin/python -I pipeline-ky/study_reach.py <studies.json> <zcta.json> <towns.json>   # which ZIP codes see each study. Only reads
```
| File | What |
|---|---|
| oil-gas.json, oil-gas-points.json | Oil and gas wells on record with no plugging date and no plugging paper. That isn't "not plugged" |
| local-facts.json | How much of a ZIP code area has old coal mines mapped; open coal permits (surface, underground); orphan wells; the state's cleanup sites (active, managed); streams in trouble, and for germs; groundwater that is easy to pollute; home wells on record |
| local-sites.json | Dams the state rates Poor or Unsatisfactory where a break could kill someone. No names |

- **Shapes.** Map servers send rings that touch or cross themselves. `from_rings` cuts such a ring where it touches, and a spot counts when an odd number of rings go around it. shapely's `build_area` isn't used: it stopped California's fetch, and it gives a wrong area for some shapes without a word (a hole along the edge came back filled in). Then only areas, or only lines, are kept, because geopandas won't cut a mix.
- **Units.** Many of the state's layers are in feet. Every layer is asked for in degrees (`outSR=4326`) and measured in EPSG 3088, which is in meters. 3089 is the same map in feet: never use it.
- **A number that looks like an ID may not be one.** Learned on December 27, 2026, when the first download stopped:
  - The cleanup list's row number is the facility's number, so one facility can have fifteen rows. Each row is its own spot. A facility counts once in each ZIP code area, as active if any entry there is.
  - The well list numbers its rows again for each question. Pages sorted by that number can skip a well without a word, so they are sorted by the state's own well number, which isn't saved.
  - The stream list sends 36 sections twice, the same in every way. Each counts once.
  - `SUBJECT_ITEM_ID` only counts the items at one facility: about 1,000 dams have 15 different ones. The first script used it alone and would have shown about 5 dangerous dams instead of about 108. A dam is the facility, the item and the place, because it's sent once for each owner.
- **A point in no ZIP code area goes to the closest one within half a mile.** `check` knows that rule: a count must lie between the points well inside and those inside or within half a mile.
- **Names never leave the state's server.** The well layers hold farm and owner names, the dam layer owners' names and streets. The script names every field it asks for, never those, and never all of them.
- **The Kentucky Geological Survey's map server refuses robots.** Nothing here asks it anything. The wells come from the state cabinet's open copy.
- **EPSG:3088 is Kentucky in meters.** 3089 is the same map in feet: never use it.
- **A download far from the size it had on December 26, 2026 stops the run,** and so does a status word nobody has read the meaning of.
- **The stream list is the state's 2026 draft.** When EPA approves it, change the words "it may still change".
- **"No old mine mapped" isn't "no mine".** The state says so, and so does the line.
- **Zero is not written.** Where the state has no row for a ZIP code area, the report says nothing, not "none".
