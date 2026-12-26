# Ground Truth pipeline: Arkansas's, West Virginia's and Mississippi's own layers
`pipeline-us/` builds what every state shares. `local.py` adds what only these states' records have, in the shapes any state can use (`content/states/README.md`). Plain Python, no installs. Run per state, after the shared build:
```
.venv/bin/python -I pipeline-local/local.py AR fetch
.venv/bin/python -I pipeline-local/local.py AR build
.venv/bin/python -I pipeline-local/local.py AR check

# West Virginia only, between fetch and build. It needs geopandas and the state's stream zip, unzipped in data/raw/WV-streams/
.venv/bin/python -I pipeline-local/local.py WV streams
```
| State | File | What |
|---|---|---|
| AR | oil-gas.json, oil-gas-points.json | Oil, gas and brine wells not marked plugged (17,831; the state's list has 20,913 rows and 3,082 repeat a well) |
| AR | local-facts.json | Orphaned wells per ZIP code area (265) |
| AR | local-sites.json | Farms with an active liquid-waste permit (192), distance only |
| WV | oil-gas.json, oil-gas-points.json | Wells the state lists as active, abandoned, shut in or for future use (73,819; 795 more have no usable location) |
| WV | local-facts.json | Old coal mine problem areas (6,635), coal sites the state took over (1,436 of 2,090, the rest have no location), orphan wells from USGS (3,787), stream sections on the 2024 list of impaired waters (5,550; iron 3,656, fecal bacteria 2,951) |
| WV | local-sites.json | Coal waste ponds (81 of 403 refuse sites) |
| MS | oil-gas.json, oil-gas-points.json | Wells not marked plugged (6,198, all but one in a ZIP code area: see the table of words below) |
| MS | local-facts.json | Wells that look plugged but have no record (664) |

- **Names never leave the state's server.** These layers hold owners, staff, phones and addresses. The script asks only for the fields it needs.
- **A new status word stops the build.** Look up what it means first.
- **West Virginia's coal layers use letters nobody explains.** So the report says how many places are on the list, never which are finished.
- **Terms.** Arkansas's permit layer says it has no limits on use. The others say nothing, neither yes nor no. Credit goes in every line. A person asking each office for a written yes is still worth doing.
- **Streams.** "Impaired" is about fishing, swimming, fish life and other uses, not the tap. A blank column means the stream isn't listed for that cause. It doesn't mean it was tested and found clean.
- **Rows aren't wells.** Arkansas lists a well again when its record has more than one line. `local.py` counts one permit number at one place once.
- **Mississippi's server** has no pages and no order, so rows are asked for by row number.
- **Wells outside every ZIP code area** (forests, water) are counted in the note of oil-gas.json, and only show around a spot on the map.
- Run on the real servers Dec 25, 2026 (JOB50): Arkansas and West Virginia passed. JOB51 saved Mississippi's 25,200 rows and stopped on 17 rarer status words; the stream step stopped on a file name. JOB52 passed on both. Before that, tested on made-up servers and maps with a mistake planted on purpose.

## Mississippi's status words: which count, and why
The rule: a well counts when a hole is in the ground and the state's list doesn't say it's plugged. It doesn't mean the well leaks. The meanings are the layer's own words. The counts are from December 25, 2026, and all 25,200 rows have a word in this table.

| Word | Rows | What the layer says | Counts? | Why |
|---|---|---|---|---|
| PR, CI, AI, SB, TA | 2,387, 2,167, 991, 336, 204 | Producing, closed in, active injection, stand by, temporarily abandoned | Yes | In use or idle, not plugged |
| PO | 2 | Potential Orphan Well | Yes | Not plugged |
| **O** | 8 | Orphaned Well | **Yes** | Nobody left to plug it. Orphans that were plugged have their own word, OPA |
| **AA** | 50 | Intent to Abandon Approved | **Yes** | The plan to plug it was approved. The list doesn't say it was done |
| **CPLNP** | 37 | Completed Well, Not Producing | **Yes** | The well is finished and idle |
| **I** | 1 | Inactive | **Yes** | Idle, no word of plugging |
| **DGW** | 5 | Domestic Gas Well | **Yes** | A gas well that serves a home is still a gas well |
| PWP, PWI | 4, 1 | Permitted for conversion between producing and injecting | Yes | The well exists; only its use changes |
| LEACH | 1 | Leaching, for salt cavern wells | Yes | In use |
| **AUS, AU** | 3, 1 | Abandoned, unapproved (surveyor inspection) | **Yes** | Left, and the state hasn't approved how |
| APS, APA | 335, 329 | Appears plugged and abandoned, no records | On their own line | It looks plugged, but the state has no record |
| PA, PAS, OPA | 17,066, 250, 472 | Plugged and abandoned | No | Plugged on record |
| DA | 307 | Dry and abandoned | No | A dry hole that was closed |
| **JA** | 3 | Junked and Abandoned | **No** | A hole lost while drilling, all three listed as dry holes. Treated like DA |
| DG, PW, CA, EX | 8, 3, 2, 2 | Drilling, permitted, permit cancelled, permit expired | No | Not a finished well, or never drilled |
| DWW | 5 | Domestic Water Well | No | A water well |
| NRR | 220 | No Report Required | No | Nearly all are monitoring, water source or disposal holes. The word says nothing about plugging, so we don't guess |

Someone at the Oil and Gas Board could settle AA, AUS, AU, JA and NRR in one call. If all of them went the other way, the total would move by less than 300 of about 6,200.
