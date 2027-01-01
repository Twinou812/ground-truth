# Rules for naming a data center

They hold for every state, every company, and both languages.

1. **Source and date.** Every site has a source link and the date we looked.
2. **Confirmed or not.** A site is *confirmed* only when the company, a partner or a public record says so. News alone is *reported*. What a writer
   thinks is a *guess*, and we call it one. *Talks* means the company says it is talking and has signed nothing. All but the first are shown as "not confirmed".
3. **Running or not.** Every site says if it is running, being built, planned or paused, or that we don't know.
4. **Never "none" beside one we name.** Where one of our own cards names a site near a place, the open part of that place's report names it too.
   It is matched by county or town, only as closely as the source gives the place. We say how, and never make up a distance.
5. **"None found" has a date, and isn't proof.** The line says so.
6. **Every company the same.** Anthropic's ties are always shown, because Claude, which Anthropic makes, writes the cards.
7. **Look again before each release**, in every state, then change `checked`.
8. **Show what an unconfirmed claim rests on.** Anything that is not confirmed, or not there yet, names who reported it and when, with a link right
   next to the claim, in the open line and in the card. With no source to name and link, the claim doesn't go in.

## Where each one is checked
| Rule | Sites tied to Anthropic (`content/anthropic-data-centers.json`) | Other companies' sites (sentences in the cards and state notes) |
|---|---|---|
| 1, 2, 3, 8 | `tests/maker.test.ts` | Not checked yet: they are plain sentences, with no list a test can read |
| 4 | `tests/maker.test.ts`, for every ZIP code area in the site's county or within 10 miles of its town | A pointer only: the open part says that the card names a site or plan in the county, for the counties in `content/data-center-mentions.json` (`tests/maker.test.ts`). Add a county there when a card names a site in it |
| 5 | `tests/maker.test.ts`, for every state | The same line |
| 6 | Every state's card has the part on Anthropic: `tests/maker.test.ts` | A person has to judge the rest |
| 7 | `scripts/check-data.mjs` stops a release when `checked` is more than 30 days old. That someone really looked, a test can't tell | A person has to do it |
