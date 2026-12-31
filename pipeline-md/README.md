# pipeline-md: Maryland's own records

Run from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/MD/site/.

| Script | What it does |
|---|---|
| md.py | `fetch` downloads the open records into data/raw, `build` makes the local files, `check` counts everything a second way, `app <public/data folder>` copies the state into the app. Its `swap()` puts right two outlines that EPA's file has the wrong way round: St. Michaels and Trappe |
| md_people.py | `count` counts the people of each ZIP area inside each water system's outline (2020 Census blocks), `write` puts the shares into zcta-water.json. **Run `write` on site-data/MD/site after every rebuild** |
| md_names.py | writes out the short words in the systems' names, in the app's copy only. **Run it with `--write` after every `app`** |
| md_fish.py | matches the state's fish advice to ZIP codes (fish-zips.json) |
| ky_tools.py, akaz_tools.py | shared helpers, copies of the ones used for Kentucky, Alaska and Arizona |
| test_md.py | tests on made-up rows; no network |

After `app`: pipeline/older.py, the 500-foot rule, pipeline-us/risk_by_people.py, pipeline-us/by_hand.py, then md_names.py, then `pipeline/lead.py` and `pipeline/limits.py` last.

- **Read again before every release,** in each system's yearly report (https://mde.maryland.gov/programs/water/water_supply/ConsumerConfidenceReports/Pages/index.aspx): St. Michaels (MD0200006, arsenic), Golden Kay Apartments (MD0070202, radium), lead at Steeplechase (MD0220010), Cecilton (MD0070004) and Smithsburg (MD0210018), and PFAS at Thurmont (MD0100023), Elkton (MD0070011), Mount Airy (MD0060007), Mount Saint Mary's (MD0100019), West Nottingham Academy (MD0070204), Naylor Mill (MD0220221), Boh-Nak (MD0220218), Twin Arch (MD0060218), Queens Castle (MD0120213), Woodbine Village (MD0060203), Darlington (MD0120214), Lakeside Vista (MD0120014), Swan Harbour Dell (MD0120215) and Mayo Center (MD1021462). Then Myersville (MD0100020) and Elkton West (MD0070015): their high tests came from plants that are shut, so check that they still are.
- **Look for a plant that was shut or got a filter** before you box a system. The state's PFAS table shows what was found in 2020 to 2025, not what runs today.
- **The state's water viewer** (https://mddwv.gecsws.com) has a bot check. Don't script it. The page links to it and says nothing about what it holds.
- **The boil list.** No statewide list was found. The page says so. It must never read as "there are none".
- **What to drink.** The state's words cover only radium and gross alpha, for home wells in northern Anne Arundel County, from about 1999. Everything else is our advice, and the page says so.
- **ZIP codes are weak here.** 106 of 477 ZIP code areas have no water system in the report. The page sends people to a map pin.
- **Fish.** The match with ZIP codes is Ground Truth's work. "Avoid" lines only for women and children stay in the fish section.
- **Reuse.** The state's pages neither allow nor forbid copying. The report restates facts with their source and date.
