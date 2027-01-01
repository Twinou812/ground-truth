# The notice checker
Boil, do-not-drink and fish notices change any day. This script reads the official pages behind the ones in the live app, and writes a report of what differs. Plain rules, no AI, only Python's own library.
```
python3 -I tools/notice-checker/checker.py A_FOLDER_OUTSIDE_THE_REPO     # about 70 seconds. Exit code 0: nothing. 1: look at the report. 2: the checker failed
python3 -I tools/notice-checker/checker.py A_FOLDER --site http://...    # the same against a preview
python3 -I tools/notice-checker/test_checker.py                          # its rules on made-up pages, no internet
```
## Its rules
- **It only reports.** It reads the live site like any visitor and has no way to change the app. A person reads the state's page and makes the change, and it goes live like any other.
- **A page that isn't reached is "not reached", never "no notice".** An empty list, a list that lost more than half its rows, a new column, a new kind of notice or a date it can't read is a doubt. Then nothing on that page is compared.
- **Names are never guessed.** The state's system number counts first. Without one, the whole name has to be in the app's line. Pairs that a person has compared are in `names.json`.
- **Gone from the list is not ended.** The report says only that the list doesn't show it.
- **A site that says no isn't asked again.** `never_script` in `sources.json` has the sites that refuse scripts or bar them in their terms. A new refusal goes in `refused.json` in the folder, and the page goes to the part to open by hand. It follows each site's robots.txt.
- **A notice in the app that nothing here checks is a doubt,** so a new state can't be forgotten. Raise `live_states` when a state goes live.
- **Every run is kept:** the lists as they came, what was read, the report, and a line in `log.txt`. To undo a run, delete its folder.

## What it can't do
- It can't read the lists under "hand" in `sources.json`. Alaska and Maine have the most lines in the app of those.
- For Massachusetts it names every other place on the list, and a person decides whether people live there.
- For fish lists it only tells that a page or file changed, not which fish. Many states' fish pages can't be read by a script at all.
