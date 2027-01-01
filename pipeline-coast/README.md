# Ground Truth pipeline: Oregon's and California's own layers
`pipeline-us/` builds what every state shares. `or.py` and `ca.py` add what only these states' records have, in the shapes any state can use (`content/states/README.md`). They need geopandas, which is in the server's .venv. Nothing else is installed.
```
.venv/bin/python -I pipeline-coast/or.py fetch                              # downloads into data/raw/OR-local/<date>/
.venv/bin/python -I pipeline-coast/or.py places pipeline-us/places/OR.csv   # systems the shared build couldn't place; then build.py OR again
.venv/bin/python -I pipeline-coast/or.py build                              # site-data/OR/local/
.venv/bin/python -I pipeline-coast/or.py check                              # counted again by other code
.venv/bin/python -I pipeline-coast/test_or.py release/public/data/OK <an empty folder>   # the whole run on made-up data, about 15 seconds
.venv/bin/python -I pipeline-coast/military.py OR                           # where each military base's one point stands. Only reads
```
The same four steps with `ca.py` and `CA`. `test_ca.py` takes about 40 seconds.
`test_more.py` tries the shape and point code on rings that touch, cross or repeat, on a real state's outlines and on points on a border.
`akaz_tools.py` is `pipeline-akaz/tools.py` of December 26, 2026, with `outlines()` mended twice: it keeps all of a ZIP code area whose outline touches itself, and a hole that shares a side with the edge stays a hole. `more.py` adds shapes, shares of a ZIP code area and two shared rules.

## Rules that hold for both states
- **Names never leave the state's server.** Some of these layers also hold owners, home addresses, phones and e-mails. The scripts name every field they ask for, and never ask for all of them. The test's made-up server refuses a question that names such a field.
- **A new status word stops the build.** Look up what it means first.
- **A blank is not a word.** Real lists leave a field empty here and there. The log counts them, no line says anything from one, and the build goes on. A column that a line needs and that is suddenly mostly blank stops it.
- **A download far from the size it had on December 26, 2026 stops the run.**
- **What people reported about their own home** (dry wells) is only a count, and a small count is left out.
- **A base's point is one spot for all its land.** EPA's release file had San Clemente Island, a Navy range 70 miles out at sea, in Compton. `military.py` holds the points read on December 26, 2026 and names any other.
- **Every count of points is worked out twice,** and so are which systems, notices, radon ratings and free kits stand where. Shares of land (fire, tsunami, the nitrate area, farm pesticides), California's radon zones and diesel are only checked in a few known places. For the points, `check` counts every ZIP code area again by the same rule (in it, or the closest one within half a mile) without the map library. Only points within 50 meters of a line may differ, and it says how many those are.
- **Each state's map is in meters.** Oregon's was in feet until December 26, 2026, so half a mile was 0.15 mile. `test_more.py` looks at that.
- **Real shapes are awkward:** rings touch, cross and repeat. `from_rings()` goes by one rule: a place is inside when an odd number of rings go around it.
- **Zero is not written.** Where a state has no row for a ZIP code area, the report says nothing, not "none".

## Oregon
| File | What |
|---|---|
| places/OR.csv | A ZIP code area for systems EPA's map leaves out, from the state's own point for the middle of each service area. First the rule is tried on systems that have a map. Under 85% right, nothing is written |
| local-facts.json | Open boil and do-not-drink notices by system; radon rating and the free kit list; the Lower Umatilla nitrate area; tsunami zones; landslides on record; old metal mines; factories with a state air permit; dry well reports |

- **Notices change every day.** Each line has the date. Run fetch, build and check right before a release. A system with both kinds gets the stricter one. A line never tells anyone to boil water for nitrate, arsenic, lead, manganese or algae toxins, even if the state's list calls it a boil notice.
- **`or_notices.py` changes only the notices,** from the state's own page, saved by a person or a script that day. The map layer leaves out every notice for part of a system: on January 1, 2027 it had 26 and the page 31. So run it after `or.py build` too. A notice that left the list becomes a line that says the list no longer has it, never that it ended, and that line goes after 14 days.
- **The state's lookup page per system turns robots away**, so no script reads it. DEQ's server for cleanup sites, tanks and oil wells does too: link only, until DEQ says yes in writing.
- **Radon ratings with asterisks (\*Low\*)** rest on only 5 to 19 tested places. The state says so under its own table of 2023 and in its guide to the levels. The line gives the number and says that the asterisks stand for few results. If they stop going with 5 to 19 places, the build stops.
- **Tsunami zones go by the zone for a quake close by.** The one for a far quake also holds the water of the Columbia and the Willamette, to Bonneville Dam and Oregon City. A study at Oregon State University found the rise in Portland almost too small to measure. So Portland gets no line.
- **Landslides:** the state's own page still says "roughly 1928-2018", but on December 27, 2026 its list went to 2024, and 8,154 of its 15,390 had no year. The line takes both from the list.
- **Very small systems** (4 to 14 connections, or 10 to 24 people at a business) are on the state's notice list and not in EPA's file. The line calls them that, not a place with its own water.
- **Free radon kits:** the state renews its list each December. The script reads the PDF when the machine has pdftotext. Else it uses `or-free-radon-kits.txt`, read from the November 2026 copy, and the line says so.

## California
| File | What |
|---|---|
| places/CA.csv | ZIP code areas for systems EPA's map leaves out, from the state's own outline of the service area: every area that holds 5% or more of it |
| oil-gas.json, oil-gas-points.json | Wells the state lists as active or idle |
| local-facts.json | One line for each water system on the state's Failing list; idle and plugged oil wells, and those in a checked health zone; the state's risk map for home wells; a line that dry well reports aren't shown; very small shared systems; leaking tanks and other open cleanups; farm pesticides and diesel from CalEnviroScreen; very high fire zones; tsunami; radon where it is mapped |
| local-sites.json | Dams the state rates poor or fair, where a break would likely cost lives |

- **`failing_CA...` lines show at the top of a system's row** once JOB92's app change is in. The list doesn't say why a system is on it, so the line doesn't either.
- **The home well map isn't a test of anyone's well.** It is worked out from public wells about as deep as home wells. No line may read as "your water is fine", and none may leave out that boiling doesn't help.
- **CalEnviroScreen: two measures, never its score.** The score mixes in who lives there.
- **Dry wells aren't shown.** On December 26, 2026 the state's site refused the file to a script (403). Nothing goes round that: the script doesn't ask for it, and every report says that the list isn't shown and links the state's page, which people can open. If the state lets programs read it again, set DRY_OPEN in `ca.py`. Then only place (to about 100 meters), date and status ever reach the disk, and under 5 reports the line says "a few".
- **One file that doesn't come** doesn't keep the others from being saved: `ca.py fetch` names each one that stopped, and a second run on the same day asks only for those.
- **Valley fever** is only looked at in the log, for a next version. The note for the 12 counties is in state.json.
- **EnviroStor** is only counted for the log: nobody has read the state's meaning of its status words.
- **"Not mapped" is never "low"** for radon.
- **Dams:** the state gives a hazard class and a condition in its own words (Division of Safety of Dams, definitions of September 2021). A dam with a blank for either is in no line, and the log names it. On December 27, 2026 Santa Rosa Creek had both blank.
