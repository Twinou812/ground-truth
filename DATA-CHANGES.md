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
- Not replaced: the 2014 report on tap water after the Elk River spill (content/states/WV/studies.json). The state's site no longer has it. No figure changed.

## 2026-12-29: fish nobody should eat, in a section of its own
- "Fish you catch" stands after the sections on drinking water. It names the waters where the state tells everyone to eat no fish, or none of a kind, and one short line in the green box points to it. "Eat less often" limits, and advice for some people only, are not matched to ZIP codes: the section says they exist and links to the state's list.
- Read on December 29, 2026: the lists of Texas (15 waters), Louisiana (5), Arkansas (15), Oklahoma (10) and Arizona. Which ZIP code areas each water touches was worked out from USGS maps of rivers and lakes, and from Louisiana's own map of its advisories. A river counts with 400 meters or more in the area or within 100 meters of it, a lake with 2 hectares.
- New Mexico, Alaska and West Virginia: their lists could not be opened, so the report says they haven't been checked (`fish_list` in content/states/XX/state.json).
- Arizona, public/data/AZ/local-sites.json: both fish lists moved to the new section, and the list of fish nobody should eat names the fish. The point of Tonto Creek near Roosevelt Lake went to the "eat less" list: the state sets a limit on carp there, and its do-not-eat advice is for smallmouth bass farther up the creek.

## 2026-12-29: where EPA's two files give a violation another status
- For four violations EPA's big download says "Unaddressed" and EPA's Envirofacts says "Known", with the same number and dates. Both mean that it isn't resolved. The record of each system now says so: AZ0413069, AZ0415220 and AZ0415373 (nitrate) and NM3505226 (nitrate and nitrite). `differs` in water-systems.json has them, from pipeline/status-differences.json. No count changed.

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

## 2026-12-30 (a card and a link for every element and chemical a report names)

### public/data/cards
- New shared cards, in English and Spanish, so every state has them: copper, gross-alpha, other-chemicals (one list for the metals and chemicals with
  no card of their own), and radium, uranium, PFAS and radon. The last four come from state cards, with that state's own parts taken out. A state's
  own file still takes their place. Every number is from EPA's tables of drinking water limits, read 2026-12-30.
- index.json lists them.

### content
- cards-AR/es/fluoride.json and studies.json: the metal radium is "radio (Radium)" in Spanish, so it isn't taken for a radio.
