"""Does the note in zcta.json say which ZIP areas a state leaves out, and why, once some have moved?

usage: .venv/bin/python -I pipeline-us/test_line_zips.py      (needs no data)
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from line_zips import tell

NOTE = "A ZCTA is an area. 3 ZCTAs touch New Mexico but lie mostly in another state and are excluded: 73933, 86504, 87328 In 87052 the point was moved a little."
WHY = "By their people and mail, not their land (pipeline-us/zip_state.py):"
one = tell(NOTE, ["87328"], ["86515"])
assert one == ("A ZCTA is an area. 2 ZCTAs touch New Mexico but lie mostly in another state and are excluded: 73933, 86504. "
               f"{WHY} 87328 included; 86515 excluded. In 87052 the point was moved a little."), one
two = tell(one, [], ["79837"])                     # a later move joins the first
assert f"{WHY} 87328 included; 79837, 86515 excluded. In 87052" in two and two.count(WHY) == 1 and "2 ZCTAs" in two, two
assert tell(two, [], ["79837"]) == two             # the same move told twice
back = tell(two, ["79837"], [])
assert "79837, 87328 included; 86515 excluded" in back, back
last = tell("5 rows. 1 ZCTAs touch Texas but lie mostly in another state and are excluded: 79837", ["79837"], [])
assert last == f"5 rows. 0 ZCTAs touch Texas but lie mostly in another state and are excluded: none. {WHY} 79837 included.", last
print("line_zips: 5 passed")
