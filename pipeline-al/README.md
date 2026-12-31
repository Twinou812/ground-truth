# Alabama's own layers

`al.py fetch`, then `build`, then `check`, from the project folder with `.venv/bin/python -B -I`. It runs after the shared build has made site-data/AL/site/, and writes four files into local-out/AL. The download, the outlines and the ZIP code finder are pipeline-local/local.py's.

- **Wells:** the State Oil and Gas Board's online map. Counted: Producing, Active, Temporarily Abandoned, Shut In. Left out: Plugged and Abandoned, Dry and Abandoned, Permitted Well, Undesignated, and water wells. Told apart, not counted: Converted, Plugged Back, Released Jurisdiction, Regulatory Change, Abandoned. The map has no key to its words and none was found, so the report says so. One hole is one API number at one place.
- **Coal seam wells:** how many of the counted ones are "Coal Bed Methane".
- **Orphan wells:** the U.S. Geological Survey's list of documented ones, 31 in Alabama.
- **Dams:** the National Inventory of Dams, the Department of Transportation's open copy, code 4 = high hazard (228). The layer has no key to its codes: 4 was matched to "high" by the count that a news report gives (Inside Climate News, December 21, 2026).

Never ask these layers for well names, operators, comments, dam names, owners or designers: small wells and dams often carry a family's name.
Not used: the Surface Mining Commission's permit map (its terms forbid passing it on), and ADEM's map server (it didn't answer in December 2026).
Terms: the well map has none written on it. Asking the Board is on the list of calls.
