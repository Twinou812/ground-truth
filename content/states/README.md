# Adding a state

A state is files, not code. `scripts/states.mjs` turns them into what the app reads, before every build and test, and stops
with a plain message when one is wrong. `scripts/check-data.mjs` (part of `npm run release`) refuses a state that isn't ready.

| File | What it holds |
|---|---|
| `content/states/XX/state.json` | On or off, and the settings below |
| `content/states/XX/words.json` | `{ "en": {...}, "es": {...} }`: lines only this state says differently. The names are the ones in `src/lib/i18n.ts` |
| `content/states/XX/studies.json` | `{ "rows": [...] }`: studies done there (Texas, Louisiana and New Mexico are in `content/studies.json`) |
| `content/cards-XX/`, `content/cards-XX/es/` | Science cards. For a card in `public/data/cards`, only the fields that differ. For any other id, a whole card |
| `public/data/XX/` | The data, from `pipeline-us/` |

## state.json
- `on`: true to offer the state. Everything can be in place, and tested with `NEXT_PUBLIC_STATES=XX npm run release`, before this is true.
- `map`: `rotate` (degrees west) and two `parallels` to draw it with. Leave it out and the state's own outline decides.
- `zip3`: the first three digits of its ZIP codes, as ranges. `content/zip-state.json` holds every state's, and wins; `zips` below wins over both.
- `zips`: single ZIP codes in this state that its ranges miss.
- `water_lookup`: the state's page for any water system's test results. If the page shows something else, such as broken rules, a map or a yearly report, `words.json` has to say so with `water_tests_before`, `water_tests_link` and `water_tests_after`, in both languages.
- `water_office`: the state's drinking water office, for a system with no phone number of its own in the report: `phone` and, if there is one,
  `free` (toll-free), ten digits each and read on the office's own page, never a person's line. `en` and `es` follow "call" and "llame": "the ...", "al ..." or "a la ...".
- `links`: `boil`, `radon`, `pfas`: the state's own pages. The report shows each only when it's here.
- `well_ask`: counties where a well test should also look for `arsenic`, `uranium` or `fluoride`, for a state whose usual test leaves them out. Its `act_well_test` line then has `{also}` where that sentence goes. What nearby tests point to is added by itself.
- `own_place_only`: numbers of water systems that serve one place only, like a base or a park's headquarters. A place that no system is matched to lists its county's, but never these.
- `notes`: lines for one part of the report, with `section` (water, well, nearby, home, safe, climate, air, moving, fish), `en`, `es`, and if
  they are only for some places, `counties` or `zips`, or `not_counties` for everywhere else. `url` adds a link, `link` its words.
  `systems` (water system numbers) puts the line inside the record of each of these, wherever it is listed, and nowhere else. `heading` is
  for advice on what to drink in a water note: the line stands in a box above the list of systems, under a heading that says whom it is for.
  When that advice is in force now, give the note an `action` with priority -1, so it leads the things to do. `systems` in the action keeps it to
  places that list one of these water systems.
  A note with a heading must say which water systems it names, in `about` or in its action's `systems`. Each of them is marked "Worth a closer look"
  wherever it is listed, and the box stands above every list that has one. `advice: true` on a note with `systems` does the same for advice that stands
  only in the record. `basis` finishes "The advice above comes from ...", for a system with no violations in EPA's file.
  Everything on eating what you catch stands in section `fish`. `fish` on such a note also puts one short line in the green box: only advice to everyone to eat no fish at all from a water,
  or none of a named kind, never "eat less often" and never advice for some people only. `as_of` is the day we last saw it at the note's `url`; each entry in
  `none` has `what`, `from` (in Spanish with its "de"), `zips` where the note itself covers more, and `short` for a long list of kinds. A group in
  local-sites.json does the same with `fish_as_of` and a `fish` on each place. See src/lib/fish.ts.
  A system from the next state brings that state's notes on it (`scripts/states.mjs`).
- `some_none: true` on a fish line: some people (like children) are told to eat none of a fish from a water here, but not everyone. The closed section then says so instead of "No match".
- `records_gap`: only for a state whose violations EPA's file mostly lacks (New York). `heading` and the text stand at the top of every report, `links` go to the state's own lists, `asked` is the day we asked the state. While it's there, none of that state's systems reads as clean, in the state next door either: the lines that say "nothing on record" say that we can't tell yet. Take it out once the state's records are in.
- `fish_list`: every state has one. `url` is its own fish advice. `read` is the day we read all of it for waters where nobody should eat a fish: leave it out until
  then, and the report says we haven't checked. `miles` when its waters are matched by distance and not by the ZIP code areas they touch.
- `must_have`: what a data refresh must not lose: `tribal` (system numbers), `towns` ([system, ZIP code]), `files`, `mines`.

Naming a data center, in a card or a note? The rules are in `content/DATA-CENTER-RULES.md`.

## words.json: write at least these for a new state
`water_tests_link`, `boil_notices_note`, `act_well_test`, `act_lead_paint`, `act_tri`, `moving_flood`, and with a radon card
`radon_intro` and `act_radon`. With oil and gas wells or old mines, `who_oilgas` and `who_uranium`. `{state}` in any line is the
state's name. Where counties aren't called counties, the data's county names
should say what they are ("Fairbanks North Star Borough", "Baltimore city"), and the app then adds nothing.

## Data only some states have
The app looks for these in `public/data/XX/` and says nothing about them when they aren't there:
`fires.json`, `lands.json`, `lands-shapes.json`, `oil-gas.json`, `oil-gas-points.json`, `water-grades.json`, and three that any
state can use (shapes in `src/lib/types.ts`):
- `local-sites.json`: places on a state's map, listed when they're close, like mine waste piles.
- `neighbors.json`: water systems from across the state line that serve part of a ZIP code here (made by `pipeline-us/neighbors.py`).
- `local-facts.json`: a number for each ZIP code from the state's records, like old wells left open.

After a state's `water-systems.json` and `neighbors.json` are in `public/data/XX/`, or are made again, run `pipeline/older.py` for it (see
`pipeline/README.md`): it adds the water violations from before the five years a report lists. The release check stops without it.
Then run `pipeline-us/by_hand.py public/data XX --write`: it ties the few systems that were placed by hand from their sources, where EPA's map doesn't show them.
Then run `pipeline/lead.py public/data XX --write`: it picks each system's newest lead test, also from a test period that isn't over yet. The release check stops without it.
Then run `pipeline/rule500.py`: it adds the violations that EPA's download leaves out, like New York's own PFOA limit.
Then run `pipeline/limits.py public/data XX --write`: it marks the systems over a limit for nitrate, arsenic, uranium, radium or gross alpha, so the report says what to drink. The release check stops without it.

After its `zcta-hazards.json` is there, or is made again, run `pipeline-us/risk_by_people.py public/data XX --write` for it, so FEMA's heat, flood and fire
ratings come from where people live. `npm run build` stops for a live state without it.

`oil-gas.json` can name counties the state keeps no records for in `meta.unknown_counties`; the report then says nothing there
instead of "none". A ZIP code area that lies on both sides of such a county's line has a row for the wells on the other side, and
`meta.unknown_zips` (`{"74003": "Osage"}`) says so: every ZIP code area with 1% or more of its land in that county, whatever
county it is named for. The report then says that the count is only for the part outside.

A file that is honestly empty says why in `meta.none`, or the release check stops.
