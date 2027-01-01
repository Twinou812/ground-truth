"""Only Oregon's boil and do-not-drink notices, without downloading the rest again.

  python -I pipeline-coast/or_notices.py SAVED_PAGE DATE public/data/OR/local-facts.json    # the page saved from NOTICE_PAGE on DATE (2027-01-01)

Why not or.py's map layer: on January 1, 2027 the layer had 26 notices and the page 31. The layer leaves out every notice for part of a system, and it was a day
behind. So the page is what counts. It must hold every row it says it has, and every row of it must be open. Anything else stops the run, and nothing is written.
Every other line of the file stays as it is. The words of each notice are or.py's own.

A notice we showed that isn't on the page any more: nobody told us that it ended, only that the list doesn't have it. The report says just that, for
ENDED_DAYS days, and then the line goes. Where the same ZIP codes have it on the page under another number, or the person should look twice, the log says so.
"""
import datetime as dt, html, importlib, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
o = importlib.import_module("or")
m = o.m
ENDED_DAYS = 14
OWN_NAMES = {"Mckee Bridge": "McKee Bridge"}      # the one name that was mended by hand in the app's file


def cells(row):
    return [" ".join(html.unescape(re.sub(r"<[^>]+>", " ", c)).split()) for c in re.findall(r"(?is)<t[dh]\b[^>]*>(.*?)</t[dh]>", row)]


def page_rows(text):
    rows, seen = [], 0
    for r in re.findall(r"(?is)<tr\b[^>]*>(.*?)</tr>", text):
        c = cells(r)
        if len(c) == 13 and re.fullmatch(r"\d{5}", c[2]):
            if c[10] != "Open":
                sys.exit(f"a row that isn't open: {c}")
            d = dt.datetime.strptime(c[9], "%b %d, %Y").replace(tzinfo=dt.timezone.utc)
            rows.append({"PWS_Number": c[2], "Advisory_Type": c[7], "Advisory_Reason": c[8], "Begin_Date": int(d.timestamp() * 1000), "Area_Affected": c[11]})
        elif len(c) > 2 and re.search(r"inventory\.php\?pwsno=", r):
            sys.exit(f"a row we can't read: {c}")
    seen = len(set(re.findall(r"inventory\.php\?pwsno=(\d+)", text)))
    if not rows or seen != len({r["PWS_Number"] for r in rows}) or "Advisories currently in effect only" not in text:
        sys.exit(f"{len(rows)} rows read, {seen} systems on the page, or the page's heading changed. Look before going on")
    return rows


def ended(old, day):
    """The line for a notice that was in our file and isn't on the page."""
    got = re.match(r"On (.+?, \d{4}), the state's list showed (a .+? notice|a notice not to .+?) for (.+?)(?:, in place since .+)?\.$", old["en"]["one"])
    es = re.match(r"El (.+? de \d{4}), la lista del estado mostraba (un aviso de .+?) para (.+?)(?:, vigente desde .+)?\.$", old["es"]["one"])
    if not got or not es:
        sys.exit(f"can't read our own line: {old['en']['one']}")
    return m.fact(old["key"].replace("boil_", "offlist_"), "water", o.NOTICE_PAGE, old["zips"],
        (f"On {m.day_en(day)}, the state's list of open notices no longer had {got[3]}. On {got[1]} it showed {got[2]} there.",
         "We didn't see what the state says about how it ended. If nobody told you that it did, ask your water system before you use the water as it comes.",
         "Oregon Health Authority, Drinking Water Services."),
        (f"El {m.day_es(day)}, la lista estatal de avisos vigentes ya no tenía a {es[3]}. El {es[1]} mostraba ahí {es[2]}.",
         "No vimos lo que dice el estado sobre cómo terminó. Si nadie le avisó que terminó, pregunte a su sistema de agua antes de usar el agua como sale.",
         "Autoridad de Salud de Oregón (OHA), Servicios de Agua Potable."))


def main(page, day, file):
    day, file = dt.date.fromisoformat(day), Path(file)
    rows = page_rows(Path(page).read_text(encoding="utf-8", errors="replace"))
    real = o.OR.raw_json
    o.OR.raw_json = lambda name: {"checked": day.isoformat(), "rows": [dict(r) for r in rows]} if name == "notices.json" else real(name)
    new = o.notices()
    for f in new:
        for side in ("en", "es"):
            for a, b in OWN_NAMES.items():
                f[side] = {k: v.replace(a, b) for k, v in f[side].items()}
    want = {"boil_OR41" + r["PWS_Number"] for r in rows}
    if {f["key"] for f in new} != want:
        sys.exit(f"on the page and not placed: {sorted(want - {f['key'] for f in new})}. Nothing written")
    d = json.loads(file.read_text(encoding="utf-8"))
    old = {f["key"]: f for f in d["facts"] if f["key"].startswith("boil_")}
    keep = [f for f in d["facts"] if f["key"].startswith("offlist_") and f["key"].replace("offlist_", "boil_") not in want
            and (day - dt.datetime.strptime(re.match(r"On (.+?, \d{4}),", f["en"]["one"])[1], "%B %d, %Y").date()).days < ENDED_DAYS]
    gone = [ended(old[k], day) for k in sorted(set(old) - want)]
    rest = [f for f in d["facts"] if not f["key"].startswith(("boil_", "offlist_"))]
    d["facts"] = new + gone + keep + rest
    src = next(s for s in d["meta"]["sources"] if s["name"] == "Oregon Health Authority, water advisories")
    src |= {"url": o.NOTICE_PAGE, "pulled": day.isoformat()}
    d["meta"]["notes"] = re.sub(r"Notices are what the state's list showed on \d{4}-\d\d-\d\d\.", f"Notices are what the state's list showed on {day}.", d["meta"]["notes"])
    file.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    print(f"new: {sorted(want - set(old))}\noff the list: {sorted(set(old) - want)}\n{len(new)} notices, {len(gone) + len(keep)} off the list, {len(rest)} other lines as they were")


if __name__ == "__main__":
    main(*sys.argv[1:])
