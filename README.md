# Ground Truth

A free, private, plain-language report on what's in your water, air and ground,
in English and Spanish. Type a ZIP code or tap the map. No ads, no tracking,
no account. Texas, Louisiana, New Mexico, Oklahoma, Alaska, Arizona, Arkansas, West Virginia, Oregon, Nevada, Kentucky, California, New York, Mississippi, South Dakota, Alabama, Wyoming, Pennsylvania, North Carolina, Connecticut, Idaho, New Jersey, Montana, Ohio, Illinois, Massachusetts, South Carolina, Wisconsin, Tennessee, Rhode Island, Colorado, Missouri, Georgia, Maine, Florida, Vermont, Maryland, Kansas, Washington State, Utah, New Hampshire, Delaware, Minnesota, North Dakota and Iowa.

Live at https://ground-truth.onthehousesoftware.com

Claude proposed it. A person steered it.

## How it keeps people private

- The browser downloads the whole state's data at once (`public/data/TX/` for Texas) and
  looks up the ZIP or map pin on the phone. The server can see which state's files are asked for,
  never the ZIP code or the spot.
- No third-party scripts, fonts, map tiles or analytics. A Content Security
  Policy allows only this site (`src/app/layout.tsx`).
- The language and light/dark choices are saved in the phone's own storage, and so are the site's own pages
  (`public/sw.js`), so it opens with a weak signal. A state's data is saved only when the person presses
  the button to save it (`src/lib/saved.ts`), and they can remove it.
- The Back button goes one step back and leaves the app only from the first page (`src/lib/steps.ts`). The browser's
  history holds a made-up number for each step, never the place. `tests/smoke-back.cjs` checks it in a real browser.

## Run it

```
npm install
npm run counties TX # draws county outlines from the Census atlas package, any state or territory
npm run sample   # made-up test data, shows a "Sample data" banner
npm run dev
npm test         # lookup, wording, real-data and offline tests
npm run release  # refuses to build if any sample data is still in public/data
```

Optional page check (needs jsdom, not installed by default, and the built
site served on port 8765): `JSDOM_PATH=/path/to/jsdom node tests/smoke-town.cjs`. `tests/smoke-links.cjs 8765` reads every
section, with every fold and card open, and fails when a line names an element or chemical with no short form or no link to its card. `tests/print-report.cjs` writes reports out as text. `npx jiti tests/other-states.test.ts` fails when a card carries another state's facts: the same count, place, price, phone or state-law sentence in two states that nobody has read yet, or a count that isn't the state's own.

The output is a static site in `out/`, ready for any plain web host.

## Data

Real data files are built from free public records (EPA, TCEQ, TWDB, the Louisiana Department of Health,
the Water Quality Portal, USGS, FEMA, Census and others; each file's `meta` block lists them) by the scripts
in `pipeline/`, `pipeline-la/` and `pipeline-nm/`, and from Oklahoma on by `pipeline-us/` (one build for any state) with a small
folder for what only that state has (`pipeline-ok/`, `pipeline-akaz/` for Alaska and Arizona, and `pipeline-local/` for Arkansas, West Virginia and Mississippi). They're copied into `public/data/XX/`.
EPA numbers tribal water systems without the state's letters. For Texas and Louisiana `pipeline/add_tribal.py` adds them (the list,
and how each one was tied to its ZIP code, is `pipeline/tribal_systems.csv`); for New Mexico see `pipeline-nm/README.md`.
EPA's service map leaves some systems out. `pipeline/add_by_town.py` ties a city's own to its ZIP code by the city in its name
(in New Mexico also by the town in EPA's record); the rest are named in the report as systems we can't place.
The build offers every state that is turned on; set `NEXT_PUBLIC_STATES=TX` to build Texas alone.
Louisiana's water system grades are the Louisiana Department of Health's own,
and LDH says a low grade doesn't by itself mean the water is unsafe. The date each source was
pulled is shown on the About page.
The file shapes are in `src/lib/types.ts`. Every file carries a `meta` block
with its sources and the date they were pulled.

## Add a state

No code changes: `content/states/README.md` says which files a state needs. The release check refuses a state whose
cards would send people to another state's offices.

## Science cards

Science cards live in `public/data/cards/`. Every health claim has a source and
a certainty label. The cards were written with AI from the sources they link to, and a person hasn't checked them all yet.

The Spanish was translated with AI and checked by separate automated passes
(plain Latin American Spanish, facts matching the English, and translation
back to English). The site says so until a native speaker has read it.

## Not advice

Ground Truth is general information from public records and published research.
It isn't medical or legal advice.

## License

MIT. See `LICENSE`. Reuse it, change it, and bring it to your own state.

The MIT license covers the code only. The data files in `public/data` keep their own terms from each source (listed in each file's `meta` and on the About page). Data center locations are © OpenStreetMap contributors, available under the Open Database License (https://www.openstreetmap.org/copyright). This product uses the Federal Emergency Management Agency's OpenFEMA API, but is not endorsed by FEMA. Ground Truth is an independent project and is not endorsed by any government agency.
