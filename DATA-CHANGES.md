# Data changes

Changes made to the published data files after they were built by the pipeline.

## 2026-12-23 (pre-launch safety pass)

### public/data/TX/water-systems.json
- Phone numbers removed (`phone: null`) for every water system serving 500 people
  or fewer: 1,877 numbers removed (109 more already had no number). Small systems
  often list an owner's own phone. Larger systems keep the number EPA lists.
- Names were checked for ones that read like a person's name rather than a utility.
  A short list was sent for review; no names were changed. All names
  are as EPA's SDWIS records them.

### public/data/TX/wells-grid.json
- Checked: holds only 10 km grid squares with 3 or more sampled wells (lowest
  count in any square: 3). No owner name, address, well id or exact well location.
  No change.

### public/data/TX/facilities.json
- `meta.notes`: added the full OpenStreetMap credit and ODbL 1.0 licence link, and
  that the rest of the file comes from EPA.
- `meta.sources`: added "OpenStreetMap contributors (ODbL)",
  https://www.openstreetmap.org/copyright.

### public/data/TX/counties.json
- Rebuilt with `node scripts/make-counties.mjs TX`; its meta now credits the U.S.
  Census Bureau cartographic boundary files (via the us-atlas package).

### Source checks (meta.sources: name, https url, pulled date)
- All files have `meta.sources` with a name and an https url.
- No `pulled` date, left as is (no single clear date in data/raw/MANIFEST.csv):
  - counties.json: Census boundaries come from the us-atlas npm package, not a
    download in the manifest.
  - facilities.json: the "OpenStreetMap contributors (ODbL)" entry is a credit
    line; the OSM pull date is on the Geofabrik entry above it (2026-12-22).

## 2026-12-23 (JOB21): violation counts fixed, data rebuilt by the pipeline

- Fixed: water-systems.json `violations_5y` was missing violations, because pipeline/water.py removed duplicates
  by `VIOLATION_ID` across all systems and EPA reuses violation IDs between systems. Duplicates are now removed by
  (PWSID, VIOLATION_ID). Texas: 6,489 health-based violations from the last 5 years (was 2,789), in 1,500 systems
  (was 680); 305 systems have one still open (was 110). Louisiana: 2,752 (was 2,202), in 433 systems (was 369),
  172 with one open (was 145). City of Georgetown now shows its TTHM violation (Apr 2026); City of La Grulla shows 12.
- Lead: when EPA has two lead results for the same period end, the later period start (then EPA's newer record) is
  used, so the value no longer depends on file order. 6 Texas systems changed (listed in the JOB21 report).
- The hand edits above (phones, OpenStreetMap credit, sources, counties meta) are now made by the pipeline
  (pipeline/publish.py), so a monthly refresh keeps them. counties.json and facilities.json sources now carry a
  pulled date. Louisiana water-limits.json now names the LDH page checked.
- pipeline/check_violations.py recounts from EPA's raw file on every build and stops the build on any difference.
- towns.json (Texas) was not rebuilt: it stays the 2025 Census Gazetteer version.

## 2026-12-23 (JOB22): germ alert, window labels, one private name

- E. coli told apart from coliform: under the Revised Total Coliform Rule, EPA files an E. coli maximum contaminant
  level violation as contaminant 8000 with violation code 1A (code 3014 is only source-water monitoring). The pipeline
  named every contaminant-8000 violation "Coliform bacteria (total coliform rule)". Code 1A is now named
  "E. coli bacteria (total coliform rule)"; treatment-technique codes 2A-2D keep the coliform name. Texas: 29 of 108
  coliform-rule violations are E. coli (none still open). The app now picks the most urgent open violation
  (E. coli, then coliform, then nitrate, ...) instead of the first one in the file.
- water-systems.json `meta.window_start` (first noncompliance start date the 5-year count includes) and
  `meta.quarters_end` (last quarter of the 12-quarter count, e.g. "September 2026") are written by the pipeline; the
  app prints them next to the counts. check_violations.py fails the build if `window_start` doesn't match its recount.
- TX1260090 (159 people) is listed by EPA under what reads as a private person's name. It is shown as
  "Small private water system (TX1260090)", from pipeline/name_overrides.csv, so a refresh keeps it. Business names
  are unchanged.

## 2026-12-25 (JOB64): a late pipe list is no longer called "Lead and copper"

- 1,383 water systems (Texas 1,034, Louisiana 173, New Mexico 176) showed "Lead and copper (rule requirements)" for one violation of October 17, 2024. It is the list
  of pipes every community system owed by October 16, 2024: late, or not made public (EPA's code 5200 with violation code 2E). Nobody tested water for it. For
  943 of them it was the only violation shown, and 321 were still open. It is now "Pipe list, late or not made public (not a lead test)", looked up one by one in EPA's
  file by pipeline/rule_names.py. Dates, status and the number of violations are unchanged. The older lead rule's violations keep their name.
- water.py gives new builds the same name. It also stops calling code 0400 "Filter backwash rule": with violation code 12 it is about an operator's license.
  No system in Texas, Louisiana or New Mexico showed it.

## 2026-12-25 (JOB62): systems drawn in the wrong place, and New Mexico's state and tribal well tests

- EPA's service map draws 13 systems in Texas and Louisiana in another county, or in another state: 3 in Louisiana and 10 in Texas (pipeline/wrong_maps.csv,
  each checked against EPA's own record of the county it serves). Their outlines, map labels and 14 ties to ZIP areas are taken out (pipeline/fix_maps.py).
  The one that mattered most: Turkey Creek Water System (Franklin Parish, 3,429 people, 14 open violations) showed for ZIP 70585, the village of Turkey Creek
  in Evangeline Parish, and nobody in Franklin Parish saw it. It is now named, with its violations, in Franklin Parish. City of Zachary keeps its
  tie to 70791; only its outline, drawn on the Georgia and Alabama line, is gone.
- New Mexico's wells: test results that state and tribal agencies sent without a USGS code were left out when their unit was written with capitals ("mg/L"),
  and uncoded nitrate was left out altogether, because the script read a column by the wrong name. 329 more results are counted, and 25 of the 10 km
  squares change (pipeline-nm/wells.py). Texas and Louisiana's wells don't change.

## 2026-12-25 (JOB39): Oklahoma added
- Built by pipeline-us/ and pipeline-ok/, not by hand. 901 community water systems, 11 of them on tribal land with numbers that don't start with OK (pipeline-us/tribal_state.csv).
- 152,592 wells the Oklahoma Corporation Commission lists as not plugged, 22,839 of them orphans. 1,822 more have no usable location and aren't counted. None in Osage County, where the Commission keeps no records; the report says so.

## 2026-12-25 (JOB70): Oklahoma's Osage County line and mine waste
- 7 ZIP code areas that are mostly in Osage County reach past its line. They now have the Commission's count for the wells on the other side (1,538 wells, 657 of them orphans). Wells inside Osage County are still not counted by anyone, and the report says so.
- Mine waste areas now carry the ZIP code areas they reach into, so a ZIP code's report lists them however far they are from its middle.

## 2026-12-25 (JOB72): what a well count covers
- In 7 ZIP code areas that are mostly in Osage County, the well counts cover only the part outside the county. The report now says that first. No number changed.

## 2026-12-25 (JOB73): systems from across a state line
- 10 ZIP code areas in Texas, Louisiana, New Mexico and Oklahoma also have a water system from a neighbor state. The report names it now, with its state (neighbors.json, made by pipeline-us/neighbors.py from EPA's service map).
- Oklahoma: 6 more systems are tied to a ZIP code. 58 (16,225 people) are still told by county.
- Private well tests: each line of the report now gives its own number of wells. Before, one number stood over all of them. No data changed.

## 2026-12-26 (JOB44): Alaska added
- Built by pipeline-us/ and pipeline-akaz/, not by hand. 408 community water systems, 3 of them told by county because nothing ties them to a ZIP code.
- 44 systems with an open boil water or do-not-drink notice on the state's list on December 26, 2026.

## 2026-12-26 (JOB49): Alaska's ZIP codes stand where their people live
- 4 ZIP codes have another county and 93 another point (pipeline-us/by_people.py). 99503, midtown Anchorage, and 99701, downtown Fairbanks, also hold empty land far away: hazards, fires and water shares there go by the part where people live.
- Three small water systems are tied to where they are and not to their office: Port Protection, the Chitina housing and Victory Bible Camp.

## 2026-12-26 (JOB57): Alaska's mines stand where they are
- EPA's release file has 4 of Alaska's sites at an office or another wrong place. They now stand where a public permit, cleanup record or notice shows them (pipeline-us/places/facility_points.csv): Greens Creek mine, Kensington gold mine, Pogo mine, Usibelli coal mine. Kensington had been 1.9 miles from the middle of Juneau's ZIP code 99801 and is about 45 miles from Juneau.

## 2026-12-26 (JOB58): two sites stand where they are
- Kenai refinery, Alaska: EPA's release file has it by an address in Kenai. It stands in Nikiski, by the state's contaminated sites record (site report 312).
- Big Lake gas plant, Texas: EPA's release file has it near Corpus Christi. It is in Reagan County, West Texas, by EPA's greenhouse gas list (facility 1013904). Only this site's point changed in Texas's facilities.json.
- Both are in pipeline-us/places/facility_points.csv.

## 2026-12-26 (JOB44E): Arizona added
- Built by pipeline-us/ and pipeline-akaz/, not by hand. 915 community water systems, 169 of them on tribal land, 4 told by county.
- 26 systems on the state's list of systems over a limit on December 26, 2026, 89 over a level in the state's PFAS tests, 502 old uranium mines from EPA's Navajo map.
- 86515, Window Rock, moved from New Mexico's files to Arizona's: most of its land is in New Mexico, but its mail and 2,561 of its 3,634 people are in Arizona (2020 Census).
- 10 ZIP codes have the county and 94 the point where their people live, not where most of their land is (pipeline-us/by_people.py).
- 87328 (Navajo, New Mexico) is now covered. By land it went to Arizona's side of the build.
- EPA's two records of the Barry M. Goldwater Range (85369SMRNCCOUNA, 85337SRFRCHWY85) aren't in facilities.json: EPA has each at an address, and the range covers over 1.7 million acres. A line in content/states/AZ/state.json gives their pounds instead. Its numbers are for 2025: change them with the next year's file.

## 2026-12-26 (JOB82): ZIP codes for post office boxes
- 1,752 ZIP codes with no area on the Census map, or with a nearly empty one far from their town, now open their town's area or name the town (366 in the states that are live). Made by pipeline-us/box_zips.py from the towns in EPA's addresses.
- No state's data changed. A ZIP code whose own area has people in it opens as before.

## 2026-12-26 (JOB85): fewer ZIP codes offered for post office boxes
- A town's own ZIP codes are offered only when the list is whole. Big cities offer none now. 74040 and 85391 are out: no list of ZIP codes has them.
- No state's data changed.

## 2026-12-26 (JOB89): older water violations
- water-systems.json and neighbors.json of TX, LA, NM, OK, AK and AZ now have "older": health violations that started before the report's five years, 73,332 at 5,140 systems in the six states' lists (TX 27,589, LA 8,078, NM 6,826, OK 19,542, AK 6,223, AZ 5,074), plus 209 in the neighbors files. Made by pipeline/older.py from EPA's file of 2026-12-22.
- 326 of them are still open in EPA's file, at 134 systems (TX 20, LA 68, NM 28, OK 1, AK 8, AZ 9). None is for a measured limit.
- A start before June 24, 1977, when the first federal limits took effect, is counted but given no date: 1, in Oklahoma (1901).

## 2026-12-26 (JOB80b): Dell City, Texas
- 79837 moved from New Mexico's files to Texas's: most of its land is in New Mexico, but its mail and 352 of its 389 people are in Texas (2020 Census). Its report now names its own water system, City of Dell, and Texas's offices. New Mexico has no water system from across the line left, so its neighbors.json is gone.

## 2026-12-26 (JOB93b): FEMA's ratings from where people live
- Heat, floods, hurricanes and wildfire: a ZIP code area now has the middle rating of its people, not the rating of most of its land (pipeline-us/risk_by_people.py). It changed in 1,413 ZIP areas (TX 709, LA 186, NM 103, OK 178, AK 20, AZ 217). With fewer than 50 people it stays by land.
- Floods and wildfire: the share of people under each rating is kept where some live under a higher one, and the report says so (1,696 ZIP areas for river flooding).

## 2026-12-26 (JOB94): who to call, and ZIP codes that changed states
- A water system with no phone number in its report now has the state's drinking water office (water_office in content/states/XX/state.json). 3,956 systems in 6 states show no number of their own, 3,836 of them because they serve 500 people or fewer.
- The notes in zcta.json of New Mexico, Texas and Arizona now say which ZIP codes came or went by their people and mail: 87328, 86515 and 79837.

## 2026-12-26 (JOB56b): ZIP codes of Texas, Louisiana, New Mexico and Oklahoma stand where their people live
- 108 ZIP codes have another county and 68 only another point (pipeline-us/places/live_zip_places.csv), because the Census Bureau's point or most of the land was 10 miles or more from their people, or in another county. Distances start at the new point.
- Oklahoma: the earthquake counts of 7 ZIP codes were counted again from there.

## 2026-12-26 (JOB54): Arkansas added
- Built by pipeline-us/ and pipeline-local/, not by hand. 658 community water systems, 0 of them told by county because nothing ties them to a ZIP code.
- The county and the point of a ZIP code follow its people (pipeline-us/by_people.py): 16 have another county than by land, and 18 another point.
- Sites that EPA's file has in the wrong place now stand where public papers show them (pipeline-us/places/facility_points.csv): Sloan Valve foundry.
- 4,645 health violations from before the five years a report lists, 1 of them still open in EPA's file at 1 system (pipeline/older.py).
- FEMA's ratings are the middle rating of a ZIP code's people, not the rating of most of its land (pipeline-us/risk_by_people.py): 308 ratings in 165 ZIP areas differ from the ones by land.
- 72338 (Frenchmans Bayou) is in Arkansas's files: most of its land is on Tennessee's side, but its mail and 62 of its 75 people are in Arkansas (2020 Census).
- 17,831 oil, gas and brine wells not marked plugged, 265 orphaned wells and 192 farms with a liquid waste permit, from the state's lists on December 25, 2026.

## 2026-12-26 (JOB95): Oklahoma's Osage County line goes by land
- 15 ZIP code areas with 1% or more of their land in Osage County and wells on the other side now say that their well counts leave that county out, whatever county they are named for (meta.unknown_zips in oil-gas.json). It was 7 before. No count changed.

## 2026-12-26 (JOB54j): West Virginia added
- Built by pipeline-us/ and pipeline-local/, not by hand. 413 community water systems, 0 of them told by county because nothing ties them to a ZIP code.
- The county and the point of a ZIP code follow its people (pipeline-us/by_people.py): 14 have another county than by land, and 5 another point.
- Sites that EPA's file has in the wrong place now stand where public papers show them (pipeline-us/places/facility_points.csv): Weyerhaeuser Sutton OSB mill, Marshall County Coal Resources.
- 1,651 health violations from before the five years a report lists, 57 of them still open in EPA's file at 34 systems (pipeline/older.py).
- FEMA's ratings are the middle rating of a ZIP code's people, not the rating of most of its land (pipeline-us/risk_by_people.py): 215 ratings in 129 ZIP areas differ from the ones by land.
- 73,819 wells the state lists as not plugged, 3,787 orphan wells (USGS), 6,635 old coal mine problem areas, 1,436 coal sites the state took over, 81 coal waste ponds and 5,550 stream sections on the 2024 list of impaired waters, from lists read on December 25, 2026.

## 2026-12-29: links that had moved or died
- New Mexico's health department moved its tracking site to phdp.doh.nm.gov, and seven old links opened only its front page. The cards of New Mexico, Arizona and Oklahoma now link the same pages there. The flooded well step links the state's 2024 well owner's handbook, and the two steps on boiling water link its boil water page.
- Links that no longer opened now lead to the current page: the National Lead Information Center (EPA), Oklahoma's sheets on testing a well, disinfecting a well and complaints, Alaska's PFAS testing sheet, New Mexico's public records guide, Greenbrier County's well page, West Virginia University's report on gas well pads, Arkansas's complaints page, and pages of Connecticut and Quebec.
- Another source took the place of five: the state revenue department for Louisiana's data center tax exemption (the sentence that names the source changed too), the federal Medicaid page for New Mexico's child lead tests, the state's page on the well commission for Arkansas, a 2026 notice for the price of a Texas well screening, and CDC's mold guide and the state's landlord and tenant booklet for Alaska.
- The states that aren't live yet had some of the same links (New Mexico's well pages, Quebec's fluoride page and the lead center), and theirs are changed too.
- Not replaced: the 2014 report on tap water after the Elk River spill (content/states/WV/studies.json). The state's site no longer has it. No figure changed.

## 2026-12-29: fish nobody should eat, in a section of its own
- "Fish you catch" stands after the sections on drinking water. It names the waters where the state tells everyone to eat no fish, or none of a kind, and one short line in the green box points to it. "Eat less often" limits, and advice for some people only, are not matched to ZIP codes: the section says they exist and links to the state's list.
- Read on December 29, 2026: the lists of Texas (15 waters), Louisiana (5), Arkansas (15), Oklahoma (10) and Arizona. Which ZIP code areas each water touches was worked out from USGS maps of rivers and lakes, and from Louisiana's own map of its advisories. A river counts with 400 meters or more in the area or within 100 meters of it, a lake with 2 hectares.
- New Mexico, Alaska and West Virginia: their lists could not be opened, so the report says they haven't been checked (`fish_list` in content/states/XX/state.json).
- States that aren't live yet: their notes on eating fish, and South Dakota's lakes with mercury, moved to the same section, with the same ZIP codes as before. Nevada's page and Pennsylvania's 2026 list were read in full on December 29, 2026. For Alabama, California, Kentucky, Mississippi, New York, North Carolina, Oregon, South Dakota and Wyoming the report says we haven't checked the state's advice, or the rest of it.
- Alabama's advice on Choccolocco Creek is a note of its own now, from the state's 2026 booklet. The note on the Anniston cleanup doesn't repeat it.
- Arizona, public/data/AZ/local-sites.json: both fish lists moved to the new section, and the list of fish nobody should eat names the fish. The point of Tonto Creek near Roosevelt Lake went to the "eat less" list: the state sets a limit on carp there, and its do-not-eat advice is for smallmouth bass farther up the creek.

## 2026-12-29: where EPA's two files give a violation another status
- For four violations EPA's big download says "Unaddressed" and EPA's Envirofacts says "Known", with the same number and dates. Both mean that it isn't resolved. The record of each system now says so: AZ0413069, AZ0415220 and AZ0415373 (nitrate) and NM3505226 (nitrate and nitrite). `differs` in water-systems.json has them, from pipeline/status-differences.json. No count changed.
- The same for one violation in New York: NY3905708 (gross alpha radioactivity, 2024 to 2026).

## 2026-12-29: one place name in Spanish
- 86028 (Petrified Forest National Park, Arizona): the place that the park's system (AZ0401704) is listed by has its article in Spanish, so the report says "al Parque Nacional del Bosque Petrificado" (pipeline-us/places/AZ.csv). No figure changed.

## 2026-12-28 (JOB126): three systems leave land that is another system's
- EPA's service map gave three systems the area of another one too, in another part of the state. Salem Waterworks in Fulton County, Arkansas (AR0000204), had that of Salem Water Users LLC: it no longer stands in 72002, 72019, 72022 and 72210. Franklin Waterworks in Izard County (AR0000257) had that of Franklin-Sebastian PWA: out of 72923, 72933 and 72941. Cordes Lakes Water Company in Arizona (AZ0413023) was also drawn at Verde Village, where Cottonwood's own systems have the land: out of 86326.
- Those pieces are gone from the map too, so a pin there finds the right system. Each system keeps its own town. No other system, tie or outline changed (pipeline-us/places/by_hand.csv, "cut" and "untie").

## 2026-12-28 (JOB125): Lafayette, Louisiana, names its own water system
- EPA's computer drew Lafayette Utilities (LA1055017), which serves about 169,000 people, only in the north of the city, so 70507 alone named it. Its own yearly engineering report says it serves mainly the city, and some homes outside it. It is tied now to 70501, 70503, 70506 and 70508 too, and to 70583, where a corner of the city lies (pipeline-us/places/by_hand.csv). The app puts it in order by the share of each ZIP area's people who live in the city.
- Two rural systems that EPA draws as small spots: Vermilion Waterworks District 1 (LA1113034) is tied to 70555 and 70548, by its plants in EPA's list, and Beauregard Water Works District 3 (LA1011008) to 70637, by its own notices for Dry Creek.

## 2026-12-28 (JOB92s): a cut-off name in Juneau, and Louisiana's points
- 99801: Churchill Park's place read "Juneau City and". It reads "Juneau" now, and pipeline-us/by_town.py takes "City and Borough" off whole.
- Louisiana's grades: the numbers are as they were. The words no longer say "out of 100", because the state can add as many as 10 points (LAC 51:XII.405). 183 of its 909 systems have more than 100.

## 2026-12-28 (JOB92r): 13 ZIP codes name their own water system
- EPA's service map draws many rural systems as one small spot, so the ZIP code next door named others or none. Each was placed by hand from its source, in EPA's list of wells and tanks, state records or the systems' own pages (pipeline-us/places/by_hand.csv says how for each): 70457, 70652, 71048, 71218, 71230, 71320, 71331, 71406, 71447, 71475 (Louisiana), 79527 (Texas), 25864 and 26845 (West Virginia). 70752 now names its two instead of its parish's.
- Four ZIP codes for post office boxes no longer open the report of a Census area that isn't their town's: 99519 (Anchorage), 99707 (Fairbanks), 76902 (San Angelo) and 79066 (Pampa) (pipeline-us/places/box_add.csv).
- Two systems in West Virginia stood in the wrong ZIP codes too: Brenton PSD (WV3305504), which 24716, 24726 and 24847 named, is off the map and tied to 24818. The VA hospital's near Martinsburg (WV3300227) isn't tied to 25430 any more: the hospital is in 25405.
- California and Oregon: 95372 names the Tuolumne Utilities District (CA5510012) and 97122 Hebo's system (OR4100367). Son Shine Properties (CA1500588) is off the map: state papers put it near Arvin, 33 miles from where EPA draws it.

## 2026-12-28 (JOB92q): three federal water systems stand where they are
- 99755 names the water system of Denali National Park's headquarters (AK2390586), and 99704 that of Clear Space Force Station (AK2390756). EPA's model draws them about 10 and 4 miles north, on Healy and Anderson, so the reports of 99743 and 99744 each named one as their own. The state's points for their wells show where they are (pipeline-us/places/map_wrong-AK.csv, places/AK.csv). EPA's list has no other community water system for 99743 and 99744, and their reports say that we couldn't match one. A system that serves one such place only is never listed for another place in its county (own_place_only in state.json), so Cantwell (99729) doesn't get the park's. Notes in 99755 and 99704 say who the system there is for.
- 87117 names Kirtland Air Force Base's own system (NM3567701). EPA's map shows only the north side of the base, in 87116 and 87123 (pipeline-nm/served_zips.csv). A note there says that most of the base's family housing gets Albuquerque's water. 87151 no longer lists the base's system among its county's.

## 2026-12-28 (JOB123): 7 ZIP codes said that hardly anyone lives there

- 71998, 75884, 76466, 88004, 88244, 99680, 99692. They are tiny and full of people, like a campus, a prison or a small town in a big empty Census tract. Shared out by land, almost nobody was placed in them, so the report said "Hardly anyone lives in this ZIP code" and gave FEMA's ratings for the land. The Census survey counts 500 people or more in each.
- Their ratings now come from the people of the tracts they are in (pipeline-us/risk_by_people.py --count). Nothing else in those files changed.

## 2026-12-27 (JOB112b): violations that EPA's download leaves out
- EPA's big download (ECHO, SDWA_latest_downloads.zip) has no violation with rule code 500, 'Not Regulated' in EPA's national rules. EPA's Envirofacts database has them, marked health-based. pipeline/rule500.py adds them from there, read 2026-12-27: 3 since each state's first day and 1,685 older ones, at 514 systems in TX, LA, NM, OK, AK, AR and WV. None of the older ones is still open.
- Left out: 29 that stand beside the same finding in EPA's file, like radium-228 beside radium-226 and -228 at AZ0408082.
- The two databases agreed on 99.6% or more of each state's other health violations.

## 2026-12-27 (JOB92m): Oregon added
- Built by pipeline-us/ and pipeline-coast/, not by hand. 948 community water systems, 5 of them told by county because nothing ties them to a ZIP code.
- The county and the point of a ZIP code follow its people (pipeline-us/by_people.py).
- FEMA's ratings come from where people live (pipeline-us/risk_by_people.py): 323 ratings in 176 ZIP areas differ from the ones by land.
- 667 systems show no phone number of their own; the report names the state's drinking water office.
- 5,217 older health violations at 746 systems, 4 of them still open at 4 systems (pipeline/older.py).
- 12 systems placed by the state's own points. 29 open water notices on 2026-12-27, radon by ZIP code, the Lower Umatilla nitrate area, tsunami zones, landslides, old metal mines, factories with a state air permit and dry well reports. A radon rating that the state marks with asterisks rests on 5 to 19 tested places, and the report says so.
- 97635 (New Pine Creek) is in Oregon's files: its post office is in Oregon, though 168 of its 285 people live in California (2020 Census). Its report says so. 89421 (McDermitt) isn't: its mail and most of its people are in Nevada.

## 2026-12-27 (JOB101g): Nevada added
- Built by pipeline-us/ and pipeline-nv/, not by hand. 217 community water systems, 5 of them told by county because nothing ties them to a ZIP code (3 by the county EPA's record gives, 2 with no county, named on every Nevada report). 32 were placed by the state's map of public wells, which shows them only to within about 3 miles.
- The county and the point of a ZIP code follow its people (pipeline-us/by_people.py).
- FEMA's ratings come from where people live (pipeline-us/risk_by_people.py): 128 ratings in 82 ZIP areas differ from the ones by land.
- 135 systems show no phone number of their own; the report names the state's Bureau of Safe Drinking Water (119 of them; the other 16 are on tribal land and the report points to EPA).
- 1,230 older health violations at 172 systems, 15 of them still open at 12 systems (pipeline/older.py).
- Violations with rule code 500, which EPA's big download leaves out, read from EPA's Envirofacts on 2026-12-27: 0 at 0 systems (pipeline/rule500.py).
- From the state on 2026-12-26 and 2026-12-27: its list of systems out of compliance for the third quarter of 2026 (typed from the PDF, 42 rows), PFAS tests, watched groundwater basins, oil, gas and geothermal wells, and open spill cleanups. Radon tests by ZIP code are the university's (9 ZIP codes whose numbers there don't agree get a range or both counts), the soil zone Clark County's, ozone and dust days EPA's.
- Sites that EPA's release file has at a town, an office or another range now stand where a public map or record shows them (pipeline-us/places/facility_points.csv): Bald Mountain mine, Eagle Springs refinery, Carlin mine (south area, Gold Quarry), Arturo mine, Emigrant mine, Phoenix mine, Gold Bar mine, Granite Creek mine, Cortez mines, Round Mountain mine, Coeur Rochester mine, Pan mine, Lone Tree mine, Relief Canyon mine, the Nevada Test and Training Range, the Hawthorne Army Depot's New Bomb disposal site, and Navy ranges Bravo 16, 19 and 20. The Nevada Test and Training Range covers millions of acres, and EPA's facility record gives it one spot.
- Not in it, and the report says so: boil water notices, a map of old mine openings, a count of dry home wells, and a wildfire map by address.

## 2026-12-27 (JOB122): Kentucky added
- Built by pipeline-us/ and pipeline-ky/, not by hand. 372 community water systems, 0 of them told by county because nothing ties them to a ZIP code.
- The county and the point of a ZIP code follow its people (pipeline-us/by_people.py). 42223, Fort Campbell, counts as Kentucky for that reason.
- FEMA's ratings come from where people live (pipeline-us/risk_by_people.py): 245 ratings in 175 ZIP areas differ from the ones by land.
- Old Louisville has no count of its own in the Census survey, so its people are placed by tract (pipeline-us/by_people.py, NO_COUNT). Any other town without a count stops the build. No other state in the app has one.
- 30 systems show no phone number of their own; the report names the state's Division of Water.
- 2,801 older health violations at 295 systems, 0 of them still open at 0 systems (pipeline/older.py).
- From the state's open maps on 2026-12-27: old coal mines, open coal permits, oil and gas wells with no plugging on record, cleanup sites, streams in trouble (the 2026 draft list), groundwater that is easy to pollute, home wells on record and dams in poor shape. Orphan wells are from the U.S. Geological Survey.
- Not in it, and the report says so: boil water notices, coal slurry ponds, landslides and sinkholes.

## 2026-12-28 (JOB92n): California added
- Built by pipeline-us/ and pipeline-coast/, not by hand. 2,917 community water systems, 12 of them told by county because nothing ties them to a ZIP code.
- The county and the point of a ZIP code follow its people (pipeline-us/by_people.py).
- FEMA's ratings come from where people live (pipeline-us/risk_by_people.py --count): 1,894 ratings in 1,028 ZIP areas differ from the ones by land. 1 tiny, full ZIP area (92278) goes by the people of its tracts. 40 with hardly anyone in them stay by land; the most the 2020 Census counts in one of them is 218.
- 1,746 systems show no phone number of their own; the report names the state's drinking water office (1,661 of them; the other 85 are on tribal land and the report points to EPA).
- 16,967 older health violations at 1,934 systems, 38 of them still open at 21 systems (pipeline/older.py). 169 more that EPA's download leaves out (53 since 2021-12-27 at 8 systems, 116 older at 35), read in Envirofacts on 2026-12-28 (pipeline/rule500.py).
- 36 systems placed by the state's own outlines. 421 systems on the state's Failing list on 2026-12-28, the state's risk map for home wells, oil and gas wells, open cleanups, farm pesticides, diesel soot, very high fire zones, tsunami zones, dams and mapped radon.
- Reports of dry home wells aren't in it: the state's site refused that file to programs on December 26, 2026. The report says so and links the state's page.
- Three military records that EPA's file has in the wrong town now stand where public papers show them: San Clemente Island, and Barstow's Nebo range and Yermo Annex.
- 93592 (Trona) opens no town area: Trona's people live in 93562, and the Census place it would open has nobody in it (pipeline-us/places/box_skip.csv).

## 2026-12-28 (JOB115): New York added
- Built by pipeline-us/ and pipeline-ny/, not by hand. 2,253 community water systems (7 of them on tribal land), 260 of them told by county because nothing ties them to a ZIP code (259 by the county EPA's record gives, 1 with no county, named on every New York report).
- The county and the point of a ZIP code follow its people (pipeline-us/by_people.py).
- Brentwood and Wyandanch: the Census Bureau left both towns out of its newest survey because of a fault in how it collected 2020's answers there (its errata note 148). For their 14 Census tracts we use the 2020 Census's count, 76,492 people. 11717 and 11798 have no numbers on the age of homes.
- FEMA's ratings come from where people live (pipeline-us/risk_by_people.py --count): 1,097 ratings in 582 ZIP areas differ from the ones by land. 1 tiny, full ZIP area (12977) goes by the people of its tracts. 97 with hardly anyone in them stay by land.
- 1,481 systems show no phone number of their own; the report names the state's water supply office (1,476 of them; the other 5 are on tribal land and the report points to EPA).
- 4,930 older health violations at 1,061 systems, 9 of them still open at 7 systems (pipeline/older.py).
- 830 violations of limits that aren't EPA's national ones, PFOA and PFOS among them, and 496 older ones come from EPA's Envirofacts, read 2026-12-28 (pipeline/rule500.py).
- New York has its own limits for chloride, iron, manganese, sulfate, zinc, odor and color, and EPA marks them health-based. pipeline-ny/ny.py names says in the name what each is for: 717 violations at 143 systems (347 since 2021-12-28, 370 older).
- 10044 (Roosevelt Island) has New York City's water system, which EPA's map leaves out there.
- The state's cleanup sites by class, old wells of unknown condition, children's lead tests by ZIP code (not New York City; only 30 or more tested and 10 or more at 5 or higher) and the city's own heat ranking, from tables of 2026-12-27.

## 2026-12-28 (JOB92p): the water system of the Marine Corps base at Twentynine Palms
- EPA's service map draws CA3610703 (USMC - 29 Palms, 16,067 people) only as a small area about 5 and a half miles northwest of the base's main side, so ZIP code 92278, the base's own, had no water system. That outline isn't used now (pipeline-us/places/map_wrong-CA.csv), and the system is tied to 92278 by its address in EPA's record, and to 92277, which holds much of the base's land (places/CA.csv). No other system changed.
- 95104 isn't a ZIP code of Cupertino's. It no longer opens 95014 (places/box_skip.csv).

## 2026-12-28 (JOB118): New York's systems in the ZIP codes they serve
- EPA's service map draws 12 systems in the wrong place, and leaves others out or too small. 24 ZIP codes now name a system that people there use, and 16 no longer name one that they don't. The tables: pipeline-us/places/NY.csv, map_wrong-NY.csv and pipeline-ny/served_zips.csv.

## 2026-12-28 (JOB92u): a state's note on the wrong ZIP code, and water systems by their names
- 93226 (Glennville, California) said that Son Shine Properties (CA1500588) is on the state's list of failing systems. That system is near Arvin, 33 miles south. Its note is in no ZIP code now, and its first line stands beside its name in Kern County's list of systems nobody can place. A state's note about one system is in the ZIP codes that system is tied to, all of them and no other, and the release check stops when one isn't.
- When California's notes are built again, that system is counted among the state's "more places" by the state's own point. If the point is in 93226, take it out there.
- Letters that stood where an owner's name should be ("Tud", "Fcsa", "Mcwa") are spelled out where a source shows what they mean, and stay letters where none does (content/water-names.json, only for the states each line names). Capitals and short words read as a person would write them: McFarland, City of Glendale Water Dept., Pine Grove Water Dist (Klamath).
- The names inside the states' own notes follow (`npx jiti scripts/note-names.ts XX --write`). Run it after a state's local-facts.json is built again.

## 2026-12-28 (JOB54p): Mississippi added
- Built by pipeline-us/ and pipeline-local/, not by hand. 1,015 community water systems, 8 of them told by county because nothing ties them to a ZIP code. The four systems of the Mississippi Band of Choctaw Indians are included.
- The county and the point of a ZIP code follow its people (pipeline-us/by_people.py).
- FEMA's ratings come from where people live (pipeline-us/risk_by_people.py --count): 260 ratings in 141 ZIP areas differ from the ones by land.
- 2,533 older health violations at 647 systems, 19 of them still open at 15 systems (pipeline/older.py). 1 more that EPA's download leaves out, read in Envirofacts on December 28, 2026 (pipeline/rule500.py).
- 237 systems show no phone number of their own; the report names the state's Bureau of Public Water Supply.
- 6,198 oil and gas wells not marked plugged and 664 that look plugged with no record, from the state's list on December 25, 2026.
- What the report says about lead in Jackson goes by the state's page, read on December 28, 2026. The state's water office was left a message that day and had not answered by December 28, 2026.
- EPA's service map for Mississippi uses the state's utility permit areas, which leave out the land inside a city's own limits. 127 of 283 towns' own systems were added to 143 ZIP codes where the town's people live, and 75 systems drawn miles from their own wells were moved to the ZIP codes of those wells, by the state's list of wells read on December 28, 2026 (pipeline-us/own_towns.py, places/by_hand.csv).
- EPA matched those permit areas to its systems by name, so four systems also had the land of another one with a similar name, in another part of the state, like South Central Water Association at Philadelphia. Those pieces were cut (places/far_piece-MS.csv). Jackson's well system (MS0250012), drawn in Clinton, was placed by the city's own list of ZIP codes.
- 32 systems are shown by their owner's name or with their right capitals, from the systems' own reports, and from the state's, the cities' and the authorities' own pages (content/water-names.json).

## 2026-12-29 (JOB143): Mississippi's coast, water systems drawn in the wrong place
- EPA's computer drew Keesler Air Force Base's system (MS0240049) as two small spots in Gulfport and west Biloxi, neither on the base. It is off the map, out of 39507, and tied to the base's own ZIP code, 39534, where it comes first, and to 39531 (pipeline-us/places/by_hand.csv).
- EPA gave Pearlington's system (MS0230067) the permit area of Diamondhead Water and Sewer District, 10 square miles about 15 miles away, and The Oaks Utilities (MS0240256) the permit area of Ancient Oaks Utilities, 0.2 square mile about 16 miles away. Both pieces were cut, by the Public Service Commission's map of permit areas, read on December 29, 2026. Pearlington is out of 39525, The Oaks out of 39532.
- Sutter Water Service's Magnolia Springs system (MS0240271) and McNair-Stampley #3 (MS0320015) keep their large outlines: they are those utilities' permit areas on the same map. The commission gives an area to the utility, not to each of its systems.

## 2026-12-29 (JOB131): South Dakota added
- Built by pipeline-us/ and pipeline-sd/, not by hand. 511 community water systems, 48 of them tribal, which EPA oversees and not the state. 1 told by county because nothing ties it to a ZIP code.
- The county and the point of a ZIP code follow its people (pipeline-us/by_people.py). FEMA's ratings come from where people live (pipeline-us/risk_by_people.py --count): 107 ratings in 62 ZIP areas differ from the ones by land.
- 2,531 older health violations at 378 systems, 2 of them still open at 2 systems (pipeline/older.py). None that EPA's download leaves out was found in Envirofacts on December 29, 2026 (pipeline/rule500.py).
- 347 systems show no phone number of their own; the report names the state's Drinking Water Program, or EPA for a tribal system.
- EPA's outline of a rural water district is its whole territory. So 242 towns' own systems carry the share of the ZIP code's people who live in the town (pipeline-sd/sd_towns.py, places/by_hand.csv), and in every state a town's own system now stands first where that is at least half. In the other states another system stands first in 1 ZIP code, 38915 (Bruce, Mississippi). Red Rocks, Wolf Creek and the Mni Wiconi plant, on or near Pine Ridge's water line, were placed by hand.
- Ellsworth Air Force Base's system comes first in 57706, the base's ZIP code. Clear Lake's was placed by hand in 57226, because two places in the state have that name. Letcher's outline, 12 miles from the town, is off the map.
- EPA's record ties 149 ZIP codes to systems by address alone, and there it is often an office's address. 81 of those ties, for 73 systems, were taken away, because the system's own outline is more than 3 miles from the ZIP code, up to 350 miles. The other 68 stay, and the report says that the ZIP code may only be the mailing address (pipeline-sd/address_ties.py).
- Outlines held against the county, town and ZIP code in EPA's own record: 452 of 482 could be. For 30 tribal systems the record gives none of the three, and the 29 systems with no outline can't be checked like that. The state's list of water system places wasn't available (December 29, 2026).
- From the state's open maps on December 28, 2026: oil and gas wells not listed as plugged, reports of home wells, spills open and closed, places with underground tanks, gravel pits, lakes and streams in trouble (2026 list), lakes with a mercury warning, algae samples of 2026, dams where a break could kill someone, and rock that can hold gypsum.
- Not in it, and the report says so: boil water notices, feedlots, gold and uranium mines, dry wells, and what shape a dam is in.
- 18 systems are shown by their owner's name or with their right capitals (content/water-names.json).
- In South Dakota, the short list of more water systems now says that they may serve the ZIP code, and that some are listed only by a name or an address. Before, the line said that they do serve it, which the records don't show for the ones known only by address.

## 2026-12-29: Element names marked in every line
- The short form and the link (Lead (Pb), Total trihalomethanes (TTHM)) now stand at the first mention in every list item, test, violation and paragraph of a report, in every state and in English and Spanish. Before, a water system's record had them only once, so a violation further down had neither. Studies keep their own titles as they are, and no card opens by itself.

## 2026-12-29 (JOB145): Alabama added
- Built by pipeline-us/ and pipeline-al/, not by hand. 502 community water systems, 8 of them told by county because nothing ties them to a ZIP code. The system of the Poarch Band of Creek Indians is included.
- EPA's service map for Alabama is mostly a computer's guess, and draws many big rural systems, and Madison, as a tiny spot. 144 systems with 2,056,584 people were put in ZIP codes they told EPA they serve, in its PFAS testing (UCMR 5). Others go by their town, their own pages or public records, and where nothing but a small spot on EPA's map places a system, the report says so (pipeline-us/told_epa.py, places/found-AL.csv, own-AL.csv and by_hand.csv).
- A town's own system stands first where most of the ZIP code's people live in the town. In 22 ZIP codes the records don't settle who serves the most homes, and the report says that other systems may also serve homes there (pipeline-us/unsettled.py, places/unsettled-AL.csv): 35049, 35077, 35079, 35111, 35117, 35120, 35130, 35585, 35739, 35752, 35978, 35981, 35986, 36005, 36035, 36042, 36069, 36071, 36551, 36749, 36782 and 36792.
- Redstone Arsenal's system is only in 35808. EPA's computer had also drawn two pieces of it in Laceys Spring (35754), across the Tennessee River; those were cut.
- No system is tied to a ZIP code by its office's address alone.
- 29 ZIP areas name no water system: most homes there have a well, or nothing ties a system to them.
- The county and the point of a ZIP code follow its people (pipeline-us/by_people.py). FEMA's ratings come from where people live (pipeline-us/risk_by_people.py --count): 356 ratings in 216 ZIP areas differ from the ones by land.
- 925 older health violations at 304 systems, 1 of them still open (pipeline/older.py). 8 more at 8 systems that EPA's download leaves out, read in Envirofacts on December 29, 2026 (pipeline/rule500.py).
- 71 systems show no phone number of their own; the report names the state's Drinking Water Branch.
- 6,224 oil and gas wells not marked plugged, 5,320 of them in coal seams, and 233 with a status that the state's map doesn't explain, from the State Oil and Gas Board's map on December 28, 2026. 30 orphan wells from the U.S. Geological Survey, and 224 places with a high hazard dam from the National Inventory of Dams, without names.
- Not in it, and the report says so: coal mines (the state doesn't let others share its map of permits without written permission), leaking fuel tanks, landfills, big chicken and hog farms, sinkholes and hurricane evacuation zones. No list shows which homes have no working sewer or septic system.

## 2026-12-29: Jackson's lead note says which water system the plant news is about
- The Fewell and Curtis plants supply the main system (MS0250008). The Maddox Road system (MS0250012) uses wells: EPA's file has six active wells and no water bought from the main system, and JXN Water's report for the quarter that ended September 30, 2026 plans work on those wells. The state's page (msdh.ms.gov/jacksonwater, read December 29, 2026) says that its lead advice is for "all City of Jackson consumers" and doesn't name Maddox Road.
- The plant news now stands inside the main system's record, and Maddox Road's record has a short note of its own. Both go with the system, wherever it is listed. The state's advice stands in a box with its own heading, above the list of systems. 19 ZIP codes in Hinds, Madison and Rankin counties that list neither system no longer show the plant news, and keep the state's advice.

## 2026-12-29: advice on what to drink stands above the list of water systems
- 10 notes in Alabama, California, Kentucky, Oregon and South Dakota have a heading that says whom they are for, and stand above the list. So does Jackson's lead advice in the 19 ZIP codes that list neither of its two systems. The advice itself reads as it did. Lakeview's note says "a short list below" where it said "above".
- No data file changed for the boil water notices and limits on the states' own lists. The page shows them in another place.
- Jackson's, Warm Springs' and Lakeview's advice, which is in force now, also leads the things to do at the top of the report. Jackson's does so only where one of its two systems is listed.

## 2026-12-29 (JOB146): Wyoming added
- Built by pipeline-us/ and pipeline-wy/, not by hand. 327 community water systems, 4 of them on the Wind River Reservation. 9 are told by county because nothing ties them to a ZIP code. EPA, not the state, runs drinking water in Wyoming, so the report names EPA's Region 8 as the office behind every system.
- 52 of 179 ZIP areas name no water system: most homes there have a well, or nothing ties a system to them.
- EPA drew most outlines from addresses, and some were put in the wrong place. Pieces of 11 systems that lie 15 to 275 miles from the rest were cut, like the 20 spots around Jackson of a system in Evanston (pipeline-wy/stray.py).
- By land nearly every system has 1 percent or less of its ZIP area. So a town's own system carries the share of the ZIP code's people who live in the town (pipeline-wy/wy_towns.py). In 82510, 82933 and 83013 the records don't settle who serves the most homes, and the report says that other systems may also serve homes there. All of it is in pipeline-us/places/by_hand.csv.
- No system is tied to a ZIP code by its office's address alone.
- The county and the point of a ZIP code follow its people (pipeline-us/by_people.py). FEMA's ratings come from where people live (pipeline-us/risk_by_people.py --count): 74 ratings in 44 ZIP areas differ from the ones by land.
- 1,135 older health violations at 221 systems, 6 of them still open (pipeline/older.py). None that EPA's download leaves out was found in Envirofacts on December 29, 2026 (pipeline/rule500.py).
- 231 systems show no phone number of their own; the report names EPA's office.
- Two small systems, Cottonwood Acres (82240) and Snake River Mobile Home Park (83001), were over the limit for nitrate in EPA's newest records, which don't show if the advice to customers still stands. The report says so, puts what to do above the list of systems, and tells people to ask.
- From open maps on December 29, 2026: lakes and streams in trouble (2024 list), old mine lands, algae warnings of 2026, old pollution that the state handles itself, and dams where a break could kill someone.
- Not in it, and the report says so: oil and gas wells (the state's map didn't answer), boil water notices, and results of home wells near F.E. Warren Air Force Base. The state's servers for spills, storage tanks and water wells didn't answer either.
- 32 rules show systems by their owner's name or with their right capitals (content/water-names.json).

## 2026-12-29: each water notice in full only twice
- Wyoming: the records of Cottonwood Acres (WY5601233) and Snake River Mobile Home Park (WY5600214) point to the box above the list for what to do. The advice stands there and in the things to do.

## 2026-12-29 (JOB147): Pennsylvania added
- Built by pipeline-us/ and pipeline-pa/, not by hand. 1,849 community water systems. 34 of them, with 5,537 people, are told by county because nothing ties them to a ZIP code.
- 250 of 1,833 ZIP areas name no water system: most homes there have a well, or nothing ties a system to them.
- The state gave EPA the outlines of 1,742 systems, so the outlines are good here. The order goes by the people inside each outline (2020 Census blocks, pipeline-pa/pa_people.py), not by land. That isn't the number of homes connected. In 61 ZIP areas two systems are close or the outline is a guess, and the report says that the order isn't settled.
- No system is tied to a ZIP code by its office's address. Three are tied by a town's name, and the report says so.
- One lead result was taken out: 30,037,000 ppb for 2000 at East Taylor Municipal Authority (PA4110043), which would be 3 percent lead. The system's record says so.
- EPA's file cuts names short. The short words in them are written out in the app's copy (pipeline-pa/pa_names.py). The numbers stay the same.
- 32 systems have advice in a box above the list: 22 where the state's newest PFAS results average over its limits, and 10 with nitrate, arsenic, alpha radiation or carbon tetrachloride over the limit in EPA's records. Ground Truth worked out the PFAS averages. Each system's own record points up to the box in one line. Blue Heron Village (PA3060141) is in no ZIP code's list, so its own record has the advice.
- From open maps on December 29, 2026: lakes and streams in trouble (2026 report), streams hurt by mine water, old mine lands and hazards, oil and gas wells, cleanups that the state handles, and dams where a break could kill someone or that were rated poor.
- Not in it, and the report says so: a list of boil water notices (there is none that is public), and the state's own drinking water search page, which didn't answer.

## 2026-12-29 (JOB147b): no system with water advice reads "nothing flagged"
- 29 water systems that an advice box, or advice in their own record, names were listed as if nothing were flagged: Alabama 2, California 1, Kentucky 2, Pennsylvania 16, South Dakota 5, Wyoming 3. One of Kentucky's is also listed in West Virginia. Each is now marked "Worth a closer look", and its record starts with the advice or points to the box.
- Each box names its water systems (`about` in content/states/XX/state.json), and stands above every list that has one of them. Before, 15 ZIP codes in Pennsylvania had a record that pointed to a box that wasn't there.
- Where EPA's file has no violations for such a system, the report says that the line covers only EPA's file, and where the advice comes from.
- Pennsylvania: the state's do-not-eat fish advice for Briar Creek (18603, 17815) and Middle Spring Creek (17257, 17240), dated February 27, 2026, and still on the state's list on December 29, 2026. The ZIP codes come from the USGS map of streams.
- Pennsylvania: the ten other waters where the state says not to eat all or some fish (its 2026 list, and its Wissahickon Creek advice of October 7, 2026, both read on December 29, 2026): Neshaminy, Wissahickon, Darby and Cobbs creeks, the tidal Delaware, and the Schuylkill, Shenango, Mahoning and Beaver rivers, Little Chartiers Creek, and Lake Erie. The ZIP codes are the ones along each water, or in its basin where the advice covers the basin, by USGS maps.
- No data file changed.

## 2026-12-29 (JOB147c): fish nobody should eat, in the green box
- The advice was only inside the closed section "Factories, cleanup sites and data centers near you". Now one short line names the waters and the fish in the box at the top, with its date and link. It comes after everything about drinking water, and never takes the place of any of that: where the box is full of it, the line stands right under the box, in the open. The full note stays where it was.
- ZIP codes with the line: Pennsylvania 157, New York 120, Arizona 64, Nevada 16, Alabama 5. In 6 of them it stands under the box.
- Only advice to eat none of a fish, never "eat less often". The dates are the days we last read each state's list: Pennsylvania, Alabama and Nevada December 29, Arizona December 26, New York a December 22 copy of its page.
- The ZIP codes along the Hudson, Choccolocco Creek, the Carson River and Nevada's lakes are worked out from USGS maps. Chimney Reservoir is in no ZIP code area, so its line shows in all of Humboldt County. In Arizona it's any such water within 15 miles.

## 2026-12-29 (JOB148): North Carolina added
- Built by pipeline-us/ and pipeline-nc/, not by hand. 1,982 community water systems. 91 of them are told by county because nothing ties them to a ZIP code.
- 66 of 853 ZIP areas name no water system: most homes there have a well, or nothing ties a system to them.
- A water agency gave EPA the outlines of 1,177 systems; EPA worked out 632 more, and 173 have none. The order goes by the people who live inside each outline (2020 Census blocks, pipeline-nc/nc_people.py), not by land. That isn't the number of homes connected. In 70 ZIP areas two systems are close or the outline is a guess, and the report says that the order isn't settled.
- No system is tied to a ZIP code by its office's address. Some are tied by a town's name, and the report says so.
- EPA's file cuts names short. The short words in them are written out in the app's copy (pipeline-nc/nc_names.py). The numbers stay the same.
- 46 systems have advice in a box above the list: 35 for PFAS and 11 where EPA's records show radium, uranium, alpha radiation or beryllium over the limit. Of the PFAS ones, 13 go by EPA's tests, and 22 by one state test in 2023, which the box says. Four more have the advice only in their own record, two of them because no ZIP code's list has them.
- From open maps on December 29, 2026: waters in trouble (2022 report), animal farms with a permit, tank leaks, old waste sites and landfills, dry cleaner cleanups, sewage spills, coal ash fills, and dams where a break could kill someone or that were rated poor. All with no names.
- The state's do-not-eat fish advice, from its fish map: Brier Creek and Lake Crabtree, the lower Cape Fear, and the lower Roanoke River and Albemarle Sound. The full notes go by county. The line in the green box has only what nobody should eat, for ZIP areas within 5 miles of the state's point for each water: 13 around Brier Creek and Lake Crabtree, 15 on the lower Cape Fear.
- Not in it, and the report says so: a list of boil water notices (we found none that is public), and the state's own drinking water search page, which refused the request.
- Where EPA's two public files differ. The check that compares them (pipeline/rule500.py) now counts a violation as the same when its number, first day and last day match, even if the status differs. Jonathan decided this on December 29, as long as the difference is stated. The 99% bar is unchanged, and North Carolina agrees at 99.7%.
- 18 violations at 14 systems say so in their record, in both languages, with what each file says and its date. For 16, the big download says Addressed and Envirofacts says Known. Neither means resolved, so they show as open. For 2, both at Wind Shadows Circle Mobile Home Park, the big download says resolved and Envirofacts says open. The report shows those two as open, to be careful, and says so. The data file keeps what the big download says.
- The check writes every difference, for every state, to pipeline/status-differences.json, and check-data stops if a report doesn't state one. Arizona has 3, New Mexico 1 and New York 1, all status only. Those pages don't state them yet.
- One violation came in from Envirofacts alone: Asheville, cloudiness (turbidity), October 2024.

## 2026-12-29 (JOB151): Connecticut added
- Built by pipeline-us/ and pipeline-ct/, not by hand. 476 community water systems for 288 ZIP areas. 267 of the ZIP areas name a system.
- The state gave EPA one merged outline for six Aquarion systems: Eastern Fairfield County, Greenwich, Stamford, Darien, New Canaan and Newtown. pipeline-ct/ct_lines.py splits it along 2020 town lines, so 06830 names Greenwich's own system. The people inside each part come within 4% of the number EPA says that system serves. In Newtown, which has two of these systems, the line is our best reading. The report says that Ground Truth moved the lines.
- The order goes by the people who live inside each outline (2020 Census blocks, pipeline-ct/ct_people.py), not by land. In 14 ZIP areas the order isn't settled, and the report says so.
- No system is tied to a ZIP code by its office's address. 25 rows in pipeline-us/places/by_hand.csv correct systems that EPA's map draws in the wrong place or not at all, each from the state's own list of towns.
- EPA's file cuts names short. The short words in them are written out in the app's copy (pipeline-ct/ct_names.py). The numbers stay the same.
- Five systems have advice in a box above the list: Manchester and Aquarion's Newtown system (PFOS), Goodspeed Actor Housing (lead), Pinecrest and Seely-Brown Village (arsenic).
- EPA's two public files agree on every violation the report lists.
- From open records on December 29, 2026: streams and lakes in trouble (2024 report, EPA's map), open tank leak cases and open hazard notices (the state's list of contaminated or potentially contaminated sites), and dams where a break could kill someone or that were rated poor (Army Corps).
- Fish nobody should eat, read in the state's 2026 guide on December 29, 2026, and told in our own words. We matched the waters to ZIP codes with USGS's map of streams and lakes (pipeline-ct/ct_fish.py). For the Hockanum River in Ellington the guide says both no fish and no bass. The report shows the stricter one and says so.
- Not in it, and the report says so: a list of boil water notices for the whole state and a state table of PFAS results (we found neither), and the state's own map of water service areas, because its page asks for a call first.
- The page tests (tests/smoke*.cjs) now fail when a line has a false in it. tests/strict.cjs lists the known ones, each with its reason.

## 2026-12-29 (JOB152): Idaho added
- Built by pipeline-us/ and pipeline-id/, not by hand. 771 community water systems, nine of them on tribal land, for 279 ZIP areas.
- Only 13 systems gave EPA an outline. EPA worked out 580 by computer, and 178 have none. 169 systems are tied to no ZIP code, so the report lists them by county. The order goes by the people who live inside each outline (2020 Census blocks, pipeline-id/id_people.py). In 88 ZIP areas it isn't settled, and the report says so.
- No system is tied to a ZIP code by its office's address. 11 rows in pipeline-us/places/by_hand.csv cut stray pieces of EPA's outlines at Priest River, Mountain View, Roberts and Twin Falls, 10 miles or more from the rest of those systems (pipeline-id/stray.py).
- EPA's file cuts names short. The short words in them are written out in the app's copy (pipeline-id/id_names.py). The numbers stay the same.
- Seven systems have advice in a box above the list: Mission Creek (uranium), Indian Village, King Hill, Fernan Estates and Hammett Haven (arsenic), Cedar Springs (germs) and Garden City (PFOS at one well). Their newest tests were read on the state's Drinking Water Watch on December 29, 2026.
- EPA's two public files agree on every violation the report lists.
- EPA's file gives copper at Indian Village as 63 parts per million. That is probably a mistake there. The number is left alone, and the report says so.
- From open records on December 29, 2026: streams and lakes in trouble (2024 report, EPA's map), and dams where a break could kill someone or that were rated poor (Army Corps).
- Fish: the state has no water where it tells everyone to eat no fish. Its limits were read on December 29, 2026, and told in our own words. We matched the waters to counties.
- Not in it, and the report says so: a list of boil water notices for the whole state (we found none), old mines on a map, and the state's cleanup map. The state's data files, with private well samples and counts by ZIP code, are left out because nobody has asked yet if they may be used.
- "Silver Valley" is a place, so the page no longer writes silver's short form after it (src/lib/terms.ts).

## 2026-12-29 (JOB153): New Jersey added
- Built by pipeline-us/ and pipeline-nj/, not by hand. 555 community water systems for 598 ZIP areas. 48 ZIP areas have no system on the map.
- 549 systems gave EPA an outline. The order goes by the people who live inside each outline (2020 Census blocks, pipeline-nj/nj_people.py). In 21 ZIP areas it isn't settled, and the report says so. No system is tied to a ZIP code by its office's address.
- EPA's file cuts names short. They are written out in the app's copy (pipeline-nj/nj_names.py). The numbers stay the same.
- New Jersey's own limits are lower than the federal ones for arsenic (5, not 10), and it has limits in force for PFOA (14), PFOS (13) and PFNA (13). EPA's file doesn't list violations of those. They were read by hand on the state's Drinking Water Viewer on December 29, 2026.
- Eleven systems have advice in a box above the list: Ridgewood, Oaks, Florence, Branchville, Wonder Lake and Livingston (PFAS), Village I (radium and gross alpha), Skyview, Medford Leas, Lake Stockholm and Norms Dale (lead).
- From the state's map data on December 29, 2026, with the credit sentence it asks for: private well tests by town, counts of lead pipes, polluted groundwater areas, urgent cases and known contaminated sites. Ground Truth matched towns and areas to ZIP codes. No site is named.
- Streams in trouble (the state's 2022 report, EPA's map), and dams where a break could kill someone or that were rated poor (Army Corps).
- Fish: nine waters where the state tells everyone to eat none of some fish, from its 2026 guide. Ground Truth matched them to ZIP codes (pipeline-nj/nj_fish.py).
- pipeline-us/risk_by_people.py has a new switch, --keep-high. In New Jersey, counting by people would have hidden a high flood or storm grade in some ZIP areas. With the switch the higher grade stays. Other states are built as before.
- Not in it, and the report says so: a list of boil water notices for the whole state. We found none.

## 2026-12-30 (JOB154): Montana added
- Built by pipeline-us/ and pipeline-mt/, not by hand. 851 community water systems, 47 of them on tribal land, for 369 ZIP areas.
- 151 systems gave EPA an outline. EPA worked out 487 by computer, and 213 have none. 73 systems are tied to no ZIP code, so the report lists them by county. The order goes by the people who live inside each outline (2020 Census blocks, pipeline-mt/mt_people.py). That order doesn't say which system serves a ZIP area, and the report says so. In 74 ZIP areas the first one isn't settled.
- No system is tied to a ZIP code by its office's address. Six rows in pipeline-us/places/by_hand.csv cut stray pieces of EPA's outlines at Belt, Lodge Grass and Glasgow, 20 miles or more from the rest of those systems (pipeline-mt/stray.py).
- EPA's file cuts names short. The short words in them are written out in the app's copy (pipeline-mt/mt_names.py). The numbers stay the same.
- Three systems have advice in a box above the list: King Ranch Colony (nitrate), and Fort Belknap Agency and Hays/White Cow Canyon (boil notices from EPA emergency orders, with no paper found that ends them). The newest tests of 26 systems were read in the state's water report tool on December 29, 2026.
- EPA's two public files differ on three violations of July to September 2026: South Chester, Valley View and Hartland Colony. They show as open, and the report says the files differ.
- From open records on December 29, 2026: streams and lakes in trouble (2024 report, EPA's map), and dams where a break could kill someone or that were rated poor (Army Corps).
- Fish: the state's guide of April 21, 2026, read twice by eye. Only what nobody should eat is in the box at the top. ZIP codes come from USGS's map of rivers and lakes, and three waters were tied by hand (pipeline-mt/mt_fish.py).
- A new science card on asbestos, for Montana only.
- Not in it, and the report says so: a list of boil water notices for the whole state (we found none), and the state's maps of cleanup places, spills and old tanks, because nobody has said yet if they may be used.

## 2026-12-30 (JOB155): Ohio added
- Built by pipeline-us/ and pipeline-oh/, not by hand. 1,122 community water systems.
- 203 systems gave EPA an outline. EPA worked out 854 by computer, and 65 have none. 57 systems are tied to no ZIP code. The order goes by the people who live inside each outline (2020 Census blocks, pipeline-oh/oh_people.py). That order doesn't say which system serves a ZIP area, and the report says so. In 260 ZIP areas the first one isn't settled.
- No system is tied to a ZIP code by its office's address. Two rows in pipeline-us/places/by_hand.csv cut a stray piece of Swanton's outline, 15 miles west of the town (pipeline-oh/stray.py).
- EPA's file cuts names short. The short words in them are written out in the app's copy (pipeline-oh/oh_names.py). The numbers stay the same.
- Six systems have PFAS advice in a box above the list, because one place averages 12 parts per trillion or more of PFOA or PFOS in EPA's tests: McDonald, Loveland, Putnam Community Water Association, Girard, Wright-Patterson Area B and Youngstown. Ground Truth worked out the averages, and the 12 is our line, not a rule.
- EPA's two public files agree on all 388 health violations. 34 systems have one still open.
- From open records on December 30, 2026: drainage areas and big rivers in trouble (2024 report, EPA's map), areas where the state agreed nobody drinks the ground water (Ohio EPA's map, credited), and dams where a break could kill someone or that were rated poor (Army Corps).
- Fish: the state's 2026 booklet, read whole. Only what nobody should eat is in the box at the top. ZIP codes come from USGS's map of rivers (pipeline-oh/oh_fish.py).
- Not in it, and the report says so: a list of drinking water notices for the whole state (we found none that works), and the state's maps of PFAS tests, spills, old cleanups, sewer overflows, mines and oil and gas wells, because nobody has said yet if they may be used.

## 2026-12-30 (JOB156): Illinois added
- Built by pipeline-us/ and pipeline-il/, not by hand. 1,788 community water systems.
- 190 systems gave EPA an outline. EPA worked out 1,435 by computer, and 163 have none. 88 systems are tied to no ZIP code. The order goes by the people who live inside each outline (2020 Census blocks, pipeline-il/il_people.py). That order doesn't say which system serves a ZIP area, and the report says so. In 404 ZIP areas the first one isn't settled.
- No system is tied to a ZIP code by its office's address. 42 rows in pipeline-us/places/by_hand.csv cut stray pieces of outlines or put a system back in its town (pipeline-il/stray.py). Known gap: Washington County Water Company shows in only 2 ZIP codes.
- EPA's file cuts names short. The short words in them are written out in the app's copy (pipeline-il/il_names.py). The numbers stay the same.
- 20 systems have advice in a box above the list. Twelve for lead (the newest full round on the state's site is over 15), four for radium and one for arsenic (the state's 2026 tests), and three for PFAS. Crest Hill and East Alton average 12 parts per trillion or more of PFOA at one place in EPA's tests. Marquette Heights is on the state's own list with PFOS at 12 and three PFAS over the coming limits. Collinsville's two tests, zero and 18, average 9, so its advice is in its own record. Ground Truth worked out the averages, and the 12 is our line, not a rule.
- EPA's two public files differ on the status of 2 of 592 health violations, both at one system. One file says Resolved, the other Known, which EPA's dictionary calls still in noncompliance. The report shows both as open and says so. 74 systems have one still open.
- From open records on December 30, 2026: rivers and beaches in trouble (2024 report, EPA's map), areas where a town bans using the ground water and coal ash ponds (Illinois EPA's maps, credited), lead service line counts (Illinois EPA), and dams where a break could kill someone (Army Corps).
- Fish: the state's April 2026 tables, read whole. Only the 13 rows that say nobody should eat a fish are in the box at the top. ZIP codes come mostly from USGS's map (pipeline-il/il_fish.py).
- Not in it, and the report says so: a list of drinking water notices for the whole state (we found none), and state cleanup sites, leaking tanks, sewer overflows, coal mines and oil and gas wells. The state's cleanup and tank maps failed when we tried them.

## 2026-12-30 (JOB157): Massachusetts added
- Built by pipeline-us/ and pipeline-ma/, not by hand. 529 community water systems.
- The order of the systems goes by the people who live inside each outline (2020 Census blocks, pipeline-ma/ma_people.py). In 6 ZIP areas the first one isn't settled, and the report says so. Both EPA and the state call the outlines estimates.
- No system is tied to a ZIP code by its office's address. 36 rows in pipeline-us/places/by_hand.csv put small systems in their towns. Sellers of water, such as the Massachusetts Water Resources Authority, are tied to none, only to a county.
- 21 systems have advice in a box above the list: three under a boil order on the state's list (read December 30, 2026), one for arsenic, three for lead, and fourteen for PFAS. The PFAS line is ours: the newest tests or the last year's average are over the state's limit of 20 parts per trillion for six PFAS added together. It isn't an order from the state, and the report says so.
- EPA's two public files differ on the status of one violation (Scituate). The report says so and shows it as open.
- From open records on December 30, 2026: the state's PFAS tests for 238 systems, home wells tested for PFAS by town, rivers and lakes in trouble (2022 list, EPA's map), counts of cleanup sites and of land with limits on its use (MassGIS, credited), and dams where a break could kill someone (Army Corps).
- Fish: the state's table, 292 rows, read whole. Only what nobody should eat is in the box at the top. ZIP codes come from the state's stretches on EPA's map and USGS's map (pipeline-ma/ma_fish.py).
- Not in it: the state's lead pipe counts by system, and which cities have combined sewers.

## 2026-12-30 (JOB158): South Carolina added
- Built by pipeline-us/ and pipeline-sc/, not by hand. 559 community water systems.
- Only 46 systems have an outline that was given to EPA. 439 are EPA's estimates, and 74 have none. The order of the systems goes by the people who live inside each outline (2020 Census blocks, pipeline-sc/sc_people.py). The report says what the order means, and where the first one isn't settled.
- No system is tied to a ZIP code by its office's address. 68 rows in pipeline-us/places/by_hand.csv place small systems by the state's own map of public wells, or keep them to their county. In by_hand.py, `untie` now also takes away a tie that rests on a town's name alone.
- 14 systems have advice in a box above the list: 11 for PFAS and 3 for lead. The state has no PFAS limit of its own. The line is ours: PFOA or PFOS averages 12 parts per trillion or more at one place, with "not found" counted as zero. It isn't an order from the state, and the report says so. Each box gives the date of its tests.
- From open records on December 30, 2026: spots with too many germs (2024 list), shellfish waters, and animal farms with a permit (S.C. Department of Environmental Services, credited), and dams where a break could kill someone (Army Corps).
- Fish: the state's table, read whole. It shows no date, and the report says so. Only what nobody should eat is in the box at the top. The state's stricter advice for people who are pregnant or nursing and for children is in the fish section. ZIP codes come from USGS's map (pipeline-sc/sc_fish.py).
- Not in it, and the report says so: a list of boil water notices for the whole state, and a list of lead service lines. We found neither.

## 2026-12-30 (JOB161): Wisconsin added
- Built by pipeline-us/ and pipeline-wi/, not by hand. 1,050 community water systems.
- Only 42 systems have an outline that was given to EPA. 871 are EPA's estimates, and 137 have none. The order of the systems goes by the people who live inside each outline (2020 Census blocks, pipeline-wi/wi_people.py). The report says what the order means, and where the first one isn't settled.
- No system is tied to a ZIP code by its office's address. 43 rows in pipeline-us/places/by_hand.csv place systems by hand, or keep them to their county.
- 8 systems have advice in a box above the list: 4 for PFAS and 4 for lead. The line for PFAS is ours: PFOA or PFOS averages 12 parts per trillion or more at one place, with "not found" counted as zero. It isn't an order from the state, and the report says so. The state's own limits, 4 for each, took effect on July 1, 2026. Two systems over that line in EPA's tests (Kewaskum, Marshfield) have newer state tests under it, so their own records say both and they have no box. Country Vineyard is the same for lead: 15.2 in 2021, and 11 or less in 2024.
- The state's PFAS map puts 38 systems in its group "above the health advisory level in one or more samples" and gives no number. Each of those systems' records quotes the group, with the date we read it. EPA's own numbers stand apart.
- From open records on December 30, 2026: waters with too many germs, lakes with too much algae, and counts of cleanup cases (Wisconsin Department of Natural Resources), and dams where a break could kill someone (Army Corps). The counts of cleanup cases name nobody, and the lines say that some places were reached by pollution from next door.
- Fish: the state's booklet, last revised in November 2026, read whole. Only what nobody should eat is in the box at the top. The stricter advice for people who are pregnant or nursing and for children is in the fish section. ZIP codes come from the waters' shapes (pipeline-wi/wi_fish.py).
- Lead pipes: the state's August 2026 table counts the utility's side and the customer's side. The report says which is which and never adds them.
- Not in it, and the report says so: a list of boil water notices for the whole state, and large farms by ZIP code. We found neither.

## 2026-12-30 (JOB162): Tennessee added
- Built by pipeline-us/ and pipeline-tn/, not by hand. 445 community water systems.
- 426 systems have an outline that was given to EPA, 17 have EPA's estimate and 2 have none. The order of the systems goes by the people who live inside each outline (2020 Census blocks, pipeline-tn/tn_people.py). The report says what the order means, and where the first one isn't settled.
- No system is tied to a ZIP code by its office's address. One row in pipeline-us/places/by_hand.csv keeps a system with no outline to its county.
- 9 systems have advice in a box above the list, all for PFAS. The line is ours: PFOA or PFOS averages 12 parts per trillion or more at one place in EPA's tests of treated water, with "not found" counted as zero. It isn't an order from the state, and the report says so.
- The state's own PFAS samples (2023 to 2025) are of lakes, rivers, springs and wells before treatment. Every line about one says so, and none of them leads to a box. Portland's was the highest (PFOS 230 in October 2024). EPA's four tests of its treated water found neither chemical.
- One status difference between EPA's two files: lindane at Lakeview Utility District West. It shows as open, and the report says that the files differ.
- Boil water notices: the state has a list with a yes or no for 447 systems. On December 30, 2026 none said yes and nearly all were blank. The report says that, and that there may be a notice that isn't on it.
- Lead pipes: the state's count of June 3, 2025. The number of unknown lines always stands beside the known one.
- From open records on December 30, 2026: waters that fail a state standard, counts of cleanup sites, oil and gas wells (Tennessee Department of Environment and Conservation), and dams where a break could kill someone (Army Corps). The cleanup counts name nobody, and say what they lack.
- Fish: the state's list of August 25, 2026. 18 rows where no one should eat some or all fish are in the box at the top. The precautionary advice is in the fish section. The list has no map, so ZIP codes come from the waters' shapes (pipeline-tn/tn_fish.py), and the report says so.
- Oak Ridge (37830): no water system's outline covers more than a small part, so the report doesn't say which one is the main one.
- Not in it, and the report says so: large farms by ZIP code, and state tests of home wells. We found no list we could use.

## 2026-12-30 (JOB163): Rhode Island added
- Built by pipeline-us/ and pipeline-ri/, not by hand. 88 community water systems.
- 30 systems have an outline that was given to EPA, 47 have EPA's estimate and 11 have none. The order of the systems goes by the people who live inside each outline (2020 Census blocks, pipeline-ri/ri_people.py). In 9 ZIP codes the first one isn't settled, and the report says so.
- No system is tied to a ZIP code by its office's address. 17 rows in pipeline-us/places/by_hand.csv take out ties that rested on one, or keep a system with no outline to its county.
- 6 systems have advice in a box above the list, all for lead over 15 in the newest test in EPA's file. Three of them also had PFAS over the state's limit in its table of October 2023. Ladd Center's box goes by county, because no ZIP code can be tied to it. The advice is ours, and every box says so.
- Echo Lake Water District: EPA has a newer lead result, for a period that isn't over (21 parts per billion, 2025 to 2027). The older one (2, 2019 to 2021) is taken out of the app's copy, so the page doesn't show an old low number beside the box (pipeline-ri/ri.py, OLD_LEAD).
- Newport: EPA has two lead results that differ, 27.7 and a newer 4.4. The page shows both, with the city's own report.
- University of Rhode Island: EPA's PFAS tests are older than the filter. The page says so and gives the test of November 10, 2026.
- The state's PFAS table (tests received by October 17, 2023) is one dated line for each system in it. The state's limit is 20 for six added together. The federal limit is 4 for each of two. Every line says which.
- Water notices: the state's list was read on December 30, 2026. Seven were open, none at a system in our list. The report names the kinds of places and links the list.
- From open records: the state's areas where home wells need tests for arsenic, beryllium or PFAS, lakes and streams that don't meet a standard (EPA's copy of the state's 2024 list), and dams where a break could kill someone (Army Corps).
- Fish: the state's table of August 6, 2026 has three rows. ZIP codes come from the waters' shapes (pipeline-ri/ri_fish.py), and the report says so.
- One Superfund site's name in EPA's file starts with a doubled letter (PPICILLO). The app's copy has PICILLO.
- When a Rhode Island or North Carolina system shows on another state's page, the link to its test results now names EPA's site, because that is where it goes.
- Not in it, and the report says so: the state's cleanup list, because it has addresses and no map points.

## 2026-12-30 (JOB165): Colorado added
- Built by pipeline-us/ and pipeline-co/, not by hand. 1,060 community water systems.
- 254 systems have an outline that was given to EPA, 478 have EPA's estimate and 328 have none. The order goes by the people who live inside each outline (2020 Census blocks, pipeline-co/co_people.py). In 82 ZIP codes the first one isn't settled, and the report says so.
- No system is tied to a ZIP code by its office's address alone. 314 systems (93,166 people) are in no ZIP code's list. Each is named by county. Ten rows were added to pipeline-us/places/by_hand.csv.
- 26 systems have advice in a box above the list: two for lead, one for PFAS, one for uranium, 21 for radium and one (Walsh) for nitrate and radium. Ten of them go by county in two boxes, because no ZIP code can be tied to them. The radium and uranium boxes are for violations open now (11 and 1), or over the limit in the newest quarter EPA has, April to June 2026 (10, and Walsh). For radium the advice is the state's own. For uranium, PFAS and Fruitland it is ours, and the box says so.
- EPA's file gives no number for an open radium or uranium violation, and the page says that.
- PFAS: EPA's own tests only, 2023 to 2025. The state's dashboard didn't open, and the page says newer state results may exist.
- Fish: only the state's general table was read. The sheets for 41 lakes and rivers with their own advice were not, and some may say not to eat a fish. fish_list in state.json has no "read" date until someone reads them all.
- Water notices: no statewide list was found. The report says so, and says where to ask.
- From open records: the state's cleanup sites, voluntary cleanups, land with limits and closed landfills, lakes and streams that miss a goal (EPA's copy of the state's 2024 list), and dams where a break could kill someone (Army Corps).
- Not in it, and the report says so: leaking fuel tanks, oil and gas wells, and the state's newest water test file.

## 2026-12-30 (a card and a link for every element and chemical a report names)

### public/data/cards
- New shared cards, in English and Spanish, so every state has them: copper, gross-alpha, other-chemicals (one list for the metals and chemicals with
  no card of their own), and radium, uranium, PFAS and radon. The last four come from state cards, with that state's own parts taken out. A state's
  own file still takes their place. Every number is from EPA's tables of drinking water limits, read 2026-12-30.
- index.json lists them.

### content
- cards-AR/es/fluoride.json and studies.json: the metal radium is "radio (Radium)" in Spanish, so it isn't taken for a radio.

## 2026-12-30 (JOB169): Missouri added
- Built by pipeline-us/ and pipeline-mo/, not by hand. 1,434 community water systems.
- Missouri's data policy asks anyone who uses its data to show this statement, word for word (https://mo.gov/data-policy): "The data made available here has been modified for use from its original source, which is the State of Missouri. THE STATE OF MISSOURI MAKES NO REPRESENTATIONS OR WARRANTY AS TO THE COMPLETENESS, ACCURACY, TIMELINESS, OR CONTENT OF ANY DATA MADE AVAILABLE THROUGH THIS SITE. THE STATE OF MISSOURI EXPRESSLY DISCLAIMS ALL WARRANTIES, WHETHER EXPRESS OR IMPLIED, INCLUDING ANY IMPLIED WARRANTIES OF MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE. The data is subject to change as modifications and updates are complete. It is understood that the information contained in the Web feed is being used at one's own risk."
  It is in the water section of every Missouri report, in the notes of public/data/MO/local-facts.json and local-sites.json, and here. It stays in English in the Spanish report, with a line that says whose words they are.
- 309 systems have an outline that was given to EPA, 946 have EPA's estimate and 179 have none. The order goes by the people who live inside each outline (2020 Census blocks, pipeline-mo/mo_people.py). In 307 of 952 ZIP codes the first one isn't settled, and the report says so.
- No system is tied to a ZIP code by its office's address alone. 145 systems (16,663 people) are in no ZIP code's list.
- Radium, nitrate and the rest: Missouri files a violation with the whole year it averages. pipeline/limits.py only took single quarters, so it missed the one system over the limit in its newest results (MO4061660). It now takes a four-quarter period too, counted by the quarter it ends in. No other state's results changed.
- PFAS: the state's own samples, newest from January 2026. Many are of well water before treatment, and each note says which. A box needs treated water that averages 12 or more at one place: Canton and Vienna. That line is ours.
- Lead: two systems over 15 in their newest test, each with a box: Plattsburg and Cole County district 5. Leonards Mobile Home Park, in no ZIP code, has a note for Jefferson County.
- Boil orders: the state's list, last changed December 1, 2026. It leaves out precautionary notices, and the report says so.
- Fish: every page of the state's list was read (last changed March 2024) and matched to ZIP codes by pipeline-mo/mo_fish.py.
- From open records: permitted animal farms, sinkholes, streams and lakes that miss a goal, and dams.
- Not in it, and the report says so: the state's cleanup sites and fuel tanks (its map asks people to accept terms first), oil and gas wells, and the state's own viewer of newer water tests.

## 2026-12-30 (JOB170): Georgia added
- Built by pipeline-us/ and pipeline-ga/, not by hand. 1,743 community water systems.
- 107 systems have an outline that was given to EPA, 1,268 have EPA's estimate and 368 have none we can use. The order goes by the people who live inside each outline (2020 Census blocks, pipeline-ga/ga_people.py). In 197 of 711 ZIP codes the first one isn't settled, and the report says so.
- No system is tied to a ZIP code by its office's address alone. 268 systems (25,852 people) are in no ZIP code's list. Three of them have a problem and a note for their county: Great Waters (Putnam), Dean Forest Road Trailer Park-North (Chatham) and Pinewood Hills (Oglethorpe).
- 24 rows in pipeline-us/places/by_hand.csv take away places that EPA's file had far from the system.
- Radium, uranium, gross alpha and arsenic: in EPA's file each violation covers one quarter, and its "returned to compliance" date is that quarter's last day. So the report doesn't call one fixed on that word. The newest tests of 35 systems were read by hand on the state's site, Drinking Water Watch. Lexington and Petross Subdivision are over for July to September 2026, and Little River Estates is over for arsenic.
- The shared box for water over a limit is left out for Mount Vernon, Scotland and Buena Vista, because their two newest rounds of tests are under the limit. Each has a line with the numbers and dates.
- Lead: 12 of 1,731 systems have a newest result over 15 in EPA's file. For Gordon and Federated Trust the state's site has a lower number, and both are shown.
- PFAS: EPA's own tests (UCMR 5). A box needs treated water that averages 12 or more at one place: Augusta-Richmond County, LaFayette, Chattooga County, Columbus, Calhoun and Chickamauga. That line is ours.
- Fish: every page of the state's 2023 booklet was read and matched to ZIP codes by pipeline-ga/ga_fish.py.
- From the state's own table: 440 places on its Hazardous Site Inventory (revised July 2026), at the state's own coordinates, with no names. From federal records: dams.
- Fort Gordon's release report is moved from downtown Augusta to the fort, where EPA's own facility record has it (pipeline-us/places/facility_points.csv).
- Not in it, and the report says so: a list of boil notices, the state's PFAS map, fuel tanks, large animal farms and lead pipes by address.

## 2026-12-30 (JOB172): Maine added
- Built by pipeline-us/ and pipeline-me/, not by hand. 386 community water systems.
- 6 systems have an outline that was given to EPA, 260 have EPA's estimate and 120 have none we can use. EPA's file had 20 of the outlines in the wrong town. Rows in pipeline-us/places/by_hand.csv take those away and put the systems in the town that EPA's own record gives.
- 160 of 426 ZIP codes have no water system in the report. Many homes there have their own well, and the report says so. No system is tied to a ZIP code by its office's address alone. 5 systems are in no ZIP code's list, and none of them has an order or an advice box.
- Boil and do-not-drink orders: the state's list, read December 30, 2026 (last changed December 29), matched by the federal system number. Seven systems where people live have a box. 14 schools, campgrounds and other places have a line. An order stays until the list drops it. **Read the list again before every release.**
- PFAS: the state's list of tests, data to June 25, 2026 (374 of the systems are on it). Maine's limit is 20 parts per trillion for six PFAS added together. A box needs treated water at or over 20 for the six, or an average of 12 or more for PFOA or PFOS at one place. The second line is ours.
- Lead: 322 Roosevelt Trail is the only system over 15 in EPA's file.
- Violations are from EPA's file, because the state has no open file of results. It has a search form for samples received this year, which we didn't use.
- Fish: the state's page, read December 30, 2026, matched to ZIP codes by pipeline-me/me_fish.py.
- From the state's own map file: cleanup places, at the state's own coordinates, with what the state says each status means.
- Not in it, and the report says so: lead pipes by address, fuel tanks, and well test results by town.

## 2026-12-30 (JOB173): Florida added
- Built by pipeline-us/ and pipeline-fl/, not by hand. 1,598 community water systems.
- 677 systems have an outline that was given to EPA, 655 have EPA's estimate and 266 have none we can use. pipeline-us/places/by_hand.csv has 70 rows for Florida, each with its reason.
- PFAS: EPA's tests of 2023 to 2025, 394 systems. A box needs an average of 12 or more for PFOA or PFOS at one place in treated water. That line is ours, because Florida has no limit. 62 systems have one. A box says when it rests on one test, and when the system buys water from another one that has PFAS too.
- Lead: four systems over 15 in EPA's file. The largest is Palatka, 16.8 for July to December 2025.
- Violations are from EPA's file. In all 42 rows for nitrate, arsenic, radium, uranium and gross alpha, the "fixed" date is only the last day of the period, and the page says so.
- Boil notices: the state's page is for storms, and its rows were blank when it was opened on December 30, 2026. The page says we couldn't read it.
- Fish: the state's guide of June 2021, read December 30, 2026, matched to ZIP codes by pipeline-fl/fl_fish.py.
- Not in it, and the report says so: the state's own cleanup places, fuel tanks, lead pipes by address, large animal farms, and algae tests.

## 2026-12-30 (JOB174): Vermont added
- Built by pipeline-us/ and pipeline-vt/, not by hand. 404 community water systems.
- 344 systems have an outline that was given to EPA, 42 have EPA's estimate and 18 have none we can use. pipeline-us/places/by_hand.csv has 7 rows for Vermont, each with its reason.
- 73 of 265 ZIP code areas have no water system in the report. The state says about 4 in 10 homes have their own well or spring, and the report says so. 5 systems are in no ZIP code's list, and none of them has an advice box.
- PFAS: Vermont's limits since January 1, 2026 are 4 parts per trillion for PFOA and for PFOS. EPA's file covers 34 of the 404 systems. One box, Mountainside Resort in Stowe, from the four 2026 tests in the state's water search. Ground Truth worked out the averages.
- Lead: six systems over 15 in EPA's file. The state's water search has a newer, lower result for two of them (Killington Gateway I and Snowtree), and both numbers are shown.
- Violations are from EPA's file. In all 46 rows for nitrate, arsenic, uranium and radium, the "fixed" date is only the last day of the period, and the page says so. The newest tests of the systems with one were read by hand in the state's water search on December 30, 2026. **Read them again before release.**
- Boil and do-not-drink notices: the state's list was looked for and not found. The page says so.
- Fish: the state's page, updated November 16, 2026, matched to ZIP codes by pipeline-vt/vt_fish.py.
- Not in it, and the report says so: the state's own cleanup places, spills and fuel tanks, lead pipes by address, and well test results by town.

## 2026-12-30 (JOB175): Maryland added, and Georgia's 211 link fixed
- Built by pipeline-us/ and pipeline-md/, not by hand. 460 community water systems.
- 441 systems have an outline that was given to EPA, 19 have none. EPA's file has the outlines of St. Michaels and Trappe swapped; pipeline-md/md.py swaps them back.
- 106 of 477 ZIP code areas have no water system in the report. 16 systems are in no ZIP code's list, and none of them has an advice box.
- PFAS: Maryland has no limit of its own. EPA's file covers 83 of the 460 systems. 14 boxes, for a place averaging 12 parts per trillion or more of one PFAS in EPA's, the state's or the system's own tests. Many rest on one state test from 2022. That line is Ground Truth's. Elkton West and Myersville have a line and no box: their 2025 reports say the plants with the high tests were shut.
- Lead: three systems over 15 in EPA's file, all old: Steeplechase (2020 to 2022), Cecilton (2018 to 2020) and Smithsburg (1993). Each has a box that says how old it is.
- Violations are from EPA's file. In all 5 rows for arsenic and radium, the "fixed" date is only the last day of the period, and the page says so. The systems' 2025 reports were read on December 30, 2026, and still show numbers over the limit at St. Michaels and Golden Kay Apartments. **Read them again before release.**
- Boil and do-not-drink notices: no statewide list was found. The state's water viewer has a bot check, so it was not read. The page says so.
- Fish: the state's table dated May 18, 2026. All 26 "Avoid" lines for everyone are in, matched to ZIP codes by pipeline-md/md_fish.py.
- Not in it, and the report says so: the state's own cleanup places, spills and fuel tanks, lead pipes by address, and algae results.
- Georgia: the extreme heat and the sewage and septic cards, in both languages, had South Carolina's 211 number, text line and link. They now say to dial 2-1-1 and link to 211.org.

## 2026-12-30 (JOB177): Kansas added
- Built by pipeline-us/ and pipeline-ks/, not by hand. 856 community water systems.
- 773 systems have an outline that was given to EPA, 54 have one EPA worked out, 29 have none.
- 25 of 704 ZIP code areas have no water system in the report. Three systems are in no ZIP code's list, and none of them has an advice box.
- Lead: three systems over 15 in EPA's file: Jefferson County Rural Water District 11 (48.1) and Montgomery County Rural Water District 2C (46.5), both in test periods that end December 31, 2026, and Wilson County Rural Water District 4 (15.4, for 2023).
- PFAS: no state limit was found. EPA's file covers 103 of the 856 systems. One box, Fort Riley's plant, where PFOA averages 14.1 parts per trillion in EPA's two tests. The line of 12 is Ground Truth's.
- Nitrate: 13 systems are over the limit in their newest quarter and get the shared advice.
- Violations are from EPA's file. In all 549 rows for limits, the "fixed" date is only the last day of the period, and the page says so.
- Rush Center (uranium) and Beverly (radium) were over through December 31, 2025, with nothing after. Each has a line that says so.
- Air: Salina's lead area came off EPA's list on December 18, 2025, so no part of Kansas is on it.
- Boil notices: the state has no list that was found, only news releases. The page says so.
- Fish: the state's advice of January 13, 2026, read as a saved page. All seven "not eating" waters are in, matched to ZIP codes by pipeline-ks/ks_fish.py.
- Not in it, and the report says so: the state's own cleanup places and fuel tanks, lead pipes by address, old oil and gas wells, animal feeding places, and algae warnings.

## 2026-12-30 (JOB178): Washington State added
- Built by pipeline-us/ and pipeline-wa/, not by hand. 2,373 community water systems, 64 of them tribal.
- 1,721 systems have an outline that was given to EPA, 415 have one EPA worked out, 237 have none. Twenty outlines that EPA draws in the wrong county were taken off or cut (pipeline-us/places/by_hand.csv).
- 38 of 605 ZIP code areas have no water system in the report. 225 systems are in no ZIP code's list. Six of those have advice, which shows by county.
- Alerts: the state's list, read December 30, 2026, had 64 rows. 32 were matched to a system and 32 show by county. Sumner's notice was lifted by the city on December 21, 2026, though the state still lists it, and the page says both.
- Lead: 17 systems over 15 with a test from 2021 on have a box. Older ones have a dated line that says not to read it as today's number.
- PFAS: the state's results table (changed December 23, 2026). 110 systems average over a state action level at a source not marked out of use. 30 have a box, at an average of 12 or more. The line of 12 is Ground Truth's.
- Violations are from EPA's file. The "fixed" date for nitrate, arsenic and uranium is only the last day of the period, and the page says so. Four systems under a nitrate order have no nitrate violation in EPA's file, and the state's order is shown anyway.
- Air: no part of Washington is on EPA's list of November 30, 2026.
- Fish: ten stretches of water from the state's fact sheets, matched to ZIP codes by pipeline-wa/wa_fish.py. The state's full table isn't copied, because its host's terms don't allow it.
- Not in it, and the report says so: the state's own cleanup places, lead pipes by address, animal feeding places, and algae warnings.

## 2026-12-30 (JOB179): whose record "no violations" is, and what EPA's file misses
- Every line that says a system has no health rule violations now names EPA's file, and is followed by a line saying that it is EPA's copy of what the state reported, runs months behind and can miss some. In Wyoming and for tribal systems the line doesn't speak of a state, because EPA or the tribe oversees them.
- Vermont: the state's yearly reports for 2021 to 2025 list 89 health violations at 38 community systems that EPA's file (October 13, 2026) lacks: 37 for byproducts, 31 over the state's own PFAS limit, 17 for the groundwater rule, 2 for E. coli, 1 coliform and 1 lead rule. They are in water-systems.json as state_reports, made by pipeline-vt/vt_state_reports.py, and stand apart from EPA's.
- The reports don't say if a violation was fixed, and the page says so. Rutland City's row for January to March 2024 is printed twice and counted once. The 2021 report doesn't say what its PFAS rows mean, so they are left out.
- Barton is over the byproduct limit through December 2025, the last quarter reported, so it gets a mark and a step.
- South Dakota: the state's 2025 report counts one nitrate limit violation that EPA's file lacks, and doesn't name the system. The statewide line says so.
- Nevada: the state's 2025 report counts nitrate over the limit (11 mg/L) at Sunset MHP for October to December 2025. EPA's file has the same months as a missed repeat test, so the page showed nothing. It now shows the state's line (pipeline-nv/nv_state_reports.py).

## 2026-12-30 (JOB179, Utah): Utah added
- Built by pipeline-us/ and pipeline-ut/, not by hand. 518 community water systems, 16 of them tribal: 13 on the Navajo Nation and 3 more that EPA checks.
- 475 systems have an outline that was given to EPA, 6 have one EPA worked out, 37 have none.
- 8 of 298 ZIP code areas have no water system in the report. 25 systems are in no ZIP code's list: 16 show by county, and 9 sell water to other systems and have no homes of their own. None of the 25 has an advice box.
- Lead: two systems over 15 in EPA's file: Lynndyl (36, for a period that starts in January 2026) and Wildwood Water LLC (17, from early 2019).
- PFAS: no state limit was found. EPA's file covers 130 of the 518 systems. One box, Hildale and Colorado City, where PFOS averages 13 parts per trillion in EPA's two tests. The line of 12 is Ground Truth's.
- Arsenic: Webb Well Water Users is over the limit in its newest quarter, and Irontown is for gross alpha. Both get the shared advice. Oak Haven has a box of its own, after 18 months over the limit through March 2026.
- Violations are from EPA's file. The "fixed" date for a limit is only the last day of the period, and the page says so. The state's yearly compliance report would not open, so EPA's file was not compared with it.
- Air: EPA's list of November 30, 2026. Parts or all of seven counties are on it for ozone, and Box Elder and Cache came off for fine particles.
- Boil orders: no statewide list was found. The page says so.
- Fish: the state's page, read by eye December 30, 2026. No row tells every adult to eat none. The state's terms allow only whole, unchanged copies, so its rows are not listed. Four places are matched to ZIP codes by pipeline-ut/ut_fish.py.
- Not in it, and the report says so: the state's own PFAS tests, cleanup places and fuel tanks, lead pipes by address, old mines, oil and gas wells, and algae warnings.

## 2026-12-30 (JOB180, New Hampshire): New Hampshire added
- Built by pipeline-us/ and pipeline-nh/, not by hand. 706 community water systems. No script may ask nh.gov or nh.us for anything: those sites answered ours with "Access Denied". What the report says from them comes from pages Jonathan saved on December 30, 2026.
- 690 systems have an outline that was given to EPA, 2 have one EPA worked out, 14 have none and were placed by town. Four pieces and one whole outline drawn in the wrong town were taken out.
- 47 of 247 ZIP code areas have no water system in the report. In only 35 do half the people or more live inside one system's outline. Every system is in some ZIP code's list, so no boxed one is hidden.
- State notices: four were in force on December 30, 2026 (three boil orders, one do-not-drink for nitrate). None is in EPA's list of places where people live all year, so each shows by ZIP code.
- Limits: five systems are over one in their newest quarter and get the shared advice. EPA's file has no uranium violation in the state after December 2025, so four systems over in the second half of 2025 have boxes of their own. So does The Reserve at Snows Brook, for one arsenic result of 390 parts per billion.
- Arsenic: the state's limit is 5, but EPA's file follows the federal 10. The page says a system between 5 and 10 may be missing.
- Lead: 227 of 272 results in EPA's file are over 15, because it mostly holds the high ones. They are never counted for the state. 25 systems over 15 since 2021 have a box, five older ones a dated line.
- PFAS: EPA's file covers 49 of the 706 systems. None averages 12 or more. The state's own four limit numbers were not read on a state page, so they are not printed.
- Fish: the state's sheet dated 2021, matched to ZIP codes by pipeline-nh/nh_fish.py. The page's "PFAS in Fish" part was closed in the saved copy, so the list is marked as not fully read.
- Not in it, and the report says so: the state's PFAS tests, cleanup places, spills and fuel tanks, lead pipes by address, algae warnings and seller rules.

## 2026-12-30 (JOB181, Delaware): Delaware added
- Built by pipeline-us/ and pipeline-de/, not by hand. 204 community water systems. No script may ask a delaware.gov site for anything: the health department's sites refused our reader. What the report says from them comes from pages Jonathan saved.
- 24 systems have an outline that was given to EPA, 141 have one EPA worked out, 39 have none. Three stray pieces of Wilmington's outline were cut, and two systems were placed by hand.
- 5 of 68 ZIP code areas have no water system in the report. In only 29 do half the people or more live inside one system's outline. Seven small systems are in no ZIP code's list. None of the seven has a violation or an advice box.
- PFAS: EPA's file covers 34 of the 204 systems. 13 had at least one sample over 4 parts per trillion, the state's number since January 15, 2026. The state goes by a yearly average and counts no violation until 2029, so the page never says violation. Georgetown averages 12 or more and has a box; the town's own June 2026 report agrees. One of Artesian's 22 places, Newark and Veolia did too, but each has a dated line and no box: Artesian's and Newark's own newer reports (2025 tests) read far lower, and Veolia has opened a filter plant since its tests. The line of 12 is Ground Truth's.
- Lead: one system over 15, Lewes Board of Public Works (21.6, January to June 2026). EPA's October 8, 2026 warning in Lewes is for a child care center with its own water, and is told apart from the city's.
- Limits: Fish Hook is over the nitrate limit in its newest quarter and gets the shared advice. Four more systems have a dated nitrate line, and Evergreen Post Acute one for radium.
- State limits that are stricter than EPA's (PCE, TCE, vinyl chloride, MTBE, nickel, fluoride) can't be seen in EPA's file. The page says so.
- Notices: the state's page holds two, both from August 2020. No public list of boil notices was found. The page says so, and never says there are none.
- Fish: the state's chart, file dated August 27, 2025, all 34 rows read by eye. No row tells everyone to eat none. Waters were matched to ZIP codes by pipeline-de/de_fish.py from Census shapes.
- Not in it, and the report says so: the state's own PFAS tests, the city of New Castle's PFAS number for August 2026 (not read at its source), cleanup places, spills and tanks, lead pipes by address, and seller rules.

## 2026-12-30 (JOB182, Minnesota): Minnesota added
- Built by pipeline-us/ and pipeline-mn/, not by hand. 999 community water systems, 30 of them on tribal land, which EPA checks and not the state. No script may ask the state health department's sites, the state pollution agency's or LakeFinder for anything.
- 950 systems have an outline that was given to EPA, 19 have one EPA worked out, 30 have none. Two were placed by hand.
- 773 of 881 ZIP code areas have a water system in the report. In 349 do half the people or more live inside one system's outline. 22 systems are in no ZIP code's list. None of the 22 has an advice box, and Elbow Lake, on tribal land, has an open violation.
- PFAS: EPA's file covers 197 systems. 16 had at least one sample over 4 parts per trillion. Hastings (18 for PFOA) and Waite Park (19 for PFOS) are over our line of 12 by their own 2025 reports and have a box. Woodbury has a line of its own. Minnesota has guide numbers but no limit systems must meet.
- Lead: seven systems over 15: Faribault, Benson, Waverly, Springfield, Richmond, Hector and City Limits. All have a box.
- Limits: EPA's file has 17 systems over a limit now, mostly for radiation. They get the shared advice. Inver Grove Heights is shown by the city's newer averages, both under the limits. Rosemount's page could not be read, so EPA's file stands.
- Fish: the state's river list of March 2026 and lake table of April 2025 were read in full. Advice for each lake sits only in LakeFinder, which we link to and did not read. The page says so. Waters were matched to ZIP codes by pipeline-mn/mn_fish.py.
- Notices: no public list of boil notices was found. The page says so, and never says there are none.
- Not in it, and the report says so: the state's own PFAS map, LakeFinder, cleanup places, spills and tanks, and Rosemount's and Faribault's own notices.

## 2026-12-30 (JOB183, North Dakota): North Dakota added
- Built by pipeline-us/ and pipeline-nd/, not by hand. 319 community water systems, 14 of them on tribal land, which EPA checks and not the state.
- 36 systems have an outline that was given to EPA, 254 have one EPA worked out, 29 have none. Eight outlines had a piece 10 to 27 miles from the town, and those ties were taken out. About 140 ties come from the ZIP code lists systems gave EPA themselves.
- 363 of 388 ZIP code areas have a water system in the report. In 234 do half the people or more live inside one system's outline. 22 systems are in no ZIP code's list, and none of them has an advice box.
- New in the app: `rank` on a ZIP code's water system, which puts a city's own system first where its outline is far too small (Grand Forks). Fish advice may give a month instead of a day as its date, and the line at the top then says when it was written and that nothing newer was found.
- Lead: one system over 15, Cando at 15.2. It has the state's one advice box. Limits: no system is over one now in EPA's file. PFAS: 40 systems tested, none with PFOA or PFOS.
- Emerado: the state's "Do Not Use" order of June 9, 2026 is on the system's record. It ended June 12, by a news report found on December 31.
- Fish: the state's one guide is from July 2003 and covers mercury only. The whole chart was read by eye.
- Notices: no public list of boil orders was found. The page says so, and never says there are none.
- Not in it, and the report says so: oil and gas wells and their spills, fuel tanks, and the state's cleanup records.

## 2026-12-30 (JOB184, Iowa): Iowa added
- Built by pipeline-us/ and pipeline-ia/, not by hand. 1,083 community water systems, one of them on tribal land (the Meskwaki Settlement), which EPA checks and not the state.
- 35 systems have an outline that was given to EPA, 931 have one EPA worked out, 117 have none. 922 of 970 ZIP code areas have a water system in the report. In 589 do half the people or more live inside one system's outline. 44 systems are in no ZIP code's list, and none of them has an advice box.
- EPA's file has no byproduct violation in Iowa that began after 2021. The state's report for 2025 was compared with it, row by row: ten health violations at community systems are in the report and in neither of EPA's files (Leon 8, Montezuma 1, Autumn Ridge Estates 1). They are shown with the state as the source. Earlier years were not compared, and the page says so.
- New in the app: `notice` on state_reports, for a report that says a notice of violation was sent for each one.
- Boxes from the limits file: Grinnell and Kesslers (radium), McBride Pointe Third (arsenic), Woodlyn Hills (gross alpha). Written by hand, because Iowa files these by the month: nitrate at Dawson and Bristow, nitrite at Schaller. Lead over 15: Bennett 60, Greenwood Acres 25, Victor 18.2, Scranton 17.
- PFAS: 151 systems tested, 7 with a sample over 4 for PFOA or PFOS, the highest 7.2. No average is over the line for a box.
- Fish: two waters with a limit for everyone and one mercury chart for some people. None says eat none for everyone, so nothing is in the green box.
- Not in it, and the report says so: churches, camps and other places with a well of their own, manganese results, boil orders, animal farms, fuel tanks, and the state's cleanup records.

## 2026-12-31: phone numbers checked by calling
- Montana, asbestos: 406-283-2442 answers as the Lincoln County Health Department, so its label says that now.
- Pennsylvania, extreme heat: 215-765-9040 answers as Philadelphia Corporation for Aging. The city opens its Heatline on the same number in a declared heat emergency. The label says both, and links to the city's page.
- Wyoming, flooding and mold: Legal Aid of Wyoming (1-877-432-9955) added, now that someone has called it.
- Pennsylvania, shutoffs: the number for LIHEAP, the state's energy help (1-866-857-7095), added to the line about heat.
- Also right, nothing changed on the page: New York's water supply office (free number), Oglala Sioux water and Ellsworth Air Force Base in South Dakota, the Northern Arapaho Tribe and the Shoshone Utility Organization in Wyoming, Pennsylvania's complaints line, Mulga and Copeland Ferry water in Alabama, and energy bill help in Alabama.
- Not confirmed yet: Mni Waste' Water in South Dakota (605-964-7766), and the Warm Springs tribal water office in Oregon.

## 2026-12-31: last rereading before the release
- Colorado, winter storms: the step on road closures named Montana's road site. It names Colorado's, cotrip.org, now. Every web address and phone number on every state's cards was sorted by state, and this was the only one in the wrong state.
- Columbus, Georgia and Palm Beach County, Florida: the PFAS boxes also give the number for the whole system, from each utility's own report. It is lower than at the one place EPA's tests found high.
- North Dakota, Emerado: news reports say the state's "do not use" order of June 9, 2026 ended on June 12, so the line says that. It said before that we found no report.
- Oregon, wells at rented homes: the rule applies from January 1, 2027, and the wording says so.
- EPA's drinking water file is still the one of October 14, 2026. The lead and violation boxes were compared with EPA's live database.
- Maine: the state's list of water alerts was read again on December 31, 2026, the day it was last changed. The same 21 orders are on it. The boil order at Marshwood Estates in Eliot is now dated December 31, not December 29.
- The lists of orders in Washington, New Hampshire, Massachusetts, Missouri and Rhode Island were read again the same day. Nothing in this report changed.

## 2026-12-31: the level on each violation line, every state
- Asked for ZIP code 19801, where the report said "over the limit" for radium and not by how much. EPA's file has the level, and pipeline/levels.py now copies it, with the limit and the unit, for recent and older violations.
- A level is left out, and the line says so, where EPA's file has no number, no unit, a unit that can't be right, or a number that is too high or not over the limit. Nothing is guessed.
- The limits are in content/violation-limits.json, from EPA's file. Arsenic (50 ppb until 2006) and trihalomethanes (100 ppb until 2002 or 2004) had a higher limit before, and older lines say which one counted.
- California's nitrate from before 2016 stays out: it was counted another way, with a limit of 45, and would read four times too high.
- For limits a state sets itself, the levels come from EPA's Envirofacts, read December 31, 2026.
- The hand-written notes with radium levels in Delaware and at Battleground, Vermont, came out, because the lines say it.

## 2026-12-31: New York, with EPA's records and a notice
- EPA's file is missing many of New York's violations. For 2024 the state's report counts 296 times over a limit at 115 systems that serve homes; EPA's file of October 13, 2026 has 18 at 7. Some of the 296 may be for limits only New York has, so the size of the gap in federal limits isn't settled. Every New York report says so at the top, with links to the state's own lists (records_gap in content/states/NY/state.json). The state was asked for its records on December 31, 2026.
- Until then no New York system reads as clean, in the reports of Connecticut, New Jersey and Pennsylvania either (Forest Park, Veolia Water New York and Blue Ridge Park). The lines say that we can't tell yet. Systems on tribal land keep the usual lines: EPA oversees them.
- 12 lead boxes: every system tied to a ZIP code whose newest lead test in EPA's database is over 15 ppb and ended in 2023 or later (Troy, 110 ppb, January to June 2026). Victor (5,800) and Preble Mobile Home Park (297) are so far from their last results that the box says it may be a mistake. All were compared with EPA's live database on December 31, 2026. Older results over 15, like Ilion's and Herkimer's of 2020, have the usual lead advice and no box.
- 12 PFAS boxes from EPA's file of violations: over the state's limit since July 2025, at 12 ppt or more, and not marked resolved. 2 more from EPA's own tests, for PFNA averaging 12 or more at one place (Locust Valley, Fallsburg). 12 is our line, as in the other states.
- Suffolk County Water Authority and Veolia Water New York have a dated line and no box: they have many wells, and only a few were over.
- Not in a box, because nothing ties them to a ZIP code: Pabst Water District and Yeshiva Kehileth Yakov (PFAS), and N.Y.U. Housing (lead, 15.1 ppb). Reports for their county name them with what's on record.
- The Hudson River fish advice was compared with the state's page as a person saved it on December 31, 2026. Nothing had changed. One line was missing and is in now: no carp or channel catfish between Corinth and South Glens Falls. No script opens health.ny.gov.
- Terms checked December 31, 2026. The state's four data tables are under OPEN-NY's terms (last modified March 8, 2013), which ask for no approval and no credit. New York City's open data has no restrictions on use. The State Health Department's data policy lets people reproduce what it publishes, if they name the Department and the dates and say that it gives no warranty, so every New York report now has a note that does. The policy was read in full as a person saved it on December 31, 2026: the note has its required sentence word for word. It also says that copies may not be changed. Nothing is copied here: the facts are in our own words. The children's lead table is on health.data.ny.gov, which links to the same OPEN-NY terms. The state's environment department (DEC) asks for written permission to use its website's text for anything but education. Nothing of its text is copied: facts are in our own words, with a link.

## 2026-12-31 (which step, on every violation with no level)

### public/data/*/water-systems.json and neighbors.json
- Every violation that isn't of a measured limit now has `s`: which step of the rule it
  was, by the violation code in EPA's file (pulled 2026-12-22). pipeline/levels.py puts it
  there. Asked for the lead and copper violation at Monroe County, New York (14564, code
  58), which had no number and stood above a lead test of 5 ppb.
- What codes 57 to 65 cover is from EPA's "Final State Reporting Requirements for LCRMR",
  Appendix B, October 2001, Table 7. The others follow the names in EPA's own code list.
- The late pipe list and the operator license have none: their names say it.
- Vermont's and Iowa's own reports: `s` on the 22 violations that aren't of a limit.

## 2026-12-31: how a water system's record reads (live that night)
- Each record is in parts with small headings: violations, what this means, lead tests, PFAS tests, more about this system, and who to call. The phone number and the state's lookup moved from the top to the end. Older violations are a list. No figure changed and no line came out.
- New York City's record gives the city's own numbers, 311 and (212) 639-9675, and a link to its yearly water quality report.
- New York's lookup link opens the state's list of broken water rules. The line called it "Latest test results" before.

## 2026-12-31: the lookup link says what it opens
- In 16 states the line said "Latest test results" over a page that has none, or not all of them. It says what the page shows now: Alabama, Arkansas, Colorado, Connecticut, Iowa, Kansas, Minnesota, Missouri, North Carolina, New Hampshire, North Dakota, Pennsylvania, Rhode Island, South Dakota, Utah and Washington.
- Utah's systems, and some in Delaware and Washington, had no lookup line at all, because of how their numbers are written. They have one now.
- Alabama: the link opened a page that only says the state's lookup moved, and the new address didn't answer on December 31, 2026. It goes to EPA's site, ECHO, now.
- Arizona and Nevada: the line has the steps to use the state's lookup, with the names of its menus and links as they were on December 31, 2026. Arizona's also says what A and P mean in the germ results.

## 2026-12-31: who writes the data center cards, and the sites tied to Anthropic
- Claude writes the cards, and Anthropic, the company that makes Claude, uses data centers. Every state's data center card says so now, and names the sites there that are tied to Anthropic, or says that we looked on December 31, 2026 and found none.
- The sites are in content/anthropic-data-centers.json, each with who said it, the date, a link, and whether it is confirmed. Reports near one name it in the open part. Before, some reports said the volunteer map showed no data centers, right above a card that named one.
- The rules for every state and every company are in content/DATA-CENTER-RULES.md.

## 2026-12-31: other companies' data centers, with a source for each
- 75 sites and plans in 21 states, in content/data-centers.json: 31 confirmed by the company, a partner or a public record, and 44 that only news or another outside source reports. Each has who said it, the date, a link, and if it is running, being built, planned or paused. Before, they were sentences in the cards and local notes.
- Corrected:
  - Montgomery, Alabama (Meta): the card said it runs. Meta says work began in 2024, and a tracker lists it as still being built.
  - Columbiana, Alabama (Digi Power X): the card said it runs. On December 15, 2026 the company said its first customer could start moving in, with about six weeks of setup and testing to go.
  - Kuna, Idaho (Meta): the card and the local note said it was being built. It started running on September 3, 2026, a news report says.
  - Mount Pleasant and Port Washington, Wisconsin: the card said both were planned. Microsoft's first one in Mount Pleasant is running, and Port Washington is being built.
  - Cheyenne, Wyoming: the card and the local note said Project Jade was planned. It is called Project Tembo now, and it is being built.
  - Town of Alabama, New York: the card said a lawsuit was filed in July 2026. The one we could confirm is from July 2025. That plan was dropped, and a bigger one came back in December 2025.
- Taken out, because the plan ended: Oldham County, Kentucky (the company withdrew it in July 2025) and Butte, Montana (news reports say the company backed out for now in 2026).
- Taken out, because we couldn't open or find a source on December 31, 2026:
  - Mississippi: "seven campuses being built, worth over $55 billion", and that Amazon's site in Canton is running. The sentences on xAI's gas turbines and two more buildings in Southaven came out too. Southaven, and Amazon's sites in Madison County, are in the list of sites tied to Anthropic.
  - Alabama: smaller data centers in Huntsville, Birmingham and Montgomery, and for Project Marvel in Bessemer, "18 buildings" and that the company said it would go ahead.
  - Pennsylvania: about 8,000 acres for four developments in Salem Township.
- California: the card said the city of Santa Clara has about 55 to 60. It says 60 now, from a KQED report of September 2026.
- New Jersey: the neighbors' complaint of a hum in Vineland came off the card. It is still in the local note, with its link.
- Not reopened: counts and local pauses elsewhere on the cards. Nobody has proofread the Spanish yet.

## 2026-12-31: a preview for links to the site
- The front page has a title, a description and a picture (public/link-preview.png) for apps that show a preview of a link. The picture is on our own site. It has no state count and no place's results.

## 2027-01-01: Oregon's boil and do-not-drink notices, read again
- public/data/OR/local-facts.json: read from the state's page (yourwater.oregon.gov/advisories.php) on January 1, 2027. It had 31 open notices. Ours were from December 27, 2026.
- Seven were missing and are in: Parkdale Water Company, Laurelwood Water Association, Hiland WC - Illahe Golf Club Estates, Twin Cedars MHP, Oneys Restaurant, Sportsmans Paradise Motel, Whaleshead Beach Resort. Four of them cover only part of the system. The state's map layer, which we read before, leaves those out.
- Five are no longer on the list: City of Rainier, Hiland WC - Lombard, Cedar Tree Mobile Home Park, Shaniko Water System, Wilderville Country Store. The report says that the list no longer has them, not that the notice ended, because we didn't see the state say so.
- Every other line of the file is as it was. Made by pipeline-coast/or_notices.py.

## 2027-01-01: water advice read again
- Acorn Acres, Illinois (IL1590220): the box said 152.8 parts per billion of lead from 2019 and "nothing newer". The state's Drinking Water Watch has two newer rounds, July to December 2019 and January to June 2020, both 0. Our search had left the dates blank, and the site then shows only the last two years. The box is gone, and the system's record gives both numbers with their dates. That line stands first in the record. The page used to say "the newest lead tests on record are from" a year; it now says "in EPA's file", because a state can have newer ones.
- Morton Grove, Illinois (IL0311950): the state has a newer round, 13.9 for July to December 2026. The two before it were 17.6 and 17.4, over the action level, so the box stays and says so. EPA's file still has 17.4, and water-systems.json keeps it with its date.
- Vernon Green Nursing Home, Vermont (VT0005532): all four gross alpha tests of 2026 are in, from the state's water search. They are the kind with radon and uranium left out, which is what the limit counts. The average, about 16.1, is our own math, and the line says so.
- Cedar Springs, Idaho (ID1090101): state page opened by hand January 1, 2027. E. coli was found on September 18, 2026 as well as June 29. The box had called September "other germs". The advice is the same. The state's page also lists a lab or method error for an E. coli test; it doesn't say which test.
- tools/notice-checker: the water sites of Idaho (dww.deq.idaho.gov) and Georgia (gadrinkingwater.net) bar scripts in their robots files, so they are on the list it never reads.

## 2027-01-01: newer state results listed with the tests they belong to

- New files `content/states/XX/tests.json` (16 states, 197 water systems): test results our own notes already gave that
  are newer than what EPA's file has of the same kind. Each has its date, its source and whether the average is ours.
  `scripts/states.mjs` checks them and puts them in `public/data/local/XX.json`. Every number is also in the system's
  note, in both languages (`tests/newer.test.ts`). EPA's older figure stays under them, with its date.
- Illinois notes: seven lead notes and five radium notes now give the test's date, and the 2026 averages say they are for
  2026. Two notes, for IL0190350 and IL1195450, named the wrong chemical: EPA's violations there are for haloacetic
  acids, so they now give that chemical's 2026 average (about 50 and 34 ppb, limit 60) in place of trihalomethanes.
- Idaho: King Hill (ID4200026) has arsenic at 12.3 ppb on December 21, 2026, read by the owner by hand on the state's
  site. Mission Creek (ID1110019): all 25 filter-tap samples of December 3 to 9 were under 1 ppb
  (it said 22), and one of November 18 was 1.6, also read by hand. It also gives its wells'
  results of August 2026 (73.3 and 73.7 ppb), which our saved pages had.
