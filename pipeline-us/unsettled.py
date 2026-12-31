"""Alabama's ZIP codes where the records don't show which water system serves the most homes, and spots that EPA's computer put in the wrong place. Runs after told_epa.py, on its rows.

usage: .venv/bin/python -B -I pipeline-us/unsettled.py <data folder> <XX> <rows.csv> <unsettled.csv> "<day>"      rewrites rows.csv and <rows.csv>.order.csv

do=open  the first system of that ZIP area keeps its place, and its tie says that other systems may also serve homes there and that the records don't show which one serves the most.
         Where only EPA's computer had it there, a tie takes the place of its share of the land. No other system's rows change.
do=cut   one piece of an outline is in the wrong place: a cut row for by_hand.py. place is a point in that piece. The ZIP areas it was in need do=off.
do=off   that system goes out of that ZIP area.
"""
import csv, json, sys
from pathlib import Path

FIELDS = ["state", "pwsid", "do", "zip", "places_en", "places_es", "basis", "people"]
WORDS = ("in this ZIP code, where other systems may also serve homes. The records we have don't show which one serves the most",
         "en este código postal, donde es posible que otros sistemas también den servicio a casas. Los registros que tenemos no muestran cuál da servicio a más casas")


def number(t):
    """How the app orders a list (src/lib/lookup.ts): half of the people first, then the larger share."""
    n, share = t.get("people") or 0, t.get("share") or 0
    return 1 + n if n >= .5 else max(share, n)


def listed(rows, ties):
    """{ZIP area: {system: its tie}} once by_hand.py has put these rows in."""
    out = {q: {p: dict(t) for p, t in s.items()} for q, s in ties.items()}
    for r in rows:
        if r["do"] in ("untie", "unmap"):
            for q in [r["zip"]] if r["zip"] else list(out):
                if out.get(q, {}).get(r["pwsid"], {}).get("match") == "overlap":
                    del out[q][r["pwsid"]]
    for r in rows:
        if r["do"] == "tie":
            t = out.setdefault(r["zip"], {}).setdefault(r["pwsid"], {"match": "zip_listed"})
            t["people"] = float(r["people"]) if r["people"] else 0
    return out


def settle(st, rows, ties, todo, day):
    """Returns the new rows and what was done. Raises ValueError where a line of todo can't be right."""
    rows, said = [dict(r) for r in rows], []
    row = lambda p, do, q, en="", es="", basis="", people="": dict(zip(FIELDS, (st, p, do, q, en, es, basis, people)))
    for t in todo:
        p, q = t["pwsid"], t["zip"]
        if t["do"] == "cut":
            rows.append(row(p, "cut", "", t["place"], "", f"{t['why']} (worked out {day})"))
        elif t["do"] == "off":
            if p not in ties.get(q, {}):
                raise ValueError(f"{q} {p}: it isn't there")
            rows = [r for r in rows if (r["pwsid"], r["zip"]) != (p, q)] + [row(p, "untie", q, basis=f"{t['why']} (worked out {day})")]
            if not any(p in s for z, s in listed(rows, ties).items()):
                raise ValueError(f"{p} would be left with no ZIP area")
        elif t["do"] != "open":
            raise ValueError(f"{t['do']}: a word this script doesn't know")
    for t in [t for t in todo if t["do"] == "open"]:
        q = t["zip"]
        here = sorted(listed(rows, ties).get(q, {}).items(), key=lambda x: -number(x[1]))
        if len(here) < 2 or number(here[0][1]) <= number(here[1][1]):
            raise ValueError(f"{q}: needs two systems or more, and one that is first by its number")
        p, tie = here[0]
        why = f"the first of the list, but the records don't settle it: {t['why']} (worked out {day})"
        mine = [r for r in rows if (r["pwsid"], r["zip"], r["do"]) == (p, q, "tie")]
        if tie["match"] == "overlap":
            rows = [r for r in rows if (r["pwsid"], r["zip"]) != (p, q)]
            rows += [row(p, "untie", q, basis=f"EPA's computer drew it here; its tie says more than the share of the land (worked out {day})"),
                     row(p, "tie", q, *WORDS, why, max(tie.get("people") or 0, tie.get("share") or 0))]
        else:
            mine[0].update(places_en=WORDS[0], places_es=WORDS[1], basis=mine[0]["basis"] + "; " + why)
        said.append(f"open {q}: {p} stays first of {len(here)}")
    rows.sort(key=lambda r: (r["pwsid"], r["do"] != "unmap", r["do"] != "cut", r["zip"], r["do"] == "tie"))
    return rows, said


def main(a):
    if len(a) != 5:
        sys.exit(__doc__)
    table = lambda f: list(csv.DictReader(open(f, encoding="utf-8", newline="")))
    ties = {r["zcta"]: {s["pwsid"]: s for s in r["systems"]} for r in json.loads((Path(a[0]) / "zcta-water.json").read_text(encoding="utf-8"))["rows"]}
    todo, numbers = table(a[3]), a[2] + ".order.csv"
    try:
        rows, said = settle(a[1], table(a[2]), ties, todo, a[4])
    except ValueError as e:
        sys.exit(f"STOP: {e}. Nothing was written.")
    off = {(t["zip"], t["pwsid"]) for t in todo if t["do"] == "off"}
    order = table(numbers)
    for f, fields, out in ((a[2], FIELDS, rows), (numbers, list(order[0]), [r for r in order if (r["zip"], r["pwsid"]) not in off])):
        with open(f, "w", encoding="utf-8", newline="") as h:
            w = csv.DictWriter(h, fields, lineterminator="\n")
            w.writeheader()
            w.writerows(out)
    print("\n".join("  " + x for x in said))
    print(f"{a[1]}: {len(said)} ZIP areas say so, {len(off)} ties gone, {sum(t['do'] == 'cut' for t in todo)} pieces to cut, {len(rows)} rows")


if __name__ == "__main__":
    main(sys.argv[1:])
