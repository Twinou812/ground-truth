# New York's own records
`ny.py` takes four public tables from the state's and New York City's open data sites, and turns them into one line for each ZIP code area. How to run it, what it says and what it never asks for: the top of the file. `test_ny.py` runs all of it on made-up data. `more.py` and `akaz_tools.py` are unchanged copies of the ones in JOB91f (pipeline-coast/), which has their own test, test_more.py.
- **Never ask these tables for every column.** The cleanup table has owners' names and home addresses, the well table has wells named after people.
- The script stops when a class or a status shows up that nobody has read the meaning of, when a download is far from the size it had on December 26, 2026, and when the state lists a site in class 1 (immediate danger).
- Children's lead is only shown for ZIP codes with 30 or more children tested and 10 or more at 5 or higher. A blank in the state's file means hidden, not zero. New York City isn't in that file.
- `names` gives New York's own limits for chloride, iron, manganese, sulfate, zinc, odor and color a name that says what they are for. EPA's list marks them health-based. They come in with pipeline/rule500.py (JOB112), so `names` runs after it.
- `places` holds 16 water systems named after one village, and the Seneca Nation's Sullivan Hollow. A row only gets through when the Census point of that village lies in the ZIP code area.
- `check` also counts whether a site number or a well number stands for more than one place. On December 27, 2026 none did.
- `app` ties the systems in `served_zips.csv` to ZIP code areas that EPA's map of them doesn't reach, like New York City's to Roosevelt Island (10044). Systems that EPA draws in the wrong place are in pipeline-us/places/map_wrong-NY.csv and NY.csv.
