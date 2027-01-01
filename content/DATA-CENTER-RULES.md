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
Sites tied to Anthropic are in `content/anthropic-data-centers.json`, every other company's in `content/data-centers.json`. Both show in the open part of
reports near them and on the state's data center card. To name a site, add it there, never only as a sentence in a card.

| Rule | How |
|---|---|
| 1, 2, 3, 8 | `tests/maker.test.ts`, for both lists. A source with `read: true` has no date of its own: the date is the day we read it |
| 4 | `tests/maker.test.ts`, for both lists and every ZIP code area in the site's county or within 10 miles of its town |
| 5 | `tests/maker.test.ts`, for every state |
| 6 | `tests/maker.test.ts` checks that both lists follow the same rules and that every card has the part on Anthropic. A person has to judge the wording |
| 7 | `scripts/check-data.mjs` stops a release when either `checked` is more than 30 days old. That someone really looked, a test can't tell |

Not in the lists: states whose cards say we didn't look for plans, and smaller sites that only the volunteer map shows.
