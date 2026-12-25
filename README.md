# Ground Truth

A free, private, plain-language report on what's in your water, air and ground,
in English and Spanish. Type a ZIP code or tap the map. No ads, no tracking,
no account. Texas, Louisiana and New Mexico.

Live at https://ground-truth.onthehousesoftware.com

Claude proposed it. A person steered it.

## How it keeps people private

- The browser downloads the whole state's data at once (`public/data/TX/` or `public/data/LA/`) and
  looks up the ZIP or map pin on the phone. The server never learns the place.
- No third-party scripts, fonts, map tiles or analytics. A Content Security
  Policy allows only this site (`src/app/layout.tsx`).
- Only the language and light/dark choices are saved, in the phone's own storage.

## Run it

```
npm install
npm run counties # draws Texas county outlines from the Census atlas package
npm run sample   # made-up test data, shows a "Sample data" banner
npm run dev
npm test         # lookup and action tests on the sample data
npm run release  # refuses to build if any sample data is still in public/data
```

Optional page check (needs jsdom, not installed by default, and the built
site served on port 8765): `JSDOM_PATH=/path/to/jsdom node tests/smoke-town.cjs`.

The output is a static site in `out/`, ready for any plain web host.

## Data

Real data files are built from free public records (EPA, TCEQ, TWDB, the Louisiana Department of Health,
the Water Quality Portal, USGS, FEMA, Census and others; each file's `meta` block lists them) by the scripts
in `pipeline/`, and copied into `public/data/TX/`, `public/data/LA/` and `public/data/NM/`.
EPA numbers tribal water systems without the state's letters. For Texas and Louisiana `pipeline/add_tribal.py` adds them (the list,
and how each one was tied to its ZIP code, is `pipeline/tribal_systems.csv`); for New Mexico see `pipeline-nm/README.md`.
EPA's service map leaves some systems out. `pipeline/add_by_town.py` ties a city's own to its ZIP code by the city in its name
(in New Mexico also by the town in EPA's record); the rest are named in the report as systems we can't place.
The build offers every state; set `NEXT_PUBLIC_STATES=TX` to build Texas alone.
Louisiana's water system grades are the Louisiana Department of Health's own,
and LDH says a low grade doesn't by itself mean the water is unsafe. The date each source was
pulled is shown on the About page.
The file shapes are in `src/lib/types.ts`. Every file carries a `meta` block
with its sources and the date they were pulled.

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
