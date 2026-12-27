# Ground Truth pipeline: Oklahoma's own layers

`pipeline-us/` builds everything Oklahoma shares with the other states. `local.py` then adds what only Oklahoma's and USGS's
records have, in the shapes any state can use (`content/states/README.md`):

```
.venv/bin/python -I pipeline-us/build.py OK
.venv/bin/python -I pipeline-ok/local.py fetch
.venv/bin/python -I pipeline-ok/local.py build
.venv/bin/python -I pipeline-ok/local.py check
```

| File | What | From |
|---|---|---|
| oil-gas.json, oil-gas-points.json | Wells the state's list shows as not plugged. That isn't the same as pumping. | Oklahoma Corporation Commission |
| local-facts.json | Orphan wells in each ZIP code area. Earthquakes of magnitude 3 or more within 25 miles of its middle since 2009. | The Commission; USGS |
| local-sites.json | Lead and zinc mine waste areas around Tar Creek, as mapped in 2012 | Oklahoma DEQ |

- **Osage County has no count.** The Commission has no oil and gas jurisdiction there, so a zero would be false. The report says who to call. A ZIP code area that lies on both sides of the line (74003, 74022, 74063) has a count for the wells on the other side, and the report says that it is only for that part. This goes by land (`meta.unknown_zips`, 1% or more of it), not by the county the ZIP code is named for: that one follows the people, and can be the next county.
- **A new well status stops the build.** Look up what it means before counting it or leaving it out. One status in the file, SIFORDER
  (1,571 wells on Dec 25, 2026), isn't on the Commission's page of meanings. Its own map puts all of them under state-funded
  plugging, so they count as wells waiting for the state.
- **The mine waste map is old.** Cleanup has taken many piles away since 2012, and the report says so. The map's field with
  the names of responsible parties is never fetched.
- **USGS's own circle is slightly wide.** Asked in kilometers it counts 111.12 to a degree, where a degree is 111.19, so 25 miles
  becomes 25.02. `check` asks in degrees, which is exact.
- **No cause is given for earthquakes.** A count near one ZIP code can't show one.
- **There are more old wells than the list has.** The Commission's own plan for them (January 27, 2025) says the real number is
  "almost undoubtedly appreciably higher", and the report says so in plain words.
